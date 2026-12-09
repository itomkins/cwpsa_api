"""Configurations module — top-level configuration types."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ConfigurationsModule(Module):
    _module_path = "configurations"

    @cached_property
    def types(self) -> Endpoint:
        return self._endpoint("types")
