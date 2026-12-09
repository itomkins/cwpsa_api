"""Procurement module — purchase orders, products, catalog, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ProcurementModule(Module):
    _module_path = "procurement"

    @cached_property
    def purchase_orders(self) -> Endpoint:
        return self._endpoint("purchaseorders")

    @cached_property
    def purchase_order_statuses(self) -> Endpoint:
        return self._endpoint("purchaseorderstatuses")

    @cached_property
    def products(self) -> Endpoint:
        return self._endpoint("products")

    @cached_property
    def catalog(self) -> Endpoint:
        return self._endpoint("catalog")

    @cached_property
    def categories(self) -> Endpoint:
        return self._endpoint("categories")

    @cached_property
    def manufacturers(self) -> Endpoint:
        return self._endpoint("manufacturers")

    @cached_property
    def adjustments(self) -> Endpoint:
        return self._endpoint("adjustments")

    @cached_property
    def types(self) -> Endpoint:
        return self._endpoint("types")

    @cached_property
    def warehouses(self) -> Endpoint:
        return self._endpoint("warehouses")

    @cached_property
    def pricing_schedules(self) -> Endpoint:
        return self._endpoint("pricingschedules")

    @cached_property
    def rma_dispositions(self) -> Endpoint:
        return self._endpoint("RMADispositions")

    @cached_property
    def rma_actions(self) -> Endpoint:
        return self._endpoint("rmaActions")

    @cached_property
    def rma_statuses(self) -> Endpoint:
        return self._endpoint("rmaStatuses")

    @cached_property
    def rma_tags(self) -> Endpoint:
        return self._endpoint("rmaTags")

    @cached_property
    def shipment_methods(self) -> Endpoint:
        return self._endpoint("shipmentmethods")

    @cached_property
    def unit_of_measures(self) -> Endpoint:
        return self._endpoint("unitOfMeasures")

    @cached_property
    def sub_categories(self) -> Endpoint:
        return self._endpoint("subcategories")
