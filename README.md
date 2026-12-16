# Blood Bridge — Supabase-backed academic demo

**Stack:** HTML, CSS, vanilla JavaScript (ES modules), Supabase Auth + PostgreSQL + Row Level Security.
**Testing:** Python, pytest and Selenium.

This project continues the original Blood Bridge design and adds a shared database/authentication layer. It is intended for a university demonstration using fictional records. It is not a clinical service and must not be used to decide blood compatibility, donor eligibility, transfusion timing or treatment.

## Repository layout

```
BloodBridge/
├── web/                      # Deployable static website (the ONLY published folder)
│   ├── index.html
│   ├── css/styles.css
│   └── js/
│       ├── app.js            # application script
│       └── config.js         # Supabase URL + anon/publishable key (browser-visible)
├── supabase/
│   ├── schema.sql            # database schema, RLS policies, RPCs and triggers
│   └── seed/seed-demo.mjs    # local-only demo data seeder (uses service-role key)
├── tests/
│   ├── conftest.py           # pytest command-line options
│   └── e2e/                  # Selenium end-to-end tests
├── docs/
│   ├── academic/             # proposal and SQE report
│   ├── qa/                   # baseline assessment, restructuring notes, test cases
│   └── project-management/   # ClickUp export
├── package.json / package-lock.json   # Node tooling for the seeder
├── requirements-dev.txt      # Python test dependencies
├── pytest.ini
├── netlify.toml / vercel.json
├── .env.example              # template for the seeder's local .env
└── AGENTS.md                 # engineering rules for this project
```

## What's implemented

### Public website
- Responsive landing page, navigation, hero, about, How It Works, eight blood groups, public request preview, FAQs and contact form.
- Public statistics are returned as aggregate counts only.
- Public request previews omit requester phone numbers and private notes.

### Authentication
- Donor and requester registration with role metadata.
- Supabase email/password login and logout.
- Email verification through Supabase Auth settings.
- Forgot-password email and password reset flow.
- Passwords are managed by Supabase Auth; they are never stored in the `profiles` table.

### Donor workspace
- Profile and availability settings.
- Matching open requests by blood group/city, plus requests targeted to that donor.
- Respond to a request; duplicate responses are prevented by a database unique constraint.
- Donation history records.
- Notifications triggered by new matching requests.

### Requester workspace
- Search reviewed donors by blood group, city, area and availability.
- Create requests, including a direct connection request to a donor.
- Track request statuses and donor responses.
- Donor phone details are returned only after that donor responds to the request. Donors receive a limited request view that excludes requester contact details and private notes.
- Mark requests fulfilled or cancelled.

### Admin workspace
- User listing and donor-profile review flag.
- Request management and status updates.
- Analytics based on database records and CSV request-report export.
- Admin role is assigned manually in Supabase or by the local demo seeder; public signup cannot create an admin.

### Security foundations
- Supabase-managed authentication.
- PostgreSQL Row Level Security policies for profiles, requests, responses, donations, notifications and contact messages.
- A minimal donor-directory RPC avoids exposing donor phone numbers in search.
- A public request RPC returns a privacy-safe preview only.
- Database triggers create request/response/status notifications.
- The service-role key is used only by the local seed script, never by browser code.
- Only `web/` is deployed; tests, schema, seed script and documentation are not published.

## Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| A modern browser (Chrome/Edge) | current | running the site |
| Python | 3.10 or newer | local static server and automated tests |
| Google Chrome | current | Selenium tests (driver is downloaded automatically by Selenium Manager) |
| Node.js | 22 or newer | demo data seeder only (`@supabase/supabase-js` 2.120 requires Node 22) |

## 1. Create your Supabase project

1. Create a project at [Supabase](https://supabase.com/).
2. Open **Project Settings → API** (or **Connect**) and copy the project URL and `anon` / publishable key.
3. Open **SQL Editor → New query**.
4. Paste the complete contents of `supabase/schema.sql` and run it. The script is intended for a fresh project (re-running it fails on the existing enum types).
5. In **Authentication → URL Configuration**, set your local Site URL (see [Supabase redirect URLs](#supabase-redirect-urls)) and add your eventual deployed URL to the Redirect URLs list.
6. In **Authentication → Providers → Email**, keep email/password enabled. For a presentation, you may temporarily disable email confirmation in the Supabase project if you want immediate demo signups; otherwise users must verify their email. Re-enable/secure email delivery before any real use.

## 2. Connect the frontend

Open `web/js/config.js` and paste the project URL and the anon/publishable key:

```js
window.BLOOD_BRIDGE_SUPABASE_URL = 'https://YOUR-PROJECT-REF.supabase.co';
window.BLOOD_BRIDGE_SUPABASE_ANON_KEY = 'YOUR_SUPABASE_ANON_OR_PUBLISHABLE_KEY';
```

Never paste the `service_role` key into `config.js`, `app.js`, HTML, GitHub or any browser-visible file.

## 3. Create the first administrator

1. Run the website and create a normal requester account using the email address you want to use as the project administrator.
2. In Supabase **SQL Editor**, run this query after replacing the email:

```sql
update public.profiles
set role = 'admin', verified = true
where id = (select id from auth.users where email = 'your-admin-email@example.com');
```

3. Sign out and sign in again. The account will open the admin workspace.

Admin role assignment is deliberately manual. A visitor cannot select `admin` during public signup.

## 4. Run the website locally

Serve the `web/` folder over HTTP. Do not open the HTML as a `file://` URL because browser ES modules and Supabase auth redirects need an HTTP origin.

**Option A — Python (no extra tools):** from the repository root run

```bash
python -m http.server 5500 --bind 127.0.0.1 --directory web
```

then open <http://127.0.0.1:5500/>.

**Option B — VS Code Live Server:** right-click `web/index.html` and choose **Open with Live Server**. If the workspace is the repository root, the page opens at `http://127.0.0.1:5500/web/index.html`.

### Supabase redirect URLs

Sign-up confirmation and password-reset links return to the exact page URL the app was opened from (`origin + path`). Add every local URL you use to **Authentication → URL Configuration → Redirect URLs** in the Supabase dashboard, for example:

- `http://127.0.0.1:5500/` (Option A)
- `http://127.0.0.1:5500/web/index.html` (Option B with the repository root as the workspace)

Before this restructuring the Live Server URL was `http://127.0.0.1:5500/Blood_Bridge/index.html`; that path no longer exists. Deployed URLs are unchanged because the site is still served from the domain root.

## 5. Load fictional demo data

The seed script creates/reuses:
- 20 fictional donors across Lahore, Islamabad, Rawalpindi, Karachi, Faisalabad, Multan and Peshawar.
- 4 fictional requester accounts.
- 1 demo administrator account.
- 6 fictional blood requests with varied statuses and urgency.
- Example donor responses and donation history.

The script uses Supabase's **service role key**, so run it only on your own computer and only against a project you own. It is not included in the deployed website.

1. Install Node.js 22 or newer.
2. In the repository root, copy `.env.example` to `.env`.
3. Put your Supabase URL and `service_role` key in `.env`. You can also change `DEMO_PASSWORD`.
4. From the repository root, run:

```bash
npm ci
npm run seed:demo
```

Demo sign-in credentials (unless you changed `DEMO_PASSWORD`):

| Role | Email | Password |
|---|---|---|
| Admin | `admin@bloodbridge.demo` | `Demo@12345` |
| Requester | `demo.requester01@bloodbridge.demo` | `Demo@12345` |
| Donor | `demo.donor01@bloodbridge.demo` | `Demo@12345` |

All names, accounts, hospitals, contact numbers and histories created by the seed script are fictional. The script replaces demo requests, donation-history rows and notifications for its demo accounts when run again; it does not delete other users' accounts. It resets the demo accounts to the password configured in `DEMO_PASSWORD`.

## 6. Run the automated tests

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt

# in a second terminal, serve the site (see section 4)
python -m http.server 5500 --bind 127.0.0.1 --directory web

python -m pytest                # headed Chrome
python -m pytest --headless     # headless Chrome
```

| Setting | Default | Purpose |
|---|---|---|
| `BLOODBRIDGE_BASE_URL` | `http://127.0.0.1:5500/` | URL where `web/` is served (e.g. `http://127.0.0.1:5500/web/index.html` for Live Server) |
| `BLOODBRIDGE_HEADLESS` / `--headless` | off | Run Chrome without a window |
| `BLOODBRIDGE_ALLOW_LIVE_BACKEND` | off | Run tests marked `live_backend` (real Supabase auth requests) |

By default the test browser cannot reach `*.supabase.co`, and tests marked `live_backend` (currently `test_invalid_login`) are skipped, so the suite never touches the Supabase project in `web/js/config.js`. Only set `BLOODBRIDGE_ALLOW_LIVE_BACKEND=1` when `config.js` points to an isolated test project containing synthetic data.

Known issue: `test_invalid_login` fails against a live backend because of defect DEF-01 (an application start-up race). See `docs/qa/BASELINE_ASSESSMENT.md`.

## 7. Deploy

This is a static website; no build step is required. Both hosting configurations publish **only** the `web/` folder.

### Netlify
1. Push the repository to Git (do not commit `.env`).
2. In Netlify, choose **Add new site → Import an existing project** and select the repository.
3. Leave the **Base directory** empty (repository root) and the build command empty. `netlify.toml` sets the publish directory to `web`.
4. Add the deployed domain to Supabase **Authentication → URL Configuration → Redirect URLs**.
5. Test signup, email verification, password reset and role redirects on the deployed domain.

### Vercel
1. Import the repository into Vercel.
2. Keep the **Root Directory** as the repository root. `vercel.json` selects the "Other" framework preset, skips the install step and serves `web/` as the output directory.
3. Deploy, then add the deployed domain to Supabase Auth redirect URLs.

If an existing Netlify/Vercel site was configured with `Blood_Bridge` as its base/root directory, change it to the repository root before deploying this version.

The browser config file contains only the public anon/publishable key. This is expected for Supabase when RLS is correctly configured. The service-role key must remain private.

## 8. Demonstration test plan

- [ ] Sign up as a donor; verify email if confirmation is enabled; log in.
- [ ] Change donor availability and confirm the donor search reflects it.
- [ ] Sign up as a requester and search for a reviewed donor using blood group/city filters.
- [ ] Send a direct donor request; log in as that donor and respond.
- [ ] Return to requester account and confirm the response and donor contact details appear only after the donor responds.
- [ ] Create a general blood request and confirm matching donor notifications.
- [ ] Change request status and confirm the requester sees the updated status/notification.
- [ ] Add a donation history entry as a donor.
- [ ] Log in as admin; verify an unreviewed donor and manage request statuses.
- [ ] Check analytics and download the CSV report.
- [ ] Test forgot-password and password-reset emails.
- [ ] Test desktop, tablet and mobile layouts; check forms, menus, tables and horizontal overflow.
- [ ] Try accessing another user's records and role-restricted pages; confirm RLS blocks unauthorized access.

## Important limitations before a real-world launch

- The seed data is fictional and the platform must clearly remain in demo mode during a university presentation.
- Supabase email delivery, custom SMTP, domain, privacy policy, terms, monitoring, backups, abuse prevention/rate limiting and a formal security review still need project-owner configuration.
- Admin verification is an account-review flag only; it is not medical verification or clearance.
- The app is not a clinical compatibility engine. Hospitals/blood banks must confirm compatibility and donor eligibility.
- Do not upload real patient identifiers, medical records or sensitive health details into the academic demo.

## Quality documentation

- `docs/qa/BASELINE_ASSESSMENT.md`: Milestone 0 audit, defects and security observations.
- `docs/qa/REPOSITORY_RESTRUCTURING.md`: Milestone 1 restructuring record.
- `docs/qa/BloodBridge_Test_Cases.csv`: test case register.
