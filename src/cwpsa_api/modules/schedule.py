"""Schedule module — entries, types, statuses, calendars, holidays."""

from __future__ import annotations

from functools import cached_property

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules._base import Module


class ScheduleModule(Module):
    _module_path = "schedule"

    @cached_property
    def entries(self) -> Endpoint:
        return self._endpoint("entries")

    @cached_property
    def types(self) -> Endpoint:
        return self._endpoint("types")

    @cached_property
    def statuses(self) -> Endpoint:
        return self._endpoint("statuses")

    @cached_property
    def calendars(self) -> Endpoint:
        return self._endpoint("calendars")

    @cached_property
    def holiday_lists(self) -> Endpoint:
        return self._endpoint("holidayLists")

    @cached_property
    def colors(self) -> Endpoint:
        return self._endpoint("colors")

    @cached_property
    def reminder_times(self) -> Endpoint:
        return self._endpoint("reminderTimes")

    @cached_property
    def details(self) -> Endpoint:
        return self._endpoint("details")

    @cached_property
    def portal_calendars(self) -> Endpoint:
        return self._endpoint("portalcalendars")
