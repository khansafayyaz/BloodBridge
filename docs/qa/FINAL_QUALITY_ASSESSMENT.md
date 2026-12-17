# BloodBridge — Final Software Quality Assessment

| Item | Value |
|---|---|
| Project | Blood Bridge, a donor–requester coordination platform (Lahore Garrison University, SQE) |
| Repository | fork `syedamahnoor-sm/BloodBridge`, branch `feat/bloodbridge-sqe-finalization` |
| Period | 2026-12-16 to 2026-12-17 (Milestones 0–11) |
| Original application | Khansa Fayyaz (commits `bd2e3eb`, `53bbb07`) |
| Academic references | `docs/academic/BloodBridge_Final_Proposal.docx`, `docs/academic/BloodBridge_SQE_Report.docx` (unchanged) |

## 1. Executive summary

The Supabase-based Blood Bridge application was audited, restructured, tested and improved without changing its
technology stack or purpose:
- **26 defects** registered (25 confirmed); **25 of 26 (all confirmed defects; DEF-18 deferred) resolved**, each with a regression test that
  failed before the fix (DEF-26 is the one exception: code-confirmed, test added with the fix).
- The originally failing test case TC06 was traced to a start-up race (DEF-01), not to login error handling.
- Five proposal requirements were implemented (FR-04, FR-07, FR-16, FR-17, and FR-15 deactivation). The blood-stock
  requirements (FR-08, FR-09, FR-11) await an instructor decision.
- Automated testing now covers unit, database, API, end-to-end, accessibility, compatibility and basic performance:
  **210 automated Python tests (210 passed, 0 failed, 0 skipped)** plus 76 JavaScript
  unit tests, a 31-assertion Postman collection and a CI pipeline.

The project is suitable for academic submission and demonstration. It is **not production-ready**:
- the database migrations have not been applied to the shared project;
- Supabase Auth is emulated in the automated tests;
- hosted-project and usability testing remain manual.

## 2. Original project baseline (Milestone 0, `53bbb07`)

| Aspect | Baseline |
|---|---|
| Repository | 50 tracked files, 19.27 MB, including a saved Supabase dashboard page (personal e-mail, project reference) and a duplicate zip of the repository |
| Deployment | Published the whole app folder (tests, schema, seed script, README) |
| Code | Single 2,284-line `app.js` (1,885 non-blank), CDN-loaded supabase-js `@2` |
| Tests | 6 Selenium tests, hard-coded Live Server URL, run against the production project; **5 passed, 1 failed** (TC06) |
| API tests | TC07–TC13 planned in Postman, **not run** |
| Traceability | RTM covered FR-01 only |

## 3. Software quality objectives

1. Repository hygiene and safe deployment. 2. Reproducible, isolated automated testing with no production access.
3. Every confirmed defect reproduced, fixed and protected by a regression test. 4. Authorisation enforced in the
database, verified by tests. 5. Maintainable code (modules ≤ 500 lines, lint clean). 6. Accessible, consistent UI
(WCAG 2.2 AA measurable criteria). 7. Traceability from requirements to tests to results. 8. Honest reporting:
mocked vs. real, executed vs. pending.

## 4. Requirements analysis

Source: `REQUIREMENTS_GAP_ANALYSIS.md`, `REQUIREMENTS_TRACEABILITY_MATRIX.csv` (37 rows: FR-01–FR-17, EX-01,
NFR-01–NFR-10, IMP-01–IMP-09).

| Implementation status (current) | Count |
|---|---|
| Fully implemented | 19 |
| Implemented | 5 |
| Not implemented | 4 |
| Partially implemented | 6 |
| Unverified | 3 |

Requirements with at least one automated test: **29 of 37 (78.38 %)**. Not implemented: FR-08, FR-09, FR-11 (stock), NFR-08
(backup/restore). Unverified by automation: NFR-02 (usability study), NFR-09 (demo availability).

**Deviation from the proposal:** the proposal specified Flask, MySQL/SQLAlchemy, Flask-Login and Playwright. The
implementation uses Supabase (Auth, PostgreSQL, RLS), vanilla JavaScript and Selenium. The SQE report records that this
change needs instructor approval; that approval is still pending. The product model also changed, from a blood-bank
stock desk to donor–requester coordination, which explains the stock-related gaps.

## 5. Repository restructuring (Milestone 1)

- Tracked content: 50 files / 19.27 MB → 108 files / 2.03 MB at the end of this work (Milestone 1 alone: 25 files / 1.35 MB).
- Published files: 16 → 4 at Milestone 1; now `web/` only, including vendored supabase-js.
- Layout: `web/`, `supabase/`, `tests/`, `docs/`, `postman/`, `tools/`. Git history was not rewritten; the historical
  exposure is documented in `SECURITY_ASSESSMENT.md` §3.

## 6. Defect identification and classification

| Severity | All registered | Remaining open/deferred |
|---|---|---|
| High | 1 | 0 |
| Medium | 17 | 0 |
| Low | 8 | 1 |

| Verification status | Count |
|---|---|
| Code-confirmed | 3 |
| Runtime-reproduced | 22 |
| Suspected (needs business decision) | 1 |

Sources of the 26 defects: 4 from the baseline (DEF-01–04), 11 earlier static/security findings (DEF-05–14, DEF-19),
and 11 found during this work by new tests, the UI audit or code review (DEF-15–18, DEF-20–26). Full details:
`DEFECT_REGISTER.md`; Jira import: `docs/project-management/BloodBridge_Jira_Defects_Import.csv`.

## 7. Root cause analysis (selected)

| Defect | Root cause | Class |
|---|---|---|
| DEF-01 | `init()` awaited network calls and then unconditionally rendered the public view, overriding a view opened meanwhile | Concurrency / state management |
| DEF-05 | Append-only schema patches with unguarded `create type` and policies | Change management |
| DEF-06 | Business rule (FR-10) existed only implicitly in UI buttons; no database constraint | Missing server-side validation |
| DEF-08 / DEF-16 / DEF-20 | No common pattern for async UI actions (errors, in-flight state, event lifetime) | Error-handling design |
| DEF-12 | Data exported without output encoding for the target format | Output encoding |
| DEF-15 / DEF-24 / DEF-25 | Visual design without accessibility acceptance criteria | Missing NFR |
| DEF-21 / DEF-22 / DEF-23 | Layout tested only at one window size and role | Insufficient compatibility testing |

## 8. Defect remediation

The process was red → green → refactor. A failing test was committed or observed first, then the smallest fix, then
the full suite. Database rules live in idempotent migrations (`supabase/migrations/`), never applied to production
by this work. Resolution rate (resolved / confirmed): **100.0 % (25/25)**. Remaining: DEF-18 (business decision needed);
DEF-04 is resolved (isolated stack + CI).

## 9. Testing methodology

| Level | Tooling | Backend | Real vs. emulated |
|---|---|---|---|
| Unit | `node:test` | none | real JS functions (`web/js/lib`) |
| Database integration | pytest + psycopg | PostgreSQL 16 (pgserver locally, service container in CI) | real SQL, RLS, triggers, functions; Supabase `auth` emulated by a shim |
| API | pytest + requests; Postman/Newman | test gateway | real PostgreSQL rules over HTTP; Auth and PostgREST emulated |
| End-to-end | pytest + Selenium (Chrome, Edge) | test gateway + local web server | real browser and app; backend emulated; fault injection simulated |
| Static | ESLint, Ruff, `npm audit` | — | real |

Production safeguards: the generated test `config.js`, the local-only backend check, and browsers that cannot
resolve `*.supabase.co`.

## 10. Test design techniques

| Technique | Examples |
|---|---|
| Equivalence partitioning | blood groups (8 valid / invalid), e-mail formats, phone formats (FR-04), roles |
| Boundary value analysis | units 0/1/10/11; donor age 17/18/65/66; interval 55/56/57 days and setting 0/28/366; needed-by yesterday/today/tomorrow; password 7/8 characters; donation date today/tomorrow |
| Decision tables | role × page access (UI); role × table visibility (RLS); donor matching (unit) |
| State transition | request status: 5 valid / 7 invalid transitions (DB), UI actions per state, end-to-end transitions |
| Negative | invalid/unknown credentials, duplicate e-mail/phone/direct request, consent missing, bypassed client validation, unauthorised API calls, role escalation |
| Security | RLS isolation, contact disclosure, XSS rendering, CSV injection, CSP, third-party scripts |
| Regression | one or more tests per resolved defect (`REGRESSION_TEST_MAP.md`) |
| Smoke | original ST-01–ST-06 |
| Compatibility | Chrome + Edge × 360/390/768/1024/1440 px |
| Performance (basic) | page load; donor search with 500 donors |
| Accessibility | accessible names, contrast, focus, target size, menu state |

## 11. Python automation implementation

`tests/support/` provides the isolated stack (`db.py`, `gateway.py`, `webserver.py`, `safety.py`), page objects
(`pages.py`), fault injection (`control.py`) and the API backend abstraction (`api_backend.py`). Reports are
`reports/report.html` (pytest-html, with screenshots and console logs on failure) and `reports/junit.xml`. Markers:
smoke, e2e, db, api, regression, security, fault_injection, compatibility, performance.

## 12. Actual test execution results

**Final local run** (Windows 11, Python 3.12.10, Chrome 158 / Edge, headless; 2026-12-17, 794 s):

| Suite | Result |
|---|---|
| pytest (DB, API, Selenium incl. Edge) | 210 passed, 0 failed, 0 skipped |
| GitHub Actions run 49886269110 (Linux) | 202 passed, 8 skipped (Edge not installed on runner); Newman 31/31 |
| JavaScript unit (`npm run test:unit`) | 76 passed, 0 failed |
| Unit line/branch coverage (`web/js/lib`, 5 files) | 99.18 % / 95.65 % (DOM modules have no code coverage measurement) |
| ESLint / Ruff / npm audit | 0 problems / all checks passed / 0 vulnerabilities |
| Postman (Newman, local stack) | 18 requests, 31/31 assertions passed |
| UI audit (75 screen states) | 0 overflow, 0 unlabelled controls, 0 targets < 24 px |

Performance (local, indicative only): public page load median 163 ms; donor directory with 500 donors median 66 ms, p95 81 ms (NFR-01 target 3 s).

**Historical results:** the original baseline was 5 passed / 1 failed (M0, production backend). Post-restructuring
was 5 passed / 1 skipped (M1, safe mode). Pass rate of the final run: **100 % (210/210)**.

**Not executed:** the Postman collection against a hosted test project; real Supabase Auth integration; NFR-02
usability study; a manual screen-reader review.

## 13. Requirements traceability

`REQUIREMENTS_TRACEABILITY_MATRIX.csv` now contains "Automated Tests" and "Verification Result" columns, generated by
`tools/qa/update_rtm.py` from test docstrings and the final JUnit results. `REGRESSION_TEST_MAP.md` maps every
defect to its regression test and latest result.

## 14. Security improvements

CSV formula neutralisation; a self-hosted, pinned supabase-js; CSP, HSTS, X-Frame-Options and COOP; publishing only
`web/`; status-transition and ownership triggers; duplicate prevention; a fallback profile that cannot request
elevated roles; donation-date helpers that members cannot execute; and verified RLS decision tables. Remaining risks
are in `SECURITY_ASSESSMENT.md` §3, notably the historical exposure in git history, the unapplied migrations, and
`style-src 'unsafe-inline'`.

## 15. Database integrity improvements

The schema is re-runnable (DEF-05). Two versioned, idempotent migrations add transitions, ownership protection,
one open direct request per donor, the donor age range, the donation interval, deactivation, consent and
phone-number uniqueness. All of this is verified on real PostgreSQL. Migration requirements and pre-checks are in
`SECURITY_ASSESSMENT.md` §4.

## 16. Maintainability improvements (ESLint complexity measurement)

| Metric | Before (`app.js`) | After (`web/js`) |
|---|---|---|
| Files | 1 | 23 |
| Largest file (non-blank lines) | 1,885 | 318 |
| Mean / median cyclomatic complexity | 2.78 / 2 | 2.43 / 1 |
| Functions with complexity > 15 | 4 | 0 |
| Maximum complexity | 20 | 14 |
| ESLint problems (project config) | 2 errors, 5 warnings | 0 |

Pure business rules (`lib/`) are unit-tested; state is centralised in `core/state.js`; the click dispatcher is
table-driven.

## 17. UI/UX improvements

See `UI_UX_ASSESSMENT.md` and `docs/qa/screenshots/`. Unlabelled controls went from 37 to 0, sub-24 px targets from
114 to 0, and contrast failures from 42 (public) and 80 (admin) to 0. The changes also fixed the public header in the
workspace, added mobile login, a visible focus indicator, an accessible notification control, non-blocking toasts, a
readable chart, and honest statistics.

## 18. Continuous integration

`.github/workflows/quality.yml`: static job (ESLint, unit tests with coverage, vendored-bundle check, npm audit, Ruff),
then a tests job (pytest against a PostgreSQL 16 service container with headless Chrome, plus Newman). Least-privilege
permissions, no secrets, no Supabase. **Status:** run 49886269110 succeeded (first run 49885809109 failed on a CI cache configuration error, fixed).

## 19. Before-and-after comparison

| Measure | Before | After |
|---|---|---|
| Automated tests | 6 Selenium | 210 Python + 76 JS unit + 31 Postman assertions |
| Test result | 5 passed / 1 failed (production backend) | 210 passed / 0 failed / 0 skipped (isolated) |
| API test cases TC07–TC13 | not run | automated (pytest) + Postman collection |
| Requirements with automated tests | 1 (FR-01) | 29 of 37 |
| Known defects open | 4 (baseline) | 1 (DEF-18, deferred) (open or deferred) |
| Published files | 16 | `web/` only |
| Largest JS file | 1,885 lines | 318 lines |
| Third-party scripts | 1 (CDN, floating) | 0 |
| Security headers | 3 | 7 |
| CI | none | GitHub Actions |

## 20. Remaining risks and limitations

1. Migrations are not applied to the shared Supabase project; the fixes they contain are not live until the owner
   applies them.
2. Automated tests emulate Supabase Auth/PostgREST; a hosted test-project run is pending.
3. Historical personal data and the project reference remain in git history (coordinated decision needed).
4. FR-08/09/11 (stock) are not implemented, and approval of the stack change is pending with the instructor.
5. DEF-18 (blood-group change after review) needs a product decision.
6. The admin password must be reset by the owner using `docs/ADMIN_ACCOUNT_RECOVERY.md`.
7. Local performance figures are not production guarantees; no load test against Supabase.
8. Accessibility verified by automated measurable checks only.
9. The final report document (`BloodBridge_SQE_Report.docx`) was not edited; this file and the CSV/MD artifacts
   supersede its testing sections.

## 21. Conclusion

The quality objectives were met within the approved scope:
- every confirmed defect except one business decision is resolved with regression protection;
- authorisation and integrity rules are verified on a real database;
- testing is isolated, reproducible and reported honestly;
- the codebase is modular and lint-clean;
- the UI meets the measured accessibility criteria.

The remaining items need owner or instructor decisions, or access to a dedicated test project, and are listed with
procedures in the documentation.
