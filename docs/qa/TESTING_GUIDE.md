# BloodBridge — Testing Guide

All automated tests run **locally and in isolation**. No test contacts the shared Supabase project: the browser can't
resolve `*.supabase.co`, the test web server never serves the committed `web/js/config.js`, and
`tests/support/safety.py` refuses non-local backends.

## 1. Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt     # pytest, pytest-html, selenium, requests, psycopg, pgserver
npm ci                                            # ESLint, supabase-js (for vendoring/seeder)
```

Requirements: Python ≥ 3.11, Node.js ≥ 22, Google Chrome (Edge optional, for compatibility tests). Selenium Manager
downloads the matching browser driver automatically.

## 2. What runs where

| Level | Command | System under test | Backend |
|---|---|---|---|
| JavaScript unit | `npm run test:unit` (coverage: `npm run test:coverage`) | `web/js/lib/*.js` pure functions | none |
| Lint | `npm run lint` | all JS | none |
| Database integration | `python -m pytest tests/db` | schema, migrations, RLS, triggers, RPCs | **real PostgreSQL 16** (pgserver) + Supabase compatibility shim |
| API | `python -m pytest tests/api` | Supabase-style HTTP API (TC07–TC13) | test gateway: **emulated Auth + PostgREST subset over real SQL/RLS** |
| End-to-end (Selenium) | `python -m pytest tests/e2e --headless` | browser UI from `web/` | same mocked backend; optional fault injection |
| Postman | `python tools/qa/run_postman_local.py` | collection TC07–TC13 via Newman | same mocked backend |
| UI audit | `python tools/qa/ui_audit.py <out-dir>` | screenshots + measurable UI checks, 5 widths × 15 screens | same mocked backend |

Everything at once (Python): `python -m pytest --headless`. The isolated database, gateway and web server start
automatically. The first start initialises a PostgreSQL data directory in `.cache/pgdata` (≈10 s).

## 3. Options

| Option / variable | Meaning |
|---|---|
| `--headless` or `BLOODBRIDGE_HEADLESS=1` | Run the browser without a window |
| `--browser edge` or `BLOODBRIDGE_BROWSER=edge` | Run E2E tests in Microsoft Edge (default: chrome) |
| `-m <marker>` | Select a group: `smoke`, `e2e`, `db`, `api`, `regression`, `security`, `fault_injection`, `compatibility`, `performance` |
| `BLOODBRIDGE_TEST_DATABASE_URL` | Use an existing **local** PostgreSQL server instead of pgserver (e.g. a CI service container) |
| `BLOODBRIDGE_API_URL`, `BLOODBRIDGE_API_ANON_KEY`, `BLOODBRIDGE_API_SERVICE_KEY` | Run `tests/api` against an official Supabase stack (must be local or an explicit test project) |
| `BLOODBRIDGE_ALLOW_LIVE_BACKEND=1` | Allow tests marked `live_backend` (none currently); only with a dedicated test project |

Examples:

```bash
python -m pytest -m smoke --headless                 # start-up and core pages
python -m pytest -m "regression and not e2e"         # fast database/API regressions
python -m pytest tests/e2e -m compatibility          # Chrome + Edge at 360-1440 px
python -m pytest -k def01 --headless                 # one defect's regression tests
```

## 4. Reports and evidence

| Output | Location (git-ignored) |
|---|---|
| HTML report (screenshots and console logs embedded for failures) | `reports/report.html` |
| JUnit XML (CI, Jira/Xray import) | `reports/junit.xml` |
| Failure screenshots / browser console | `reports/artifacts/*.png`, `*.console.json` |
| Performance figures | `record_property` values in `reports/junit.xml` |
| Postman/Newman | `reports/postman/` |

## 5. Mocked vs. real: how to read results

- **Real:** PostgreSQL execution of the BloodBridge schema, RLS policies, triggers, constraints and functions;
  browser behaviour of the web app; JavaScript unit logic.
- **Emulated (test double):** Supabase Auth (GoTrue) and the PostgREST HTTP translation
  (`tests/support/gateway.py`). Auth results (sessions, password checks, error formats) follow Supabase's documented
  behaviour but are not Supabase's implementation.
- **Simulated:** tests marked `fault_injection` inject latency or HTTP errors to verify frontend handling.
- **Not run automatically (awaiting manual execution):** the Postman collection against a hosted test project
  (`postman/README.md`), and usability testing with people (NFR-02).

## 6. Writing new tests

- Use the fixtures: `driver`, `base_url`, `admin_sql` (superuser connection for arranging synthetic data), `control`
  (fault injection), `db` + `actor` (DB tests in a rolled-back transaction), `api` (API backend).
- Create data with `tests/e2e/helpers.new_user()` / `tests/support/db.create_user()` using `@example.test` e-mails.
- Wait for conditions (`pages.wait`, `wait_ready()`, `control.wait_for()`), never fixed sleeps.
- A new defect gets a failing test first; record the test in `docs/qa/DEFECT_REGISTER.csv`, then run
  `python tools/qa/render_defect_register.py` and `python tools/qa/export_jira_csv.py`.
