"""Credential loading in the shipped package, from a path the caller names.

The same question as ``test_cw_settings.py`` — does each failure surface where
the fault is, naming it — asked of the package module directly, with the path
passed in rather than found.  Plus the property that justifies the module being
in the package at all: it never decides for itself where the file is.

Every file here is a temporary one; nothing touches a real credentials file.
"""

from __future__ import annotations

import ast
import base64
import inspect
import os
import stat
from pathlib import Path

import httpx
import pytest
import respx

import cwpsa_api
from cwpsa_api import credentials
from cwpsa_api.credentials import (
    REQUIRED_KEYS,
    CredentialsError,
    connect_from_file,
    load_credentials,
    parse_env_file,
)

COMPLETE = """
CW_COMPANY_ID=testco
CW_PUBLIC_KEY=pub
CW_PRIVATE_KEY=priv
CW_CLIENT_ID=client-uuid
CW_HOST=api-eu.myconnectwise.net
"""


@pytest.fixture
def env_file(tmp_path: Path):
    """Write a credentials file and return its path."""

    def write(text: str, *, mode: int = 0o600) -> Path:
        path = tmp_path / "cwpsa.env"
        path.write_text(text, encoding="utf-8")
        path.chmod(mode)
        return path

    return write


# ----------------------------------------------------------------------
# The package never chooses the location
# ----------------------------------------------------------------------


def _code_names_and_strings() -> tuple[set[str], list[str]]:
    """Every identifier the module's code uses, and every string literal that
    is not a docstring -- prose may say "environment"; code may not use it."""

    tree = ast.parse(inspect.getsource(credentials))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }

    names: set[str] = set()
    strings: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.alias):
            names.add(node.name.rpartition(".")[2])
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            strings.append(node.value)
    return names, strings


@pytest.mark.parametrize(
    "forbidden", ["environ", "getenv", "putenv", "expanduser", "expandvars", "home"]
)
def test_the_module_never_reads_the_environment_or_the_home_directory(forbidden: str) -> None:
    """A library deployed to Azure and to laptops alike has no business knowing
    about a path under someone's home directory, or reading the environment to
    find one.  Asserted on the source, since that is where the guess would be
    written."""

    names, _ = _code_names_and_strings()

    assert forbidden not in names


@pytest.mark.parametrize("forbidden", ["~", ".config", "apikeys", "CWPSA_ENV_FILE", "cwpsa.env"])
def test_the_module_holds_no_default_path(forbidden: str) -> None:
    _, strings = _code_names_and_strings()

    assert not [text for text in strings if forbidden in text]


def test_the_path_is_required() -> None:
    for function in (load_credentials, connect_from_file):
        parameter = inspect.signature(function).parameters["path"]
        assert parameter.default is inspect.Parameter.empty, function.__name__


def test_the_entry_points_are_exported_from_the_package() -> None:
    assert cwpsa_api.connect_from_file is connect_from_file
    assert cwpsa_api.CredentialsError is CredentialsError
    assert {"connect_from_file", "CredentialsError"} <= set(cwpsa_api.__all__)


# ----------------------------------------------------------------------
# Parsing
# ----------------------------------------------------------------------


def test_a_line_that_is_not_a_pair_is_refused_naming_its_line() -> None:
    with pytest.raises(CredentialsError, match=r"^f line 2: expected KEY=value"):
        parse_env_file("CW_HOST=example.net\nCW_PUBLIC_KEY pub\n", source="f")


def test_an_unusable_name_is_refused_naming_its_line() -> None:
    with pytest.raises(CredentialsError, match=r"^f line 3: .* is not a valid name"):
        parse_env_file("# comment\nCW_HOST=x\nexport CW_PUBLIC_KEY=pub\n", source="f")


def test_a_repeated_key_is_refused() -> None:
    with pytest.raises(CredentialsError, match=r"^f line 2: CW_HOST is set more than once"):
        parse_env_file("CW_HOST=one\nCW_HOST=two\n", source="f")


def test_values_keep_their_equals_signs_and_lose_their_quotes() -> None:
    parsed = parse_env_file("""CW_PRIVATE_KEY=abc==\nCW_HOST="example.net"\n""", source="f")

    assert parsed == {"CW_PRIVATE_KEY": "abc==", "CW_HOST": "example.net"}


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------


def test_a_missing_file_names_the_path_only(tmp_path: Path) -> None:
    """How to fix it depends on the caller's setup, which the library does not
    know; the developer wrapper adds its own hint."""

    missing = tmp_path / "absent.env"

    with pytest.raises(CredentialsError) as caught:
        load_credentials(missing)

    assert str(caught.value) == f"no credentials file at {missing}"


def test_a_string_path_is_accepted(env_file) -> None:
    path = env_file(COMPLETE)

    assert load_credentials(str(path))["CW_COMPANY_ID"] == "testco"


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o644, 0o660, 0o606])
def test_a_file_others_can_read_is_refused(env_file, mode: int) -> None:
    path = env_file(COMPLETE, mode=mode)

    with pytest.raises(CredentialsError, match="chmod 600"):
        load_credentials(path)

    assert stat.S_IMODE(path.stat().st_mode) == mode  # refused, not silently repaired


def test_missing_keys_are_all_named(env_file) -> None:
    kept = "\n".join(
        line
        for line in COMPLETE.splitlines()
        if not line.startswith(("CW_PUBLIC_KEY=", "CW_CLIENT_ID="))
    )
    path = env_file(kept + "\nCW_PRIVATE_KEY_UNUSED=x\n")

    with pytest.raises(CredentialsError) as caught:
        load_credentials(path)

    assert str(caught.value) == f"{path} is missing a value for: CW_PUBLIC_KEY, CW_CLIENT_ID"


def test_an_empty_value_counts_as_missing(env_file) -> None:
    path = env_file(COMPLETE.replace("CW_PRIVATE_KEY=priv", "CW_PRIVATE_KEY="))

    with pytest.raises(CredentialsError, match="missing a value for: CW_PRIVATE_KEY$"):
        load_credentials(path)


def test_a_complete_file_returns_exactly_the_required_keys(env_file) -> None:
    path = env_file(COMPLETE + "SOME_OTHER_TOOL_KEY=whatever\n")

    loaded = load_credentials(path)

    assert tuple(loaded) == REQUIRED_KEYS
    assert loaded["CW_HOST"] == "api-eu.myconnectwise.net"
    assert not set(REQUIRED_KEYS) & set(os.environ)


# ----------------------------------------------------------------------
# Building a client
# ----------------------------------------------------------------------


@respx.mock
def test_connect_from_file_builds_a_client_without_a_request(env_file) -> None:
    """``codebase=`` skips discovery, so construction makes no call at all —
    respx would raise on one — and the URL proves the host came from the file."""

    path = env_file(COMPLETE)

    with connect_from_file(path, codebase="v4_6_release", max_retries=0) as cw:
        assert cw.transport._max_retries == 0
        assert cw.transport._base_url == "https://api-eu.myconnectwise.net/v4_6_release/apis/3.0"

    assert not respx.calls


@respx.mock
def test_connect_from_file_authenticates_with_the_file_values(env_file) -> None:
    path = env_file(COMPLETE)
    route = respx.get(
        "https://api-eu.myconnectwise.net/v4_6_release/apis/3.0/service/tickets"
    ).mock(return_value=httpx.Response(200, json=[]))

    with connect_from_file(path, codebase="v4_6_release") as cw:
        cw.service.tickets.get()

    request = route.calls.last.request
    assert request.headers["clientId"] == "client-uuid"
    expected = base64.b64encode(b"testco+pub:priv").decode()
    assert request.headers["Authorization"] == f"Basic {expected}"


def test_connect_from_file_refuses_before_building_anything(env_file) -> None:
    path = env_file(COMPLETE, mode=0o644)

    with pytest.raises(CredentialsError, match="readable beyond its owner"):
        connect_from_file(path, codebase="v4_6_release")
