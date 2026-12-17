# BloodBridge — Security Assessment (Milestone 5)

**Scope:** a defensive review of the browser application (`web/`), the Supabase database design
(`supabase/schema.sql`, `supabase/migrations/`), deployment configuration and dependencies.

**Method:** code review, plus automated tests against the isolated test stack: real PostgreSQL with the project's
schema, RLS, triggers and functions; the Supabase Auth and PostgREST HTTP layer is emulated by
`tests/support/gateway.py`.

**Not performed:** penetration testing of the hosted Supabase project, and any test against production. Supabase's
own services (GoTrue, PostgREST, Realtime) were not exercised.

## 1. Summary

| Area | Status |
|---|---|
| Authentication | Supabase Auth (bcrypt hashing, sessions in localStorage via supabase-js). Generic login error, no account enumeration (TC09 tests) |
| Authorisation | Enforced in the database by RLS and SECURITY DEFINER RPCs; UI menus are only convenience. Verified by the RLS decision-table tests and API tests |
| Role escalation | Signup cannot create admins (trigger); members cannot change role, review flag, disabled flag or consent record (policy WITH CHECK). Tested |
| Data privacy | Donor directory and donor request RPCs omit phone/e-mail/notes; donor phone disclosed only to the requester after that donor responds. Tested |
| Injection | No dynamic SQL in functions (parameters only). HTML output escaped with `esc()`; an XSS payload in a hospital name renders as text (E2E test). CSV formula injection fixed (DEF-12) |
| Supply chain | supabase-js self-hosted and version-pinned (DEF-13); `npm audit`: 0 vulnerabilities in runtime dependencies at time of writing |
| Transport/headers | CSP, HSTS, X-Frame-Options, COOP, nosniff, Referrer-Policy, Permissions-Policy (DEF-14); app verified working under the CSP |
| Deployment exposure | Only `web/` is published (DEF-19) |
| Secrets | No service-role key, token or password in the repository (pattern scan M0/M11). `.env*` ignored; the admin password tool uses a hidden prompt |

## 2. Findings and resolutions

| ID | Finding | Severity | Resolution | Evidence |
|---|---|---|---|---|
| DEF-12 | CSV formula injection in the admin report | Medium | Cells starting with `= + - @ \t \r` are prefixed with `'` (`web/js/lib/csv.js`) | `tests/unit/csv.test.mjs` (red before fix); `test_admin_csv_export_neutralises_formulas` (E2E) |
| DEF-13 | supabase-js loaded from jsDelivr with a floating `@2` range, no SRI | Medium | Self-hosted 2.120.1 UMD build from the lockfile, SHA-256 recorded in `web/js/vendor/VERSIONS.json` | `test_no_third_party_scripts_loaded` |
| DEF-14 | No CSP/HSTS/frame protection | Medium | Headers in `netlify.toml` and `vercel.json` (identical) | `tests/e2e/test_security_headers.py`, including the app under CSP |
| DEF-06 | Status transitions unenforced; requesters could reassign their own requests | Medium | Trigger `guard_blood_request_update` | `tests/db/test_request_status_transitions.py` |
| DEF-09 | Duplicate open direct requests | Medium | Partial unique index | `tests/db/test_integrity.py` |
| DEF-07 | Client fallback profile could send role metadata unchecked (it was constrained by RLS anyway) and blood_group '' | Low | `lib/profile.js` limits roles to donor/requester | `tests/unit/profile.test.mjs` |
| DEF-19 | Repository internals deployed | Low | Publish `web/` only (M1) | `test_only_web_directory_is_published` |
| FR-07 | Donation-interval helper must not leak donation dates | — | `within_donation_interval()` / `donor_is_matchable()` not executable by members | `test_fr07_last_donation_dates_not_exposed_to_other_members` |

### Positive controls verified by tests

- Anonymous callers cannot read any application table (42501), and cannot call the donor directory.
- Requesters see only their own requests; donors see none of the raw request rows (RPC only); admins see all.
- Members cannot update other members' profiles (0 rows affected) or escalate their own role or review flag.
- `get_request_donor_contacts` rejects non-owners; contacts appear only after a donor response.
- Notifications are private to their recipient; contact messages are readable only by admins.
- Every SECURITY DEFINER function pins `search_path` (`test_security_definer_functions_pin_search_path`).

## 3. Remaining risks and recommendations

| Risk | Recommendation |
|---|---|
| **Historical exposure in git history:** commits `bd2e3eb` / `53bbb07` (and the upstream repository) still contain the saved Supabase dashboard page with a team member's personal e-mail and the production project reference | Removing it needs a coordinated history rewrite of the upstream and fork repositories. That is prohibited without the owners' decision, and is **not done**. The team member should be informed |
| Production database has **not** received the migrations, so the fixes for DEF-06, DEF-09, DEF-11 and FR-04/07/15/16/17 are not live | Apply them only after the review below and with the owner's approval |
| `style-src 'unsafe-inline'` in the CSP (inline `style=""` attributes in templates) | Move remaining inline styles to classes, then drop `'unsafe-inline'` |
| No rate limiting on the anonymous contact form; Auth rate limits are Supabase defaults | Configure Supabase Auth rate limits and CAPTCHA; consider an Edge Function for contact messages |
| Sessions stored in `localStorage` (supabase-js default): an XSS bug would expose tokens | Keep output escaping and the strict `script-src 'self'` CSP; avoid new `innerHTML` with unescaped data |
| Phone uniqueness is enforced by a trigger, not a unique index (race window under concurrent signups) | Acceptable for the prototype; use a generated normalised column with a unique partial index in production |
| Donation interval uses the database's `current_date` (UTC on Supabase), while date inputs use the user's local date | Up to a one-day difference near midnight for users in UTC+5; document, or compute in a fixed project time zone |
| DEF-18: a reviewed donor can change blood group without re-review | Needs a product decision (re-review vs lock) |
| The demo seeder resets demo accounts to a documented default password | Never run it against a shared/real project; change `DEMO_PASSWORD` |
| Admin account created by SQL could not log in | See `docs/ADMIN_ACCOUNT_RECOVERY.md`: supported recovery only, no bypass |

## 4. Migration requirements (production)

Migrations live in `supabase/migrations/` and are applied **after** `supabase/schema.sql`, in file-name order. They are
idempotent and were verified repeatedly on a fresh PostgreSQL 16 test database. They have **not** been applied to
production.

| Migration | Changes | Pre-checks / risks |
|---|---|---|
| `20261216100000_request_integrity.sql` | Transition/ownership trigger; partial unique index for open direct requests; donor age check (NOT VALID) | Run the duplicate pre-check query in the file first (must return no rows, or the index creation fails). Existing rows already in terminal states stay as they are. Existing donors aged over 65 keep their rows, but any update to those rows will be rejected until the age is corrected |
| `20261216110000_proposal_requirements.sql` | Columns `is_active`, `account_disabled`, `consent_at`; `app_settings`; interval functions; redefined directory/matching/response RPCs and signup trigger; donor phone uniqueness trigger | Check for existing duplicate donor numbers: `select normalize_phone(phone), count(*) from profiles where role='donor' group by 1 having count(*) > 1` (run it after creating `normalize_phone`, or adapt the expression). Duplicates are not rejected retroactively, but a later phone or role update on those rows will be. Donors whose last donation is within 56 days disappear from search immediately |
| `supabase/schema.sql` (DEF-05 edit) | Guards for types and two policies | No behavioural change; makes re-running the setup safe |

**Recommended procedure:** back up the project, apply to a staging copy first, run `pytest tests/db tests/api` with
`BLOODBRIDGE_TEST_DATABASE_URL` pointing to a local restore of that copy, then apply to production in a maintenance
window. The application code is backward-compatible with the old schema, except for the new features: notices,
deactivation, the interval setting and consent, which need the new columns and functions.

## 5. Dependency inventory

| Dependency | Version | Where | Notes |
|---|---|---|---|
| @supabase/supabase-js | 2.120.1 (exact, lockfile) | browser (vendored), seeder | Node >= 22 for the seeder |
| dotenv | 16.6.1 | seeder | |
| eslint, @eslint/js, globals | 9.39.5 / 9.39.5 / 17.15.0 | dev only | |
| pytest, pytest-html, selenium, requests, psycopg[binary], pgserver | see `requirements-dev.txt` (pinned) | tests only | `pgserver` bundles a local PostgreSQL 16 |
| Newman | 6.2.1 (via npx) | local Postman runs | not a project dependency |
| Google Fonts | CSS from fonts.googleapis.com | browser | Third-party style/font origin allowed by the CSP |
