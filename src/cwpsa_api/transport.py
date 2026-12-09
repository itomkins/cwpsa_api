"""HTTP transport layer — authentication, retries, rate-limit backoff."""

from __future__ import annotations

import base64
import time
from collections.abc import Mapping
from typing import Any

import httpx

from cwpsa_api.exceptions import (
    AuthenticationError,
    ConnectWiseError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
)

_STATUS_MAP: dict[int, type[ConnectWiseError]] = {
    401: AuthenticationError,
    403: ForbiddenError,
    404: NotFoundError,
    429: RateLimitError,
}


class HttpTransport:
    """Low-level HTTP client with ConnectWise auth, retry, and error mapping.

    All API requests flow through :meth:`request`.  Higher layers
    (``Endpoint``, modules, ``ConnectWiseClient``) never touch ``httpx``
    directly.
    """

    def __init__(
        self,
        base_url: str,
        company_id: str,
        public_key: str,
        private_key: str,
        client_id: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._backoff_factor = backoff_factor

        # Build auth header once: Basic base64(companyId+publicKey:privateKey)
        credentials = f"{company_id}+{public_key}:{private_key}"
        b64 = base64.b64encode(credentials.encode()).decode()

        self._client = httpx.Client(
            base_url=self._base_url,
            headers={
                "Authorization": f"Basic {b64}",
                "clientId": client_id,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=timeout,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> httpx.Response:
        """Send an HTTP request with retry and error handling.

        Args:
            method: HTTP method (GET, POST, PATCH, PUT, DELETE).
            path: API path relative to base URL (e.g. ``service/tickets``).
            params: Query parameters.
            json: JSON-serialisable request body.

        Returns:
            The ``httpx.Response`` on success (2xx).

        Raises:
            ConnectWiseError: (or a subclass) on any non-2xx response.
        """
        url = f"/{path.lstrip('/')}"
        last_exc: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                resp = self._client.request(method, url, params=params, json=json)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    time.sleep(self._compute_wait(None, attempt))
                    continue
                raise ConnectWiseError(f"HTTP request failed: {exc}") from exc

            if resp.is_success:
                return resp

            # Retry on 429 or 5xx
            if resp.status_code == 429 or resp.status_code >= 500:
                last_exc = self._make_exception(resp)
                if attempt < self._max_retries:
                    time.sleep(self._compute_wait(resp, attempt))
                    continue

            # Non-retryable error or retries exhausted
            raise self._make_exception(resp)

        # Unreachable: every path through the loop returns, raises, or retries,
        # and the last iteration cannot retry. Kept as a raise rather than a
        # fallback so that if it ever does become reachable it fails loudly.
        raise ConnectWiseError(
            f"Request failed after {self._max_retries + 1} attempts"
        ) from last_exc

    def close(self) -> None:
        """Close the underlying ``httpx.Client``."""
        self._client.close()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_retry_after(resp: httpx.Response) -> float | None:
        """Extract ``Retry-After`` header as a float, or ``None``."""
        raw = resp.headers.get("Retry-After")
        if raw is not None:
            try:
                return float(raw)
            except ValueError:
                pass
        return None

    def _compute_wait(self, resp: httpx.Response | None, attempt: int) -> float:
        """Compute retry delay: prefer ``Retry-After`` header, fall back to exponential backoff."""
        if resp is not None:
            retry_after = self._parse_retry_after(resp)
            if retry_after is not None:
                return retry_after
        return self._backoff_factor * (2**attempt)

    @staticmethod
    def _error_message(resp: httpx.Response) -> str:
        """Describe a failure for whoever reads the traceback.

        Only the wording is uncertain here: the exception type and
        ``status_code`` carry the meaning, so falling back to the raw body
        costs polish rather than information.  ConnectWise answers some
        validation failures with a bare array of error objects instead of a
        ``{"message": ...}`` envelope, and reaching for ``.get`` on that
        raised ``AttributeError`` from inside the error path — turning a
        reportable 400 into a crash with no status code on it.
        """
        try:
            body = resp.json()
        except ValueError:
            return resp.text or f"HTTP {resp.status_code}"

        if isinstance(body, Mapping):
            message = body.get("message") or body.get("Message")
            if message:
                return str(message)

        return resp.text or f"HTTP {resp.status_code}"

    @staticmethod
    def _make_exception(resp: httpx.Response) -> ConnectWiseError:
        """Map an HTTP response to the appropriate exception type."""
        message = HttpTransport._error_message(resp)
        exc_cls = _STATUS_MAP.get(resp.status_code)

        if exc_cls is RateLimitError:
            return RateLimitError(
                message,
                status_code=resp.status_code,
                response=resp,
                retry_after=HttpTransport._parse_retry_after(resp),
            )

        if exc_cls is not None:
            return exc_cls(message, status_code=resp.status_code, response=resp)

        if 400 <= resp.status_code < 500:
            return ValidationError(message, status_code=resp.status_code, response=resp)

        if resp.status_code >= 500:
            return ServerError(message, status_code=resp.status_code, response=resp)

        return ConnectWiseError(message, status_code=resp.status_code, response=resp)
