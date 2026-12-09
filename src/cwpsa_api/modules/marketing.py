"""Marketing module — campaigns, groups."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class MarketingModule(Module):
    _module_path = "marketing"

    @cached_property
    def campaigns(self) -> Endpoint:
        return self._endpoint("campaigns")

    @cached_property
    def groups(self) -> Endpoint:
        return self._endpoint("groups")
