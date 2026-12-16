// Set a new password for an existing Supabase Auth user (e.g. the BloodBridge administrator).
//
// LOCAL USE ONLY. Uses the service-role key from the repository-root .env file (never commit it).
// The password is typed at a hidden prompt, so it never appears in shell history or in this repository.
// It changes the user's password through the official Supabase Auth admin API; it does not change roles
// or bypass authentication.
//
// Usage (from the repository root):
//   node supabase/admin/set-user-password.mjs admin@example.com
import 'dotenv/config';
import { createClient } from '@supabase/supabase-js';
import readline from 'node:readline';

const MIN_LENGTH = 12;

function fail(message) {
  console.error(`Error: ${message}`);
  process.exit(1);
}

function promptHidden(question) {
  if (!process.stdin.isTTY) fail('run this script in an interactive terminal (password prompt is hidden).');
  return new Promise(resolve => {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: true });
    rl._writeToOutput = text => { if (text.includes(question)) process.stdout.write(text); };
    rl.question(question, answer => { rl.close(); process.stdout.write('\n'); resolve(answer); });
  });
}

export function passwordProblems(password) {
  const problems = [];
  if (password.length < MIN_LENGTH) problems.push(`at least ${MIN_LENGTH} characters`);
  if (!/[a-z]/.test(password)) problems.push('a lowercase letter');
  if (!/[A-Z]/.test(password)) problems.push('an uppercase letter');
  if (!/[0-9]/.test(password)) problems.push('a digit');
  if (!/[^A-Za-z0-9]/.test(password)) problems.push('a symbol');
  return problems;
}

async function findUserByEmail(admin, email) {
  for (let page = 1; page < 100; page += 1) {
    const { data, error } = await admin.auth.admin.listUsers({ page, perPage: 200 });
    if (error) throw error;
    const match = data.users.find(user => (user.email || '').toLowerCase() === email);
    if (match) return match;
    if (data.users.length < 200) return null;
  }
  return null;
}

async function main() {
  const email = (process.argv[2] || '').trim().toLowerCase();
  if (!email) fail('usage: node supabase/admin/set-user-password.mjs <email>');
  const url = process.env.SUPABASE_URL;
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !serviceKey) fail('set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the local .env file.');

  const admin = createClient(url, serviceKey, { auth: { autoRefreshToken: false, persistSession: false } });
  const user = await findUserByEmail(admin, email);
  if (!user) fail(`no Supabase Auth user with e-mail ${email}. Create it in Authentication > Users first.`);

  const password = await promptHidden('New password: ');
  const problems = passwordProblems(password);
  if (problems.length) fail(`password must contain ${problems.join(', ')}.`);
  if (password !== await promptHidden('Repeat password: ')) fail('passwords do not match.');

  const { error } = await admin.auth.admin.updateUserById(user.id, { password, email_confirm: true });
  if (error) throw error;

  const { data: profile } = await admin.from('profiles').select('role, verified').eq('id', user.id).maybeSingle();
  console.log(`Password updated for ${email}.`);
  console.log(profile
    ? `Profile role: ${profile.role}${profile.role === 'admin' ? '' : ' (not admin; see docs/ADMIN_ACCOUNT_RECOVERY.md step 4)'}`
    : 'Warning: no public.profiles row exists for this user; it will be created as a requester at first sign-in.');
}

// Run only when executed directly (the module can be imported by unit tests).
if (process.argv[1]?.endsWith('set-user-password.mjs')) {
  main().catch(error => fail(error.message || String(error)));
}
