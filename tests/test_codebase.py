"""Codebase discovery — the unauthenticated lookup that precedes every call.

``discover_codebase`` runs before the client has a transport, so it uses
``httpx`` directly and gets none of the retry or error mapping the rest of the
library has.  That asymmetry is the reason it is tested on its own.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from cwpsa_api.codebase import discover_codebase
from cwpsa_api.exceptions import ConnectWiseError

COMPANYINFO = "https://api-eu.myconnectwise.net/login/companyinfo/testco"


@respx.mock
def test_returns_the_codebase_for_the_named_company() -> None:
    route = respx.get(COMPANYINFO).mock(
        return_value=httpx.Response(200, json={"Codebase": "v4_6_release/"})
    )

    assert discover_codebase("api-eu.myconnectwise.net", "testco") == "v4_6_release"
    assert route.called


@respx.mock
def test_trailing_slash_is_stripped() -> None:
    """The caller interpolates this into ``https://{host}/{codebase}/apis/3.0``.

    ConnectWise returns it with a trailing slash; carrying that through gives a
    double slash in every URL the library then builds.
    """

    respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={"Codebase": "v2020_1/"}))

    assert "/" not in discover_codebase("api-eu.myconnectwise.net", "testco")


@respx.mock
def test_lowercase_spelling_is_accepted() -> None:
    """Older ConnectWise instances answer with ``codebase``, not ``Codebase``."""

    respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={"codebase": "v4_6_release"}))

    assert discover_codebase("api-eu.myconnectwise.net", "testco") == "v4_6_release"


@respx.mock
def test_a_response_without_a_codebase_is_an_error_not_a_guess() -> None:
    """There is no sane default here.

    Guessing ``v4_6_release`` would send every subsequent request to a URL that
    404s, and the report would be "ticket not found" rather than "this instance
    was never identified".
    """

    respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={"CompanyName": "Test Co"}))

    with pytest.raises(ConnectWiseError, match="Codebase field missing"):
        discover_codebase("api-eu.myconnectwise.net", "testco")


@respx.mock
def test_an_empty_codebase_is_rejected() -> None:
    respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={"Codebase": ""}))

    with pytest.raises(ConnectWiseError, match="Codebase field missing"):
        discover_codebase("api-eu.myconnectwise.net", "testco")


@respx.mock
def test_an_http_error_names_the_url_it_tried() -> None:
    respx.get(COMPANYINFO).mock(return_value=httpx.Response(404))

    with pytest.raises(ConnectWiseError, match=COMPANYINFO):
        discover_codebase("api-eu.myconnectwise.net", "testco")


@respx.mock
def test_a_connection_failure_is_wrapped_not_leaked() -> None:
    """Callers catch ``ConnectWiseError``; a bare ``httpx`` error escapes that."""

    respx.get(COMPANYINFO).mock(side_effect=httpx.ConnectError("no route to host"))

    with pytest.raises(ConnectWiseError, match="Failed to discover codebase"):
        discover_codebase("api-eu.myconnectwise.net", "testco")
