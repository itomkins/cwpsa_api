"""Company module — companies, contacts, sites, configurations, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class CompanyModule(Module):
    _module_path = "company"

    @cached_property
    def companies(self) -> Endpoint:
        return self._endpoint("companies")

    @cached_property
    def contacts(self) -> Endpoint:
        return self._endpoint("contacts")

    @cached_property
    def configurations(self) -> Endpoint:
        return self._endpoint("configurations")

    @cached_property
    def communication_types(self) -> Endpoint:
        return self._endpoint("communicationTypes")

    @cached_property
    def company_type_associations(self) -> Endpoint:
        return self._endpoint("companyTypeAssociations")

    @cached_property
    def contact_type_associations(self) -> Endpoint:
        return self._endpoint("contactTypeAssociations")

    @cached_property
    def countries(self) -> Endpoint:
        return self._endpoint("countries")

    @cached_property
    def states(self) -> Endpoint:
        return self._endpoint("states")

    @cached_property
    def address_formats(self) -> Endpoint:
        return self._endpoint("addressFormats")

    @cached_property
    def note_types(self) -> Endpoint:
        return self._endpoint("noteTypes")

    @cached_property
    def ownership_types(self) -> Endpoint:
        return self._endpoint("ownershipTypes")

    @cached_property
    def payment_types(self) -> Endpoint:
        return self._endpoint("paymentTypes")

    @cached_property
    def market_descriptions(self) -> Endpoint:
        return self._endpoint("marketDescriptions")

    @cached_property
    def portal_configurations(self) -> Endpoint:
        return self._endpoint("portalConfigurations")

    @cached_property
    def team_roles(self) -> Endpoint:
        return self._endpoint("teamRoles")

    @cached_property
    def tracks(self) -> Endpoint:
        return self._endpoint("tracks")

    @cached_property
    def management(self) -> Endpoint:
        return self._endpoint("management")

    @cached_property
    def entity_types(self) -> Endpoint:
        return self._endpoint("entityTypes")

    @cached_property
    def expense_types(self) -> Endpoint:
        return self._endpoint("expenseTypes")
