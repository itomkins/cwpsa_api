"""Credential loading for the developer scripts.

Every failure here is a setup problem on the machine running the script, and
the cost of being quiet about one is specific: a partial or wrong credential
set reaches ConnectWise and comes back as a 401, which looks exactly like a
revoked integration key and sends you to the wrong place to fix it. So each
test below is really asking the same question — does this fail where the fault
is, naming it.

Nothing here touches the real credentials file: every test points
``CWPSA_ENV_FILE`` at a temporary one.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import httpx
import pytest
import respx

from cw_settings import (
    REQUIRED_KEYS,
    CredentialsError,
    connect,
    env_path,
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
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Write a credentials file and point the loader at it."""

    def write(text: str, *, mode: int = 0o600) -> Path:
        path = tmp_path / "cwpsa.env"
        path.write_text(text, encoding="utf-8")
        path.chmod(mode)
        monkeypatch.setenv("CWPSA_ENV_FILE", str(path))
        return path

    return write


# ----------------------------------------------------------------------
# Locating the file
# ----------------------------------------------------------------------


def test_the_default_location_is_outside_the_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole point of the move. A default that resolved back inside the
    working tree would reintroduce exactly what it was meant to remove."""

    monkeypatch.delenv("CWPSA_ENV_FILE", raising=False)
    resolved = env_path()

    assert resolved == Path.home() / ".config" / "apikeys" / "cwpsa.env"
    assert Path.cwd() not in resolved.parents


def test_the_override_moves_the_whole_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CWPSA_ENV_FILE", str(tmp_path / "elsewhere.env"))

    assert env_path() == tmp_path / "elsewhere.env"


def test_the_override_expands_a_tilde(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shells expand `~` but a value read from a file or a CI variable is
    literal, and a path starting with a literal tilde just does not exist."""

    monkeypatch.setenv("CWPSA_ENV_FILE", "~/somewhere/cwpsa.env")

    assert env_path() == Path.home() / "somewhere" / "cwpsa.env"


def test_a_missing_file_says_where_it_looked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = tmp_path / "absent.env"
    monkeypatch.setenv("CWPSA_ENV_FILE", str(missing))

    with pytest.raises(CredentialsError, match=str(missing)):
        load_credentials()


# ----------------------------------------------------------------------
# Parsing
# ----------------------------------------------------------------------


def test_comments_and_blank_lines_are_ignored() -> None:
    parsed = parse_env_file(
        "# a comment\n\n  \nCW_HOST=example.net\n   # indented comment\n", source="f"
    )

    assert parsed == {"CW_HOST": "example.net"}


def test_surrounding_whitespace_is_trimmed() -> None:
    assert parse_env_file("  CW_HOST  =  example.net  \n", source="f") == {"CW_HOST": "example.net"}


def test_quotes_are_stripped() -> None:
    parsed = parse_env_file("""A="one"\nB='two'\n""", source="f")

    assert parsed == {"A": "one", "B": "two"}


def test_a_value_may_contain_equals_signs() -> None:
    """Base64 pads with `=`. Splitting on the last one, or on all of them,
    silently truncates a key to something that authenticates as nobody."""

    assert parse_env_file("CW_PRIVATE_KEY=abc==\n", source="f") == {"CW_PRIVATE_KEY": "abc=="}


def test_a_line_that_is_not_a_pair_is_refused() -> None:
    """The usual dotenv reader skips this. A skipped line in a credentials file
    is a missing credential, reported later as an authentication failure with
    nothing pointing back at the typo."""

    with pytest.raises(CredentialsError, match="line 2"):
        parse_env_file("CW_HOST=example.net\nCW_PUBLIC_KEY pub\n", source="f")


def test_an_unusable_name_is_refused() -> None:
    """`export CW_PUBLIC_KEY=...` is the common way to hit this: it parses as a
    key called "export CW_PUBLIC_KEY", which no lookup will ever find."""

    with pytest.raises(CredentialsError, match="line 1"):
        parse_env_file("export CW_PUBLIC_KEY=pub\n", source="f")


def test_a_repeated_key_is_refused() -> None:
    """One of the two is dead and there is no way to tell which was meant.
    Last-one-wins would make a stale line at the top of the file invisible."""

    with pytest.raises(CredentialsError, match="more than once"):
        parse_env_file("CW_HOST=one\nCW_HOST=two\n", source="f")


def test_the_error_names_the_file_it_came_from() -> None:
    with pytest.raises(CredentialsError, match="/some/path.env"):
        parse_env_file("nonsense\n", source="/some/path.env")


# ----------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------


def test_a_complete_file_loads(env_file) -> None:
    env_file(COMPLETE)

    assert load_credentials() == {
        "CW_COMPANY_ID": "testco",
        "CW_PUBLIC_KEY": "pub",
        "CW_PRIVATE_KEY": "priv",
        "CW_CLIENT_ID": "client-uuid",
        "CW_HOST": "api-eu.myconnectwise.net",
    }


@pytest.mark.parametrize("omitted", REQUIRED_KEYS)
def test_every_required_key_is_required(env_file, omitted: str) -> None:
    """Named individually so the report says which one, not "check your file"."""

    kept = "\n".join(line for line in COMPLETE.splitlines() if not line.startswith(f"{omitted}="))
    env_file(kept)

    with pytest.raises(CredentialsError, match=omitted):
        load_credentials()


def test_an_empty_value_counts_as_missing(env_file) -> None:
    """A half-filled template. The key is present, so a membership check passes
    and the empty string goes on to authenticate as nobody."""

    env_file(COMPLETE.replace("CW_PRIVATE_KEY=priv", "CW_PRIVATE_KEY="))

    with pytest.raises(CredentialsError, match="CW_PRIVATE_KEY"):
        load_credentials()


def test_unrelated_keys_are_ignored(env_file) -> None:
    """So the file can be shared with other tooling under ~/.config/apikeys."""

    env_file(COMPLETE + "SOME_OTHER_TOOL_KEY=whatever\n")

    assert set(load_credentials()) == set(REQUIRED_KEYS)


# ----------------------------------------------------------------------
# Permissions
# ----------------------------------------------------------------------


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o604, 0o666])
def test_a_file_others_can_read_is_refused(env_file, mode: int) -> None:
    """0644 is what most editors and `cp` produce, so this is the likely state
    of a file someone creates by hand rather than an exotic one."""

    path = env_file(COMPLETE, mode=mode)

    with pytest.raises(CredentialsError, match="chmod 600"):
        load_credentials()

    assert stat.S_IMODE(path.stat().st_mode) == mode  # refused, not silently repaired


def test_owner_only_is_accepted(env_file) -> None:
    env_file(COMPLETE, mode=0o600)

    assert load_credentials()["CW_COMPANY_ID"] == "testco"


# ----------------------------------------------------------------------
# Building a client
# ----------------------------------------------------------------------


@respx.mock
def test_connect_builds_a_client_on_the_configured_host(env_file) -> None:
    env_file(COMPLETE)
    route = respx.get(
        "https://api-eu.myconnectwise.net/v4_6_release/apis/3.0/service/tickets"
    ).mock(return_value=httpx.Response(200, json=[]))
    respx.get("https://api-eu.myconnectwise.net/login/companyinfo/testco").mock(
        return_value=httpx.Response(200, json={"Codebase": "v4_6_release"})
    )

    with connect() as cw:
        cw.service.tickets.get()

    assert route.called


@respx.mock
def test_connect_forwards_client_options(env_file) -> None:
    env_file(COMPLETE)

    with connect(api_url="https://example.test/apis/3.0", max_retries=0) as cw:
        assert cw.transport._max_retries == 0


def test_connect_does_not_leave_credentials_in_the_environment(env_file) -> None:
    """Loading a file into `os.environ` would be the easy implementation and it
    would spill the private key into every subprocess the script starts."""

    env_file(COMPLETE)
    load_credentials()

    assert not set(REQUIRED_KEYS) & set(os.environ)
