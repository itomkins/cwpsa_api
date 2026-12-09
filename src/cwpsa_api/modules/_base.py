"""Base class for all ConnectWise API modules."""

from __future__ import annotations

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.transport import HttpTransport


class Module:
    """Base for API modules (Company, Service, etc.).

    Subclasses set ``_module_path`` and expose endpoints as
    ``cached_property`` attributes using :meth:`_endpoint`.
    """

    _module_path: str = ""

    def __init__(self, transport: HttpTransport) -> None:
        self._transport = transport

    def _endpoint(self, resource: str) -> Endpoint:
        """Build an :class:`Endpoint` for ``{_module_path}/{resource}``."""
        return Endpoint(self._transport, f"{self._module_path}/{resource}")
