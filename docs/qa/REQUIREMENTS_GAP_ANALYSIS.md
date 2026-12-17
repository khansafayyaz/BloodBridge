# BloodBridge — Requirements Gap Analysis (Milestone 2)

| Item | Value |
|---|---|
| Sources | `docs/academic/BloodBridge_Final_Proposal.docx` (§10 requirements and acceptance criteria), `docs/academic/BloodBridge_SQE_Report.docx` (Phase 2), README feature list |
| Code reviewed | `web/index.html`, `web/js/app.js` (2,284 lines, 63 top-level functions), `web/css/styles.css`, `supabase/schema.sql` (6 tables, 12 functions, 6 triggers, RLS policies), `supabase/seed/seed-demo.mjs`, `tests/` |
| Traceability | `docs/qa/REQUIREMENTS_TRACEABILITY_MATRIX.csv` (37 rows) |
| Defects | `docs/qa/DEFECT_REGISTER.md` / `.csv` |

Classification used: **Fully implemented**, **Partially implemented**, **Not implemented**, **Implemented but defective**, **Unverified**.
"Implemented" describes what the code does; whether it has been *verified* by a test is tracked separately in the RTM
(`Verification Result`). At the start of Milestone 2 no requirement other than the UI smoke checks (TC01–TC05) had automated evidence.

## 1. Context: the implemented product differs from the proposed product

The proposal describes a **blood-bank desk system**: staff manage blood stock, fulfil requests by deducting stock,
apply a donation-interval filter, and mediate donor contact. The implemented application is a **donor–requester
connection platform** on Supabase: requesters find reviewed donors or post requests, donors respond, and a requester
or admin marks the outcome. There is no staff role and no stock model. The SQE report records the stack change
(Flask/MySQL/Playwright → Supabase/Selenium) as needing instructor approval. The change in *product model* is not
recorded anywhere and is the main source of gaps below.

## 2. Functional requirements

| ID | Requirement | Status | Gap / evidence |
|---|---|---|---|
| FR-01 | Login; reject invalid credentials | Implemented but defective | Works, but **DEF-01** (start-up race) can hide the login form and its error |
| FR-02 | Role-based restriction | Implemented (unverified) | UI allow-lists plus RLS and SECURITY DEFINER RPCs; no automated RLS evidence yet |
| FR-03 | Donor registration; optional last donation date; reject future dates | Partially implemented | No last-donation-date field. Future-date rejection exists only as an HTML `max` on the donation-history form; the database accepts future dates |
| FR-04 | Reject duplicate donors (normalised phone) and invalid blood groups | Partially implemented | Blood group enforced by a check constraint. **No duplicate-phone detection** |
| FR-05 | Request with 1–10 units, urgency, location | Fully implemented (unverified) | UI and DB check `units between 1 and 10`. Initial status `pending` corresponds to the proposal's "Open" |
| FR-06 | Search donors by group/area without exposing contacts | Fully implemented (unverified) | `get_donor_directory()` returns no phone/e-mail |
| FR-07 | Donation-interval filter (configurable; sample 56 days; first-time donors pass) | **Not implemented** | No interval logic anywhere |
| FR-08 | Staff add/update blood stock | **Not implemented** | No stock table, no staff role |
| FR-09 | Atomic fulfilment with stock deduction | **Not implemented** | Fulfilment is a status flag set by requester/admin |
| FR-10 | Valid status transitions; terminal states final | Implemented but defective | **DEF-06**: any transition allowed, including from fulfilled/cancelled |
| FR-11 | Low-stock alert | **Not implemented** | Depends on FR-08 |
| FR-12 | Availability; unavailable donors excluded from matching | Fully implemented (unverified) | Notification trigger and default directory filter use `availability` |
| FR-13 | Stock and fulfilled-request reports by date range | Partially implemented | CSV of all requests only; no date range, no stock; **DEF-12** formula injection |
| FR-14 | Log simulated donor contact; no private contacts to requesters | Partially implemented | Responses and notifications act as the contact log. By design, the donor's phone is disclosed to the requester **after the donor responds** (README), which differs from the proposal's "contact mediated by staff" |
| FR-15 | Admin creates and deactivates accounts (Could) | **Not implemented** | Creation needs the service-role key (trusted backend); deactivation is feasible |
| FR-16 | Record donor consent | Partially implemented | Required checkbox in the UI; consent is not stored |
| FR-17 | Donors deactivate their profile; excluded from search | Partially implemented | Only the availability toggle exists |
| EX-01 | No medical advice, screening, real SMS/e-mail/payments | Fully implemented (unverified) | Disclaimers present; Supabase sends account e-mails only |

### Investigation of the headline gaps

- **FR-07 (donation interval).** Clearly specified: configurable value, fictional 56-day sample, acceptance criteria
  55 → excluded, 56/57 → pass, first-time donors pass. The data needed (`donation_history.donation_date`) already exists.
  It fits the existing model: exclude recent donors from the directory, matching notifications and request responses.
  **Decision: implement** as a configurable, explicitly non-clinical preliminary filter.
- **FR-08 / FR-09 / FR-11 (stock).** These need a new stock data model, a staff role or admin mapping, and a change to
  what "fulfilled" means. In the implemented product a request is fulfilled by a donor connection, not by deducting
  stock. Coupling the two would change existing workflows, so this is an academic/product scope decision, not a
  defect fix. **Decision: not implemented; recorded for instructor/product-owner decision.**
- **FR-15 (Could).** Account *creation* by an admin needs a trusted server holding the service-role key, which the
  static architecture does not have (no Edge Functions in scope). Account *deactivation* is feasible with the same
  mechanism as FR-17. **Decision: implement deactivation/reactivation; document creation as not feasible in the current architecture.**
- **FR-04 / FR-16 / FR-17** are clearly specified and fit the current model. **Decision: implement.**
  - FR-04: normalise Pakistani mobile formats per the acceptance example `0300-0000001` ≡ `+92 300 0000001`.
  - FR-16: store a consent timestamp.
  - FR-17: an `is_active` flag that removes the donor from directory, matching and responses.

## 3. Non-functional requirements

| ID | Status | Notes |
|---|---|---|
| NFR-01 Performance (search < 3 s, 500 donors) | Unverified | Measurable on an isolated stack; not a production guarantee |
| NFR-02 Usability study | Unverified | Needs human participants; out of automated scope |
| NFR-03 Security (auth required, salted hashes) | Partially implemented | Hashing by Supabase Auth; RLS present; no tests yet |
| NFR-04 Reliability under invalid input | Unverified | DEF-08 affects user feedback on errors |
| NFR-05 Privacy of contact numbers | Implemented (unverified) | RPC-mediated disclosure |
| NFR-06 Compatibility (Chrome, Edge; 360/1366 px) | Unverified | Chrome and Edge are available locally; Firefox is not |
| NFR-07 Maintainability (modules ≤ 500 lines) | Not met | Single 2,284-line `app.js` |
| NFR-08 Backup/restore | Not implemented | Supabase dashboard backups not configured; a documented local dump/restore can be demonstrated on the test database |
| NFR-09 Demo availability | Unverified | Static hosting |
| NFR-10 Scalability (500 donors, 100 requests, 10 users) | Unverified | Measurable on an isolated stack |

## 4. Quality review by characteristic

| Characteristic | Findings |
|---|---|
| Functional correctness | DEF-01, DEF-06, DEF-07, DEF-09, DEF-10, DEF-16 |
| Reliability | DEF-08 (unhandled async errors), DEF-05 (non-reproducible schema setup) |
| Security | DEF-12 (CSV injection), DEF-13 (unpinned CDN), DEF-14 (no CSP/HSTS), DEF-19 (resolved in M1); RLS model is sound in design but untested |
| Maintainability | Monolithic `app.js`, HTML built from template strings, global mutable state, no lint |
| Usability | DEF-02 (stray contact form), DEF-10 (help link), missing loading states, generic error toasts |
| Accessibility | DEF-15 (unlabelled inputs), DEF-17 (menu state, icon glyphs) |
| Performance | `refreshData()` loads all visible rows of five tables after every action (suspected cost at scale) |
| Compatibility | Responsive CSS present; 360 px shows no overflow (M0); Edge untested |
| Testability | DEF-04: no isolated backend, no unit seams in `app.js`, no readiness signal |

## 5. Missing functionality vs. defects

- **Missing functionality (not defects):** FR-07, FR-08, FR-09, FR-11, FR-15, the persistence part of FR-16, FR-17,
  the duplicate-phone part of FR-04, the stock/date-range parts of FR-13, NFR-08.
- **Defects in implemented functionality:** DEF-01 … DEF-17 (DEF-18 is a business-rule question, DEF-19 resolved).

## 6. Prioritised remediation backlog

| Order | Item | Type | Milestone |
|---|---|---|---|
| 1 | DEF-04 isolated backend, safe test harness, DEF-01 deterministic reproduction | Test infrastructure | M3 |
| 2 | DEF-01 start-up race | High defect | M4 |
| 3 | DEF-06 status transitions (UI and database) | FR-10 defect | M4/M5 |
| 4 | DEF-08 / DEF-16 async errors and double submission | Reliability | M4 |
| 5 | DEF-09 duplicate direct requests | Integrity | M4/M5 |
| 6 | DEF-02, DEF-03, DEF-07, DEF-10, DEF-11 | Functional/UI | M4 |
| 7 | DEF-12, DEF-13, DEF-14 | Security | M5 |
| 8 | DEF-05 idempotent schema + versioned migrations | Database | M5 |
| 9 | FR-07, FR-04, FR-16, FR-17, FR-15 (deactivation) | Missing requirements | M4/M5 |
| 10 | NFR-07 modularisation, lint | Maintainability | M6 |
| 11 | DEF-15, DEF-17 and UI consistency | Accessibility/UX | M7 |
| 12 | Comprehensive test design, NFR-01/06/10 measurements | Testing | M8 |
| — | FR-08, FR-09, FR-11, FR-13 stock report, DEF-18 | Needs instructor/product decision | Deferred |
