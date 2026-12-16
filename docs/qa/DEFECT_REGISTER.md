# BloodBridge — Defect Register

> Generated from `docs/qa/DEFECT_REGISTER.csv` by `tools/qa/render_defect_register.py`. Edit the CSV, then re-run the script.

Verification status: **Runtime-reproduced** (observed by executing the application or tests), **Code-confirmed** (deterministic from code/schema reading), **Suspected** (plausible, needs reproduction or a decision), **Blocked** (cannot be investigated with available environments).

## Summary

| Severity | Count |
|---|---|
| Critical | 0 |
| High | 1 |
| Medium | 17 |
| Low | 8 |
| **Total** | **26** |

| Resolution status | Count |
|---|---|
| Deferred | 1 |
| Resolved | 25 |

| Verification status | Count |
|---|---|
| Code-confirmed | 3 |
| Runtime-reproduced | 22 |
| Suspected | 1 |

## Register

| ID | Legacy | Module | Title | Severity | Priority | Verification | Status |
|---|---|---|---|---|---|---|---|
| [DEF-01](#def-01) | ST-06 / DEF-01 (SQE report) | Initialisation / Auth UI | Start-up race resets the view the user opened | High | P1 | Runtime-reproduced | Resolved (M4) |
| [DEF-02](#def-02) | — | Layout | Contact section visible outside the public view | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-03](#def-03) | — | Static assets | Missing favicon | Low | P4 | Runtime-reproduced | Resolved (M4) |
| [DEF-04](#def-04) | — | Test infrastructure | Automated tests not isolated or CI-ready | Medium | P1 | Code-confirmed | Resolved (M3/M9) |
| [DEF-05](#def-05) | S-01 | Database | schema.sql cannot be re-run | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-06](#def-06) | S-02 | Requests / Database | Request status transitions not enforced | Medium | P1 | Runtime-reproduced | Resolved (M4) |
| [DEF-07](#def-07) | S-03 | Auth / Profiles | Fallback profile insert violates blood-group check | Low | P3 | Runtime-reproduced | Resolved (M4) |
| [DEF-08](#def-08) | S-04 | Reliability | Unhandled asynchronous errors | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-09](#def-09) | S-05 | Requests | Duplicate direct donor requests | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-10](#def-10) | S-06 | Navigation | Sidebar help link does not navigate | Low | P3 | Runtime-reproduced | Resolved (M4) |
| [DEF-11](#def-11) | S-07 | Validation | Inconsistent donor age limits | Low | P3 | Runtime-reproduced | Resolved (M4) |
| [DEF-12](#def-12) | SEC-07 | Security / Admin export | CSV formula injection in request report | Medium | P2 | Runtime-reproduced | Resolved (M5) |
| [DEF-13](#def-13) | SEC-05 | Security / Dependencies | Unpinned third-party script without integrity | Medium | P2 | Runtime-reproduced | Resolved (M5) |
| [DEF-14](#def-14) | SEC-06 | Security / Deployment | Missing Content-Security-Policy and HSTS | Medium | P2 | Code-confirmed | Resolved (M5) |
| [DEF-15](#def-15) | — | Accessibility | Form labels not associated with inputs | Medium | P2 | Runtime-reproduced | Resolved (M7) |
| [DEF-16](#def-16) | — | Requests | Double submission creates duplicate requests | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-17](#def-17) | — | Accessibility | Menu and icon buttons lack state and clear labels | Low | P3 | Runtime-reproduced | Resolved (M7) |
| [DEF-18](#def-18) | — | Profiles / Business rule | Donor can change blood group after admin review | Low | P3 | Suspected (needs business decision) | Deferred |
| [DEF-19](#def-19) | SEC-04 | Deployment | Repository internals published with the website | Low | P2 | Runtime-reproduced | Resolved (M1, 65b15f8) |
| [DEF-20](#def-20) | — | Contact form | Contact form throws after a successful submission | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-21](#def-21) | — | Layout / Navigation | Sidebar 'Sign out' unreachable on short screens | Medium | P2 | Runtime-reproduced | Resolved (M4) |
| [DEF-22](#def-22) | — | Navigation / Mobile | 'Log in' hidden on mobile | Medium | P2 | Runtime-reproduced | Resolved (M7) |
| [DEF-23](#def-23) | — | Layout | Public site header shown inside the signed-in workspace | Medium | P2 | Runtime-reproduced | Resolved (M7) |
| [DEF-24](#def-24) | — | Accessibility | Keyboard focus indicator nearly invisible on form fields | Medium | P2 | Runtime-reproduced | Resolved (M7) |
| [DEF-25](#def-25) | — | Accessibility | Text contrast below WCAG AA | Medium | P2 | Runtime-reproduced | Resolved (M7) |
| [DEF-26](#def-26) | — | Public homepage | Unknown statistics displayed as 0 | Low | P3 | Code-confirmed | Resolved (M7) |

## Details

### DEF-01

**Start-up race resets the view the user opened**

| Field | Value |
|---|---|
| Legacy ID | ST-06 / DEF-01 (SQE report) |
| Module | Initialisation / Auth UI |
| Description | init() awaits loadPublicData() and getSession() and then unconditionally calls showPublic(), overriding the login/signup view a user opened before initialisation finished. |
| Code Location | web/js/app.js init(), showPublic() |
| Reproduction Steps | 1. Load the homepage. 2. Click 'Log in' before the Supabase requests complete. 3. Wait for initialisation to finish. |
| Expected Result | Login form stays visible; an invalid-login error is visible to the user. |
| Actual Result | About 4 s after load the public view replaces the login form; the error text is hidden (test_invalid_login times out). |
| Severity | High |
| Priority | P1 |
| Evidence | M0 runtime reproduction; M3 deterministic reproduction with 2.5 s injected start-up latency (strict xfail); passes after fix |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Only show the public view after start-up if the user has not navigated to another view; render the session view only when a session exists. |
| Regression Test | tests/e2e/test_regression_defects.py::test_def01_login_view_survives_slow_startup |
| Resolution Status | Resolved (M4) |

### DEF-02

**Contact section visible outside the public view**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Layout |
| Description | #contact sits outside #public-view, so setView() never hides it; it is shown under the auth view and the signed-in dashboard. |
| Code Location | web/index.html (#contact section); web/js/app.js setView() |
| Reproduction Steps | 1. Open the homepage. 2. Click 'Log in'. 3. Scroll down. |
| Expected Result | Only the authentication view is visible. |
| Actual Result | The public contact form is displayed beneath the login card. |
| Severity | Medium |
| Priority | P2 |
| Evidence | M0 runtime probe: contact_section_visible_on_auth = true |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Move #contact inside #public-view (or toggle it in setView). |
| Regression Test | tests/e2e/test_regression_defects.py::test_def02_contact_hidden_outside_public_view |
| Resolution Status | Resolved (M4) |

### DEF-03

**Missing favicon**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Static assets |
| Description | No favicon is provided, so every page load logs a 404 for /favicon.ico in the console. |
| Code Location | web/index.html <head> |
| Reproduction Steps | Load the homepage with DevTools open. |
| Expected Result | No console errors on a clean load. |
| Actual Result | GET /favicon.ico -> 404 logged as a SEVERE console error. |
| Severity | Low |
| Priority | P4 |
| Evidence | M0/M1 browser console capture |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Add an SVG favicon and a <link rel=icon>. |
| Regression Test | tests/e2e/test_regression_defects.py::test_def03_no_console_errors_on_load |
| Resolution Status | Resolved (M4) |

### DEF-04

**Automated tests not isolated or CI-ready**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Test infrastructure |
| Description | Original Selenium suite used a hard-coded Live Server URL, headed Chrome only, no readiness waits, committed bytecode, no dependency manifest, and sent real auth requests to the production Supabase project. |
| Code Location | tests/e2e/* |
| Reproduction Steps | Run the original suite on a clean machine or in CI. |
| Expected Result | Suite runs headless against an isolated backend with deterministic data. |
| Actual Result | Required manual Live Server setup; test_invalid_login contacted production. |
| Severity | Medium |
| Priority | P1 |
| Evidence | Isolated stack, readiness signal, page objects, reports and CI (GitHub Actions run 49886269110: 202 passed, 8 skipped for Edge unavailable) |
| Verification Status | Code-confirmed |
| Proposed Correction | Isolated test backend, readiness detection, fixtures, page objects, reports, CI. |
| Regression Test | tests/ (whole suite runs in CI) |
| Resolution Status | Resolved (M3/M9) |

### DEF-05

**schema.sql cannot be re-run**

| Field | Value |
|---|---|
| Legacy ID | S-01 |
| Module | Database |
| Description | create type statements have no existence guard; the second execution of the script aborts with 'type already exists', so the documented setup is not reproducible or upgradable. |
| Code Location | supabase/schema.sql lines 4-6 |
| Reproduction Steps | Run supabase/schema.sql twice on the same database. |
| Expected Result | Script is idempotent or superseded by versioned migrations. |
| Actual Result | Second run fails at the first create type. |
| Severity | Medium |
| Priority | P2 |
| Evidence | M3 test: second run failed with DuplicateObject type member_role already exists; two policies were also created without a preceding drop |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Guard type creation with DO blocks; introduce versioned migrations. |
| Regression Test | tests/db/test_schema.py::test_schema_is_idempotent |
| Resolution Status | Resolved (M4) |

### DEF-06

**Request status transitions not enforced**

| Field | Value |
|---|---|
| Legacy ID | S-02 |
| Module | Requests / Database |
| Description | Admin UI offers Contacted/Fulfilled/Cancel for every request, and the RLS update policy allows any status value, so fulfilled or cancelled (terminal) requests can be re-opened. Requesters can also rewrite any column of their own request. Contradicts FR-10. |
| Code Location | web/js/app.js renderAdminRequestTable(), setRequestStatus(); supabase/schema.sql update policy on blood_requests |
| Reproduction Steps | 1. As admin, mark a request Fulfilled. 2. Click Contacted on the same request. |
| Expected Result | Transition rejected; terminal states are immutable. |
| Actual Result | Status changes back to contacted. |
| Severity | Medium |
| Priority | P1 |
| Evidence | M3 tests: 7 invalid transitions accepted (strict xfail); pass after migration 20261216100000 |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Database trigger enforcing pending->contacted->fulfilled/cancelled, terminal states final; UI shows only valid actions. |
| Regression Test | tests/db/test_request_status_transitions.py |
| Resolution Status | Resolved (M4) |

### DEF-07

**Fallback profile insert violates blood-group check**

| Field | Value |
|---|---|
| Legacy ID | S-03 |
| Module | Auth / Profiles |
| Description | When no profile row exists, loadSessionProfile() inserts blood_group '' for non-donors; the column check only accepts NULL or the eight groups, so the insert fails and the user cannot sign in. |
| Code Location | web/js/app.js loadSessionProfile() |
| Reproduction Steps | Sign in as a user whose profile row is missing (e.g. trigger disabled or deleted row). |
| Expected Result | Missing profile is created (requester with NULL blood group) or a clear message is shown. |
| Actual Result | Insert rejected by check constraint; error toast; user stuck. |
| Severity | Low |
| Priority | P3 |
| Evidence | Static analysis (check constraint vs '' value) |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Send null for empty blood group/age and never send role 'admin' from the client. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def07_missing_profile_is_recreated_on_sign_in |
| Resolution Status | Resolved (M4) |

### DEF-08

**Unhandled asynchronous errors**

| Field | Value |
|---|---|
| Legacy ID | S-04 |
| Module | Reliability |
| Description | refreshData() throws on any query error; ten call sites await it inside event handlers with no try/catch, producing unhandled promise rejections and no user feedback; form buttons stay usable mid-request. |
| Code Location | web/js/app.js refreshData() and action handlers |
| Reproduction Steps | Make any data query fail (e.g. backend returns 500) after submitting a form. |
| Expected Result | User sees an error message; UI stays consistent. |
| Actual Result | Unhandled promise rejection in console; no feedback. |
| Severity | Medium |
| Priority | P2 |
| Evidence | E2E with injected HTTP 500 on notifications reload: console 'Uncaught Object: Injected test failure', no user feedback; passes after fix |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Central async action wrapper with error toast and in-flight state. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def08_backend_error_is_reported |
| Resolution Status | Resolved (M4) |

### DEF-09

**Duplicate direct donor requests**

| Field | Value |
|---|---|
| Legacy ID | S-05 |
| Module | Requests |
| Description | 'Send request' inserts a new direct request on every click; there is no check for an existing open request to the same donor and no in-flight guard. |
| Code Location | web/js/app.js sendDonorRequest(); supabase/schema.sql blood_requests |
| Reproduction Steps | As requester, click 'Send request' on the same donor twice. |
| Expected Result | Second request rejected with a clear message. |
| Actual Result | Two identical open requests are created. |
| Severity | Medium |
| Priority | P2 |
| Evidence | tests/db/test_integrity.py failed before migration (second open direct request accepted) |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Database guard against a second open direct request for the same requester/donor pair; disable button while sending. |
| Regression Test | tests/db/test_integrity.py::test_duplicate_open_direct_request_rejected |
| Resolution Status | Resolved (M4) |

### DEF-10

**Sidebar help link does not navigate**

| Field | Value |
|---|---|
| Legacy ID | S-06 |
| Module | Navigation |
| Description | 'Visit help centre' (href=#faq) is intercepted and only shows a toast telling the user to read the project README. |
| Code Location | web/js/app.js bindGlobal() #help-link |
| Reproduction Steps | Sign in, click 'Visit help centre'. |
| Expected Result | Help content (FAQ) is shown. |
| Actual Result | Toast 'Please use the project README...' appears; nothing else happens. |
| Severity | Low |
| Priority | P3 |
| Evidence | Static analysis |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Open an in-app help panel with the existing FAQ content. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def10_help_link_shows_help |
| Resolution Status | Resolved (M4) |

### DEF-11

**Inconsistent donor age limits**

| Field | Value |
|---|---|
| Legacy ID | S-07 |
| Module | Validation |
| Description | Signup UI requires donor age 18-65 while the database accepts 18-100; profile editing has no age field. The approved documents do not define an age rule. |
| Code Location | web/js/app.js renderAuth()/signup(); supabase/schema.sql profiles.age |
| Reproduction Steps | Compare UI min/max with the database check. |
| Expected Result | Single documented rule enforced consistently. |
| Actual Result | UI 18-65, DB 18-100. |
| Severity | Low |
| Priority | P3 |
| Evidence | BVA test: donor age 66 accepted by the database before migration |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Adopt the range already presented to users by the original UI (18-65) as the single donor registration rule, enforce it in the database for new or changed donor rows only (existing rows untouched), and record it as a platform rule pending instructor confirmation, not as clinical eligibility. |
| Regression Test | tests/db/test_integrity.py::test_donor_age_boundaries |
| Resolution Status | Resolved (M4) |

### DEF-12

**CSV formula injection in request report**

| Field | Value |
|---|---|
| Legacy ID | SEC-07 |
| Module | Security / Admin export |
| Description | exportReport() writes user-controlled hospital/city values verbatim; values starting with =, +, -, @ are interpreted as formulas by spreadsheet software. |
| Code Location | web/js/app.js downloadCSV()/exportReport() |
| Reproduction Steps | Create a request with hospital '=HYPERLINK("http://example.test","x")'; admin downloads the CSV and opens it in Excel. |
| Expected Result | Cell shows the literal text. |
| Actual Result | Cell is evaluated as a formula. |
| Severity | Medium |
| Priority | P2 |
| Evidence | Unit tests: 6 formula payloads passed through unchanged before the fix (tests/unit/csv.test.mjs) |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Prefix risky leading characters with an apostrophe when serialising. |
| Regression Test | tests/unit/csv.test.mjs |
| Resolution Status | Resolved (M5) |

### DEF-13

**Unpinned third-party script without integrity**

| Field | Value |
|---|---|
| Legacy ID | SEC-05 |
| Module | Security / Dependencies |
| Description | supabase-js is imported at runtime from jsDelivr using the floating major '@2' with no Subresource Integrity; any upstream release or CDN compromise changes the code that holds user sessions. |
| Code Location | web/js/app.js import statement |
| Reproduction Steps | Inspect network requests on page load. |
| Expected Result | Pinned, integrity-verified or self-hosted dependency. |
| Actual Result | Resolved to whatever 2.x is latest (2.120.1 observed). |
| Severity | Medium |
| Priority | P2 |
| Evidence | M0 network capture |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Self-host the lockfile-pinned UMD build in web/js/vendor/. |
| Regression Test | tests/e2e/test_security_headers.py::test_no_third_party_scripts |
| Resolution Status | Resolved (M5) |

### DEF-14

**Missing Content-Security-Policy and HSTS**

| Field | Value |
|---|---|
| Legacy ID | SEC-06 |
| Module | Security / Deployment |
| Description | Netlify/Vercel headers set only nosniff, Referrer-Policy and Permissions-Policy; no CSP, HSTS or frame protection. |
| Code Location | netlify.toml; vercel.json |
| Reproduction Steps | Inspect deployment header configuration. |
| Expected Result | CSP restricting script/connect sources, HSTS, frame-ancestors none. |
| Actual Result | Not configured. |
| Severity | Medium |
| Priority | P2 |
| Evidence | Static analysis |
| Verification Status | Code-confirmed |
| Proposed Correction | Add CSP, HSTS, X-Frame-Options; test the app under the CSP locally. |
| Regression Test | tests/e2e/test_security_headers.py |
| Resolution Status | Resolved (M5) |

### DEF-15

**Form labels not associated with inputs**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Accessibility |
| Description | All 37 field labels are siblings of their inputs without for/id, so screen readers announce unlabeled fields (WCAG 1.3.1 / 4.1.2). |
| Code Location | web/index.html contact form; web/js/app.js form templates |
| Reproduction Steps | Inspect any form with an accessibility tree viewer. |
| Expected Result | Each input has an accessible name. |
| Actual Result | Inputs have no programmatic label (only placeholders on some). |
| Severity | Medium |
| Priority | P2 |
| Evidence | Static analysis: 37 <label>, 0 with for=; UI audit: 37 unlabelled controls across 9 screens |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Associate labels with inputs (for/id). |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def15_public_and_auth_forms_have_accessible_names |
| Resolution Status | Resolved (M7) |

### DEF-16

**Double submission creates duplicate requests**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Requests |
| Description | Create-request, donation and contact forms keep their submit buttons enabled while the request is in flight; a double click submits twice. |
| Code Location | web/js/app.js createRequest(), addDonation(), submitContact() |
| Reproduction Steps | Double-click 'Submit blood request' on a slow connection. |
| Expected Result | One record created. |
| Actual Result | Suspected: two records. |
| Severity | Medium |
| Priority | P2 |
| Evidence | E2E double click with 1.5 s injected insert latency created 2 requests; 1 after fix |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Disable submit buttons while an action is pending. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def16_double_submit_creates_one_request |
| Resolution Status | Resolved (M4) |

### DEF-17

**Menu and icon buttons lack state and clear labels**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Accessibility |
| Description | Mobile menu buttons have no aria-expanded/aria-controls; the notification bell uses a club glyph (♧) and the unread indicator is colour-only. |
| Code Location | web/index.html header/topbar |
| Reproduction Steps | Navigate with a screen reader. |
| Expected Result | Toggle state announced; meaningful icon/label. |
| Actual Result | State not exposed. |
| Severity | Low |
| Priority | P3 |
| Evidence | Static analysis (0 aria-expanded); test_def17 failed (no aria-expanded, club glyph) |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Add aria-expanded/aria-controls, accessible labels and a text unread count. |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def17_menu_and_notification_controls_are_accessible |
| Resolution Status | Resolved (M7) |

### DEF-18

**Donor can change blood group after admin review**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Profiles / Business rule |
| Description | Profile edit lets a reviewed donor change blood group without resetting the review flag; requesters then see an unreviewed value labelled 'Reviewed profile'. |
| Code Location | web/js/app.js saveProfile(); RLS profile update policy |
| Reproduction Steps | Reviewed donor changes blood group in profile. |
| Expected Result | Needs decision: re-review or lock blood group. |
| Actual Result | Value changes; verified flag stays true. |
| Severity | Low |
| Priority | P3 |
| Evidence | Static analysis |
| Verification Status | Suspected (needs business decision) |
| Proposed Correction | Record for instructor/product decision; do not change without approval. |
| Regression Test | — |
| Resolution Status | Deferred |

### DEF-19

**Repository internals published with the website**

| Field | Value |
|---|---|
| Legacy ID | SEC-04 |
| Module | Deployment |
| Description | Netlify/Vercel published the whole app folder including tests, schema, seed script and README. |
| Code Location | netlify.toml; vercel.json (before M1) |
| Reproduction Steps | Request /supabase/schema.sql on the deployed site. |
| Expected Result | 404. |
| Actual Result | Served (before M1). |
| Severity | Low |
| Priority | P2 |
| Evidence | M1 verification: 404 for all non-web paths |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Publish only web/. |
| Regression Test | M1 validation; tests/e2e/test_security_headers.py |
| Resolution Status | Resolved (M1, 65b15f8) |

### DEF-20

**Contact form throws after a successful submission**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Contact form |
| Description | submitContact() calls event.currentTarget.reset() after awaiting the insert; currentTarget is null once the event has finished dispatching, so a TypeError is thrown, the form is not cleared and the visitor never sees the confirmation (the message is stored). |
| Code Location | web/js/app.js submitContact() |
| Reproduction Steps | 1. Open the homepage. 2. Fill in the contact form with valid data. 3. Submit. |
| Expected Result | Form clears and 'Thank you. Your message has been submitted.' is shown. |
| Actual Result | Console: Uncaught TypeError: Cannot read properties of null (reading 'reset'); no confirmation shown. |
| Severity | Medium |
| Priority | P2 |
| Evidence | Found while fixing DEF-08; reproduced by tests/e2e/test_regression_frontend.py::test_def20_contact_form_confirms_submission (failed with the TypeError in the captured console) |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Keep a reference to the form element before awaiting. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def20_contact_form_confirms_submission |
| Resolution Status | Resolved (M4) |

### DEF-21

**Sidebar 'Sign out' unreachable on short screens**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Layout / Navigation |
| Description | .sidebar is sticky with height 100vh and no overflow handling, so on viewports shorter than the sidebar content (e.g. 1366x768 laptops with browser chrome) the bottom of the sidebar, including 'Sign out', is clipped and cannot be scrolled to. |
| Code Location | web/css/styles.css .sidebar |
| Reproduction Steps | 1. Resize the browser to 1280x650. 2. Sign in. 3. Try to reach 'Sign out' in the sidebar. |
| Expected Result | Sign out can be reached and clicked. |
| Actual Result | Button lies below the viewport; clicking at its position hits another element (Selenium ElementClickInterceptedException at y=607 with a 498 px viewport). |
| Severity | Medium |
| Priority | P2 |
| Evidence | Found by tests/e2e/test_requirements_features.py; reproduced by test_def21 with the CSS fix stashed |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Allow the sidebar to scroll (overflow-y: auto). |
| Regression Test | tests/e2e/test_regression_frontend.py::test_def21_sign_out_reachable_on_short_screens |
| Resolution Status | Resolved (M4) |

### DEF-22

**'Log in' hidden on mobile**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Navigation / Mobile |
| Description | A media query hides the header 'Log in' button at widths <= 760 px and the mobile menu only contains page anchors, so phone users can reach login only through the signup page link. |
| Code Location | web/css/styles.css @media(max-width:760px) .header-actions .btn-quiet |
| Reproduction Steps | Open the site at 390 px width and look for a way to log in. |
| Expected Result | A visible 'Log in' control. |
| Actual Result | No login control in the header or mobile menu. |
| Severity | Medium |
| Priority | P2 |
| Evidence | UI audit (tools/qa/ui_audit.py) could not click the header login at 360-390 px; test_def22 failed |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Keep a compact 'Log in' button visible at all widths. |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def22_login_available_on_mobile |
| Resolution Status | Resolved (M7) |

### DEF-23

**Public site header shown inside the signed-in workspace**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Layout |
| Description | The public .site-header (site navigation, 'Log in', 'Join as donor') is outside the view containers, so it stays visible on the authentication view and above the signed-in workspace: duplicate logos and menus, and a 'Log in' button for a signed-in user. |
| Code Location | web/index.html .site-header; core/views.js setView() |
| Reproduction Steps | Sign in as any role and look at the top of the page. |
| Expected Result | Only the workspace chrome is shown when signed in. |
| Actual Result | Public header with Log in / Join as donor remains above the dashboard (two hamburger menus on mobile). |
| Severity | Medium |
| Priority | P2 |
| Evidence | UI audit screenshots (before); test_def23 failed |
| Verification Status | Runtime-reproduced |
| Proposed Correction | setView() hides the public header outside the public view. |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def23_public_header_hidden_when_signed_in |
| Resolution Status | Resolved (M7) |

### DEF-24

**Keyboard focus indicator nearly invisible on form fields**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Accessibility |
| Description | Inputs remove the outline and use a 3 px box-shadow at about 6 % opacity on focus, so keyboard users cannot see which field has focus (WCAG 2.4.7). |
| Code Location | web/css/styles.css input:focus rules |
| Reproduction Steps | Tab into any form field. |
| Expected Result | A clearly visible focus indicator. |
| Actual Result | Outline none; faint shadow only. |
| Severity | Medium |
| Priority | P2 |
| Evidence | UI audit focus-style probe; test_def24 failed |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Global :focus-visible outline (3 px, #1d4ed8) for all controls. |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def24_keyboard_focus_is_visible |
| Resolution Status | Resolved (M7) |

### DEF-25

**Text contrast below WCAG AA**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Accessibility |
| Description | About 40 grey text colours (labels, captions, table headers, helper text, the base --muted token #77818d) have contrast ratios of 2.4:1 to 4.3:1 on white; chart labels were 8 px. |
| Code Location | web/css/styles.css colour declarations |
| Reproduction Steps | Measure rendered text contrast on the public page and admin workspace. |
| Expected Result | Normal text >= 4.5:1, large text >= 3:1. |
| Actual Result | 42 failing text elements on the public page and 80 in the admin workspace (4 pages). |
| Severity | Medium |
| Priority | P2 |
| Evidence | Rendered-contrast check (CONTRAST_JS) per text element; test_def25 failed at 390/1440 px |
| Verification Status | Runtime-reproduced |
| Proposed Correction | Accessible --muted token and darker text colours; restructured chart labels |
| Regression Test | tests/e2e/test_accessibility_ui.py::test_def25_public_text_contrast_meets_wcag_aa |
| Resolution Status | Resolved (M7) |

### DEF-26

**Unknown statistics displayed as 0**

| Field | Value |
|---|---|
| Legacy ID | — |
| Module | Public homepage |
| Description | The stats band starts at 0 and updatePublicStats() renders 0 when the statistics RPC fails, presenting an unknown figure as 'no donors / no requests'. |
| Code Location | web/index.html stats band; features/public.js updatePublicStats() |
| Reproduction Steps | Load the homepage while the statistics RPC fails or is slow. |
| Expected Result | A neutral placeholder until real counts arrive. |
| Actual Result | '0 Registered donors' etc. |
| Severity | Low |
| Priority | P3 |
| Evidence | Code reading during the UI audit (initial markup and renderer); not executed before the fix |
| Verification Status | Code-confirmed |
| Proposed Correction | publicStats is null until loaded; counters show '—'. |
| Regression Test | tests/e2e/test_regression_frontend.py::test_public_statistics_not_shown_as_zero_when_unavailable |
| Resolution Status | Resolved (M7) |
