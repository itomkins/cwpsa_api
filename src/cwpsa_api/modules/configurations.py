"""Configurations module — configuration types, served under /company/configurations."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ConfigurationsModule(Module):
    _module_path = "company/configurations"

    @cached_property
    def types(self) -> Endpoint:
        return self._endpoint("types")
