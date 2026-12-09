"""ConnectWise credentials for the developer scripts in this directory.

The credentials used to live in ``src/settings.py``: a real file, holding real
keys, sitting inside the working tree and kept out of git by one line of
``.gitignore``.  That works right up until it doesn't — a ``git add -A`` from a
tool that does not consult ``.gitignore``, a stray ``git add -f``, an archive of
the directory, a copy of the repo handed to someone.  The protection was one
line deep and the blast radius was a live integration key.

They now live outside the repository entirely, in a file this code reads by
path.  Nothing under the working tree holds a secret, so there is no longer a
rule that has to keep holding for the keys to stay out of git.

The file is ``~/.config/apikeys/cwpsa.env`` unless ``CWPSA_ENV_FILE`` says
otherwise.  Its format, and the strictness with which it is read, belong to
:mod:`cwpsa_api.credentials`; this module only decides *where* the file is,
which is a fact about a developer's machine and so stays out of the shipped
package.

There is deliberately no per-key environment override.  It would mean a stale
``export CW_PRIVATE_KEY=...`` in a forgotten shell silently shadowing the file,
and the failure would look like bad credentials rather than the wrong ones.
``CWPSA_ENV_FILE`` moves the whole file or nothing.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from cwpsa_api import ConnectWiseClient
from cwpsa_api import credentials as _credentials
from cwpsa_api.credentials import REQUIRED_KEYS, CredentialsError, parse_env_file

__all__ = [
    "DEFAULT_ENV_PATH",
    "PATH_OVERRIDE",
    "REQUIRED_KEYS",
    "CredentialsError",
    "connect",
    "env_path",
    "load_credentials",
    "parse_env_file",
]

DEFAULT_ENV_PATH = Path.home() / ".config" / "apikeys" / "cwpsa.env"
PATH_OVERRIDE = "CWPSA_ENV_FILE"


def env_path() -> Path:
    """Where the credentials are read from."""

    override = os.environ.get(PATH_OVERRIDE)
    if override:
        return Path(override).expanduser()
    return DEFAULT_ENV_PATH


def _require_file(path: Path) -> None:
    """Say how to fix a missing file, which the library cannot: it does not
    know about the example template or the override variable."""

    if not path.is_file():
        raise CredentialsError(
            f"no credentials file at {path}. Copy cwpsa.env.example there, fill it in, "
            f"and chmod 600 it — or point {PATH_OVERRIDE} at another file."
        )


def load_credentials() -> dict[str, str]:
    """Read and validate the credentials file at :func:`env_path`."""

    path = env_path()
    _require_file(path)
    return _credentials.load_credentials(path)


def connect(**kwargs: Any) -> ConnectWiseClient:
    """Build a :class:`ConnectWiseClient` from the credentials file."""

    path = env_path()
    _require_file(path)
    return _credentials.connect_from_file(path, **kwargs)
