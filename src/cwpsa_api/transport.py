"""HTTP transport layer — authentication, retries, rate-limit backoff."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Mapping
from contextlib import AbstractContextManager, nullcontext
from typing import Any

import httpx

from cwpsa_api.auth import Auth
from cwpsa_api.exceptions import (
    AuthenticationError,
    ConnectWiseError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
)

# The library only emits. Handlers, levels and formatting are the
# application's business, so none are configured here.
logger = logging.getLogger(__name__)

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
        auth: Auth,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
        serialize_requests: bool = False,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._backoff_factor = backoff_factor
        self._auth = auth
        self._request_count = 0
        self._count_lock = threading.Lock()
        # Held around the HTTP send only. The auth headers are fetched and the
        # backoff sleep happens outside it, so a thread waiting out its own 429
        # does not stall every other thread sharing this client.
        self._send_lock: AbstractContextManager[object] = (
            threading.Lock() if serialize_requests else nullcontext()
        )

        # Only what is not a credential lives on the client. Auth headers are
        # asked for on each attempt (see ``request``), so one that expires can
        # be renewed between requests.
        self._client = httpx.Client(
            base_url=self._base_url,
            headers={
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
        # Two separate bounds. ``retries`` counts backoff retries for transient
        # failures and is capped by ``max_retries``. ``refreshed`` allows one
        # immediate retry after a 401, if the auth says it renewed its
        # credential; it costs no backoff retry and can happen only once.
        retries = 0
        refreshed = False

        while True:
            with self._count_lock:
                self._request_count += 1
            headers = dict(self._auth.headers())
            try:
                with self._send_lock:
                    resp = self._client.request(
                        method, url, params=params, json=json, headers=headers
                    )
            except httpx.HTTPError as exc:
                # The exception's type and message only, never its repr: an
                # httpx error can carry the request, and the request carries
                # the Authorization header.
                reason = f"{type(exc).__name__}: {exc}"
                if retries < self._max_retries:
                    wait = self._compute_wait(None, retries)
                    self._log_retry(method, path, retries, reason, wait)
                    time.sleep(wait)
                    retries += 1
                    continue
                self._log_exhausted(method, path, retries, reason)
                raise ConnectWiseError(f"HTTP request failed: {exc}") from exc

            if resp.is_success:
                return resp

            if resp.status_code == 401 and not refreshed and self._auth.refresh():
                refreshed = True
                logger.info(
                    "%s %s: HTTP 401; auth renewed its credential, retrying once", method, path
                )
                continue

            # Retry on 429 or 5xx
            if resp.status_code == 429 or resp.status_code >= 500:
                reason = f"HTTP {resp.status_code}"
                if retries < self._max_retries:
                    wait = self._compute_wait(resp, retries)
                    self._log_retry(method, path, retries, reason, wait)
                    time.sleep(wait)
                    retries += 1
                    continue
                self._log_exhausted(method, path, retries, reason)

            # Non-retryable error or retries exhausted
            raise self._make_exception(resp)

    @property
    def request_count(self) -> int:
        """HTTP attempts made so far, retries included.

        Every attempt spends ConnectWise's rate budget the same way, so a retry
        counts exactly as the first try did. That is also why the count cannot
        be reconstructed by the caller, who sees one call either way.
        """
        return self._request_count

    def close(self) -> None:
        """Close the underlying ``httpx.Client``."""
        self._client.close()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _log_retry(self, method: str, path: str, retries: int, reason: str, wait: float) -> None:
        logger.warning(
            "%s %s: attempt %d of %d failed (%s); retrying in %.1fs",
            method,
            path,
            retries + 1,
            self._max_retries + 1,
            reason,
            wait,
        )

    def _log_exhausted(self, method: str, path: str, retries: int, reason: str) -> None:
        logger.warning(
            "%s %s: giving up after %d attempt%s (%s)",
            method,
            path,
            retries + 1,
            "" if retries == 0 else "s",
            reason,
        )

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
