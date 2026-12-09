"""System module — members, info, departments, locations, callbacks, documents, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class SystemModule(Module):
    _module_path = "system"

    @cached_property
    def members(self) -> Endpoint:
        return self._endpoint("members")

    @cached_property
    def info(self) -> Endpoint:
        return self._endpoint("info")

    @cached_property
    def departments(self) -> Endpoint:
        return self._endpoint("departments")

    @cached_property
    def locations(self) -> Endpoint:
        return self._endpoint("locations")

    @cached_property
    def callbacks(self) -> Endpoint:
        return self._endpoint("callbacks")

    @cached_property
    def documents(self) -> Endpoint:
        return self._endpoint("documents")

    @cached_property
    def audit_trail(self) -> Endpoint:
        return self._endpoint("audittrail")

    @cached_property
    def custom_reports(self) -> Endpoint:
        return self._endpoint("customReports")

    @cached_property
    def security_roles(self) -> Endpoint:
        return self._endpoint("securityRoles")

    @cached_property
    def my_account(self) -> Endpoint:
        return self._endpoint("myAccount")

    @cached_property
    def my_company(self) -> Endpoint:
        return self._endpoint("myCompany")

    @cached_property
    def my_members(self) -> Endpoint:
        return self._endpoint("myMembers")

    @cached_property
    def my_security(self) -> Endpoint:
        return self._endpoint("mySecurity")

    @cached_property
    def api_members(self) -> Endpoint:
        return self._endpoint("apiMembers")

    @cached_property
    def email_connectors(self) -> Endpoint:
        return self._endpoint("emailConnectors")

    @cached_property
    def integrator_logins(self) -> Endpoint:
        return self._endpoint("integratorlogins")

    @cached_property
    def integrator_tags(self) -> Endpoint:
        return self._endpoint("integratorTags")

    @cached_property
    def kpis(self) -> Endpoint:
        return self._endpoint("kpis")

    @cached_property
    def kpi_categories(self) -> Endpoint:
        return self._endpoint("kpiCategories")

    @cached_property
    def menu_entries(self) -> Endpoint:
        return self._endpoint("menuEntries")

    @cached_property
    def reports(self) -> Endpoint:
        return self._endpoint("reports")

    @cached_property
    def surveys(self) -> Endpoint:
        return self._endpoint("surveys")

    @cached_property
    def time_zones(self) -> Endpoint:
        return self._endpoint("cwTimeZones")

    @cached_property
    def document_types(self) -> Endpoint:
        return self._endpoint("documentTypes")

    @cached_property
    def bundles(self) -> Endpoint:
        return self._endpoint("bundles")

    @cached_property
    def certifications(self) -> Endpoint:
        return self._endpoint("certifications")

    @cached_property
    def skills(self) -> Endpoint:
        return self._endpoint("skills")

    @cached_property
    def links(self) -> Endpoint:
        return self._endpoint("links")

    @cached_property
    def notifications(self) -> Endpoint:
        return self._endpoint("notificationRecipients")

    @cached_property
    def workflows(self) -> Endpoint:
        return self._endpoint("workflows")

    @cached_property
    def in_out_boards(self) -> Endpoint:
        return self._endpoint("inOutBoards")

    @cached_property
    def in_out_types(self) -> Endpoint:
        return self._endpoint("inOutTypes")

    @cached_property
    def user_defined_fields(self) -> Endpoint:
        return self._endpoint("userDefinedFields")

    @cached_property
    def sso_configurations(self) -> Endpoint:
        return self._endpoint("ssoConfigurations")

    @cached_property
    def sso_users(self) -> Endpoint:
        return self._endpoint("ssoUsers")
