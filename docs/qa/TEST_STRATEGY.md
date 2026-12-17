# BloodBridge — Test Strategy

## 1. Objectives

1. Provide repeatable, isolated, automated evidence for every implemented requirement in
   `REQUIREMENTS_TRACEABILITY_MATRIX.csv`.
2. Reproduce each confirmed defect with a failing test before fixing it (red → green), and keep the test as a regression guard.
3. Verify security properties (RLS, role restrictions, privacy of contact data) **at the database/API layer**, not only in the UI.
4. Never contact the production Supabase project from automated tests.

## 2. Environment constraints (observed, Milestone 2/3)

| Resource | Status | Consequence |
|---|---|---|
| Python 3.12, Node.js 24, Chrome, Edge | Available | Python/pytest/Selenium and Node's built-in test runner usable |
| Docker | Installed, engine not running; 13 GB free disk (95 % used) | The official Supabase local stack (~5–7 GB of images) is not practical on this machine |
| Supabase CLI | Not installed | Real Supabase stack only in CI (GitHub runners have Docker) |
| Firefox | Not installed | Compatibility limited to Chrome and Edge locally |
| Hosted Supabase test project | None | Real hosted integration blocked; configuration is documented |

## 3. Test levels and what each one really verifies

| Level | Location | Tooling | System under test | Backend | Honest label |
|---|---|---|---|---|---|
| Unit | `tests/unit/*.test.mjs` | `node:test` (built-in), `--experimental-test-coverage` | Pure JavaScript modules (validation, CSV, status rules, formatting) | none | Unit tests of JavaScript code (not Python) |
| Database integration | `tests/db/` | pytest + psycopg | `supabase/` schema, migrations, RLS policies, triggers, RPCs | **Real PostgreSQL** (`pgserver`) with a test-only Supabase compatibility shim (`auth` schema, `auth.uid()`, `anon`/`authenticated` roles) | Real SQL and RLS execution; Supabase's own `auth` internals are emulated |
| API integration | `tests/api/` | pytest + requests | HTTP API used by the browser (PostgREST + Auth endpoints) | **Real PostgREST binary** over the same database, plus a test-only auth gateway issuing HS256 JWTs | Real PostgREST/RLS over HTTP; GoTrue (Supabase Auth) is emulated. CI additionally runs against the official Supabase local stack where available |
| End-to-end (system) | `tests/e2e/` | pytest + Selenium (Chrome, Edge) | Browser UI from `web/` | Same isolated stack; gateway can inject latency/errors for fault tests | Real browser + real database; auth emulated; fault injection is deterministic simulation |
| Static checks | CI | ESLint, Ruff, `node --check` | Source quality | none | Static analysis |

A test that uses injected latency or errors is labelled `fault_injection` and verifies **frontend handling**, not backend behaviour.

## 4. Production safeguards

1. The test web server **never serves `web/js/config.js`**. It serves a generated test config that points to the local stack.
2. Test configuration accepts only `localhost`/`127.0.0.1` backends unless `BLOODBRIDGE_TEST_SUPABASE_URL` is set explicitly. A URL matching the production project reference in `web/js/config.js` is rejected.
3. The Selenium browser resolves `*.supabase.co` to nothing (host-resolver rule) unless an explicitly allowed test host is configured.
4. Test secrets (JWT secret, keys) are generated per run and never written to the repository.
5. The seed script is never run by tests. Database tests create their own synthetic data in a throw-away database.

## 5. Test design techniques and where they apply

| Technique | Applied to |
|---|---|
| Equivalence partitioning | Blood groups (8 valid / invalid), roles (donor/requester/admin/anon), e-mail formats, phone formats |
| Boundary value analysis | Units 0/1/10/11; donor age 17/18/65/66; donation interval 55/56/57 days; needed-by date yesterday/today; text length limits |
| Decision tables | Who may read/update which table (role × ownership × status); donor matching (group × city × target × availability × verified × active) |
| State transition testing | Request status: pending → contacted → fulfilled/cancelled; terminal states; invalid transitions |
| Negative testing | Invalid credentials, empty/malformed input, duplicates, unauthorised actions, privilege escalation |
| Security testing | RLS isolation, role escalation, contact disclosure, XSS escaping, CSV formula injection, CSP |
| Regression testing | One test per resolved defect (`regression` marker, mapped in the RTM and defect register) |
| Smoke testing | Start-up, public page, auth views (`smoke` marker; original TC01–TC05) |
| Compatibility testing | Chrome and Edge; widths 360, 390, 768, 1024, 1440 px |
| Basic performance | Directory/search RPC latency with 500 synthetic donors; page load timings (local only, not a production guarantee) |

## 6. Entry and exit criteria

- **Entry:** isolated stack starts; schema and migrations apply cleanly; synthetic data loaded.
- **Exit:** all mandatory suites executed. Every failure is either fixed or recorded with evidence. No open Critical/High defect is hidden. RTM and defect register updated with actual results.

## 7. Reporting

- pytest: JUnit XML and self-contained HTML reports in `reports/` (git-ignored). Failure screenshots and browser console logs are attached per failing E2E test.
- Node unit tests: TAP/spec output and coverage summary.
- CI uploads all reports as workflow artifacts.

## 8. Test identifiers

Original identifiers are preserved: `TC01`–`TC13` (test-case CSV), `ST-01`–`ST-06` (SQE report). Each automated test
carries its requirement and legacy IDs in its docstring/marker, and the RTM maps them to test files.
