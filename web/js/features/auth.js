/* BloodBridge: Authentication: session profile, login, signup, password recovery and reset. */
import { supabase } from '../core/supabase.js';
import { $, fail, guardedSubmit, ready, toast } from '../core/ui.js';
import { showApp, showAuth } from '../core/views.js';
import { refreshData } from '../core/data.js';
import { groupOptions } from '../lib/format.js';
import { signupProblem } from '../lib/validation.js';
import { state } from '../core/state.js';
import { profileFromMetadata } from '../lib/profile.js';

/* ---- Authentication ---- */
/*
  Loads the logged-in user's profile.

  If the profile does not exist, it attempts to create it
  using the metadata saved during signup.
*/

/* Creates the profile row when the signup trigger did not (DEF-07). */
async function createMissingProfile(authUser) {
  const { data, error } = await supabase
    .from('profiles')
    .insert(profileFromMetadata(authUser))
    .select()
    .single();

  if (error) {
    throw new Error(
      'Your account exists, but its profile could not be created. ' +
      'Check your profiles table and Row Level Security policies. ' +
      error.message
    );
  }

  return data;
}

export async function loadSessionProfile(authUser) {
  if (!authUser || !ready()) return;

  try {
    const { data, error } = await supabase
      .from('profiles')
      .select('*')
      .eq('id', authUser.id)
      .maybeSingle();

    if (error) throw error;

    let profile = data;

    if (!profile) {
      profile = await createMissingProfile(authUser);
    }

    profile.email = authUser.email;

    if (!['donor', 'requester', 'admin'].includes(profile.role)) {
      throw new Error('Your account has an invalid user role.');
    }

    state.currentUser = profile;

    await refreshData();
    showApp();

  } catch (error) {
    fail(error, 'Unable to load your account profile.');
    console.error('Profile loading error:', error);
  }
}

/* ---- Login / Signup Forms ---- */
export function renderAuth(mode) {
  const card = $('#auth-card');

  if (mode === 'reset') {
    card.innerHTML = `
      <div class="eyebrow">SECURE YOUR ACCOUNT</div>
      <h2>Choose a new password.</h2>
      <form id="reset-form">
        <div class="field">
          <label>New password</label>
          <input name="password" type="password" minlength="8" required>
        </div>
        <div class="field">
          <label>Confirm password</label>
          <input name="confirm" type="password" minlength="8" required>
        </div>
        <div class="form-error" id="auth-error"></div>
        <button class="btn btn-primary auth-submit">Update password →</button>
      </form>`;

    $('#reset-form').addEventListener('submit', guardedSubmit(async event => {

      const form = new FormData(event.currentTarget);
      const password = String(form.get('password'));
      const confirm = String(form.get('confirm'));

      if (password !== confirm) {
        $('#auth-error').textContent = 'Passwords do not match.';
        return;
      }

      const { error } = await supabase.auth.updateUser({ password });

      if (error) {
        $('#auth-error').textContent = error.message;
      } else {
        toast('Password updated successfully.', 'success');
        await supabase.auth.signOut();
        state.currentUser = null;
        showAuth('login');
      }
    }));

    return;
  }

  if (mode === 'forgot') {
    card.innerHTML = `
      <div class="eyebrow">ACCOUNT RECOVERY</div>
      <h2>Reset your password.</h2>
      <p class="auth-subtitle">We'll send a recovery link to your registered email.</p>
      <form id="forgot-form">
        <div class="field">
          <label>Email address</label>
          <input name="email" type="email" required placeholder="you@example.com">
        </div>
        <div class="form-error" id="auth-error"></div>
        <button class="btn btn-primary auth-submit">Send recovery email →</button>
      </form>
      <div class="auth-switch">
        <button data-auth-mode="login">Back to login</button>
      </div>`;

    $('#forgot-form').addEventListener('submit', guardedSubmit(forgotPassword));
    return;
  }

  if (mode === 'login') {
    card.innerHTML = `
      <div class="eyebrow">WELCOME BACK</div>
      <h2>Good to see you.</h2>
      <p class="auth-subtitle">Log in to continue making meaningful connections.</p>
      <form id="login-form">
        <div class="field">
          <label>Email address</label>
          <input name="email" type="email" autocomplete="email" required placeholder="you@example.com">
        </div>
        <div class="field">
          <label>Password</label>
          <input name="password" type="password" autocomplete="current-password" required placeholder="Enter your password">
        </div>
        <div class="form-error" id="auth-error"></div>
        <button class="btn btn-primary auth-submit">Log in to Blood Bridge →</button>
      </form>
      <div class="auth-switch">
        <button data-auth-mode="forgot">Forgot password?</button>
      </div>
      <div class="auth-switch">
        New to Blood Bridge?
        <button data-auth-mode="signup">Create an account</button>
      </div>`;

    $('#login-form').addEventListener('submit', guardedSubmit(login));
    return;
  }

  card.innerHTML = `
    <div class="eyebrow">JOIN THE COMMUNITY</div>
    <h2>Create your account.</h2>
    <p class="auth-subtitle">Choose how you'd like to use Blood Bridge.</p>

    <div class="role-options">
      <button class="role-option ${state.selectedRole === 'donor' ? 'selected' : ''}" data-role-choice="donor">
        <i>♡</i><b>Become a donor</b>
        <span>Offer to help someone in need</span>
      </button>
      <button class="role-option ${state.selectedRole === 'requester' ? 'selected' : ''}" data-role-choice="requester">
        <i>✚</i><b>Request blood</b>
        <span>Find potential donor connections</span>
      </button>
    </div>

    <form id="signup-form">
      <div class="form-grid">
        <div class="field">
          <label>Full name *</label>
          <input name="name" required maxlength="80" placeholder="Your full name">
        </div>

        <div class="field">
          <label>Phone number *</label>
          <input name="phone" required type="tel" placeholder="+92 3XX XXXXXXX">
        </div>

        <div class="field">
          <label>Email address *</label>
          <input name="email" required type="email" placeholder="you@example.com">
        </div>

        <div class="field">
          <label>Password *</label>
          <input name="password" required type="password" minlength="8" placeholder="At least 8 characters">
        </div>

        <div class="field">
          <label>City *</label>
          <input name="city" required placeholder="e.g. Lahore">
        </div>

        <div class="field">
          <label>Area / locality</label>
          <input name="area" placeholder="e.g. Johar Town">
        </div>

        ${state.selectedRole === 'donor' ? `
          <div class="field">
            <label>Blood group *</label>
            <select name="bloodGroup" required>${groupOptions()}</select>
          </div>
          <div class="field">
            <label>Age *</label>
            <input name="age" type="number" min="18" max="65" required placeholder="18–65">
          </div>
        ` : `
          <div class="field full">
            <label>Relationship to patient</label>
            <select name="relationship">
              <option>Family member</option>
              <option>Friend</option>
              <option>Patient</option>
              <option>Other</option>
            </select>
          </div>
        `}
      </div>

      <label class="checkline">
        <input type="checkbox" name="consent" required>
        I agree to the platform terms and understand that donor eligibility and compatibility must be confirmed by healthcare professionals.
      </label>

      <div class="form-error" id="auth-error"></div>

      <button class="btn btn-primary auth-submit">
        Create ${state.selectedRole} account →
      </button>
    </form>

    <div class="auth-switch">
      Already registered?
      <button data-auth-mode="login">Log in</button>
    </div>`;

  $('#signup-form').addEventListener('submit', guardedSubmit(signup));
}

/* ---- Login ---- */
export async function login(event) {
  event.preventDefault();
  if (!ready()) return;

  const form = new FormData(event.currentTarget);

  const email = String(form.get('email')).trim().toLowerCase();
  const password = String(form.get('password'));

  const errorBox = $('#auth-error');

  const { data, error } = await supabase.auth.signInWithPassword({
    email,
    password
  });

  if (error) {
    errorBox.textContent = error.message;
    return;
  }

  await loadSessionProfile(data.user);

  if (state.currentUser) {
    toast('Welcome back.', 'success');
  }
}

/* ---- Signup ---- */
export async function signup(event) {
  event.preventDefault();
  if (!ready()) return;

  const form = new FormData(event.currentTarget);

  const name = String(form.get('name')).trim();
  const email = String(form.get('email')).trim().toLowerCase();
  const password = String(form.get('password'));
  const phone = String(form.get('phone')).trim();
  const city = String(form.get('city')).trim();
  const area = String(form.get('area') || '').trim();
  const age = Number(form.get('age') || 0);

  const errorBox = $('#auth-error');

  const problem = signupProblem({
    password,
    consent: Boolean(form.get('consent')),
    role: state.selectedRole,
    bloodGroup: String(form.get('bloodGroup') || ''),
    age
  });

  if (problem) {
    errorBox.textContent = problem;
    return;
  }

  /*
    IMPORTANT FIX:
    The metadata is now actually passed to Supabase.
  */

  const metadata = {
    full_name: name,
    phone,
    city,
    area,
    role: state.selectedRole,
    blood_group: String(form.get('bloodGroup') || ''),
    age: state.selectedRole === 'donor' ? age : null,
    relationship: String(form.get('relationship') || ''),
    verified: false,
    availability: false,
    consent: true
  };

  const { data, error } = await supabase.auth.signUp({
    email,
    password,
    options: {
      data: metadata,
      emailRedirectTo: window.location.origin + window.location.pathname
    }
  });

  if (error) {
    errorBox.textContent = /database error saving new user/i.test(error.message)
      ? 'Registration could not be completed. If you are registering as a donor, this phone number may already be registered.'
      : error.message;
    return;
  }

  if (data.session && data.user) {
    await loadSessionProfile(data.user);

    if (state.currentUser) {
      toast('Account created successfully!', 'success');
    }
  } else {
    errorBox.textContent =
      'Account created. Please verify your email, then log in.';

    toast('Verification email sent.', 'success');
  }
}

/* ---- Forgot Password ---- */
export async function forgotPassword(event) {
  event.preventDefault();
  if (!ready()) return;

  const email = String(
    new FormData(event.currentTarget).get('email')
  ).trim().toLowerCase();

  const { error } = await supabase.auth.resetPasswordForEmail(email, {
    redirectTo: window.location.origin + window.location.pathname
  });

  $('#auth-error').textContent = error
    ? error.message
    : 'If this email is registered, a recovery link has been sent.';
}
