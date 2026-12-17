# BloodBridge — Demonstration Guide (≈20 minutes)

Every step uses synthetic data and the isolated local stack. Nothing touches the shared Supabase project unless you
choose step 6.

## 0. Preparation (once)

```bash
python -m venv .venv && .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
npm ci
```

## 1. Show the quality baseline (2 min)

- `docs/qa/BASELINE_ASSESSMENT.md`: original state (5 passed / 1 failed, a cluttered repository, 19.27 MB).
- `docs/qa/REPOSITORY_RESTRUCTURING.md`: before/after tree; only `web/` is published.

## 2. Run the automated tests live (5 min)

```bash
npm run lint                         # ESLint: 0 problems
npm run test:coverage                # node:test unit tests + coverage of web/js/lib
python -m pytest -m smoke            # original ST-01..ST-06 smoke tests, visible browser
python -m pytest --headless          # full suite: DB, API, E2E
```

Open `reports/report.html` and show the pass/fail/skip summary, the per-test durations, and how a failing test would
appear (embedded screenshot and browser console).

## 3. Demonstrate a defect fix with its regression test (4 min)

**DEF-01, the original failing test case TC06.**

1. Explain the root cause: `docs/qa/DEFECT_REGISTER.md` → DEF-01.
2. Run `python -m pytest -k def01 -v`. These tests inject 2.5 s of latency into the start-up requests, then check
   that the login form and the invalid-login error stay visible.
3. Show the history: the failing reproduction was committed first (`c5fee00`, strict xfail), then the fix
   (`366089f`, which removed the xfail): `git show 366089f --stat`.

Other quick ones: `-k def16` (double submission creates 1 request), `-k def25` (WCAG contrast), and
`python -m pytest tests/db -k transition -v` (state-transition table).

## 4. Show the application (5 min)

Start the isolated stack with synthetic data and open it in a browser:

```bash
python tools/qa/ui_audit.py reports/ui --widths 1440 --screenshots 1440
```

This produces screenshots of every role/page in `reports/ui/`. For an interactive demo against your own Supabase
project, follow README §1–4. Walk through:

- requester: search donors → send request → create request;
- donor: respond, then see the interval notice after adding a recent donation;
- admin: verify donor, state-aware request actions, analytics, interval setting, CSV export.

Before/after screenshots: `docs/qa/screenshots/` and `docs/qa/UI_UX_ASSESSMENT.md`.

## 5. API testing with Postman (2 min)

```bash
python tools/qa/run_postman_local.py      # Newman: 18 requests, 31 assertions
```

Import `postman/BloodBridge.postman_collection.json` into the Postman app to show the TC07–TC13 requests and their
`pm.test` scripts.

## 6. (Optional, owner approval required) Hosted test project

Follow `postman/README.md` option 2 against a **dedicated test project**, never the shared production project.

## 7. Project management evidence (2 min)

- Jira: import `docs/project-management/BloodBridge_Jira_Defects_Import.csv` (field mapping in
  `tools/qa/export_jira_csv.py`).
- ClickUp: import `docs/project-management/BloodBridge_ClickUp_Import_Updated.csv`. The original plan is kept as
  `BloodBridge_ClickUp_Import.csv`.
- Traceability: `docs/qa/REQUIREMENTS_TRACEABILITY_MATRIX.csv` and `docs/qa/REGRESSION_TEST_MAP.md`.

## 8. Close with the quality summary

`docs/qa/FINAL_QUALITY_ASSESSMENT.md`: metrics, remaining risks and pending manual actions.
