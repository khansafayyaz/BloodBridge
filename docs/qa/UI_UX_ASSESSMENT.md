# BloodBridge — UI/UX Assessment (Milestone 7)

**Method:** `tools/qa/ui_audit.py` signs in as each role with synthetic data on the isolated stack and visits
15 screens (public home, login, signup; 4 donor, 4 requester and 4 admin pages) at **5 widths** (360, 390, 768, 1024,
1440 px), giving 75 screen states. For each it records horizontal overflow, unlabelled form controls, unnamed buttons,
targets smaller than 24×24 px, and focus styles, and saves screenshots at 390 and 1440 px.

Text contrast is measured in the rendered page by `tests/e2e/test_accessibility_ui.py` (`CONTRAST_JS`): for every
visible text element it finds the effective background and applies the WCAG 2.2 ratios (4.5:1 normal, 3:1 large).

Automated checks cover measurable criteria only. A manual review with a screen reader, and a usability study with
first-time users (NFR-02), are still recommended.

## 1. Findings before the improvements

| # | Finding | Evidence | Defect |
|---|---|---|---|
| 1 | Public header (site nav, "Log in", "Join as donor") shown above the signed-in workspace and the auth view; two logos and two menus on mobile | Screenshots `before/admin-dashboard-1440.png`, `before/requester-find-390.png` | DEF-23 |
| 2 | "Log in" hidden on screens ≤ 760 px; login reachable only via the signup page | Audit could not click it at 360/390 px | DEF-22 |
| 3 | 37 form controls without an accessible name (labels not associated) on 9 screens | Audit `unlabelled_controls` | DEF-15 |
| 4 | Text contrast below WCAG AA: 42 elements on the public page, 80 in the admin workspace; base `--muted` token 3.9:1 | Rendered contrast check | DEF-25 |
| 5 | Focus indicator on inputs almost invisible (outline none, 6 % opacity shadow) | Audit focus probe | DEF-24 |
| 6 | Menu buttons without `aria-expanded`; notification "bell" rendered as a ♧ club glyph with a colour-only unread dot | Markup review | DEF-17 |
| 7 | Toasts at the top-right covered header actions and intercepted clicks | Selenium click interception; screenshots | — (fixed with #1) |
| 8 | Sidebar "Sign out" unreachable on short screens | E2E at 1280×650 | DEF-21 |
| 9 | Stats band showed "0" while loading or when the stats service failed | Code review | DEF-26 |
| 10 | Donor chart labels 8 px and placed over the coloured bars; no text alternative | Screenshot, contrast check | DEF-25 |
| 11 | 114 interactive targets smaller than 24 px (standalone text links) | Audit `small_targets` | — |
| 12 | Card helper text larger than the card title on mobile; interval form label at heading size | Screenshots | — |

No horizontal overflow was found at any width before or after the changes.

## 2. Changes (existing HTML/CSS/JS architecture, existing brand)

The red/burgundy, navy and neutral palette, typography (Manrope / DM Sans) and layout were kept. The changes target
clarity, consistency and accessibility rather than a redesign.

- **Navigation:** public header only on the public view; compact "Log in" on mobile; `aria-expanded`/`aria-controls`
  on both menus; `aria-current` on the active sidebar page; the sidebar scrolls on short screens.
- **Forms:** every control has an accessible name (labels linked automatically, `aria-label` on filters); the
  contact feedback is a live region; strong 3 px `:focus-visible` outline on every control.
- **Feedback:** toasts moved to the bottom-right, never block clicks, and errors are announced (`role=alert`); busy
  controls show a progress cursor while disabled (DEF-16); statistics show "—" until real data arrives.
- **Contrast:** accessible `--muted` token (#5f6a76, 5.4:1) replaces 42 low-contrast greys; darker amber/green text
  on tinted backgrounds; light text restored on the dark stats band.
- **Data visualisation:** donor chart columns show values and 11 px labels under the bars, with a text alternative.
- **Icons:** bell SVG with an unread count; decorative sidebar glyphs hidden from assistive technology; ✉ replaces
  the club glyph for Notifications.
- **Touch targets:** standalone links and link-style buttons get a 24 px minimum hit area.
- **Layout details:** card helper text at body size; compact donation-interval form.

## 3. Results after the improvements

| Measure (75 screen states unless stated) | Before | After |
|---|---|---|
| Screens with horizontal overflow | 0 | 0 |
| Form controls without an accessible name | 37 | **0** |
| Unnamed buttons/links | 0 | 0 |
| Targets smaller than 24×24 px | 114 | **0** |
| Input focus outline | none | 3 px solid |
| Text elements below WCAG AA contrast (public page, 390 and 1440 px) | 42 | **0** |
| Text elements below WCAG AA contrast (admin workspace, 4 pages) | 80 | **0** |

Regression protection: `tests/e2e/test_accessibility_ui.py` (12 tests), `tests/e2e/test_compatibility_performance.py`
(Chrome and Edge at 5 widths), and `tests/e2e/test_regression_frontend.py::test_def21_*`.

## 4. Screenshots

`docs/qa/screenshots/before/` and `docs/qa/screenshots/after/` contain the same screens captured by the same tool
with the same synthetic data (1440 px desktop and 390 px mobile). The 'after' set was captured before the last minor polish (envelope icon, compact interval form):

| Screen | Before | After |
|---|---|---|
| Admin dashboard (1440) | `before/admin-dashboard-1440.png` | `after/admin-dashboard-1440.png` |
| Admin analytics (1440) | `before/admin-analytics-1440.png` | `after/admin-analytics-1440.png` |
| Requester find donors (390) | `before/requester-find-390.png` | `after/requester-find-390.png` |
| Donor dashboard (390) | `before/donor-dashboard-390.png` | `after/donor-dashboard-390.png` |
| Public home (390) | `before/public-home-390.png` | `after/public-home-390.png` |
| Signup (1440) | `before/public-signup-1440.png` | `after/public-signup-1440.png` |

## 5. Remaining UX work

- Inline `style=""` attributes remain in a few templates (they require `style-src 'unsafe-inline'`).
- Loading skeletons for slow networks (the app currently shows empty states until data loads).
- A manual screen-reader pass (NVDA/VoiceOver) and a keyboard-only walkthrough of every workflow.
- A usability study with first-time users (NFR-02).
