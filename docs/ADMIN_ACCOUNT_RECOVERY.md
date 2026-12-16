# Administrator account: diagnosis and secure password recovery

**Situation reported:** an administrator account was created with a Supabase SQL query, and its password was not set
correctly, so it cannot sign in.

**Constraints followed:** the shared Supabase project was **not** queried or modified during this investigation. No
authentication bypass, hard-coded credential or client-side role override was added. Every step below is for the
project owner to run deliberately.

## 1. How BloodBridge decides that a user is an administrator

1. `login()` calls Supabase Auth `signInWithPassword(email, password)`. The e-mail is trimmed and lower-cased.
   Supabase Auth checks the password against the bcrypt hash in `auth.users.encrypted_password`.
2. On success, `loadSessionProfile()` reads the caller's row in `public.profiles`. RLS allows a user to read their own
   profile.
3. The workspace is chosen from `profiles.role`. `admin` opens Overview, User management, Request management,
   Analytics and Notifications.
4. Public signup can never create an admin. The `handle_new_user` trigger maps any requested role other than `donor`
   to `requester`, and RLS prevents users from changing their own role or verification flag. Admin is granted only by an
   owner-run SQL update (README step 3).

Verified against the mocked backend (real PostgreSQL schema and RLS, emulated Auth) by `tests/e2e/test_admin_login.py`:

| Scenario | Result |
|---|---|
| Admin with a valid password | Admin workspace with the five admin menu entries; role shown as "Administrator" |
| Admin row whose password hash is missing (as after a direct SQL insert) | Generic "Invalid login credentials"; stays on the login form |
| Requester forcing an admin page | Falls back to the requester dashboard |
| E-mail typed in upper case | Signs in (e-mail normalised) |

`tests/api/test_api_contract.py::test_tc07_signup_cannot_self_assign_admin` and `tests/db/test_rls.py` confirm that
admin cannot be self-assigned at signup, and that users cannot escalate their role.

## 2. Why an SQL-created admin usually cannot sign in

Creating users by inserting directly into `auth.users` is not supported by Supabase Auth. Typical results:

| Symptom at login | Likely cause |
|---|---|
| "Invalid login credentials" | `encrypted_password` is NULL, plain text, or not a bcrypt hash (`$2a$`/`$2b$`) |
| "Email not confirmed" | `email_confirmed_at` is NULL while e-mail confirmation is enabled |
| "Database error querying schema" (HTTP 500) | Token columns such as `confirmation_token`, `recovery_token`, `email_change`, `email_change_token_new` left NULL by a manual insert |
| Login works but the requester dashboard opens | `public.profiles.role` is not `admin` (or the profile row is missing) |

## 3. Read-only diagnosis (Supabase SQL editor)

This query **does not change anything** and **does not reveal the password hash**. Replace the e-mail address:

```sql
select
  u.id,
  u.email,
  u.email_confirmed_at is not null                          as email_confirmed,
  coalesce(u.encrypted_password like '$2%', false)          as has_bcrypt_password,
  u.aud = 'authenticated' and u.role = 'authenticated'      as auth_role_ok,
  u.confirmation_token is null                              as confirmation_token_is_null,
  u.recovery_token is null                                  as recovery_token_is_null,
  exists (select 1 from auth.identities i where i.user_id = u.id) as has_email_identity,
  p.role                                                    as profile_role,
  p.verified                                                as profile_verified
from auth.users u
left join public.profiles p on p.id = u.id
where u.email = lower('your-admin-email@example.com');
```

A healthy admin shows `email_confirmed = true`, `has_bcrypt_password = true`, `auth_role_ok = true`, both
`*_token_is_null = false`, `has_email_identity = true` and `profile_role = admin`.

## 4. Secure recovery procedures (choose one)

### Option A: password recovery e-mail (recommended; no secrets handled locally)
1. Supabase Dashboard → **Authentication → URL Configuration**: make sure the Site URL / Redirect URLs include the URL
   where BloodBridge runs (for example `http://127.0.0.1:5500/` locally, or the deployed URL).
2. **Authentication → Users** → select the admin → **Send password recovery**. Alternatively, use **Forgot password?**
   on the BloodBridge login page.
3. Open the e-mail link. BloodBridge detects the recovery session and shows **Choose a new password** (`reset` view).
   The new password must be at least 8 characters; prefer 12+ with mixed character types.
4. Sign in with the new password.

### Option B: set the password locally with the service-role key
1. Copy `.env.example` to `.env` (git-ignored) and set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.
2. From the repository root: `npm ci` then `node supabase/admin/set-user-password.mjs your-admin-email@example.com`.
3. Type the new password at the hidden prompt (12+ characters with upper/lower case, digit and symbol).
   The script uses `auth.admin.updateUserById` (which hashes with bcrypt and confirms the e-mail), then reports the
   profile role. It never prints secrets and never changes roles.
4. Delete the service-role key from `.env` when finished if the machine is shared.

### Option C: the row was inserted manually and is malformed (NULL tokens / no identity)
1. Dashboard → **Authentication → Users** → delete the malformed user. The profile row is removed by
   `on delete cascade`; check first that it owns no data worth keeping.
2. Recreate it properly: **Add user → Create new user**, tick **Auto Confirm User**, enter the e-mail and a strong
   password. Alternatively, sign up through the BloodBridge form.
3. Grant admin with the README's owner-only query:
   ```sql
   update public.profiles set role = 'admin', verified = true
   where id = (select id from auth.users where email = lower('your-admin-email@example.com'));
   ```
4. Sign out and in again.

### Not recommended
Setting `encrypted_password = crypt('…', gen_salt('bf'))` in SQL works technically, but it writes the plain-text
password into the SQL editor history and query logs, and it skips Auth's own checks. Use Options A–C instead.

## 5. After recovery
- Re-run the diagnostic query (§3) and confirm all checks.
- Sign in, and confirm the role label shows "Administrator" and the admin menu appears.
- Do not store the admin password in the repository, README, test data or chat logs.
