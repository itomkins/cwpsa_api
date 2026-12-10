# cwpsa_api — working notes

A wrapper for the ConnectWise Manage PSA REST API, published to PyPI as
`cwpsa-api`. [README.md](README.md) covers what it does
and how to use it; this file covers working *on* it.

## Two things to know before running anything

**`pytest` is scoped to `tests/` in `pyproject.toml` and must stay that way.**
`src/` holds developer scripts beside the package that call the live
ConnectWise API when run. Keep every script's body behind
`if __name__ == "__main__":`, so that importing one, by a test runner, a type
checker or an editor, never reaches production.

**No secret belongs in this repository.** Credentials live outside the working
tree (see below). Do not add a settings file, a `.env`, or a fixture with a real
key — and do not print a credential value into terminal output, which is how one
ends up in a log or a transcript.

## Layout

| Path | What it is |
| --- | --- |
| `src/cwpsa_api/` | The package. This is what ships in the wheel. |
| `src/cw_settings.py` | Where the scripts below find their credentials file. **Not** shipped. |
| `src/*.py` | Developer scripts. Not shipped, but linted and type-checked. |
| `tests/` | The suite. |

## Credentials

Read from `~/.config/apikeys/cwpsa.env` by default, overridden by
`CWPSA_ENV_FILE`; `cwpsa.env.example` is the template. Scripts get a configured
client from `cw_settings.connect()`.

One file per ConnectWise identity, never two keys in one file. The default
`cwpsa.env` holds a personal member key: use it for interactive work, where
writes are attributed to you and your security role is the limit. The
integration (API member) key lives in `cwpsa-integration.env`. Use it for
unattended or long-lived jobs, or for anything that needs that member's
broader role. Select it with
`CWPSA_ENV_FILE=~/.config/apikeys/cwpsa-integration.env`. Both share
`cwpsa.env.example`'s format.

The split is deliberate. `src/cwpsa_api/credentials.py` (shipped) parses and
validates a file at a path it is given; `src/cw_settings.py` (not shipped)
decides the path. The package must never hold a default path or read an
environment variable to find the file — `tests/test_credentials.py` asserts
that on the module's source.

The loader is strict on purpose: every failure here is a setup problem on the
machine, and the alternative report is a 401 that looks exactly like a revoked
integration key and sends you to the wrong place. So it refuses a
world-readable file, refuses a line it cannot parse rather than skipping it (a
skipped line in a credentials file is a missing credential), refuses a repeated
key rather than last-one-wins, and names the specific key that is missing.

Two properties to preserve if you touch it. It does **not** load values into
`os.environ` — that would spill the private key into every subprocess a script
starts. And there is no per-key environment override, so a stale
`export CW_PRIVATE_KEY=...` cannot silently shadow the file; `CWPSA_ENV_FILE`
moves the whole file or nothing.

## Checks

```console
$ uv sync --extra dev
$ uv run pytest          # 685 tests, ~1.3s
$ uv run ruff check .
$ uv run ruff format --check .
$ uv run mypy src
$ uv lock --check
```

All of these gate in `.github/workflows/ci.yml`, which also runs the suite on
Python 3.10–3.13 — the range `requires-python` claims. The ruff baseline is
clean, so treat a new finding as something to fix rather than a number to watch.

Tests run against `respx`, which intercepts at httpx's transport layer: the real
`HttpTransport` is exercised and only the socket is replaced. It raises on a
request it was not told to expect, so no test can reach ConnectWise.

**Adding an endpoint needs no test.** `tests/test_modules.py` discovers the
surface by introspection and asserts invariants over whatever it finds, so a new
`cached_property` is covered the moment it is declared. Don't add a test per
endpoint — 136 tests asserting the same thing is how a table like this stops
being added to.

`ruff`'s isort has `known-first-party` pinned in `pyproject.toml` rather than
inferred. Inference reads the filesystem, which once made `ruff check` pass
locally and fail in CI. Keep it named.

## Releasing

See **Releasing** in [README.md](README.md). In short: the version lives once,
in `src/cwpsa_api/__init__.py`; add a `CHANGELOG.md` section; tag `vX.Y.Z`. The
release workflow refuses a tag whose version disagrees, whose changelog section
is empty, whose gates fail, or whose wheel will not install and import with its
`py.typed` marker intact, and publishes to PyPI by trusted publishing —
there is no token to manage, and none should be added.

While on `0.x`, a breaking change bumps the minor.

## Repository

Hosted at `github.com/itomkins/cwpsa_api`. A PyPI release is permanent — a
version can be yanked but never reused — so nothing is tagged until CI is green
on the commit being tagged.

`Plans/`, `MEMORY/` and `output/` are gitignored working directories. Leave them
alone: they are excluded deliberately, and a clean `git status` says nothing
about whether their contents are backed up anywhere.
