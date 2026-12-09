# Blood Bridge — Supabase-backed academic demo

**Stack:** HTML, CSS, vanilla JavaScript (ES modules), Supabase Auth + PostgreSQL + Row Level Security.

This project continues the original Blood Bridge design and adds a shared database/authentication layer. It is intended for a university demonstration using fictional records. It is not a clinical service and must not be used to decide blood compatibility, donor eligibility, transfusion timing or treatment.

## What's implemented in this source package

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

## 1. Create your Supabase project

1. Create a project at [Supabase](https://supabase.com/).
2. Open **Project Settings → API** (or **Connect**) and copy the project URL and `anon` / publishable key.
3. Open **SQL Editor → New query**.
4. Paste the complete contents of `supabase/schema.sql` and run it.
5. In **Authentication → URL Configuration**, set your local Site URL, for example `http://localhost:5500`, and add your eventual deployed URL to the Redirect URLs list.
6. In **Authentication → Providers → Email**, keep email/password enabled. For a presentation, you may temporarily disable email confirmation in the Supabase project if you want immediate demo signups; otherwise users must verify their email. Re-enable/secure email delivery before any real use.

## 2. Connect the frontend

Open `config.js` and paste the project URL and the anon/publishable key:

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

Use VS Code Live Server or another static local server. For example, with the VS Code Live Server extension, right-click `index.html` and choose **Open with Live Server**. Do not open the HTML as a `file://` URL because browser ES modules and Supabase auth redirects work best from a local HTTP origin.

## 5. Load fictional demo data

The seed script creates/reuses:
- 20 fictional donors across Lahore, Islamabad, Rawalpindi, Karachi, Faisalabad, Multan and Peshawar.
- 4 fictional requester accounts.
- 1 demo administrator account.
- 6 fictional blood requests with varied statuses and urgency.
- Example donor responses and donation history.

The script uses Supabase's **service role key**, so run it only on your own computer. It is not included in the frontend bundle.

1. Install Node.js 18 or newer.
2. In the project folder, copy `.env.example` to `.env`.
3. Put your Supabase URL and `service_role` key in `.env`. You can also change `DEMO_PASSWORD`.
4. In a terminal in this folder, run:

```bash
npm install
npm run seed:demo
```

Demo sign-in credentials (unless you changed `DEMO_PASSWORD`):

| Role | Email | Password |
|---|---|---|
| Admin | `admin@bloodbridge.demo` | `Demo@12345` |
| Requester | `demo.requester01@bloodbridge.demo` | `Demo@12345` |
| Donor | `demo.donor01@bloodbridge.demo` | `Demo@12345` |

All names, accounts, hospitals, contact numbers and histories created by the seed script are fictional. The script replaces demo requests, donation-history rows and notifications for its demo accounts when run again; it does not delete other users' accounts. It resets the demo accounts to the password configured in `DEMO_PASSWORD`.

## 6. Deploy

This is a static website; no build step is required.

### Netlify
1. Push the project folder to a private/public Git repository (do not commit `.env`).
2. In Netlify, choose **Add new site → Import an existing project** and select the repository.
3. Leave the build command empty and set the publish directory to `.` (project root).
4. Add the deployed domain to Supabase **Authentication → URL Configuration → Redirect URLs**.
5. Test signup, email verification, password reset and role redirects on the deployed domain.

### Vercel
1. Import the repository into Vercel.
2. Select **Other** as the framework preset; leave the build command empty and the output directory as `.`.
3. Deploy, then add the deployed domain to Supabase Auth redirect URLs.

The browser config file contains only the public anon/publishable key. This is expected for Supabase when RLS is correctly configured. The service-role key must remain private.

## 7. Demonstration test plan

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
