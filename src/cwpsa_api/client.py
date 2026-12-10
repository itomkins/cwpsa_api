"""Top-level ConnectWise Manage API client."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.auth import BasicAuth
from cwpsa_api.codebase import discover_codebase
from cwpsa_api.modules.company import CompanyModule
from cwpsa_api.modules.configurations import ConfigurationsModule
from cwpsa_api.modules.expense import ExpenseModule
from cwpsa_api.modules.finance import FinanceModule
from cwpsa_api.modules.marketing import MarketingModule
from cwpsa_api.modules.procurement import ProcurementModule
from cwpsa_api.modules.project import ProjectModule
from cwpsa_api.modules.sales import SalesModule
from cwpsa_api.modules.schedule import ScheduleModule
from cwpsa_api.modules.service import ServiceModule
from cwpsa_api.modules.system import SystemModule
from cwpsa_api.modules.time import TimeModule
from cwpsa_api.transport import HttpTransport


class ConnectWiseClient:
    """Entry point for the ConnectWise Manage REST API.

    Usage::

        # Auto-discover base URL from host + company_id
        client = ConnectWiseClient(
            company_id="myco",
            public_key="abc",
            private_key="xyz",
            client_id="uuid",
            host="api-eu.myconnectwise.net",
        )

        # Or provide the full API URL directly
        client = ConnectWiseClient(
            company_id="myco",
            public_key="abc",
            private_key="xyz",
            client_id="uuid",
            api_url="https://cw.example.com/v4_6_release/apis/3.0",
        )

    When *api_url* is provided, *host* and *codebase* are ignored.

    Supports context-manager protocol for clean resource teardown::

        with ConnectWiseClient(...) as cw:
            companies = cw.company.companies.get()
    """

    def __init__(
        self,
        company_id: str,
        public_key: str,
        private_key: str,
        client_id: str,
        *,
        api_url: str | None = None,
        host: str = "api-na.myconnectwise.net",
        codebase: str | None = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
    ) -> None:
        if api_url is not None:
            base_url = api_url.rstrip("/")
        else:
            if codebase is None:
                codebase = discover_codebase(host, company_id)
            base_url = f"https://{host}/{codebase}/apis/3.0"

        self._transport = HttpTransport(
            base_url,
            BasicAuth(company_id, public_key, private_key, client_id),
            timeout=timeout,
            max_retries=max_retries,
            backoff_factor=backoff_factor,
        )

    # ------------------------------------------------------------------
    # Modules
    # ------------------------------------------------------------------

    @cached_property
    def company(self) -> CompanyModule:
        return CompanyModule(self._transport)

    @cached_property
    def configurations(self) -> ConfigurationsModule:
        return ConfigurationsModule(self._transport)

    @cached_property
    def expense(self) -> ExpenseModule:
        return ExpenseModule(self._transport)

    @cached_property
    def finance(self) -> FinanceModule:
        return FinanceModule(self._transport)

    @cached_property
    def marketing(self) -> MarketingModule:
        return MarketingModule(self._transport)

    @cached_property
    def procurement(self) -> ProcurementModule:
        return ProcurementModule(self._transport)

    @cached_property
    def project(self) -> ProjectModule:
        return ProjectModule(self._transport)

    @cached_property
    def sales(self) -> SalesModule:
        return SalesModule(self._transport)

    @cached_property
    def schedule(self) -> ScheduleModule:
        return ScheduleModule(self._transport)

    @cached_property
    def service(self) -> ServiceModule:
        return ServiceModule(self._transport)

    @cached_property
    def system(self) -> SystemModule:
        return SystemModule(self._transport)

    @cached_property
    def time(self) -> TimeModule:
        return TimeModule(self._transport)

    # ------------------------------------------------------------------
    # Escape hatch
    # ------------------------------------------------------------------

    @property
    def transport(self) -> HttpTransport:
        """Direct access to the HTTP transport for unlisted endpoints."""
        return self._transport

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP client and release resources."""
        self._transport.close()

    def __enter__(self) -> ConnectWiseClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
