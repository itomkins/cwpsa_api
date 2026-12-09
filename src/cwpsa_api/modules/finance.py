"""Finance module — agreements, invoices, tax codes, billing, GL, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class FinanceModule(Module):
    _module_path = "finance"

    @cached_property
    def agreements(self) -> Endpoint:
        return self._endpoint("agreements")

    @cached_property
    def agreement_types(self) -> Endpoint:
        return self._endpoint("agreementTypes")

    @cached_property
    def invoices(self) -> Endpoint:
        return self._endpoint("invoices")

    @cached_property
    def closed_invoices(self) -> Endpoint:
        return self._endpoint("closedInvoices")

    @cached_property
    def tax_codes(self) -> Endpoint:
        return self._endpoint("taxCodes")

    @cached_property
    def billing_setups(self) -> Endpoint:
        return self._endpoint("billingSetups")

    @cached_property
    def billing_cycles(self) -> Endpoint:
        return self._endpoint("billingCycles")

    @cached_property
    def billing_statuses(self) -> Endpoint:
        return self._endpoint("billingStatuses")

    @cached_property
    def billing_terms(self) -> Endpoint:
        return self._endpoint("billingTerms")

    @cached_property
    def currencies(self) -> Endpoint:
        return self._endpoint("currencies")

    @cached_property
    def gl_accounts(self) -> Endpoint:
        return self._endpoint("glAccounts")

    @cached_property
    def gl_captions(self) -> Endpoint:
        return self._endpoint("glCaptions")

    @cached_property
    def gl_paths(self) -> Endpoint:
        return self._endpoint("glpaths")

    @cached_property
    def accounting(self) -> Endpoint:
        return self._endpoint("accounting")

    @cached_property
    def accounting_packages(self) -> Endpoint:
        return self._endpoint("accountingPackages")

    @cached_property
    def accounting_package_setup(self) -> Endpoint:
        return self._endpoint("accountingPackageSetup")

    @cached_property
    def delivery_methods(self) -> Endpoint:
        return self._endpoint("deliveryMethods")

    @cached_property
    def invoice_templates(self) -> Endpoint:
        return self._endpoint("invoiceTemplates")

    @cached_property
    def invoice_email_templates(self) -> Endpoint:
        return self._endpoint("invoiceEmailTemplates")

    @cached_property
    def batch_setups(self) -> Endpoint:
        return self._endpoint("batchSetups")

    @cached_property
    def tax_integrations(self) -> Endpoint:
        return self._endpoint("taxIntegrations")
