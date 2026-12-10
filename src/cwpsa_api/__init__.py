"""cwpsa_api — lightweight Python wrapper for the ConnectWise Manage PSA REST API."""

from cwpsa_api.client import ConnectWiseClient
from cwpsa_api.credentials import CredentialsError, connect_from_file
from cwpsa_api.endpoint import Endpoint
from cwpsa_api.exceptions import (
    AuthenticationError,
    ConnectWiseError,
    ForbiddenError,
    NotFoundError,
    PaginationLimitError,
    RateLimitError,
    ServerError,
    UnexpectedResponseError,
    ValidationError,
)

__all__ = [
    "ConnectWiseClient",
    "connect_from_file",
    "CredentialsError",
    "Endpoint",
    "AuthenticationError",
    "ConnectWiseError",
    "ForbiddenError",
    "NotFoundError",
    "PaginationLimitError",
    "RateLimitError",
    "ServerError",
    "UnexpectedResponseError",
    "ValidationError",
]

__version__ = "0.5.0"
