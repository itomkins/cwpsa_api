# cwpsa_api

A small, dependency-light Python wrapper for the **ConnectWise Manage PSA REST
API**: 136 endpoints across 12 modules, one generic CRUD class behind all of
them, and `httpx` as the only runtime dependency.

It exists so that a one-off question about ConnectWise does not need a project
scaffold to answer, and so that a real integration gets typed, tested,
fail-loudly behaviour without pulling in a framework.

This is an independent project. It is not affiliated with, endorsed by or
supported by ConnectWise; "ConnectWise" and "ConnectWise Manage" are their
trademarks, used here only to say what the library talks to.

## Install

```console
$ pip install cwpsa-api
```

**For a throwaway script**, inline the dependency and let `uv` handle the rest:

```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["cwpsa-api"]
# ///
from cwpsa_api import ConnectWiseClient
```

```console
$ uv run myscript.py
```

No venv, no install step, no project.

**For a real project**, pin an exact version and read
[CHANGELOG.md](CHANGELOG.md) before moving it. While on `0.x`, a breaking
change bumps the minor.

## Use

```python
from cwpsa_api import ConnectWiseClient

with ConnectWiseClient(
    company_id="...",
    public_key="...",
    private_key="...",
    client_id="...",
    host="api-eu.myconnectwise.net",
) as cw:
    ticket = cw.service.tickets.get(12345, fields=["id", "summary", "status"])

    for row in cw.service.tickets.get_all(conditions="closedFlag=false"):
        ...

    open_count = cw.service.tickets.count(conditions="closedFlag=false")
    cw.service.tickets.update(12345, {"status": {"name": "Closed"}})
    notes = cw.service.tickets.child(12345, "notes").get()
```

Or read the same five values from a credentials file (see **Credentials**
below):

```python
from cwpsa_api import connect_from_file

with connect_from_file("/path/to/cwpsa.env") as cw:
    ...
```

Or, behind an API gateway that authenticates callers its own way and injects
the ConnectWise credential itself, supply the auth and the gateway's URL:

```python
from cwpsa_api import Auth, ConnectWiseClient


class BearerAuth(Auth):
    def __init__(self, fetch_token):
        self._fetch_token = fetch_token
        self._token = fetch_token()

    def headers(self):
        return {"Authorization": f"Bearer {self._token}"}

    def refresh(self):  # called once after a 401; True means "retry it"
        self._token = self._fetch_token()
        return True


with ConnectWiseClient.with_auth(
    BearerAuth(get_token), api_url="https://gateway.example.com/cw-manage"
) as cw:
    ...
```

`headers()` is asked for on every request, so a token can be renewed between
calls. No codebase discovery runs and no `clientId` is sent with a custom auth.

`host` is resolved to a full API URL by querying ConnectWise's `companyinfo`
endpoint once at construction. Pass `codebase=` to skip that round trip, or
`api_url=` to bypass it entirely (on-premise, or pointing at a proxy).

Every module is a namespace of endpoints — `cw.service.tickets`,
`cw.company.companies`, `cw.time.entries`, `cw.system.members`. All of them share
the same CRUD surface: `get`, `get_all`, `count`, `create`, `update`, `replace`,
`delete`, `child`. `cw.transport` is the escape hatch for anything not wrapped.

`fields=` is worth using on anything that returns more than a handful of rows —
a ConnectWise ticket is a couple of KB and you usually want four fields of it.

### Errors

Everything non-2xx raises a subclass of `ConnectWiseError`, so one `except`
catches the lot while callers that care can branch:

| Status | Exception |
| --- | --- |
| 401 | `AuthenticationError` |
| 403 | `ForbiddenError` |
| 404 | `NotFoundError` |
| 400 / 422 / other 4xx | `ValidationError` |
| 429 | `RateLimitError` (carries `retry_after`) |
| 5xx | `ServerError` |

`get_all` adds two of its own: `PaginationLimitError` if it is still receiving
full pages after `max_pages` (default 1000), and `UnexpectedResponseError` if a
page is not a list of objects.

429 and 5xx are retried with exponential backoff, honouring `Retry-After` when
ConnectWise sends one. 4xx is not retried — it will still be a 404 in two
seconds, and retrying it spends the rate budget the real work needs.

### Credentials

The library takes credentials as arguments and has no opinion about where they
come from — deliberately, since consumers range from Azure App Service to a
script on a laptop.

If they are in a file, `connect_from_file(path, **kwargs)` reads it and builds
the client; `cwpsa.env.example` shows the format. The path is always yours to
give: the package has no default location and reads no environment variable to
find one. The reading is strict, and every failure raises `CredentialsError`
naming the file — it refuses a file readable beyond its owner, refuses a line it
cannot parse or a key set twice rather than skipping it, names each missing key,
and never puts the private key into `os.environ`. `load_credentials(path)` in
`cwpsa_api.credentials` returns the values without building a client.

**Nothing in this repository holds a secret.** The developer scripts in `src/`
read `~/.config/apikeys/cwpsa.env` (override with `CWPSA_ENV_FILE`) via
`src/cw_settings.py`; copy `cwpsa.env.example` there and `chmod 600` it.
`cw_settings.py` is the part that knows that path, so it ships with the repo,
not the wheel: it picks the file and hands it to `cwpsa_api.credentials`.

Keep one file per ConnectWise identity rather than commenting keys in and out.
A personal member key in `cwpsa.env` is the default for interactive work. An
integration (API member) key goes in a second file, such as
`~/.config/apikeys/cwpsa-integration.env`. Select it with `CWPSA_ENV_FILE` for
unattended jobs, or for work that needs that member's role.

## Releasing

The version lives in exactly one place — `__version__` in
`src/cwpsa_api/__init__.py` — and `pyproject.toml` reads it from there.

1. Bump `__version__`. While on `0.x`, a breaking change bumps the minor.
2. Add a `CHANGELOG.md` section for it. This is what a consumer reads to decide
   whether to move their pin, so it is not optional.
3. Tag `vX.Y.Z` and push the tag.

`.github/workflows/release.yml` then refuses the tag unless the version matches
it, the changelog has something to say about it, every gate passes, and the
built wheel installs and imports in a clean environment with its `py.typed`
marker intact. If all of that holds it publishes the wheel and sdist to PyPI
and creates a GitHub Release with the changelog section as the body.

Publishing uses PyPI trusted publishing (OIDC), so no API token is stored
anywhere. The workflow runs in a GitHub environment named `pypi`, and the PyPI
project trusts exactly this repository, this workflow file and that
environment.

## Development

```console
$ uv sync --extra dev
$ uv run pytest          # 685 tests, ~1.3s
$ uv run ruff check .
$ uv run mypy src
```

Tests run against `respx`, which intercepts at httpx's transport layer: the real
`HttpTransport` is exercised and only the socket is replaced. An undeclared
request raises rather than reaching ConnectWise, so the suite cannot touch live
data.

The 136 endpoints are not tested one at a time — `tests/test_modules.py`
discovers the surface by introspection and asserts invariants over whatever it
finds, so a new endpoint is covered the moment it is declared.

`pytest` is scoped to `tests/` in `pyproject.toml` and must stay that way: `src/`
holds developer scripts beside the package, one named `test.py`, which calls the
live API at import.

[AGENTS.md](AGENTS.md) has the rest of the working notes — layout, and the
strictness rules the credential loader is holding to.

## Licence

[MIT](LICENSE).
