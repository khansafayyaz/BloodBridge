# BloodBridge — Implementation Progress (Milestones 2–11)

Persistent log for autonomous execution. Each entry records what was done, actual evidence and what remains,
so work can resume accurately.

## Status overview

| Milestone | Status |
|---|---|
| M2 Defect analysis and traceability | Complete |
| M3 Isolated testing infrastructure | Pending |
| M4 Functional defect remediation | Pending |
| M5 Security and database integrity | Pending |
| M6 JavaScript modularisation | Pending |
| M7 UI/UX improvements | Pending |
| M8 Comprehensive SQE testing | Pending |
| M9 CI | Pending |
| M10 Final documentation | Pending |
| M11 Final verification and PR | Pending |

## Key decisions

| Date | Decision | Reason |
|---|---|---|
| 2026-12-16 | Branch `feat/bloodbridge-sqe-finalization` created from `chore/repository-cleanup` (`9c6b000`), not from `main` | GitHub shows **no PR and no merge**: `origin/main` is still `53bbb07`. M0/M1 commits exist only on `chore/repository-cleanup`. Merging requires owner approval, so the feature branch builds on it; its PR to `main` will include M0/M1 commits. |
| 2026-12-16 | No local Docker Supabase stack | Docker engine not running and only 13 GB of free disk (95 % used); Supabase images need ~5–7 GB |
| 2026-12-16 | Isolated stack = real PostgreSQL (`pgserver`) + real PostgREST binary + test-only auth gateway; official Supabase CLI stack in CI | Gives real SQL/RLS/HTTP behaviour locally without Docker; auth emulation is labelled as such |
| 2026-12-16 | Implement FR-07, FR-04, FR-16, FR-17, FR-15 (deactivation only) | Clearly specified in the approved proposal and compatible with the implemented product model |
| 2026-12-16 | Defer FR-08, FR-09, FR-11 (blood stock) and DEF-18 | Product/academic scope decision: would change the fulfilment model; needs instructor/product-owner input |

## Log

### M2 — Defect analysis and requirements traceability
- Re-read all application, schema, seed and test files plus academic documents (M0 notes and new targeted checks: 37 labels without `for`, 0 `aria-expanded`, 10 unguarded `await refreshData()`, 0 submit in-flight guards).
- Created `REQUIREMENTS_GAP_ANALYSIS.md`, `DEFECT_REGISTER.csv` (source) + generated `DEFECT_REGISTER.md` (`tools/qa/render_defect_register.py`), `REQUIREMENTS_TRACEABILITY_MATRIX.csv` (37 rows), `TEST_STRATEGY.md`.
- Defects: 19 registered (DEF-01–DEF-04 preserved; S-01–S-07 and SEC-04/05/06/07 mapped to DEF-05–DEF-14/DEF-19; new DEF-15–DEF-18). 5 runtime-reproduced, 12 code-confirmed, 2 suspected.

## Remaining tasks
- M3 onwards (see overview).
