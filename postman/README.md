# BloodBridge Postman collection (TC07–TC13)

| File | Purpose |
|---|---|
| `BloodBridge.postman_collection.json` | Postman v2.1 collection: 18 requests, 31 `pm.test` assertions |
| `BloodBridge.postman_environment.template.json` | Environment **template**. Secrets are empty; fill them in Postman, never commit them |

The collection calls the same endpoints the web app uses through `supabase-js`: Supabase Auth (`/auth/v1/...`)
and PostgREST (`/rest/v1/...`).

| Folder | Original test case | Checks |
|---|---|---|
| TC07 Signup | TC07 | Valid donor signup (unique synthetic e-mail/phone per run); weak password rejected |
| TC08 Login (valid) | TC08 | 200, access token, token belongs to the user; stores `access_token`, `user_id` |
| TC09 Login (invalid) | TC09 | Wrong password → 400 with a generic message and no token; unknown e-mail → same 400 (no account enumeration) |
| TC10 Create blood request | TC10 | 201 with status `pending`; BVA 0 and 11 units → 23514; EP invalid blood group → 23514; creating for another user → 401/403 (RLS) |
| TC11 Get blood requests | TC11 | 200; only the caller's rows (RLS) |
| TC12 Donor search | TC12 | 200; reviewed donors only; no `phone`/`email` fields |
| TC13 Unauthorised access | TC13 | Anonymous reads of `profiles` / `blood_requests` denied or empty; directory RPC requires auth; public stats expose counts only |
| State transitions and cleanup | FR-10 | pending → cancelled accepted; cancelled → pending rejected (needs migration `20261216100000`) |

## Safety rules

- Run it **only** against an isolated environment with synthetic data: the local test stack (below), or a dedicated
  Supabase **test** project.
- The collection **creates users and blood requests**. Running it against the shared production project would modify
  production data, so it must not be done without the project owner's approval.
- Use `@example.test` addresses (reserved, undeliverable) and fictional phone numbers.

## Option 1: local, fully isolated (automated)

Requires Python dev dependencies (`pip install -r requirements-dev.txt`) and Node.js. From the repository root:

```bash
python tools/qa/run_postman_local.py
```

This starts a throw-away PostgreSQL database with the schema and migrations, starts the test gateway, seeds a synthetic
requester and donor, and runs the collection with **Newman 6.2.1** (fetched by `npx`). Reports are written to
`reports/postman/` (git-ignored): `newman-junit.xml` and `newman-summary.json`.

**Last local result (2026-12-17):** 18 requests, 31/31 assertions passed, 0 failures.

**What this proves:** RLS, constraints, triggers and RPCs are real PostgreSQL behaviour. The Auth endpoints and the
PostgREST HTTP layer are emulated by the test gateway (`tests/support/gateway.py`), so this run validates the
collection logic and the database rules, **not** Supabase's hosted services.

## Option 2: Postman app against a dedicated Supabase test project (manual)

1. Create a separate Supabase project for testing. Run `supabase/schema.sql`, then every file in
   `supabase/migrations/` in name order.
2. In **Authentication → Providers → Email**, disable e-mail confirmation for this test project, so TC07 returns a
   session.
3. Create a synthetic requester, for example by signing up through the app or with the dashboard's **Add user**.
   Create and review (verify) at least one synthetic donor for TC12.
4. In Postman: **Import** both JSON files. Duplicate the environment, select it, and set `supabase_url`
   (`https://<test-ref>.supabase.co`), `anon_key`, `requester_email`, `requester_password` and `test_password`
   (12+ characters).
5. Run the collection with the **Collection Runner**, or with the CLI:
   `npx newman@6.2.1 run postman/BloodBridge.postman_collection.json -e <your-environment>.json`.
6. Record the results in `docs/qa/BloodBridge_Test_Cases.csv`.

**Status:** awaiting manual execution. No hosted test project was available during this work.
