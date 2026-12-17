# Blood Bridge

**A donor–requester coordination platform, built as a university Software Quality Engineering (SQE) project.**

Lahore Garrison University, Department of Software Engineering, Software Quality Engineering.
Academic demonstration only. Blood Bridge is **not** a clinical service and must not be used to decide blood
compatibility, donor eligibility, transfusion timing or treatment. Use fictional data only.

| | |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript (native ES modules, no build step) |
| Backend | Supabase Auth, PostgreSQL, Row Level Security, SQL functions and triggers |
| Testing | Python · pytest · Selenium · requests · Postman/Newman · `node:test` (unit) · ESLint · Ruff |
| Project tracking | Jira (defect import CSV), ClickUp (project plan CSV) |
| Hosting | Static hosting on Netlify or Vercel (publishes `web/` only) |

## Problem and objectives

Families searching for blood donors rely on social media and phone calls; donors are not tracked consistently, and it
is hard to know who is available with a matching blood group (approved proposal, §2). Blood Bridge aims to:

1. Help requesters find reviewed, available donors by blood group and area without exposing donor contact details.
2. Let donors respond to matching requests and manage availability, profile and donation history.
3. Give administrators oversight: donor review, request outcomes, analytics and reports.
4. Restrict data access by role at the database level.
5. Deliver a tested prototype with manual and automated testing (the SQE objective of this repository).

## Implemented features

**Public site:** landing page, How it works, blood groups, aggregate statistics (shown as "—" when unavailable), a
privacy-safe public request preview, FAQ, and a contact form.

**Authentication:** donor/requester signup (consent recorded), login with a generic error message, logout, forgot
and reset password. Admin accounts cannot be self-registered.

**Donor:** dashboard, availability switch, matching requests (same group and city, or addressed to the donor),
responding, donation history, profile editing, profile deactivation, notifications. Donors see a notice while their
last recorded donation is inside the configurable donation interval (a preliminary platform filter, not a medical
rule).

**Requester:** reviewed-donor directory with filters (no phone numbers), direct donor requests (one open request per
donor), general requests (1–10 units), tracking, donor contact shown only after that donor responds, marking a
request fulfilled or cancelled.

**Admin:** overview, verification queue, user management (review, disable/enable accounts), request management with
only valid status transitions, analytics, donation-interval setting, and a CSV report with formula-injection
protection.

**Database rules:** RLS on every table; privacy-preserving RPCs; triggers for notifications, status transitions,
request ownership and duplicate prevention; donor age 18–65; one donor per normalised phone number.

**Not implemented (needs an instructor/product decision):** the blood-stock module from the original proposal
(FR-08 stock records, FR-09 stock-based fulfilment, FR-11 low-stock alerts) and admin account *creation* (FR-15 part).
See `docs/qa/REQUIREMENTS_GAP_ANALYSIS.md`.

## Architecture

```
Browser ── web/index.html + css/styles.css + js/main.js (ES modules) + js/vendor/supabase.js (pinned 2.120.1)
   │          core/  supabase client · state · ui · views · data · components · router · events
   │          features/ auth · public · dashboard · account · donor · requester · admin · actions
   │          lib/   pure rules: format · validation · request-rules · profile · csv   (unit-tested)
   ▼
Supabase ── Auth (auth.users) ──trigger──► public.profiles
            PostgREST + RLS: profiles, blood_requests, request_responses, donation_history, notifications,
                             contact_messages, app_settings
            RPCs: public_stats, get_public_requests, get_donor_directory, get_donor_requests,
                  respond_to_request, get_request_donor_contacts, my_donation_status
```

## Repository structure

```
web/                         Deployable static site (the ONLY published folder)
  index.html  favicon.svg  css/styles.css
  js/main.js  js/core/*  js/features/*  js/lib/*  js/config.js  js/vendor/ (supabase.js + licence + SHA-256)
supabase/
  schema.sql                 Base schema (re-runnable)
  migrations/                Versioned migrations, applied after schema.sql in name order
  seed/seed-demo.mjs         Local-only fictional demo data (service-role key)
  admin/set-user-password.mjs  Local-only secure password reset for an existing user
tests/
  support/                   Isolated test stack: PostgreSQL, Supabase-compatible gateway, web server, page objects
  unit/  db/  api/  e2e/     node:test unit · database · API (TC07–TC13) · Selenium end-to-end
postman/                     Postman collection + environment template (TC07–TC13)
tools/                       QA tooling (defect register, Jira export, RTM update, UI audit, Postman runner, vendoring)
docs/
  academic/                  Original proposal and SQE report (unchanged)
  qa/                        Baseline, restructuring, gap analysis, defect register, RTM, strategy, testing guide,
                             security assessment, UI/UX assessment, final quality assessment, screenshots
  project-management/        ClickUp plan (original + updated), Jira defect import CSV
.github/workflows/quality.yml  CI: lint, unit, dependency checks, DB/API/E2E tests, Postman
```

## Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| A modern browser (Chrome/Edge) | current | running the site |
| Python | 3.11 or newer | automated tests, local static server |
| Node.js | 22 or newer | ESLint, unit tests, vendoring, demo seeder (`@supabase/supabase-js` 2.120 requires Node 22) |
| Google Chrome | current | Selenium tests (driver downloaded automatically) |

## 1. Create your Supabase project

1. Create a project at [Supabase](https://supabase.com/).
2. Open **Project Settings → API** (or **Connect**) and copy the project URL and `anon` / publishable key.
3. Open **SQL Editor → New query**, run the complete contents of `supabase/schema.sql`, then each file in
   `supabase/migrations/` in name order. Read `docs/qa/SECURITY_ASSESSMENT.md` §4 before migrating an existing
   database.
4. In **Authentication → URL Configuration**, set your local Site URL (see [Supabase redirect URLs](#supabase-redirect-urls))
   and add your deployed URL to the Redirect URLs list.
5. In **Authentication → Providers → Email**, keep email/password enabled. For a presentation you may temporarily
   disable e-mail confirmation in the project; otherwise users must verify their e-mail. Re-enable or secure e-mail
   delivery before any real use.

## 2. Connect the frontend

Open `web/js/config.js` and paste the project URL and the anon/publishable key:

```js
window.BLOOD_BRIDGE_SUPABASE_URL = 'https://YOUR-PROJECT-REF.supabase.co';
window.BLOOD_BRIDGE_SUPABASE_ANON_KEY = 'YOUR_SUPABASE_ANON_OR_PUBLISHABLE_KEY';
```

Never paste the `service_role` key into `config.js`, JavaScript, HTML, GitHub or any browser-visible file.

## 3. Create the first administrator

1. Run the website and create a normal requester account with the e-mail address you want to use as administrator.
2. In the Supabase **SQL Editor**, run this query after replacing the e-mail:

```sql
update public.profiles
set role = 'admin', verified = true
where id = (select id from auth.users where email = 'your-admin-email@example.com');
```

3. Sign out and sign in again. The account opens the admin workspace.

Admin role assignment is deliberately manual; a visitor cannot select `admin` during signup. **If an admin account
was created directly with SQL and cannot sign in**, follow `docs/ADMIN_ACCOUNT_RECOVERY.md` (read-only diagnosis and
supported password recovery; never an authentication bypass).

## 4. Run the website locally

Serve the `web/` folder over HTTP. Opening the file directly (`file://`) does not work with ES modules and Supabase
auth redirects.

```bash
python -m http.server 5500 --bind 127.0.0.1 --directory web
```

Then open <http://127.0.0.1:5500/>. Alternatively, use VS Code Live Server on `web/index.html`; with the repository
root as the workspace, the URL is `http://127.0.0.1:5500/web/index.html`.

### Supabase redirect URLs

Sign-up confirmation and password-reset links return to the exact page URL the app was opened from. Add each local
URL you use to **Authentication → URL Configuration → Redirect URLs**, for example `http://127.0.0.1:5500/` or
`http://127.0.0.1:5500/web/index.html`. The old `…/Blood_Bridge/index.html` path no longer exists.

## 5. Load fictional demo data (optional)

The seed script creates or reuses 20 fictional donors in seven cities, 4 requesters, 1 demo administrator,
6 fictional requests, and example responses and donation history. It uses the **service-role key**, so run it only on
your own computer and only against a project you own.

```bash
cp .env.example .env      # then set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (never commit .env)
npm ci
npm run seed:demo
```

Demo sign-in credentials, unless you changed `DEMO_PASSWORD`:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@bloodbridge.demo` | `Demo@12345` |
| Requester | `demo.requester01@bloodbridge.demo` | `Demo@12345` |
| Donor | `demo.donor01@bloodbridge.demo` | `Demo@12345` |

All seeded data is fictional. Re-running the script replaces the demo accounts' requests, history and notifications,
and resets their passwords to `DEMO_PASSWORD`.

## 6. Automated testing

All automated tests run against an **isolated local stack**: a throw-away PostgreSQL database with this schema, and
a Supabase-compatible test gateway. They never contact the Supabase project in `web/js/config.js`. Full details:
`docs/qa/TESTING_GUIDE.md`.

```bash
python -m venv .venv && .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci

npm run lint                       # ESLint
npm run test:unit                  # JavaScript unit tests (npm run test:coverage for coverage)
python -m pytest --headless        # database, API and Selenium end-to-end tests
python tools/qa/run_postman_local.py   # Postman collection via Newman (local stack)
```

Reports: `reports/report.html` (HTML, with screenshots and console logs for failures), `reports/junit.xml`, and
`reports/postman/`.

| Suite | Location | Techniques |
|---|---|---|
| Unit (JavaScript) | `tests/unit` | EP, BVA, decision tables, state transition table |
| Database integration | `tests/db` | RLS decision tables, state transitions, BVA/EP on constraints, idempotency |
| API (TC07–TC13) | `tests/api`, `postman/` | functional, negative, security |
| End-to-end (Selenium) | `tests/e2e` | functional journeys, regression per defect, EP/BVA through forms, role/page decision table, accessibility, compatibility (Chrome/Edge, 360–1440 px), fault injection, basic performance |

What is real and what is emulated: PostgreSQL, RLS, triggers and functions are real. Supabase Auth and the PostgREST
HTTP layer are emulated by `tests/support/gateway.py`. Running the Postman collection against a dedicated hosted test
project is documented as a manual step (`postman/README.md`).

## 7. Continuous integration

`.github/workflows/quality.yml` runs on pushes and pull requests:
- ESLint, unit tests with coverage, a check that the vendored supabase-js matches the lockfile, `npm audit`, Ruff;
- then all pytest suites against a PostgreSQL 16 service container, and the Postman collection via Newman.

Reports are uploaded as artifacts. CI needs no secrets and never connects to Supabase.

## 8. Deploy

This is a static website with no build step. Both hosting configurations publish **only** `web/` and send security
headers (CSP, HSTS, X-Frame-Options and others).

- **Netlify:** import the repository, leave **Base directory** and the build command empty; `netlify.toml` publishes
  `web`.
- **Vercel:** keep the **Root Directory** as the repository root; `vercel.json` selects "Other", skips installation
  and serves `web/`.

Add the deployed domain to the Supabase Auth Redirect URLs. If an existing site was configured with `Blood_Bridge` as
its base or root directory, change it to the repository root. The browser config contains only the public anon key,
which is expected for Supabase when RLS is configured; the service-role key must stay private.

## 9. Demonstration test plan (manual)

- [ ] Sign up as a donor; verify e-mail if confirmation is enabled; log in.
- [ ] Change donor availability and confirm the donor search reflects it.
- [ ] Sign up as a requester and search for a reviewed donor using blood group/city filters.
- [ ] Send a direct donor request; log in as that donor and respond.
- [ ] Return to the requester account and confirm the response, and that donor contact details appear only after the donor responds.
- [ ] Create a general blood request and confirm matching donor notifications.
- [ ] Change request status and confirm the requester sees the updated status/notification.
- [ ] Add a donation history entry as a donor; confirm the interval notice appears for a recent donation.
- [ ] Log in as admin; verify an unreviewed donor, disable/enable an account and manage request statuses.
- [ ] Check analytics, change the donation interval and download the CSV report.
- [ ] Test forgot-password and password-reset e-mails.
- [ ] Test desktop, tablet and mobile layouts.
- [ ] Try accessing another user's records and role-restricted pages; confirm RLS blocks unauthorised access.

## Screenshots

Curated before/after screenshots from the UI audit (synthetic data, isolated stack) are in
`docs/qa/screenshots/` and are discussed in `docs/qa/UI_UX_ASSESSMENT.md`.

| Admin analytics (after) | Public page, 390 px (after) |
|---|---|
| ![Admin analytics](docs/qa/screenshots/after/admin-analytics-1440.png) | ![Public page mobile](docs/qa/screenshots/after/public-home-390.png) |

## Contributors

| Team member | Role (approved proposal) |
|---|---|
| Khansa Fayyaz | Project coordination, requirements and SRS; original Blood Bridge application and Supabase implementation (initial repository commits) |
| Syeda Mahnoor | Database design; SQE improvement work in this repository (audit, restructuring, testing infrastructure, defect fixes, security, refactoring, UI/accessibility, documentation) |
| Syeda Addus Nizami | UI wireframes, prototype and front-end implementation (per proposal) |
| Iraj Dilawar | Back-end implementation (per proposal) |
| Faiqa Arooj | Test plan, test cases, RTM, manual testing (per proposal) |
| Kaneez Fatima | Automation scripts, defect log, regression testing, guides (per proposal) |

Git authorship in this repository: Khansa Fayyaz (original upload) and Syeda Mahnoor (all later commits).
Contributions by other members are recorded in the academic documents, not in this repository's history.

## Known limitations

- Demo/academic use only. No real patient, donor or contact data.
- The blood-stock requirements (FR-08, FR-09, FR-11) are not implemented. The technology change from
  Flask/MySQL/Playwright to Supabase/Selenium still needs instructor approval (recorded in the SQE report).
- The fixes that need database migrations are live only after the owner applies `supabase/migrations/` to the project.
- Automated tests emulate Supabase Auth and PostgREST; the Postman run against a hosted test project and usability
  testing with people (NFR-02) are pending manual execution.
- Supabase e-mail delivery, custom SMTP, rate limiting, monitoring and backups need project-owner configuration.
- Admin review is an account flag, not medical verification. Hospitals and blood banks must confirm compatibility
  and eligibility.
