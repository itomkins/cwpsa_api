"""ConnectWise credentials read from a ``KEY=value`` file the caller names.

The file looks like::

    CW_COMPANY_ID=example
    CW_PUBLIC_KEY=...
    CW_PRIVATE_KEY=...
    CW_CLIENT_ID=...
    CW_HOST=api-eu.myconnectwise.net

Where it lives is the caller's business, not the library's.  Every function
here takes the path as a required argument, and nothing in this module has a
default location or reads an environment variable to find one: consumers
range from Azure App Service to a script on a laptop, and a library that
guessed would be guessing about somebody else's machine.

Every failure here is a setup problem on the machine running the code, which
is to say a deployment bug rather than anything a caller can sensibly carry on
past.  So each one raises :class:`CredentialsError`, naming the file and the
specific thing wrong with it, rather than returning a partial set of
credentials that fails later as an authentication error against ConnectWise --
which is the same symptom as a revoked key and sends you looking in the wrong
place.

Values are returned to the caller and never exported as environment
variables, which would spill the private key into every subprocess the caller
starts.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

from cwpsa_api.client import ConnectWiseClient

REQUIRED_KEYS = (
    "CW_COMPANY_ID",
    "CW_PUBLIC_KEY",
    "CW_PRIVATE_KEY",
    "CW_CLIENT_ID",
    "CW_HOST",
)


class CredentialsError(RuntimeError):
    """The credentials file is missing, badly formed, or incomplete."""


def _unquote(value: str) -> str:
    """Strip one layer of matching surrounding quotes, if present."""

    for quote in ('"', "'"):
        if len(value) >= 2 and value.startswith(quote) and value.endswith(quote):
            return value[1:-1]
    return value


def parse_env_file(text: str, *, source: str) -> dict[str, str]:
    """Parse ``KEY=value`` lines, refusing anything it does not understand.

    Deliberately stricter than the usual dotenv reader, which skips a line it
    cannot parse.  A silently skipped line in a credentials file is a missing
    credential, and the report for that arrives later as an authentication
    failure with nothing pointing at the typo that caused it.  A repeated key
    is refused rather than last-one-wins, which would make a stale line at the
    top of the file invisible.
    """

    values: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        key, separator, value = line.partition("=")
        if not separator:
            raise CredentialsError(f"{source} line {number}: expected KEY=value, found {raw!r}")

        key = key.strip()
        if not key.isidentifier():
            raise CredentialsError(f"{source} line {number}: {key!r} is not a valid name")
        if key in values:
            raise CredentialsError(f"{source} line {number}: {key} is set more than once")

        values[key] = _unquote(value.strip())

    return values


def _check_permissions(path: Path) -> None:
    """Refuse a credentials file that anyone but its owner can read."""

    mode = path.stat().st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise CredentialsError(
            f"{path} is readable beyond its owner (mode {stat.S_IMODE(mode):04o}). "
            f"It holds live ConnectWise credentials: chmod 600 {path}"
        )


def load_credentials(path: str | os.PathLike[str]) -> dict[str, str]:
    """Read and validate the credentials file at ``path``.

    ``path`` is used exactly as given.  Returns exactly :data:`REQUIRED_KEYS`;
    anything else in the file is ignored so the file can be shared with other
    tooling.
    """

    path = Path(path)
    if not path.is_file():
        raise CredentialsError(f"no credentials file at {path}")

    _check_permissions(path)
    values = parse_env_file(path.read_text(encoding="utf-8"), source=str(path))

    missing = [key for key in REQUIRED_KEYS if key not in values or not values[key]]
    if missing:
        raise CredentialsError(f"{path} is missing a value for: {', '.join(missing)}")

    return {key: values[key] for key in REQUIRED_KEYS}


def connect_from_file(path: str | os.PathLike[str], **kwargs: Any) -> ConnectWiseClient:
    """Build a :class:`ConnectWiseClient` from the credentials file at ``path``.

    ``kwargs`` are passed to the client unchanged -- ``codebase=``, ``timeout=``,
    ``max_retries=`` and so on.
    """

    credentials = load_credentials(path)
    return ConnectWiseClient(
        company_id=credentials["CW_COMPANY_ID"],
        public_key=credentials["CW_PUBLIC_KEY"],
        private_key=credentials["CW_PRIVATE_KEY"],
        client_id=credentials["CW_CLIENT_ID"],
        host=credentials["CW_HOST"],
        **kwargs,
    )
