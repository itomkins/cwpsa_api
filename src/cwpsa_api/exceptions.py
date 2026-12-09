"""Exception hierarchy for ConnectWise Manage API errors."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import httpx


class ConnectWiseError(Exception):
    """Base exception for all ConnectWise API errors."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        response: httpx.Response | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.response = response
        super().__init__(message)


class AuthenticationError(ConnectWiseError):
    """401 Unauthorized — invalid credentials or expired keys."""


class ForbiddenError(ConnectWiseError):
    """403 Forbidden — valid credentials but insufficient permissions."""


class NotFoundError(ConnectWiseError):
    """404 Not Found — resource does not exist."""


class ValidationError(ConnectWiseError):
    """400/422 — request body or parameters failed validation."""


class RateLimitError(ConnectWiseError):
    """429 Too Many Requests — rate limit exceeded."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = 429,
        response: httpx.Response | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code, response=response)
        self.retry_after = retry_after


class ServerError(ConnectWiseError):
    """5xx — ConnectWise server-side error."""
