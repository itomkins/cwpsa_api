"""The whole endpoint surface, checked generically.

There are 136 endpoints across 12 modules and they are pure declaration —
each one a ``cached_property`` returning ``self._endpoint("someResource")``.
Writing a test per endpoint would be 136 tests that all assert the same thing
and a standing tax on every endpoint added afterwards, which is how a table
like this stops being added to.

So the surface is discovered by introspection and the invariants are asserted
over whatever is found.  A new endpoint is covered the moment it is declared,
and needs no test written for it.  What that buys is the class of mistake this
shape actually produces: a copy-pasted property still naming the resource it
was copied from, a module wired to the wrong path prefix, or a module never
wired onto the client at all.
"""

from __future__ import annotations

import pkgutil
from collections import Counter
from functools import cached_property
from importlib import import_module

import httpx
import pytest
import respx

from cwpsa_api import ConnectWiseClient
from cwpsa_api.endpoint import Endpoint
from cwpsa_api.modules import _base
from tests.conftest import API_URL, CREDENTIALS


def _cached_property_names(cls: type) -> list[str]:
    return [
        name
        for name, attr in vars(cls).items()
        if isinstance(attr, cached_property) and not name.startswith("_")
    ]


MODULE_NAMES = _cached_property_names(ConnectWiseClient)


def _surface() -> list[tuple[str, str]]:
    """Every ``(module, endpoint)`` pair the client exposes."""

    probe = ConnectWiseClient(**CREDENTIALS, api_url=API_URL)
    try:
        return [
            (module_name, endpoint_name)
            for module_name in MODULE_NAMES
            for endpoint_name in _cached_property_names(type(getattr(probe, module_name)))
        ]
    finally:
        probe.close()


SURFACE = _surface()
SURFACE_IDS = [f"{module}.{endpoint}" for module, endpoint in SURFACE]


# ----------------------------------------------------------------------
# Wiring
# ----------------------------------------------------------------------


def test_the_surface_was_actually_discovered() -> None:
    """Guard against the introspection silently finding nothing.

    Every parametrised test below would then pass by vacuity, reporting a green
    suite over zero endpoints.
    """

    assert len(MODULE_NAMES) >= 12
    assert len(SURFACE) >= 130


def test_every_module_exposes_at_least_one_endpoint() -> None:
    covered = {module for module, _ in SURFACE}

    assert covered == set(MODULE_NAMES)


def test_every_module_class_in_the_package_is_reachable_from_the_client() -> None:
    """A module file that nothing imports is invisible: it lints, it type-checks
    and no caller can get at it.  This is the check that notices."""

    declared: set[type] = set()
    for info in pkgutil.iter_modules(import_module("cwpsa_api.modules").__path__):
        if info.name.startswith("_"):
            continue
        namespace = vars(import_module(f"cwpsa_api.modules.{info.name}"))
        declared |= {
            value
            for value in namespace.values()
            if isinstance(value, type)
            and issubclass(value, _base.Module)
            and value is not _base.Module
        }

    probe = ConnectWiseClient(**CREDENTIALS, api_url=API_URL)
    try:
        wired = {type(getattr(probe, name)) for name in MODULE_NAMES}
    finally:
        probe.close()

    assert declared == wired


def test_no_two_endpoints_resolve_to_the_same_path(client: ConnectWiseClient) -> None:
    """The realistic failure in a declaration table this size.

    A property copied and renamed but with the resource string left alone gives
    two names for one resource and no name at all for the intended one — and
    both of them work, so nothing complains until someone wonders why
    ``ticket_links`` returns tickets.
    """

    paths = Counter(
        getattr(getattr(client, module), endpoint)._path for module, endpoint in SURFACE
    )
    duplicates = {path: count for path, count in paths.items() if count > 1}

    assert duplicates == {}


# ----------------------------------------------------------------------
# Per-endpoint invariants
# ----------------------------------------------------------------------


@pytest.mark.parametrize(("module_name", "endpoint_name"), SURFACE, ids=SURFACE_IDS)
def test_each_property_is_an_endpoint_under_its_module_path(
    client: ConnectWiseClient, module_name: str, endpoint_name: str
) -> None:
    module = getattr(client, module_name)
    endpoint = getattr(module, endpoint_name)

    assert isinstance(endpoint, Endpoint)
    # A module path can span segments (company/configurations), so split on
    # the module path itself rather than the first slash.
    assert endpoint._path.startswith(f"{module._module_path}/")
    resource = endpoint._path.removeprefix(f"{module._module_path}/")
    assert resource, f"{module_name}.{endpoint_name} declares no resource"


@pytest.mark.parametrize(("module_name", "endpoint_name"), SURFACE, ids=SURFACE_IDS)
def test_each_endpoint_is_built_once_and_reused(
    client: ConnectWiseClient, module_name: str, endpoint_name: str
) -> None:
    module = getattr(client, module_name)

    assert getattr(module, endpoint_name) is getattr(module, endpoint_name)


@pytest.mark.parametrize(("module_name", "endpoint_name"), SURFACE, ids=SURFACE_IDS)
@respx.mock
def test_each_endpoint_requests_the_url_it_advertises(
    client: ConnectWiseClient, module_name: str, endpoint_name: str
) -> None:
    """End to end for all 136: property, path join, base URL, transport.

    ``respx`` refuses any request it was not told to expect, so an endpoint
    whose URL does not come out as advertised fails here rather than reaching
    ConnectWise.
    """

    endpoint = getattr(getattr(client, module_name), endpoint_name)
    route = respx.get(f"{API_URL}/{endpoint._path}").mock(return_value=httpx.Response(200, json=[]))

    endpoint.get()

    assert route.called


@pytest.mark.parametrize(("module_name", "endpoint_name"), SURFACE, ids=SURFACE_IDS)
def test_each_endpoint_is_named_in_snake_case(module_name: str, endpoint_name: str) -> None:
    """ConnectWise spells its resources ``knowledgeBaseArticles`` and ``SLAs``.

    The Python surface does not: the resource string carries ConnectWise's
    spelling and the attribute carries ours, so a caller never has to remember
    which convention a particular endpoint was added under.
    """

    assert endpoint_name == endpoint_name.lower()
    assert endpoint_name.replace("_", "").isalnum()
