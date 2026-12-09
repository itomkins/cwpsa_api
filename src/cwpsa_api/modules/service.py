"""Service module — tickets, boards, priorities, SLAs, etc."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ServiceModule(Module):
    _module_path = "service"

    @cached_property
    def tickets(self) -> Endpoint:
        return self._endpoint("tickets")

    @cached_property
    def boards(self) -> Endpoint:
        return self._endpoint("boards")

    @cached_property
    def priorities(self) -> Endpoint:
        return self._endpoint("priorities")

    @cached_property
    def sources(self) -> Endpoint:
        return self._endpoint("sources")

    @cached_property
    def slas(self) -> Endpoint:
        return self._endpoint("SLAs")

    @cached_property
    def codes(self) -> Endpoint:
        return self._endpoint("codes")

    @cached_property
    def impacts(self) -> Endpoint:
        return self._endpoint("impacts")

    @cached_property
    def severities(self) -> Endpoint:
        return self._endpoint("severities")

    @cached_property
    def teams(self) -> Endpoint:
        return self._endpoint("teams")

    @cached_property
    def team_members(self) -> Endpoint:
        return self._endpoint("teamMembers")

    @cached_property
    def locations(self) -> Endpoint:
        return self._endpoint("locations")

    @cached_property
    def templates(self) -> Endpoint:
        return self._endpoint("templates")

    @cached_property
    def ticket_links(self) -> Endpoint:
        return self._endpoint("ticketLinks")

    @cached_property
    def knowledge_base_articles(self) -> Endpoint:
        return self._endpoint("knowledgeBaseArticles")

    @cached_property
    def knowledge_base_categories(self) -> Endpoint:
        return self._endpoint("knowledgeBaseCategories")

    @cached_property
    def surveys(self) -> Endpoint:
        return self._endpoint("surveys")

    @cached_property
    def email_templates(self) -> Endpoint:
        return self._endpoint("emailTemplates")
