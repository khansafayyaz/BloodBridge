# BloodBridge — Implementation Progress (Milestones 2–11)

Persistent log for autonomous execution. Each entry records what was done, actual evidence and what remains,
so work can resume accurately.

## Status overview

| Milestone | Status |
|---|---|
| M2 Defect analysis and traceability | Complete |
| M3 Isolated (mocked-backend) testing infrastructure | Complete |
| M4 Functional defect remediation | Complete (DEF-01–03, 05–11, 16, 20, 21 + FR-04/07/15/16/17) |
| M5 Security and database integrity | Mostly complete (DEF-12, 13, 14 fixed); SECURITY_ASSESSMENT.md pending |
| M6 JavaScript modularisation | Pending |
| M7 UI/UX improvements | Pending |
| M8 Comprehensive SQE testing (Selenium focus) | In progress |
| Postman collection + environment | Pending |
| Jira defect CSV / ClickUp plan update | Pending |
| M9 CI (optional per scope update) | Pending / optional |
| M10 Final documentation | Pending |
| M11 Final verification and PR | Pending |

## Key decisions

| Date | Decision | Reason |
|---|---|---|
| 2026-12-16 | Branch `feat/bloodbridge-sqe-finalization` created from `chore/repository-cleanup` (`9c6b000`), not from `main` | GitHub shows **no PR and no merge**: `origin/main` is still `53bbb07`; M0/M1 commits exist only on `chore/repository-cleanup`. The final PR to `main` therefore includes M0/M1 commits. |
| 2026-12-16 | No Docker/Supabase CLI | Docker engine stopped, 13 GB free disk; later removed from scope by the user |
| 2026-12-16 | Mocked Supabase backend for automated tests: real PostgreSQL (`pgserver` pip package) + Python test gateway (Auth emulated, PostgREST subset translated into SQL run as the JWT role) | Keeps Selenium/API tests off production; RLS/triggers/functions execute for real. Downloading the PostgREST binary was denied by the permission policy, so the gateway implements the needed subset. |
| 2026-12-16 | Implement FR-07, FR-04, FR-16, FR-17, FR-15 (deactivation only) | Clearly specified in the approved proposal and compatible with the product model |
| 2026-12-16 | Defer FR-08, FR-09, FR-11 (blood stock) and DEF-18 | Product/academic scope decision; changes the fulfilment model |
| 2026-12-16 | Scope update from user: Python/pytest/Selenium, Postman, Jira, ClickUp are the priority tools; Docker/CLI/hosted test project and dedicated RLS infrastructure dropped; CI optional; investigate admin password | Existing DB/RLS tests kept (already built, fast) but not expanded |

## Log

### M2 — Defect analysis and requirements traceability
- `REQUIREMENTS_GAP_ANALYSIS.md`, `DEFECT_REGISTER.csv/.md`, `REQUIREMENTS_TRACEABILITY_MATRIX.csv` (37 rows), `TEST_STRATEGY.md`.

### M3 — Testing infrastructure
- `tests/support/` (db, gateway, webserver, safety, pages, control, api_backend), pytest-html + JUnit reports, failure screenshots + console logs, markers.
- First red evidence: DEF-05 (DuplicateObject), DEF-06 (7 invalid transitions accepted), DEF-01 (2.5 s injected latency), DEF-02, DEF-03.
- Original ST-01–ST-06 tests pass against the mocked backend (6/6). **Note:** TC06 passes locally only because the local backend is fast; DEF-01 was proven with the delayed-backend test.

### M4 — Defect remediation (each with a failing test first)
- DEF-01 start-up race; DEF-02 contact section; DEF-03 favicon (note: the favicon `<link>` line landed in the DEF-02 commit because both edits were in index.html); DEF-05 idempotent schema (also two policies lacked drops); DEF-06/09/11 integrity migration; DEF-07/08/10/16/20 async-action wrapper and fixes; DEF-21 sidebar overflow (found by new tests).
- New defects found during M4: DEF-20 (contact form TypeError), DEF-21 (sign-out unreachable on short screens).
- Admin investigation: `docs/ADMIN_ACCOUNT_RECOVERY.md`, `supabase/admin/set-user-password.mjs` (not executed), `tests/e2e/test_admin_login.py`.
- Requirements migration 20261216110000 + UI + tests (FR-04, FR-07, FR-15 deactivation, FR-16, FR-17).

### M5 — Security
- DEF-12 CSV formula injection (node:test unit tests red→green), DEF-13 self-hosted supabase-js 2.120.1, DEF-14 CSP/HSTS/X-Frame-Options/COOP with E2E under CSP.

### Latest full local run (mocked backend, headless Chrome)
- `python -m pytest --headless`: **133 passed** (235.7 s). `npm run test:unit`: 11 passed.

## Remaining tasks
- SECURITY_ASSESSMENT.md; TESTING_GUIDE.md.
- M6 modularise app.js (+ ESLint), M7 UI/UX (noted: public header visible on auth view; toast overlaps bottom actions), M8 Selenium expansion (EP/BVA/decision table/state transition/compat Edge/responsive/performance), RTM update.
- Postman collection + environment (TC07–TC13), Jira CSV, ClickUp CSV update.
- Optional CI; final docs (README, FINAL_QUALITY_ASSESSMENT.md, demo guide); PR.
- `.gitattributes`: mark web/js/vendor/supabase.js `-text` so the recorded SHA-256 matches on Windows checkouts.
