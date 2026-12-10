# Changelog

Notable changes to `cwpsa_api`. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[semantic versioning](https://semver.org/) — while on `0.x`, a breaking change
bumps the minor.

Pin an exact version; this file is how you decide whether to move.

## [Unreleased]

## [0.6.0] — 2026-12-10

Two changes to check before moving your pin. Code that builds `HttpTransport`
directly must now pass `BasicAuth(...)`. And `get_all` raises
`PaginationLimitError` past 1000 full pages (pass `max_pages` to go further).
Everything else is additive: caller-supplied auth for use behind a gateway,
request counting, opt-in serialisation and retry logging.

### Changed

- **`HttpTransport` takes an `Auth` object** instead of four credential
  strings, and asks it for headers on every attempt, retries included. Build
  one with `HttpTransport(base_url, BasicAuth(company_id, public_key,
  private_key, client_id), ...)`. This only matters if you construct the
  transport yourself: `ConnectWiseClient`'s signature is unchanged, and the
  Basic header it sends is byte-identical.
- **`get_all` is bounded.** It takes `max_pages` (default 1000) and raises
  `PaginationLimitError` if every one of those pages came back full, rather
  than walking forever. A server or proxy that ignores the `page` parameter
  answered page 1 on every request, so the generator never ended. Pass a
  larger `max_pages` if a result set really is over a million rows.
- **`get_all` checks each page's shape.** A page that is not a JSON array, or
  a row that is not an object, raises `UnexpectedResponseError` naming the
  path, page and row. Previously an object such as `{"message": ...}` was
  iterated as its keys and came back as bogus rows.

### Added

- **Logging.** Each retry and each give-up is logged at WARNING under the
  `cwpsa_api` logger, with method, path, attempt, reason (status code or
  exception) and delay. A 401 refresh is logged at INFO. Nothing is logged on
  success, the library configures no handler or level, and no credential
  reaches a log record, which a test asserts.
- **`serialize_requests=True`** on `ConnectWiseClient`, `with_auth` and
  `HttpTransport` lets only one HTTP send through at a time, for a client
  shared across threads against one API identity. It is off by default. The
  backoff sleep happens outside the lock, so a thread waiting out its own 429
  does not stall the others.
- **`ConnectWiseClient.request_count`** (and `HttpTransport.request_count`):
  HTTP attempts made so far, counting retries, the 401 refresh retry and
  attempts that failed at the network. Read it before and after a piece of
  work to see what it cost against the account's API rate budget.
- **`ConnectWiseClient.with_auth(auth, api_url=...)`** builds a client that
  authenticates with a caller-supplied `Auth`, for reaching ConnectWise through
  an API gateway. It runs no codebase discovery and sends no `clientId` unless
  the auth does. The README has a bearer-token example.
- **`Auth.refresh()`**, called once after a 401. If it returns `True`, the
  request is retried once, immediately and without spending a backoff retry; a
  second 401 is raised. The default returns `False`, so `BasicAuth` raises a
  401 straight away as before.
- **`Auth` and `BasicAuth`** in `cwpsa_api.auth`, exported from `cwpsa_api`.
  `BasicAuth` is the ConnectWise integration key; its `repr` names the company
  and public key and never the private key.
- `PaginationLimitError` and `UnexpectedResponseError`, both subclasses of
  `ConnectWiseError` and exported from `cwpsa_api`.

## [0.5.0] — 2026-12-10

### Fixed

- **`cw.configurations.types` now reaches ConnectWise.** It requested
  `/configurations/types`, which does not exist; configuration types are
  served under `/company/configurations/types`. The module path is now
  `company/configurations`, so the attribute is unchanged.
- **`cw.finance.agreement_types` now requests `/finance/agreements/types`.**
  `/finance/agreementTypes` returns 404.

### Removed

Eight endpoints whose paths 404 against ConnectWise. Every call to them
raised `NotFoundError`, so nothing can have depended on them working. Code
that names one now raises `AttributeError` where it used to raise
`NotFoundError`, though, so treat this as breaking on `0.x`.

- `cw.company.payment_types`: use `cw.expense.payment_types`.
- `cw.company.expense_types`: use `cw.expense.types`.
- `cw.project.phases`: phases are per project, so use
  `cw.project.projects.child(project_id, "phases")`.
- `cw.finance.accounting`: not a collection. ConnectWise serves only its
  children (`finance/accounting/batches`, `…/unpostedinvoices`); reach them
  through `cw.transport` until they are wrapped.
- `cw.finance.closed_invoices`, `cw.system.document_types`,
  `cw.system.my_account`, `cw.system.my_company`: no equivalent confirmed.

Found by issuing a one-row `GET` against every declared endpoint on the live
API. The test suite could not catch these: it asserts that each endpoint
requests the URL it advertises, and a wrong path does that faithfully.

## [0.4.0] — 2026-12-09

The first public release.

### Changed

- **Published to PyPI under the MIT licence.** Install with
  `pip install cwpsa-api`; the git-URL dependency used for earlier versions is
  no longer the way to get it. Nothing in the package's API changed.

## [0.3.0] — 2026-12-02

### Added

- **`connect_from_file(path, **kwargs)`** builds a `ConnectWiseClient` from a
  `KEY=value` credentials file, and **`CredentialsError`** is what it raises;
  both are exported from `cwpsa_api`. `cwpsa_api.credentials` also holds
  `load_credentials(path)`, `parse_env_file(text, *, source)` and
  `REQUIRED_KEYS`. This is the loader the developer scripts have used since
  0.2.0, moved into the package so a consumer that installs it can use the
  same strict reading: it refuses a file readable beyond its owner, refuses a
  line it cannot parse or a repeated key, and names every missing key. The
  path is a required argument. The package has no default location and reads
  no environment variable to find one — where the file lives is the caller's
  decision — so reaching the loader no longer needs a checkout's `src/` on
  `sys.path`.

### Changed

- **The default credentials directory is now `~/.config/apikeys/`**, renamed
  from `~/.config/iankeys/`. It holds one file per tool and is not specific to
  any one person, so it should not have read as though it were. Only the
  default moved; `CWPSA_ENV_FILE` overrides it as before, and nothing in the
  shipped package is affected — `cw_settings.py` travels with the repository,
  not the wheel, and is now a thin wrapper that supplies the path to
  `cwpsa_api.credentials`. Move the directory to match, or set
  `CWPSA_ENV_FILE`.

## [0.2.0] — 2026-09-18

The first release with tests behind it. Four behaviour changes, all of them
turning a silent wrong answer into a loud one — so read **Changed** before
bumping.

### Changed

- **`Endpoint.get(id)` no longer ignores list filters.** Passing `conditions`,
  `child_conditions`, `custom_field_conditions`, `order_by`, `page` or
  `page_size` alongside an id now raises `ValueError`. ConnectWise ignores those
  on a single-resource fetch, so the request previously succeeded and returned
  the resource whether or not it matched the filter — a caller asking "is this
  ticket still open" could be told yes about a closed one.
- **`Endpoint.count()` raises instead of returning `0`** when the response
  carries no count field. Zero is a legitimate answer to "how many breached
  SLA", which made that the most dangerous available way to be wrong.
- **`dict_to_json_patch` accepts `dict | list`** in its signature, which is what
  it already did and documented.
- **`requires-python` is now `>=3.10`**, raised from `>=3.9`. Nothing had ever
  run on 3.9; CI now proves 3.10 through 3.13 on every commit.

### Added

- **`fields=` works on a fetch by id** — `get(12345, fields=["id", "summary"])`.
  It was accepted and silently dropped, so callers got the whole record back with
  no sign that the request they wrote was not the request that was sent.
- **`py.typed`**, so consumers actually get the type information. The library was
  fully annotated and none of it was visible downstream: mypy skipped the package
  entirely and every ConnectWise call came back as `Any`.
- **Tests** — 687 of them, about 1.3 seconds, run against `respx` so none can
  reach ConnectWise.
- **CI** — ruff, `ruff format`, `uv lock --check` and mypy all gating, with the
  suite on Python 3.10–3.13.

### Fixed

- **A ConnectWise error returned as a bare JSON array no longer crashes the
  error path.** `_make_exception` called `.get` on the decoded body, so a 400
  answered with `[{...}]` raised `AttributeError` and lost the status code with
  it — a reportable validation failure became an unhandled crash.

### Security

- **Credentials moved out of the working tree** to `~/.config/iankeys/cwpsa.env`
  (override with `CWPSA_ENV_FILE`), read through the new `src/cw_settings.py`.
  They had been in `src/settings.py`, held back from git by a single
  `.gitignore` line — which holds only as long as everything touching the
  directory consults it. Nothing in the repository holds a secret now, so
  keeping keys out of git no longer depends on a rule continuing to be applied.
  The loader refuses a world-readable file, refuses a line it cannot parse
  rather than skipping it, and never puts credentials into `os.environ`.

## [0.1.0] — 2026-03-29

Initial version: transport with auth, retry and error mapping; the generic
`Endpoint` CRUD class; 144 endpoints across 12 modules; codebase discovery.

[Unreleased]: https://github.com/itomkins/cwpsa_api/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/itomkins/cwpsa_api/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/itomkins/cwpsa_api/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/itomkins/cwpsa_api/releases/tag/v0.4.0
