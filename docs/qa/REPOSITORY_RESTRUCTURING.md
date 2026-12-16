# BloodBridge — Milestone 1: Repository Restructuring and Engineering Hygiene

| Item | Value |
|---|---|
| Date | 2026-12-16 |
| Branch | `chore/repository-cleanup` |
| Starting point | `03ef5bb` (Milestone 0 docs on top of original upload `53bbb07`) |
| Scope | Repository layout, generated-artifact removal, tooling/test configuration, deployment isolation, documentation |
| Out of scope | Application behaviour, UI, database schema, defect fixes (DEF-01 to DEF-04, S-01 to S-08 remain open) |

## 1. Original repository problems (from the baseline assessment)

| ID | Problem | Resolution in this milestone |
|---|---|---|
| R1 | Saved Supabase SQL Editor web page (1 HTML file + 28-file resource folder, ~13.5 MB) committed; it identified a team member's personal account and the production project | Removed from the working tree (history unchanged) |
| R2 | `.pytest_cache.zip`, a misnamed archive of the whole repository | Re-verified (49/49 project files identical to HEAD; only extra entries were generated `.pytest_cache` metadata and an empty `assets/` folder), then removed |
| R3 | Committed CPython 3.14 bytecode (`selenium_tests/__pycache__`) | Removed; ignored going forward |
| R4 | No root `.gitignore`; minimal app-level ignore file | Replaced with a repository-wide `.gitignore` |
| R5 | Nested `Blood_Bridge/` app folder, no root README | App split into `web/`, `supabase/`, `tests/`; README moved to the root |
| R6 | Tests, schema, seeder, README and `package.json` were inside the published folder | Deployment restricted to `web/` |
| R7 | Academic documents mixed into the repository root | Moved under `docs/` |
| R8 | No Python requirements, `pytest.ini` or `package-lock.json` | Added |
| R9 | No `.gitattributes` | Added |
| R10 | Cumulative, non-idempotent `schema.sql` | **Not changed** (schema changes are out of scope); documented in README |

## 2. Before and after

### Before (`53bbb07`, 50 tracked files, 19,272,757 bytes)

```
BloodBridge/
├── .pytest_cache.zip
├── BloodBridge_ClickUp_Import.csv
├── BloodBridge_Final_Proposal.docx
├── BloodBridge_SQE_Report.docx
├── BloodBridge_Test_Cases.csv
├── Untitled query _ SQL Editor _ <personal account> … _ Supabase.html
├── Untitled query _ SQL Editor _ <personal account> … _ Supabase_files/   (28 files)
└── Blood_Bridge/                         ← published as "." by Netlify/Vercel
    ├── .env.example  .gitignore  README.md  package.json
    ├── index.html  styles.css  app.js  config.js
    ├── netlify.toml  vercel.json
    ├── scripts/seed-demo.mjs
    ├── supabase/schema.sql
    └── selenium_tests/ (conftest.py, test_blood_bridge.py, __pycache__/*.pyc)
```

### After (25 tracked files, 1,354,368 bytes)

```
BloodBridge/
├── .env.example
├── .gitattributes
├── .gitignore
├── AGENTS.md
├── README.md
├── netlify.toml                 # publish = "web"
├── vercel.json                  # outputDirectory = "web"
├── package.json
├── package-lock.json
├── pytest.ini
├── requirements-dev.txt
├── docs/
│   ├── academic/
│   │   ├── BloodBridge_Final_Proposal.docx
│   │   └── BloodBridge_SQE_Report.docx
│   ├── project-management/
│   │   └── BloodBridge_ClickUp_Import.csv
│   └── qa/
│       ├── BASELINE_ASSESSMENT.md
│       ├── BloodBridge_Test_Cases.csv
│       └── REPOSITORY_RESTRUCTURING.md
├── supabase/
│   ├── schema.sql
│   └── seed/seed-demo.mjs
├── tests/
│   ├── conftest.py
│   └── e2e/
│       ├── conftest.py
│       └── test_blood_bridge.py
└── web/                         ← only published folder (4 files, 102,031 bytes)
    ├── index.html
    ├── css/styles.css
    └── js/
        ├── app.js
        └── config.js
```

No `assets/` directory was created because the site has no local images, fonts or icons.

### Size comparison

| Measure | Before | After |
|---|---|---|
| Tracked files | 50 | 25 |
| Tracked content (HEAD tree) | 19,272,757 bytes | 1,354,368 bytes (−93%) |
| Files in published folder | 16 (159,375 bytes, including tests, schema, seed, README) | 4 (102,031 bytes, frontend only) |
| `.git` pack size | 8.41 MiB | 8.41 MiB packed + loose objects; **unchanged by design** because history is not rewritten |

## 3. Files moved (all with `git mv`; Git records them as renames)

| From | To | Content change |
|---|---|---|
| `Blood_Bridge/index.html` | `web/index.html` | 3 asset paths only (`css/styles.css`, `js/config.js`, `js/app.js`) |
| `Blood_Bridge/styles.css` | `web/css/styles.css` | none |
| `Blood_Bridge/app.js` | `web/js/app.js` | none (byte-identical) |
| `Blood_Bridge/config.js` | `web/js/config.js` | none |
| `Blood_Bridge/supabase/schema.sql` | `supabase/schema.sql` | none |
| `Blood_Bridge/scripts/seed-demo.mjs` | `supabase/seed/seed-demo.mjs` | none |
| `Blood_Bridge/selenium_tests/conftest.py` | `tests/e2e/conftest.py` | later commit: configurable browser/backend |
| `Blood_Bridge/selenium_tests/test_blood_bridge.py` | `tests/e2e/test_blood_bridge.py` | later commit: URL from env + marker; assertions unchanged |
| `Blood_Bridge/package.json` | `package.json` | seed path; later `engines` |
| `Blood_Bridge/.env.example` | `.env.example` | none |
| `Blood_Bridge/netlify.toml` | `netlify.toml` | later: `publish = "web"` |
| `Blood_Bridge/vercel.json` | `vercel.json` | later: `outputDirectory`, `framework`, `installCommand` |
| `Blood_Bridge/README.md` | `README.md` | later: paths and setup updated |
| `Blood_Bridge/.gitignore` | `.gitignore` | later: rewritten |
| `BloodBridge_Final_Proposal.docx`, `BloodBridge_SQE_Report.docx` | `docs/academic/` | none |
| `BloodBridge_Test_Cases.csv` | `docs/qa/` | none |
| `BloodBridge_ClickUp_Import.csv` | `docs/project-management/` | none |

Content identity was verified by comparing Git blob IDs against `53bbb07` for `schema.sql`, `seed-demo.mjs`,
`app.js`, `styles.css`, `config.js`, both `.docx` files and both `.csv` files: all are **identical**.

## 4. Files removed

| File(s) | Reason |
|---|---|
| `Untitled query _ SQL Editor _ … _ Supabase.html` + `…_files/` (29 files) | Saved browser page; not part of the application; privacy exposure |
| `.pytest_cache.zip` | Duplicate of repository content plus generated cache |
| `Blood_Bridge/selenium_tests/__pycache__/*.pyc` (2 files) | Generated bytecode |

### Previously exposed personal information (values intentionally not reproduced)

- The saved page's **file name and content** contained a team member's **personal email address** and the
  **production Supabase project reference**. No access token, service-role key or password was detected
  (pattern scan in Milestone 0).
- `.pytest_cache.zip` contained a second copy of the same page.
- These files remain retrievable from Git history (`bd2e3eb`, `53bbb07`, and the upstream repository). Removing them
  from history would require a history rewrite and force-push, which project rules prohibit without the owner's approval.
  The team member concerned should be informed. If complete removal is wanted, it needs a coordinated decision with the
  upstream owner.
- `web/js/config.js` still contains the project URL and **publishable/anon** key. This is by design for Supabase browser
  clients, and it is no longer the only route to the project ID.

## 5. Configuration changes

| File | Change |
|---|---|
| `.gitignore` | Repository-wide: `.env`/`.env.*` (keeps `.env.example`), `node_modules/`, Python bytecode/caches, virtual envs, pytest cache, coverage/test reports, screenshots/driver logs, temp files and archives, Office lock files, editor/IDE files, local AI-tool logs, OS files, `.netlify/`/`.vercel/` |
| `.gitattributes` | `* text=auto`; explicit text types; `.docx`, images, fonts, PDF and archives marked binary. `git add --renormalize .` produced no changes (index was already LF). |
| `requirements-dev.txt` | `pytest==9.2.0`, `selenium==4.55.0` (both require Python ≥ 3.10) |
| `pytest.ini` | `testpaths = tests`, `-ra --strict-markers`, `live_backend` marker |
| `tests/conftest.py` | `--headless` command-line option |
| `tests/e2e/conftest.py` | Headless via option or `BLOODBRIDGE_HEADLESS`; skips `live_backend` tests and blocks `*.supabase.co` in the test browser unless `BLOODBRIDGE_ALLOW_LIVE_BACKEND=1` |
| `tests/e2e/test_blood_bridge.py` | `BASE_URL` from `BLOODBRIDGE_BASE_URL` (default `http://127.0.0.1:5500/`); `@pytest.mark.live_backend` on `test_invalid_login`. **No assertion changed.** |
| `package.json` | `seed:demo` → `node supabase/seed/seed-demo.mjs`; `engines.node >= 22` |
| `package-lock.json` | New (lockfile v3): `@supabase/supabase-js` 2.120.1 (requires Node ≥ 22), `dotenv` 16.6.1, 10 packages |
| `.env.example` | Moved to the root (where `dotenv` now looks); already contained placeholders only |
| `README.md` | Layout, prerequisites, local run, redirect URLs, seeding from root, test execution, deployment |
| `AGENTS.md` | Key paths updated |

## 6. Deployment isolation

| Host | Before | After |
|---|---|---|
| Netlify | `Blood_Bridge/netlify.toml`, `publish = "."`, which published the whole app folder | Root `netlify.toml`, `publish = "web"` (relative to the repository root per Netlify docs) |
| Vercel | `Blood_Bridge/vercel.json`, output = project root | Root `vercel.json`: `"outputDirectory": "web"` (per Vercel docs, only the output directory is served), `"framework": null` ("Other" preset), `"installCommand": ""` (documented skip of the install step) |

Security headers and `cleanUrls` were kept unchanged.

### Manual configuration required (not performed; no dashboard or production settings were changed)

1. **Netlify:** if the existing site has **Base directory = `Blood_Bridge`** in Site settings → Build & deploy, clear it
   (repository root). Leave the build command empty.
2. **Vercel:** if the project's **Root Directory = `Blood_Bridge`**, change it to the repository root. Clear any
   dashboard override of Output Directory / Install Command so `vercel.json` takes effect.
3. **Supabase Auth → URL Configuration → Redirect URLs:** confirm or add the local URL now used:
   - `http://127.0.0.1:5500/` (Python server serving `web/`), and/or
   - `http://127.0.0.1:5500/web/index.html` (VS Code Live Server with the repository root as workspace).
   The old local URL `http://127.0.0.1:5500/Blood_Bridge/index.html` no longer exists. Deployed URLs are unchanged
   (the site is still served from the domain root).

## 7. Validation results

Environment: Windows 11, Python 3.12.10 (fresh venv from `requirements-dev.txt`), Node.js 24.20.0, Chrome,
`python -m http.server 5500 --bind 127.0.0.1 --directory web`.

### Verified

| Check | Result |
|---|---|
| Python test dependencies install | `pip install -r requirements-dev.txt` succeeded in a fresh venv; `pip check` reports no broken requirements |
| Node dependencies | `npm ci --ignore-scripts` succeeded from the lockfile; imports of `@supabase/supabase-js` and `dotenv` succeed; `npm audit` reports 0 vulnerabilities |
| Application starts from `web/` | `/`, `/index.html`, `/css/styles.css`, `/js/app.js`, `/js/config.js` → HTTP 200 with `text/html`, `text/css`, `text/javascript` |
| No broken references | Browser loaded only `/`, `/css/styles.css`, `/js/app.js`, `/js/config.js` (200); stylesheet applied; config globals defined; `app.js` executed (8 blood-group buttons rendered) |
| Navigation | Header anchor (`#how`), Log in view, switch to Sign up, role switch to requester, Back to home: all work |
| Console | Only pre-existing `favicon.ico` 404 (DEF-03), the intentionally blocked Supabase calls, and Chrome autocomplete DEBUG hints; no JavaScript exceptions |
| Repo-only files not in the web root | `supabase/schema.sql`, `supabase/seed/seed-demo.mjs`, `tests/e2e/test_blood_bridge.py`, `package.json`, `README.md`, `.env.example`, `docs/qa/BASELINE_ASSESSMENT.md`, `netlify.toml` → 404 when serving `web/` |
| Deploy config | `netlify.toml` parses (`publish = "web"`); `vercel.json` parses (`outputDirectory = "web"`); `web/` contains exactly 4 frontend files |
| Test discovery | `pytest --collect-only`: 6 tests collected from `tests/e2e/` |
| Safe E2E run (`pytest -v --headless`) | **5 passed, 1 skipped** (40.15 s); `test_invalid_login` skipped as `live_backend` |
| Env-var configuration (`BLOODBRIDGE_HEADLESS=1`, `BLOODBRIDGE_BASE_URL=http://localhost:5500/index.html`) | 5 passed, 1 skipped (42.15 s) |
| Default headed mode | `-k homepage`: 1 passed |
| Backend isolation | With the default configuration, zero responses from `*.supabase.co` (requests fail with `ERR_NAME_NOT_RESOLVED`) |
| Retained scripts and documents | `schema.sql`, `seed-demo.mjs`, `app.js`, `styles.css`, `config.js`, both `.docx` and both `.csv` byte-identical to `53bbb07` |
| Seeder entry point | `seed:demo` target path exists; `node --check` passes for `seed-demo.mjs` and `app.js` |
| Working tree hygiene | After test runs, only ignored paths (`node_modules/`, local tool logs) remain untracked |

### Blocked or skipped

| Check | Status | Reason |
|---|---|---|
| `test_invalid_login` | **Skipped** | Sends a real authentication request; no isolated Supabase test project exists. The historical 5 passed / 1 failed baseline (Milestone 0) was **not re-executed** against production in this milestone, so it is not claimed as reproduced. The 5 UI tests pass as before. |
| Executing `npm run seed:demo` | **Not run** | Writes to Supabase with the service-role key; running even the no-credential guard path was declined by the tool permission policy. Only static checks were performed. |
| Authenticated donor/requester/admin flows, RLS tests | Blocked | Require an isolated backend and test accounts |
| Actual Netlify/Vercel deployment | Not performed | No deploy credentials; changing hosted sites is out of scope. Isolation was verified by configuration and by serving `web/` locally. |
| Cross-browser (Edge) | Not run | Out of scope for this milestone |

### Comparison with the baseline assessment's proposed structure

Implemented as proposed, with these deliberate differences:
- `web/` uses `css/` and `js/` subfolders (requested in this milestone); no `favicon` was added because DEF-03 is a defect fix.
- The ClickUp CSV is in `docs/project-management/`, and the test-case CSV is in `docs/qa/`.
- `tests/conftest.py` was added because pytest only registers command-line options from start-up conftest files.
- CI (`.github/workflows/`) is deferred to a later milestone.

## 8. Remaining risks and blockers

- **Git history** still contains the saved page, the zip, the personal email and the project reference (see §4).
- **No isolated Supabase test project.** Authentication, RLS and API tests stay blocked, and `test_invalid_login` stays skipped by default.
- **Hosted sites** need the manual dashboard updates in §6 before deploying this branch. Otherwise a base directory of `Blood_Bridge` will fail.
- **Node.js ≥ 22** is now required for the seeder (the README previously said 18).
- **Open defects are unchanged:** DEF-01 (startup race), DEF-02, DEF-03, DEF-04 (partly mitigated by configurable URL/headless/isolation), S-01 to S-08.
- The README still documents the default fictional demo password created by the seeder (teammate's original content).
- The `.docx`/`.csv` academic documents still describe the old paths (e.g. "open the project folder … Live Server"). They were not edited, to preserve the submitted academic record.
