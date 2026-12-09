"""Sales module — opportunities, activities, stages, orders, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class SalesModule(Module):
    _module_path = "sales"

    @cached_property
    def opportunities(self) -> Endpoint:
        return self._endpoint("opportunities")

    @cached_property
    def activities(self) -> Endpoint:
        return self._endpoint("activities")

    @cached_property
    def stages(self) -> Endpoint:
        return self._endpoint("stages")

    @cached_property
    def orders(self) -> Endpoint:
        return self._endpoint("orders")

    @cached_property
    def commissions(self) -> Endpoint:
        return self._endpoint("commissions")

    @cached_property
    def probabilities(self) -> Endpoint:
        return self._endpoint("probabilities")

    @cached_property
    def roles(self) -> Endpoint:
        return self._endpoint("roles")

    @cached_property
    def quotas(self) -> Endpoint:
        return self._endpoint("quotas")

    @cached_property
    def sales_teams(self) -> Endpoint:
        return self._endpoint("salesTeams")
