"""Project module — projects, phases, statuses, tickets."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ProjectModule(Module):
    _module_path = "project"

    @cached_property
    def projects(self) -> Endpoint:
        return self._endpoint("projects")

    @cached_property
    def phases(self) -> Endpoint:
        return self._endpoint("phases")

    @cached_property
    def statuses(self) -> Endpoint:
        return self._endpoint("statuses")

    @cached_property
    def tickets(self) -> Endpoint:
        return self._endpoint("tickets")
