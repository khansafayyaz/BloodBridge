# BloodBridge — Milestone 0: Baseline Quality Assessment

| Item | Value |
|---|---|
| Assessment date | 2026-12-16 |
| Branch assessed | `chore/repository-cleanup` (at `53bbb07`, identical to `main` and `origin/main`) |
| Scope | Read-only audit. No application source code, schema or production data was modified. |
| Environment | Windows 11 Pro, Python 3.12.10, Node.js 24.20.0, Google Chrome (Selenium Manager driver), isolated virtualenv outside the repository |

Evidence labels used in this document:

- **Confirmed**: reproduced by running the application or tests during this assessment.
- **Static (high confidence)**: found by reading code where the behaviour is deterministic, but not executed.
- **Suspected**: plausible issue that still needs a reproduction or a decision.

---

## 1. Project overview

BloodBridge is an academic web prototype that connects blood donors with requesters. It was built for a
Software Quality Engineering course at Lahore Garrison University. The deployed codebase is a
Supabase-backed static website with three roles: **donor**, **requester** and **admin**. It explicitly
states that it is not a clinical service and that all data must be fictional.

## 2. Technology stack (as actually implemented)

| Layer | Technology | Evidence |
|---|---|---|
| Frontend | Static HTML5 + CSS3 + vanilla JavaScript (ES module, single 2,284-line `app.js`) | `Blood_Bridge/index.html`, `app.js`, `styles.css` |
| Client SDK | `@supabase/supabase-js@2` imported at runtime from jsDelivr CDN (resolved to 2.120.1 at test time) | `app.js:8` |
| Backend / BaaS | Supabase: PostgREST API, RPC functions, triggers | `supabase/schema.sql` |
| Database | PostgreSQL (Supabase-hosted) with Row Level Security | `supabase/schema.sql` |
| Authentication | Supabase Auth (email/password, email verification, password reset) | `app.js` `login`/`signup`/`forgotPassword` |
| Demo data tooling | Node.js ≥18 script using the Supabase service-role key (`npm run seed:demo`) | `package.json`, `scripts/seed-demo.mjs` |
| Deployment | Netlify (`netlify.toml`) or Vercel (`vercel.json`), static, no build step, publish dir `.` | config files |
| Fonts | Google Fonts (DM Sans, Manrope) | `index.html` |
| Automated tests | Python pytest + Selenium WebDriver (Chrome), 6 UI tests | `selenium_tests/` |
| Project management | ClickUp (CSV export), Jira (screenshots in report) | root CSV/DOCX |

There is **no** custom server, build tool, bundler, linter, formatter, lockfile, Python requirements file, or CI configuration.

**Deviation from proposal:** the approved proposal planned Python Flask + MySQL/SQLAlchemy + Flask-Login + Playwright
+ pytest/Flask Test Client. The implementation uses Supabase + vanilla JS + Selenium. The SQE report acknowledges
this ("this change needs instructor approval").

## 3. Application architecture

```
Browser (index.html + styles.css + config.js + app.js ES module)
   │  supabase-js (CDN)  ── anon/publishable key only
   ▼
Supabase project
   ├─ Auth (auth.users) ──trigger handle_new_user──► public.profiles
   ├─ PostgREST tables (RLS enabled):
   │     profiles, blood_requests, request_responses,
   │     donation_history, notifications, contact_messages
   ├─ SECURITY DEFINER RPCs:
   │     public_stats, get_public_requests, get_donor_directory,
   │     get_donor_requests, respond_to_request, get_request_donor_contacts, is_admin
   └─ Triggers: notify_matching_donors, notify_requester_of_response,
                notify_requester_of_status, touch_updated_at
Local only: scripts/seed-demo.mjs (service-role key from .env)
```

`app.js` is a single-page application with three views (`public-view`, `auth-view`, `app-view`) that are toggled with a
`hidden` class. Pages are rendered as HTML template strings and inserted through `innerHTML`; user data passes through an
`esc()` HTML-escaping helper. A single delegated `click` listener dispatches actions through `data-*` attributes.

## 4. Existing functionality (implemented in code)

| Area | Features |
|---|---|
| Public site | Landing page, how-it-works, 8 blood groups, aggregate statistics, privacy-safe public request preview (max 3 shown), FAQ, contact form (inserts into `contact_messages`) |
| Auth | Donor/requester signup with role metadata and consent checkbox, login, logout, forgot password, password reset via recovery link |
| Donor | Dashboard, availability toggle, matching open requests (same group + city or directly targeted), respond via `respond_to_request` RPC, donation history, profile edit, notifications |
| Requester | Donor directory search (group/city/area/availability) via RPC without phone numbers, create request, direct donor request, track requests, see donor contact only after donor responds, mark fulfilled/cancelled |
| Admin | Overview metrics, user list with donor "verify" flag, request status management, analytics (donors by group, requests by status), CSV request report |
| Database | RLS on all tables, privacy-preserving RPCs, notification triggers, unique response constraint |

### Requirements coverage vs. proposal (FR-01 to FR-17)

| ID | Requirement (short) | Status in code |
|---|---|---|
| FR-01 | Login / reject invalid credentials | Implemented (but see DEF-01 race) |
| FR-02 | Role-based restriction | Implemented (client menus + RLS) |
| FR-03 | Donor registration; reject future donation dates | Partial: no last-donation-date field at registration |
| FR-04 | Reject duplicate donors (normalised phone) and invalid groups | Partial: blood group validated (DB check); **no duplicate-phone check** (email uniqueness only) |
| FR-05 | Requests of 1–10 units | Implemented (UI + DB check) |
| FR-06 | Search donors without exposing contacts | Implemented (`get_donor_directory`) |
| FR-07 | Donation-interval filter (56 days) | **Not implemented** |
| FR-08 | Staff manage blood stock | **Not implemented** (no stock table, no staff role) |
| FR-09 | Atomic fulfilment with stock deduction | **Not implemented** |
| FR-10 | Valid status transitions; terminal states immutable | Partial: statuses exist; **transitions not enforced** |
| FR-11 | Low-stock alerts | **Not implemented** |
| FR-12 | Donor availability; unavailable excluded | Implemented (default filter "Available only"; requester can choose "All donors") |
| FR-13 | Stock & fulfilled-request reports by date range | Partial: CSV of all requests, no stock, no date range |
| FR-14 | Log simulated donor contact | Partial: responses + notifications; no staff contact log |
| FR-15 | Admin create/deactivate accounts | **Not implemented** |
| FR-16 | Record donor consent | Partial: required checkbox in UI; consent not persisted |
| FR-17 | Donor deactivates profile | Partial: availability toggle only |

## 5. Current repository structure

```
BloodBridge/                                   (git root)
├── .pytest_cache.zip                          4.4 MB — misnamed full snapshot of the repo (see §6)
├── BloodBridge_ClickUp_Import.csv             project tasks export
├── BloodBridge_Final_Proposal.docx            approved proposal
├── BloodBridge_SQE_Report.docx                SQE report (1.0 MB, 5 images)
├── BloodBridge_Test_Cases.csv                 13 test cases (6 Selenium, 7 Postman NOT RUN)
├── Untitled query _ SQL Editor _ <teammate email>'s Project _ … _ Supabase.html   2.9 MB saved browser page
├── Untitled query _ SQL Editor _ … _ Supabase_files/                               28 vendor assets (~10.6 MB)
└── Blood_Bridge/                              ← actual application root (Netlify/Vercel publish dir)
    ├── .env.example  .gitignore  README.md
    ├── index.html  styles.css  app.js  config.js
    ├── netlify.toml  vercel.json  package.json   (no package-lock.json)
    ├── scripts/seed-demo.mjs
    ├── supabase/schema.sql
    └── selenium_tests/
        ├── conftest.py  test_blood_bridge.py
        └── __pycache__/*.cpython-314-pytest-9.2.0.pyc   (committed bytecode)
```

50 tracked files in total; 29 of them belong to the saved Supabase web page.

## 6. Repository organisation problems

| # | Problem | Evidence |
|---|---|---|
| R1 | **Saved Supabase dashboard page committed** (HTML + 28-file `_files` folder, ~13.5 MB in total). It contains Supabase/Stripe/PostHog vendor bundles. Its filename and contents include a teammate's **personal email address**, and the HTML references the production Supabase project ID 21 times. It has no value to the application. | `git ls-files` |
| R2 | **`.pytest_cache.zip` is misnamed.** It is a zip of the whole repository (app, docs, saved page) plus a `.pytest_cache` folder. All its project files are byte-identical to tracked files after line-ending normalisation, so it duplicates the repo. It does record that `test_invalid_login` was the last failure. | zip inspection |
| R3 | **Committed Python bytecode** (`selenium_tests/__pycache__/*.pyc`, CPython 3.14) | `git ls-files` |
| R4 | **No root `.gitignore`**; the app-level `.gitignore` covers only `.env`, `node_modules/`, `.DS_Store` (no `__pycache__/`, `.pytest_cache/`, `.venv/`, `*.zip`) | `.gitignore` |
| R5 | **Nested, inconsistently named app folder** (`Blood_Bridge/` under `BloodBridge/`) with no root README | tree |
| R6 | **Tests, seed script, schema and tooling live inside the deploy/publish directory.** With `publish = "."`, `selenium_tests/`, `scripts/`, `supabase/schema.sql`, `package.json` and `README.md` are served publicly. | `netlify.toml`, `vercel.json` |
| R7 | Academic documents (`.docx`, `.csv`) are mixed into the repository root | tree |
| R8 | No dependency manifest for tests (`requirements.txt`/`pyproject.toml`), no `pytest.ini`, no `package-lock.json` | tree |
| R9 | No `.gitattributes`; repository relies on each contributor's `core.autocrlf` (set to `true` here) | git config |
| R10 | Schema is one cumulative 425-line script that redefines policies and functions several times (append-only patches), rather than ordered migrations | `schema.sql` |

## 7. Existing testing infrastructure

| Asset | Content | Observations |
|---|---|---|
| `selenium_tests/conftest.py` | `driver` fixture: Chrome, maximised, non-headless | No headless/CI option; no base-URL configuration |
| `selenium_tests/test_blood_bridge.py` | 6 UI tests: homepage, login form, signup form, empty-login "validation", forgot-password form, invalid login | `BASE_URL` hard-coded to `http://127.0.0.1:5500/Blood_Bridge/index.html` (Live Server opened at repo root); no waits for app initialisation; unused `import os`, `import pytest`; `test_empty_login_validation` only checks a `required` attribute, it does not submit; tests run against the **live shared Supabase project** |
| `BloodBridge_Test_Cases.csv` | TC01–TC13 | TC01–TC05 PASS, TC06 FAIL, TC07–TC13 (Postman/API, RLS) NOT RUN |
| `BloodBridge_SQE_Report.docx` | Test plan, ST-01–ST-06, RTM, DEF-01, Jira/ClickUp evidence | RTM covers only FR-01; FR-02–FR-17 "to be written"; no manual results recorded; SRS/design attachments pending |
| `BloodBridge_ClickUp_Import.csv` | 25 tasks | Several backend/DB tasks still IN PROGRESS/TO DO (RLS, notifications, Postman), although the code now contains them. The tracker is out of date. |
| README "Demonstration test plan" | 13 manual checklist items | Unchecked; no recorded results |

There are no unit tests, API tests, database/RLS tests, linting, accessibility tests or CI.

## 8. Actual baseline test results

### 8.1 How the application was started

`python -m http.server 5500 --bind 127.0.0.1` from the repository root. This mirrors the Live Server URL that the tests expect.
`index.html`, `app.js`, `config.js` and `styles.css` all returned HTTP 200 with correct MIME types (`text/javascript`, `text/css`).
`node --check` passed for `app.js` and `scripts/seed-demo.mjs`. `npm install` and `npm run seed:demo` were **not** run:
the seeder needs the service-role key and writes to the shared database.

### 8.2 Existing Selenium suite (unchanged code)

Command (isolated venv in a temp dir; selenium 4.55.0, pytest 9.2.0; no bytecode or cache written to the repo):

```
python -B -m pytest Blood_Bridge/selenium_tests -v -p no:cacheprovider
```

| Test | Result | Duration (call) |
|---|---|---|
| test_homepage_opens | PASSED | 3.35 s (+46.6 s first-run driver download) |
| test_login_button_opens_form | PASSED | 3.62 s |
| test_signup_button_opens_form | PASSED | 3.52 s |
| test_empty_login_validation | PASSED | 3.29 s |
| test_forgot_password_form | PASSED | 3.38 s |
| test_invalid_login | **FAILED**: `TimeoutException` at `test_blood_bridge.py:94` (waiting for non-empty `#auth-error` text) | 18.39 s |

**Summary: 6 collected, 5 passed, 1 failed (101.99 s).** A second isolated run of `test_invalid_login` failed the same
way (22.39 s). This matches the previously reported result (SQE report ST-06 / DEF-01; ClickUp; cached `lastfailed`).

### 8.3 Root-cause analysis of DEF-01 (Confirmed)

- With a 3 s pause after page load, a headless reproduction showed `Invalid login credentials` in `#auth-error` within
  **1.2 s**. Supabase returned HTTP 400 for `auth/v1/token`, so the error handling in `login()` works.
- Without a pause (as in the test), clicking **Log in** immediately showed the auth view. **About 4 s later the app
  switched back to the public view on its own** (`[auth, public]` visibility went from `[true, false]` to `[false, true]`).
- Cause: `init()` is asynchronous (`loadPublicData()` → `getSession()`). When it finishes it calls `showPublic()`, which
  overrides any view the user opened before initialisation completed. Selenium's `.text` returns only visible text, so
  the error, now hidden, reads as empty and the wait times out.
- Conclusion: DEF-01 is a **real application defect** (an initialisation race condition that affects real users on slow
  networks), and the test lacks a wait for app readiness. The original "login error handling" hypothesis is incorrect.

### 8.4 Read-only runtime probe (headless Chrome)

| Check | Result |
|---|---|
| Page title | "Blood Bridge — Connecting Lives" |
| Public stats / public requests | 0 / 0 / 0, no request cards. Direct RPC calls confirm the database is empty: `public_stats` → all zero, `get_public_requests` → `[]` |
| Blood group buttons | 8 rendered |
| Browser console | Only `favicon.ico` 404 on the public page. During invalid login: the expected 400 from `auth/v1/token`. No JavaScript exceptions. |
| Empty login submit | Blocked by HTML5 validation ("Please fill out this field.") |
| `#contact` section while auth view is shown | **Visible** (see DEF-02) |
| 360 px viewport | No horizontal overflow (`scrollWidth == clientWidth`), no overflowing elements |
| Anon direct `select` on `profiles` / `blood_requests` | `42501 permission denied`: table privileges correctly block anonymous reads |

Not executed (blocked; see §11): authenticated donor/requester/admin flows, RLS cross-user tests, seed script, schema
re-application, Postman/API tests, cross-browser (Edge) and performance checks.

## 9. Initial defect observations

### Confirmed defects

| ID | Severity | Title | Evidence |
|---|---|---|---|
| DEF-01 | High | Async `init()` calls `showPublic()` after the user has opened the login/signup view, resetting the UI; causes `test_invalid_login` failure | §8.3; `app.js:2221-2279` |
| DEF-02 | Medium | Public "Contact" section (`#contact`) sits outside `#public-view`, so it remains visible below the auth view (and, by the same code path, below the app dashboard) | probe; `index.html` structure, `setView()` `app.js:118` |
| DEF-03 | Low | Missing favicon → console 404 on every page load | probe |
| DEF-04 | Medium (test) | Selenium suite is not portable or CI-ready: hard-coded Live Server URL, non-headless only, no readiness waits, committed `.pyc`, no requirements file, hits the shared production Supabase project | §7, §8.2 |

### Static findings (high confidence, not executed)

| ID | Severity | Finding | Location |
|---|---|---|---|
| S-01 | Medium | `schema.sql` is not re-runnable: `create type …` has no guard, so a second run fails at line 4. The README asks users to paste and run the "complete contents". | `schema.sql:4-6` |
| S-02 | Medium | Request status transitions are not enforced. Admin buttons allow moving `fulfilled`/`cancelled` requests back to `contacted`, and the RLS update policy allows any status. This contradicts FR-10 ("terminal states cannot be changed"). | `app.js:1567-1577`, `schema.sql` update policy |
| S-03 | Low | Profile fallback insert sends `blood_group: ''` for non-donors, which violates `check (blood_group in (...))` (only `NULL` passes). This only runs if the signup trigger did not create the profile. | `app.js:188`, `schema.sql:15` |
| S-04 | Low | Failures in `refreshData()` are thrown from inside event handlers (`createRequest`, `acceptRequest`, etc.) with no `try/catch`, which leads to unhandled promise rejections and no user feedback. | `app.js:231-312`, handlers |
| S-05 | Low | A requester can send repeated direct requests to the same donor (no de-duplication) | `sendDonorRequest`, `app.js:1725` |
| S-06 | Low | Sidebar "Visit help centre" link (`href="#faq"`) is intercepted and only shows a toast pointing to the README | `app.js:2213-2216` |
| S-07 | Low | Donor age limits are inconsistent: UI 18–65, DB 18–100 | `app.js:563`, `schema.sql:16` |
| S-08 | Info | `contact_messages` are stored, but the admin UI never shows them | `app.js` (no reader) |

### Suspected issues (need reproduction or decision)

- `refreshData()` loads `select('*')` from `profiles`, `request_responses` and `notifications` for every role on every action.
  This could be slow with large data (NFR-01/NFR-10 untested).
- `seed-demo.mjs` lists at most 1,000 auth users (`perPage: 1000`) to detect existing accounts.
- Admin cannot use `get_request_donor_contacts` (requester-only check). This may or may not be intended.
- Notification bell uses a club glyph (`♧`), and the page `<title>`/emoji icons may have accessibility issues (not yet audited).

## 10. Security observations

| # | Observation | Assessment |
|---|---|---|
| SEC-01 | `config.js` contains the Supabase project URL and a **publishable (anon)** key. | Expected for Supabase browser clients. Not a secret by itself, but it ties the repo to the production project. Security depends entirely on RLS. Values intentionally not reproduced here. |
| SEC-02 | No service-role key, JWT, `sb_secret_`, private key, AWS key or database connection string was found in tracked files (pattern scan; values never printed). `.env` is git-ignored and absent. | OK |
| SEC-03 | The saved Supabase dashboard page (R1) exposes a teammate's personal email and the production project reference. No session tokens were detected by pattern scan. | Privacy exposure. Recommend removal from the working tree. It remains in git history, which must not be rewritten without the owner's decision. |
| SEC-04 | Netlify/Vercel publish directory `.` serves tests, seed script, schema and README publicly | Information disclosure (low) |
| SEC-05 | `supabase-js` is loaded from a CDN with a floating major version (`@2`) and no Subresource Integrity; Google Fonts are also third-party | Supply-chain risk |
| SEC-06 | No `Content-Security-Policy` or `Strict-Transport-Security` header in `netlify.toml`/`vercel.json` (only `nosniff`, `Referrer-Policy`, `Permissions-Policy`) | Hardening gap |
| SEC-07 | Admin CSV export does not neutralise values starting with `=`, `+`, `-` or `@`. User-controlled `hospital`/`city` values could carry spreadsheet formulas (CSV injection). | Static finding |
| SEC-08 | No rate limiting or CAPTCHA on the anonymous `contact_messages` insert | Abuse risk (README acknowledges) |
| SEC-09 | Seed script resets all demo accounts to a known default password, which is also documented in the README | Acceptable for demo only. Must never run against a shared/real project. |
| SEC-10 | Existing UI tests and app runs send real auth requests to the production Supabase project | Violates test-isolation goal. A dedicated test project or mocks are needed. |
| SEC-11 | Positive controls confirmed: anon cannot read `profiles`/`blood_requests` directly (42501). Public RPCs return aggregate/preview data only. Output is HTML-escaped via `esc()`. Admin role cannot be self-assigned (trigger + RLS). | Good |

## 11. Risks and blockers

| Type | Item |
|---|---|
| Blocker | No isolated Supabase test project/credentials. Authenticated, RLS and API tests cannot run without touching the shared production project. |
| Blocker | No demo/test accounts exist in the production DB (stats all 0), and running the seeder needs the service-role key and would write to production. |
| Blocker | Postman collection/environment for TC07–TC13 does not exist |
| Missing config | `requirements.txt`/`pyproject.toml`, `pytest.ini`, `package-lock.json`, `.gitattributes`, root `.gitignore`, CI workflow |
| Risk | Restructuring could break Live Server/Netlify/Vercel paths and the hard-coded test URL |
| Risk | Proposal ↔ implementation scope gap (stock, donation interval, staff role, status transitions) may affect academic grading. Instructor approval of the stack change is still pending according to the report. |
| Risk | Large binary/vendor files remain in history even after deletion (history must not be rewritten without approval) |
| Risk | `schema.sql` non-idempotency makes reproducible test databases harder |

## 12. Recommended directory structure

```
BloodBridge/
├── AGENTS.md
├── README.md                    # root overview + quick start (new; links to docs)
├── .gitignore                   # root-level: __pycache__/, .pytest_cache/, .venv/, node_modules/, .env, *.zip …
├── .gitattributes               # text=auto, binary *.docx/*.png
├── .github/workflows/ci.yml     # later milestone
├── web/                         # deployable static site ONLY (publish dir)
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── config.js
│   └── favicon.svg              # (later, fixes DEF-03)
├── supabase/
│   ├── schema.sql               # kept as-is first; later split into migrations/
│   └── seed/seed-demo.mjs
├── tests/
│   ├── conftest.py              # base URL via env/CLI option, headless option
│   ├── e2e/test_blood_bridge.py
│   └── (later) api/, db/
├── docs/
│   ├── academic/                # proposal, SQE report
│   ├── project-management/      # ClickUp/test-case CSVs (or docs/qa/)
│   └── qa/BASELINE_ASSESSMENT.md
├── package.json                 # seeder tooling at root (+ package-lock.json)
├── requirements-dev.txt         # selenium, pytest, …
├── pytest.ini
├── netlify.toml                 # publish = "web"
└── vercel.json                  # outputDirectory = "web"
```

### Files to move

| From | To |
|---|---|
| `Blood_Bridge/index.html`, `styles.css`, `app.js`, `config.js` | `web/` |
| `Blood_Bridge/supabase/schema.sql` | `supabase/schema.sql` |
| `Blood_Bridge/scripts/seed-demo.mjs` | `supabase/seed/seed-demo.mjs` |
| `Blood_Bridge/selenium_tests/conftest.py`, `test_blood_bridge.py` | `tests/`, `tests/e2e/` |
| `Blood_Bridge/package.json`, `.env.example`, `netlify.toml`, `vercel.json` | repo root |
| `Blood_Bridge/README.md` | root `README.md` (merged), or `docs/SETUP.md` |
| `BloodBridge_Final_Proposal.docx`, `BloodBridge_SQE_Report.docx` | `docs/academic/` |
| `BloodBridge_Test_Cases.csv`, `BloodBridge_ClickUp_Import.csv` | `docs/qa/` and `docs/project-management/` |

### Files to remove (working tree only; history is not rewritten)

- `Untitled query _ SQL Editor _ … _ Supabase.html` and its `_files/` folder (R1/SEC-03)
- `.pytest_cache.zip` (R2; duplicate of repo content)
- `Blood_Bridge/selenium_tests/__pycache__/` (R3)
- `Blood_Bridge/.gitignore` (superseded by root `.gitignore`)

### Files to retain unchanged in content

`index.html`, `styles.css`, `app.js`, `config.js`, `schema.sql`, `seed-demo.mjs`, the test files, the academic documents
and CSVs. Content changes and bug fixes belong to later milestones.

### Paths and references that will need updates

- `netlify.toml` `publish = "."` → `"web"`; `vercel.json` needs `"outputDirectory": "web"` (or project setting).
- `package.json` script `node scripts/seed-demo.mjs` → `node supabase/seed/seed-demo.mjs`; `dotenv` will then read the root `.env`.
- Test `BASE_URL` (`…/Blood_Bridge/index.html`) → configurable, e.g. `http://127.0.0.1:5500/` serving `web/`.
- README sections on Live Server, `config.js`, `supabase/schema.sql`, `.env`, `npm run seed:demo`, deploy publish directory.
- SQE report/ClickUp references to "open the project folder … Live Server" and `py -m pytest -v`.
- Supabase Auth Site URL / redirect URLs if the local path changes (redirects use `origin + pathname`).
- Connected Netlify/Vercel sites must have their publish directory updated at the same time as the merge.

### Restructuring risks

- Breaking deployed sites if the host's publish directory is not updated in sync.
- `git mv` keeps history per file, but reviewers must diff carefully. Do moves in a separate commit from any edits.
- Teammates with Live Server bookmarks/URLs or open branches will hit merge conflicts. Coordinate with the upstream owner.
- Removed large files remain in history (repository size unchanged) unless history is rewritten, which is prohibited without approval.
- Academic documents may be referenced by file name in submissions. Keep names unchanged when moving.

## 13. Recommended next steps

1. **Milestone 1 — Repository restructuring and hygiene:** apply §12 with `git mv`, add root `.gitignore`/`.gitattributes`,
   remove R1–R3 artefacts, update deploy configs, `package.json` script and README paths, and add `requirements-dev.txt` and
   `pytest.ini`. Make no behavioural changes, and verify the site still loads and the suite still gives the same 5/1 result.
2. **Milestone 2 — Test infrastructure:** configurable base URL, headless mode, readiness waits, page objects, a dedicated
   Supabase test project (or local `supabase start`) with synthetic seed data, and pytest markers for UI/API/DB.
3. **Milestone 3 — Defect fixing:** DEF-01 (init race), DEF-02 (contact section), DEF-03 (favicon), S-01 (idempotent schema),
   S-02 (status transitions), S-03 to S-07, each with a failing test first.
4. **Milestone 4 — Security hardening:** CSP/HSTS headers, pinned SDK with SRI or vendored build, CSV-injection
   neutralisation, publish-dir isolation, RLS tests per role.
5. **Milestone 5 — API/RLS tests (pytest + requests against PostgREST)** to replace the NOT RUN Postman cases TC07–TC13.
6. **Milestone 6 — UI/UX and accessibility refinement**, then **CI** (GitHub Actions: lint, unit/API tests, headless E2E).
7. Update the RTM, defect log and ClickUp status to match the real implementation, and confirm the stack change with the instructor.
