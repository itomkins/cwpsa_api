"""Time module — time entries, sheets, work types, work roles."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class TimeModule(Module):
    _module_path = "time"

    @cached_property
    def entries(self) -> Endpoint:
        return self._endpoint("entries")

    @cached_property
    def sheets(self) -> Endpoint:
        return self._endpoint("sheets")

    @cached_property
    def accruals(self) -> Endpoint:
        return self._endpoint("accruals")

    @cached_property
    def work_types(self) -> Endpoint:
        return self._endpoint("workTypes")

    @cached_property
    def work_roles(self) -> Endpoint:
        return self._endpoint("workRoles")
