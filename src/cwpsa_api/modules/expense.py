"""Expense module — entries, types, reports, classifications."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ExpenseModule(Module):
    _module_path = "expense"

    @cached_property
    def entries(self) -> Endpoint:
        return self._endpoint("entries")

    @cached_property
    def types(self) -> Endpoint:
        return self._endpoint("types")

    @cached_property
    def reports(self) -> Endpoint:
        return self._endpoint("reports")

    @cached_property
    def classifications(self) -> Endpoint:
        return self._endpoint("classifications")

    @cached_property
    def payment_types(self) -> Endpoint:
        return self._endpoint("paymentTypes")
