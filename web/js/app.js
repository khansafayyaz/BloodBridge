
/* =========================================================
   BLOOD BRIDGE
   HTML + CSS + Vanilla JavaScript + Supabase
   Complete application script
========================================================= */

import { toCsv } from './lib/csv.js';

// supabase-js is self-hosted (web/js/vendor/supabase.js, version pinned by package-lock.json; DEF-13).
const { createClient } = window.supabase;

/* ================= CONFIGURATION ================= */

const CONFIG = {
  url: window.BLOOD_BRIDGE_SUPABASE_URL || '',
  anonKey: window.BLOOD_BRIDGE_SUPABASE_ANON_KEY || ''
};

const supabase = CONFIG.url && CONFIG.anonKey
  ? createClient(CONFIG.url, CONFIG.anonKey)
  : null;

const bloodGroups = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

let currentUser = null;
let activePage = 'dashboard';
let selectedRole = 'donor';

let cache = {
  profiles: [],
  directory: [],
  requests: [],
  publicRequests: [],
  responses: [],
  donations: [],
  notifications: [],
  contacts: [],
  donationStatus: null,
  settings: {}
};

let publicStats = {
  donor_count: 0,
  request_count: 0,
  fulfilled_count: 0
};

/* ================= HELPERS ================= */

const esc = (value = '') =>
  String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[char]);

const initials = (name = 'User') =>
  name.trim().split(/\s+/).slice(0, 2)
    .map(part => part[0]).join('').toUpperCase();

const today = () => {
  const date = new Date();
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
};

const dateLabel = value => value
  ? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric'
    })
  : 'Not specified';

const roleLabel = role =>
  role === 'admin' ? 'Administrator' :
  role === 'donor' ? 'Blood donor' : 'Requester';

const groupOptions = selected =>
  `<option value="">Select blood group</option>
   ${bloodGroups.map(group =>
     `<option value="${group}" ${selected === group ? 'selected' : ''}>${group}</option>`
   ).join('')}`;

const isConfigured = () => !!supabase;

function toast(message, type = '') {
  const region = $('#toast-region');
  if (!region) {
    console.log(message);
    return;
  }

  const element = document.createElement('div');
  element.className = `toast ${type}`;
  element.textContent = message;
  region.append(element);

  setTimeout(() => element.remove(), 3600);
}

function fail(error, fallback = 'Something went wrong. Please try again.') {
  console.error(error);
  toast(error?.message || fallback, 'error');
}

/*
  Runs a user action with in-flight protection (DEF-16) and error reporting (DEF-08).
  The triggering control (or every button of a form) is disabled until the action settles.
*/
async function runAction(trigger, action, fallback) {
  const controls = !trigger ? [] :
    trigger.tagName === 'FORM' ? [...trigger.querySelectorAll('button')] : [trigger];

  if (controls.some(control => control.dataset.busy === 'true')) return undefined;

  const previous = controls.map(control => control.disabled);
  controls.forEach(control => {
    control.dataset.busy = 'true';
    control.disabled = true;
    control.setAttribute('aria-busy', 'true');
  });

  try {
    return await action();
  } catch (error) {
    fail(error, fallback);
    return undefined;
  } finally {
    controls.forEach((control, index) => {
      delete control.dataset.busy;
      control.disabled = previous[index];
      control.removeAttribute('aria-busy');
    });
  }
}

// Wraps a submit handler so the form cannot be submitted twice and failures are reported.
const guardedSubmit = handler => event => {
  event.preventDefault();
  return runAction(event.currentTarget, () => handler(event));
};

function ready() {
  if (!isConfigured()) {
    toast('Please configure Supabase in config.js first.', 'error');
    return false;
  }
  return true;
}

/* ================= VIEW MANAGEMENT ================= */

function setView(view) {
  $('#public-view').classList.toggle('hidden', view !== 'public');
  $('#auth-view').classList.toggle('hidden', view !== 'auth');
  $('#app-view').classList.toggle('hidden', view !== 'app');
  $('.site-footer').classList.toggle('hidden', view !== 'public');

  window.scrollTo(0, 0);
}

function showPublic() {
  setView('public');
  updatePublicStats();
  renderPublicRequests();
}

function showAuth(mode = 'login', role = 'donor') {
  selectedRole = role;
  setView('auth');
  renderAuth(mode);
}

function showApp() {
  setView('app');

  $('#user-name').textContent = currentUser.full_name;
  $('#user-role').textContent = roleLabel(currentUser.role);
  $('#user-avatar').textContent = initials(currentUser.full_name);

  $('#today-date').textContent = new Date().toLocaleDateString(
    undefined,
    { weekday: 'short', month: 'short', day: 'numeric' }
  );

  renderSidebar();
  renderPage('dashboard');
}

/* ================= AUTHENTICATION ================= */

/*
  Loads the logged-in user's profile.

  If the profile does not exist, it attempts to create it
  using the metadata saved during signup.
*/

async function loadSessionProfile(authUser) {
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
      const metadata = authUser.user_metadata || {};

      profile = {
        id: authUser.id,
        full_name: metadata.full_name || metadata.name || authUser.email?.split('@')[0] || 'User',
        phone: metadata.phone || '',
        city: metadata.city || '',
        area: metadata.area || '',
        // Never send '' for constrained columns, and never let client metadata request an elevated role (DEF-07).
        role: metadata.role === 'donor' ? 'donor' : 'requester',
        blood_group: metadata.role === 'donor' && metadata.blood_group ? metadata.blood_group : null,
        age: Number(metadata.age) || null,
        relationship: metadata.relationship || '',
        verified: false,
        availability: false
      };

      const { data: inserted, error: insertError } = await supabase
        .from('profiles')
        .insert(profile)
        .select()
        .single();

      if (insertError) {
        throw new Error(
          'Your account exists, but its profile could not be created. ' +
          'Check your profiles table and Row Level Security policies. ' +
          insertError.message
        );
      }

      profile = inserted;
    }

    profile.email = authUser.email;

    if (!['donor', 'requester', 'admin'].includes(profile.role)) {
      throw new Error('Your account has an invalid user role.');
    }

    currentUser = profile;

    await refreshData();
    showApp();

  } catch (error) {
    fail(error, 'Unable to load your account profile.');
    console.error('Profile loading error:', error);
  }
}

/* ================= DATABASE DATA ================= */

async function refreshData() {
  if (!currentUser) return;

  const requestLoad = currentUser.role === 'donor'
    ? supabase.rpc('get_donor_requests')
    : supabase.from('blood_requests')
        .select('*')
        .order('created_at', { ascending: false });

  const [
    profiles,
    directory,
    requests,
    responses,
    donations,
    notifications
  ] = await Promise.all([
    supabase.from('profiles').select('*'),
    supabase.rpc('get_donor_directory'),
    requestLoad,
    supabase.from('request_responses').select('*'),
    supabase.from('donation_history')
      .select('*')
      .order('donation_date', { ascending: false }),
    supabase.from('notifications')
      .select('*')
      .order('created_at', { ascending: false })
  ]);

  for (const result of [
    profiles, directory, requests,
    responses, donations, notifications
  ]) {
    if (result.error) throw result.error;
  }

  const email = currentUser.email;

  cache = {
    profiles: profiles.data || [],
    directory: directory.data || [],
    requests: requests.data || [],
    publicRequests: cache.publicRequests || [],
    responses: responses.data || [],
    donations: donations.data || [],
    notifications: notifications.data || [],
    contacts: []
  };

  currentUser = cache.profiles.find(
    profile => profile.id === currentUser.id
  ) || currentUser;

  currentUser.email = email;

  const stats = await supabase.rpc('public_stats');

  if (!stats.error && stats.data?.[0]) {
    publicStats = stats.data[0];
  }

  cache.donationStatus = null;
  cache.settings = {};

  if (currentUser.role === 'donor') {
    const status = await supabase.rpc('my_donation_status');
    if (status.error) throw status.error;
    cache.donationStatus = status.data?.[0] || null;
  }

  if (currentUser.role === 'admin') {
    const settings = await supabase.from('app_settings').select('*');
    if (settings.error) throw settings.error;
    cache.settings = Object.fromEntries((settings.data || []).map(row => [row.key, row.value]));
  }

  if (currentUser.role === 'requester') {
    const ownRequests = cache.requests.filter(
      request => request.requester_id === currentUser.id
    );

    const results = await Promise.all(
      ownRequests.map(request =>
        supabase.rpc('get_request_donor_contacts', {
          p_request_id: request.id
        })
      )
    );

    cache.contacts = results.flatMap(result =>
      result.error ? [] : (result.data || [])
    );
  }

  updatePublicStats();
  renderPublicRequests();
}

async function loadPublicData() {
  if (!supabase) return;

  const [stats, requests] = await Promise.all([
    supabase.rpc('public_stats'),
    supabase.rpc('get_public_requests')
  ]);

  if (!stats.error && stats.data?.[0]) {
    publicStats = stats.data[0];
  }

  if (!requests.error) {
    cache.publicRequests = requests.data || [];
  }

  updatePublicStats();
  renderPublicRequests();
}

function profileById(id) {
  return cache.profiles.find(profile => profile.id === id)
    || cache.directory.find(profile => profile.id === id);
}

function responsesFor(requestId) {
  return cache.responses.filter(
    response => response.request_id === requestId
  );
}

function notificationsForMe() {
  return cache.notifications.filter(
    notification => notification.user_id === currentUser?.id
  );
}

async function addNotification(userId, title, message) {
  if (!userId) return;

  const { error } = await supabase
    .from('notifications')
    .insert({ user_id: userId, title, message });

  if (error) console.warn('Notification:', error.message);
}

/* ================= PUBLIC HOMEPAGE ================= */

function updatePublicStats() {
  $('#stat-donors').textContent =
    Number(publicStats.donor_count || 0).toLocaleString();

  $('#stat-requests').textContent =
    Number(publicStats.request_count || 0).toLocaleString();

  $('#stat-fulfilled').textContent =
    Number(publicStats.fulfilled_count || 0).toLocaleString();

  $('#public-blood-groups').innerHTML = bloodGroups.map(group =>
    `<button class="blood-type" data-public-group="${group}">
      <span class="blood-symbol">${group}</span>
      <span class="blood-caption">BLOOD GROUP</span>
    </button>`
  ).join('');
}

function renderPublicRequests() {
  const list = cache.publicRequests
    .filter(request => request.status !== 'cancelled')
    .slice(0, 3);

  $('#public-requests').innerHTML = list.length
    ? list.map(request => `
      <article class="urgent-card">
        <div class="urgent-card-top">
          <span class="group-pill">${esc(request.blood_group)}</span>
          <span class="urgent-tag">${esc(request.urgency)} priority</span>
        </div>
        <h3>${esc(request.hospital)}</h3>
        <div class="urgent-meta">
          <span>⌖ ${esc(request.city)}</span>
          <span>▣ ${request.units} unit(s)</span>
        </div>
        <div class="urgent-card-foot">
          <span>Needed by ${dateLabel(request.needed_by)}</span>
          <button class="text-link" data-open="signup" data-role="donor">
            Help with this ↗
          </button>
        </div>
      </article>
    `).join('')
    : '<div class="empty-state">No public requests yet. Sign in to create the first request.</div>';
}

/* ================= LOGIN / SIGNUP FORMS ================= */

function renderAuth(mode) {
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
        currentUser = null;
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
      <button class="role-option ${selectedRole === 'donor' ? 'selected' : ''}" data-role-choice="donor">
        <i>♡</i><b>Become a donor</b>
        <span>Offer to help someone in need</span>
      </button>
      <button class="role-option ${selectedRole === 'requester' ? 'selected' : ''}" data-role-choice="requester">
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

        ${selectedRole === 'donor' ? `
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
        Create ${selectedRole} account →
      </button>
    </form>

    <div class="auth-switch">
      Already registered?
      <button data-auth-mode="login">Log in</button>
    </div>`;

  $('#signup-form').addEventListener('submit', guardedSubmit(signup));
}

/* ================= LOGIN ================= */

async function login(event) {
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

  if (currentUser) {
    toast('Welcome back.', 'success');
  }
}

/* ================= SIGNUP ================= */

async function signup(event) {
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

  if (password.length < 8) {
    errorBox.textContent = 'Password must contain at least 8 characters.';
    return;
  }

  if (!form.get('consent')) {
    errorBox.textContent = 'Please accept the platform terms.';
    return;
  }

  if (selectedRole === 'donor' &&
      (!form.get('bloodGroup') || age < 18 || age > 65)) {
    errorBox.textContent = 'Donors must enter an age from 18 to 65 and select a blood group.';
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
    role: selectedRole,
    blood_group: String(form.get('bloodGroup') || ''),
    age: selectedRole === 'donor' ? age : null,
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

    if (currentUser) {
      toast('Account created successfully!', 'success');
    }
  } else {
    errorBox.textContent =
      'Account created. Please verify your email, then log in.';

    toast('Verification email sent.', 'success');
  }
}

/* ================= FORGOT PASSWORD ================= */

async function forgotPassword(event) {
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

/* ================= SIDEBAR ================= */

function renderSidebar() {
  const menus = {
    donor: [
      ['dashboard', '▦', 'Dashboard'],
      ['profile', '♙', 'My profile'],
      ['requests', '✚', 'Blood requests'],
      ['history', '◷', 'Donation history'],
      ['notifications', '♧', 'Notifications']
    ],

    requester: [
      ['dashboard', '▦', 'Dashboard'],
      ['find', '⌕', 'Find donors'],
      ['create', '＋', 'Create request'],
      ['myrequests', '▤', 'My requests'],
      ['notifications', '♧', 'Notifications'],
      ['profile', '♙', 'My profile']
    ],

    admin: [
      ['dashboard', '▦', 'Overview'],
      ['users', '♙', 'User management'],
      ['requests', '✚', 'Request management'],
      ['analytics', '▥', 'Analytics'],
      ['notifications', '♧', 'Notifications']
    ]
  };

  $('#side-nav').innerHTML =
    (menus[currentUser.role] || menus.requester)
      .map(([key, icon, label]) => `
        <button data-page="${key}" class="${activePage === key ? 'active' : ''}">
          <span>${icon}</span>${label}
        </button>
      `).join('');

  const unread = notificationsForMe().some(
    notification => !notification.is_read
  );

  $('#notification-count').style.display = unread ? 'block' : 'none';
}

/* ================= PAGE HELPERS ================= */

const pageIntro = (key, title, description, action = '') => `
  <div class="page-intro">
    <div>
      <div class="eyebrow">${key}</div>
      <h1>${title}</h1>
      <p>${description}</p>
    </div>
    ${action}
  </div>`;

const metric = (label, value, icon, footer = '') => `
  <div class="metric-card">
    <div class="metric-top">
      <span>${label}</span><span class="metric-icon">${icon}</span>
    </div>
    <div class="metric-value">${value}</div>
    <div class="metric-foot">${footer}</div>
  </div>`;

const panel = (title, body, extra = '') => `
  <section class="panel">
    <div class="panel-heading">
      <h3>${title}</h3>${extra}
    </div>
    ${body}
  </section>`;

const badge = status => `
  <span class="status ${esc(status)}">
    ${esc(String(status || 'pending').replace(/^./, char => char.toUpperCase()))}
  </span>`;

/* ================= PAGE RENDERING ================= */

function renderPage(page) {
  const allowed = {
    donor: ['dashboard', 'profile', 'requests', 'history', 'notifications'],
    requester: ['dashboard', 'profile', 'find', 'create', 'myrequests', 'notifications'],
    admin: ['dashboard', 'users', 'requests', 'analytics', 'notifications']
  };

  if (!allowed[currentUser.role]?.includes(page)) {
    page = 'dashboard';
  }

  activePage = page;
  renderSidebar();

  const pageNames = {
    dashboard: 'Dashboard',
    profile: 'My profile',
    requests: currentUser.role === 'admin' ? 'Request management' : 'Blood requests',
    history: 'Donation history',
    find: 'Find donors',
    create: 'Create request',
    myrequests: 'My requests',
    notifications: 'Notifications',
    users: 'User management',
    analytics: 'Analytics'
  };

  $('#page-name').textContent = pageNames[page] || 'Dashboard';

  const pages = {
    dashboard: renderDashboard,
    profile: renderProfile,
    requests: currentUser.role === 'admin'
      ? renderAdminRequests
      : renderDonorRequests,
    history: renderHistory,
    find: renderFind,
    create: renderCreate,
    myrequests: renderMyRequests,
    notifications: renderNotifications,
    users: renderUsers,
    analytics: renderAnalytics
  };

  $('#app-content').innerHTML =
    (pages[page] || renderDashboard)();

  bindPageEvents();
}

/* ================= REQUEST TABLE ================= */

function requestTable(items, donorActions = false) {
  if (!items.length) {
    return '<div class="empty-state">Nothing to show yet.</div>';
  }

  return `
    <div class="data-table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>BLOOD GROUP</th>
            <th>LOCATION / HOSPITAL</th>
            <th>UNITS</th>
            <th>STATUS</th>
            ${donorActions ? '<th>ACTION</th>' : ''}
          </tr>
        </thead>
        <tbody>
          ${items.map(request => `
            <tr>
              <td class="table-strong">${esc(request.blood_group)}</td>
              <td>
                ${esc(request.city)}<br>
                <span>${esc(request.hospital)}</span>
              </td>
              <td>${request.units}</td>
              <td>${badge(request.status)}</td>
              ${donorActions ? `
                <td>
                  ${responsesFor(request.id).some(
                    response => response.donor_id === currentUser.id
                  )
                    ? '<span class="status accepted">Responded</span>'
                    : `<button class="mini-btn primary" data-accept="${esc(request.id)}">Respond</button>`
                  }
                </td>
              ` : ''}
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>`;
}

/* ================= DASHBOARD ================= */

function renderDashboard() {
  if (currentUser.role === 'donor') {
    const incoming = cache.requests.filter(request =>
      ['pending', 'contacted'].includes(request.status) &&
      request.blood_group === currentUser.blood_group &&
      (
        request.city.toLowerCase() ===
        (currentUser.city || '').toLowerCase() ||
        request.target_donor_id === currentUser.id
      ) &&
      (!request.target_donor_id ||
        request.target_donor_id === currentUser.id)
    );

    const mine = cache.responses.filter(
      response => response.donor_id === currentUser.id
    );

    return pageIntro(
      'YOUR DONOR SPACE',
      `Hello, ${esc(currentUser.full_name.split(' ')[0])}.`,
      'Your willingness to help can make a meaningful difference.'
    ) + `
      <div class="notice">
        ${currentUser.verified
          ? 'Your profile has been reviewed by an administrator.'
          : 'Your profile is awaiting admin review.'}
        This is not medical clearance.
      </div>
      ${accountNotices()}

      <div class="dash-grid">
        ${metric('Your blood group', esc(currentUser.blood_group), '♥', 'Your registered blood group')}
        ${metric('Matching requests', incoming.length, '✚', 'Same group and city')}
        ${metric('Responses sent', mine.length, '✓', 'Potential donor connections')}
        ${metric('Availability', currentUser.availability ? 'On' : 'Off', '◉',
          currentUser.availability ? 'Visible in donor search' : 'Hidden from search')}
      </div>

      <div class="content-grid">
        ${panel(
          'Requests near your area',
          requestTable(incoming.slice(0, 5), true),
          '<button data-page="requests">View all →</button>'
        )}

        ${panel(
          'Your availability',
          `
            <p class="panel-desc">Control whether requesters can discover your donor profile.</p>
            <div class="toggle-row">
              <span>Show me as available</span>
              <input class="switch" type="checkbox" id="availability-toggle"
                ${currentUser.availability ? 'checked' : ''}>
            </div>
            <p class="panel-desc">Availability is not a guarantee of medical eligibility.</p>
          `
        )}
      </div>`;
  }

  if (currentUser.role === 'requester') {
    const mine = cache.requests.filter(
      request => request.requester_id === currentUser.id
    );

    const open = mine.filter(
      request => !['fulfilled', 'cancelled'].includes(request.status)
    );

    return pageIntro(
      'YOUR REQUEST SPACE',
      `Welcome, ${esc(currentUser.full_name.split(' ')[0])}.`,
      'Keep your blood requests organised and follow responses from potential donors.',
      '<button class="btn btn-primary" data-page="create">＋ New request</button>'
    ) + accountNotices() + `
      <div class="dash-grid">
        ${metric('Your requests', mine.length, '▤', 'Total requests created')}
        ${metric('Open requests', open.length, '◷', 'Awaiting an outcome')}
        ${metric('Fulfilled', mine.filter(r => r.status === 'fulfilled').length, '✓', 'Marked fulfilled')}
        ${metric('Donor responses',
          mine.reduce((number, request) =>
            number + responsesFor(request.id).length, 0),
          '♡', 'Potential donor connections')}
      </div>

      <div class="content-grid">
        ${panel(
          'Recent requests',
          requestTable(mine.slice(0, 5)),
          '<button data-page="myrequests">View all →</button>'
        )}

        ${panel(
          'Quick actions',
          `
            <div class="value-list">
              <button class="mini-btn primary" data-page="find">⌕ &nbsp; Find donors</button>
              <button class="mini-btn" data-page="create">＋ &nbsp; Create a request</button>
              <button class="mini-btn" data-page="profile">♙ &nbsp; Update profile</button>
            </div>
            <p class="panel-desc">Share only necessary information.</p>
          `
        )}
      </div>`;
  }

  const donors = cache.profiles.filter(
    profile => profile.role === 'donor'
  );

  const pending = donors.filter(profile => !profile.verified);

  return pageIntro(
    'ADMINISTRATION',
    'Platform overview.',
    'Monitor the Blood Bridge demonstration platform and manage community activity.'
  ) + `
    <div class="dash-grid">
      ${metric('Registered users', cache.profiles.length, '♙', 'All member accounts')}
      ${metric('Donors', donors.length, '♡', 'Registered donor accounts')}
      ${metric('Blood requests', cache.requests.length, '✚', 'Total requests submitted')}
      ${metric('Awaiting review', pending.length, '◷', 'Donor profiles awaiting review')}
    </div>

    <div class="content-grid">
      ${panel(
        'Recent blood requests',
        requestTable(cache.requests.slice(0, 6)),
        '<button data-page="requests">Manage →</button>'
      )}

      ${panel(
        'Verification queue',
        `
          <p class="panel-desc">Verification is an admin review flag, not medical clearance.</p>
          ${pending.slice(0, 5).map(profile => `
            <div class="toggle-row">
              <span>
                <b>${esc(profile.full_name)}</b><br>
                ${esc(profile.blood_group)} · ${esc(profile.city)}
              </span>
              <button class="mini-btn primary" data-verify="${esc(profile.id)}">Verify</button>
            </div>
          `).join('') || '<p class="panel-desc">No donor profiles waiting for review.</p>'}
        `
      )}
    </div>`;
}

/* ================= ACCOUNT NOTICES ================= */

function accountNotices() {
  const notices = [];
  if (currentUser.account_disabled) {
    notices.push('Your account has been disabled by an administrator. Contact the platform administrator for help.');
  }
  if (currentUser.role === 'donor' && currentUser.is_active === false) {
    notices.push('Your donor profile is deactivated, so requesters cannot find you. Reactivate it from My profile.');
  }
  const status = cache.donationStatus;
  if (currentUser.role === 'donor' && status?.within_interval) {
    notices.push(`Your last recorded donation was on ${dateLabel(status.last_donation_date)}. ` +
      `This platform uses a preliminary ${Number(status.interval_days)}-day interval, so you are hidden from donor ` +
      `search and matching until ${dateLabel(status.next_eligible_date)}. This is not a medical eligibility decision.`);
  }
  return notices.map(text => `<div class="notice warning" data-account-notice>${esc(text)}</div>`).join('');
}

/* ================= DONOR REQUESTS ================= */

function renderDonorRequests() {
  const list = cache.requests.filter(request =>
    ['pending', 'contacted'].includes(request.status) &&
    request.blood_group === currentUser.blood_group &&
    (
      request.city.toLowerCase() ===
      (currentUser.city || '').toLowerCase() ||
      request.target_donor_id === currentUser.id
    ) &&
    (!request.target_donor_id ||
      request.target_donor_id === currentUser.id)
  );

  return pageIntro(
    'DONOR REQUESTS',
    'Requests that may match you.',
    'Showing open requests with your registered blood group and city.'
  ) + `
    <div class="notice warning">
      A search match is not a clinical compatibility decision.
    </div>
    ${requestTable(list, true)}`;
}

/* ================= FIND DONORS ================= */

function renderFind() {
  return pageIntro(
    'DONOR DIRECTORY',
    'Find a donor connection.',
    'Search reviewed donor profiles by blood group and location.'
  ) + `
    <div class="toolbar">
      <select id="filter-group" class="search-input">${groupOptions()}</select>
      <input id="filter-city" class="search-input" placeholder="City">
      <input id="filter-area" class="search-input" placeholder="Area">
      <select id="filter-availability" class="search-input">
        <option value="available">Available only</option>
        <option value="all">All donors</option>
      </select>
    </div>
    <div id="donor-results" class="request-cards"></div>`;
}

function renderDonorResults() {
  const group = $('#filter-group')?.value || '';
  const city = ($('#filter-city')?.value || '').toLowerCase().trim();
  const area = ($('#filter-area')?.value || '').toLowerCase().trim();
  const availability = $('#filter-availability')?.value || 'available';

  let list = cache.directory.filter(profile =>
    profile.verified && profile.id !== currentUser.id
  );

  if (group) {
    list = list.filter(profile => profile.blood_group === group);
  }

  if (city) {
    list = list.filter(profile =>
      (profile.city || '').toLowerCase().includes(city)
    );
  }

  if (area) {
    list = list.filter(profile =>
      (profile.area || '').toLowerCase().includes(area)
    );
  }

  if (availability === 'available') {
    list = list.filter(profile => profile.availability);
  }

  $('#donor-results').innerHTML = list.length
    ? list.map(profile => `
      <article class="request-card">
        <div class="urgent-card-top">
          <span class="group-pill">${esc(profile.blood_group)}</span>
          ${profile.availability
            ? '<span class="status verified">Available</span>'
            : '<span class="status">Unavailable</span>'}
        </div>
        <h3>${esc(profile.full_name)}</h3>
        <p>⌖ ${esc(profile.area ? profile.area + ', ' : '')}${esc(profile.city)} · Reviewed profile</p>
        <div class="card-bottom">
          <span class="panel-desc">Potential donor connection</span>
          ${openDirectRequestTo(profile.id)
            ? '<span class="status accepted">Request sent</span>'
            : `<button class="mini-btn primary" data-contact="${esc(profile.id)}"
                ${!profile.availability ? 'disabled' : ''}>
                Send request
              </button>`}
        </div>
      </article>
    `).join('')
    : '<div class="empty-state">No matching reviewed donors found. Try changing the filters.</div>';
}

/* ================= CREATE REQUEST ================= */

function renderCreate() {
  return pageIntro(
    'NEW BLOOD REQUEST',
    'Tell us what is needed.',
    'Add only the details required to coordinate a potential donor connection.'
  ) + `
    <div class="panel">
      <form id="request-form">
        <div class="form-grid">

          <div class="field">
            <label>Blood group *</label>
            <select name="blood_group" required>${groupOptions()}</select>
          </div>

          <div class="field">
            <label>Units required *</label>
            <input name="units" type="number" min="1" max="10" value="1" required>
          </div>

          <div class="field">
            <label>City *</label>
            <input name="city" value="${esc(currentUser.city)}" required>
          </div>

          <div class="field">
            <label>Area / locality</label>
            <input name="area" value="${esc(currentUser.area || '')}">
          </div>

          <div class="field">
            <label>Hospital / facility *</label>
            <input name="hospital" maxlength="120" required placeholder="Hospital or blood bank">
          </div>

          <div class="field">
            <label>Needed by *</label>
            <input name="needed_by" type="date" min="${today()}" required>
          </div>

          <div class="field">
            <label>Urgency *</label>
            <select name="urgency">
              <option>Normal</option>
              <option>Urgent</option>
              <option>Critical</option>
            </select>
          </div>

          <div class="field">
            <label>Contact number *</label>
            <input name="contact" value="${esc(currentUser.phone)}" required>
          </div>

          <div class="field full">
            <label>Additional note (optional)</label>
            <textarea name="note" rows="3" maxlength="400"
              placeholder="Avoid patient names, ID numbers or sensitive medical details."></textarea>
          </div>

        </div>

        <label class="checkline">
          <input type="checkbox" name="public_visible">
          Show a privacy-safe summary on the public homepage
        </label>

        <div class="notice warning">
          Contact a qualified healthcare facility directly for clinical advice.
        </div>

        <button class="btn btn-primary" type="submit">
          Submit blood request →
        </button>
      </form>
    </div>`;
}

/* ================= MY REQUESTS ================= */

function renderMyRequests() {
  const list = cache.requests.filter(
    request => request.requester_id === currentUser.id
  );

  return pageIntro(
    'REQUEST TRACKING',
    'Your blood requests.',
    'Review donor responses and update request status when confirmed.',
    '<button class="btn btn-primary" data-page="create">＋ New request</button>'
  ) + requestTable(list) + `
    <div class="request-cards" style="margin-top:16px">
      ${list.map(request => `
        <article class="request-card">
          <div class="urgent-card-top">
            <span class="group-pill">${esc(request.blood_group)}</span>
            ${badge(request.status)}
          </div>

          <h3>${esc(request.hospital)}</h3>

          <p>
            ⌖ ${esc(request.city)} · ${request.units} unit(s) ·
            Needed ${dateLabel(request.needed_by)}
          </p>

          <div class="card-bottom">
            <span class="panel-desc">
              ${responsesFor(request.id).length} donor response(s)
            </span>

            ${!['fulfilled', 'cancelled'].includes(request.status) ? `
              <button class="mini-btn primary" data-fulfill="${esc(request.id)}">
                Mark fulfilled
              </button>
              <button class="mini-btn danger" data-cancel="${esc(request.id)}">
                Cancel
              </button>
            ` : ''}
          </div>

          ${cache.contacts.filter(
            contact => contact.request_id === request.id
          ).map(contact => `
            <div class="notice">
              <b>Donor responded: ${esc(contact.donor_name)}</b><br>
              ${esc(contact.donor_city)} · ${esc(contact.donor_blood_group)}<br>
              Contact: ${esc(contact.donor_phone || 'Not provided')}
            </div>
          `).join('')}
        </article>
      `).join('')}
    </div>`;
}

/* ================= DONATION HISTORY ================= */

function renderHistory() {
  const list = cache.donations.filter(
    donation => donation.donor_id === currentUser.id
  );

  return pageIntro(
    'YOUR CONTRIBUTION',
    'Donation history.',
    'Only add a record after a donation has been confirmed by the healthcare facility.'
  ) + `
    <div class="panel">
      <div class="panel-heading">
        <h3>Confirmed donation records</h3>
        <button data-add-donation>＋ Add record</button>
      </div>

      ${list.length ? `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>DATE</th><th>FACILITY</th><th>NOTE</th></tr>
            </thead>
            <tbody>
              ${list.map(donation => `
                <tr>
                  <td>${dateLabel(donation.donation_date)}</td>
                  <td>${esc(donation.facility)}</td>
                  <td>${esc(donation.note || '—')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      ` : '<div class="empty-state">No donation records yet.</div>'}
    </div>`;
}

/* ================= PROFILE ================= */

function renderProfile() {
  return pageIntro(
    'ACCOUNT DETAILS',
    'Your profile.',
    'Keep your contact and location details up to date.'
  ) + `
    <div class="profile-layout">

      <section class="panel profile-summary">
        <div class="profile-big-avatar">${initials(currentUser.full_name)}</div>
        <h3>${esc(currentUser.full_name)}</h3>

        <p>
          ${roleLabel(currentUser.role)} account ·
          ${currentUser.verified ? 'Reviewed' : 'Awaiting review'}
        </p>

        <div class="profile-detail">
          <div>
            <span>EMAIL</span>
            <b>${esc(currentUser.email || 'Managed by Supabase Auth')}</b>
          </div>
          <div>
            <span>PHONE</span>
            <b>${esc(currentUser.phone)}</b>
          </div>
          <div>
            <span>CITY</span>
            <b>${esc(currentUser.city)}</b>
          </div>
          <div>
            <span>BLOOD GROUP</span>
            <b>${esc(currentUser.blood_group || 'Not applicable')}</b>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-heading"><h3>Edit profile</h3></div>

        <form id="profile-form">
          <div class="field">
            <label>Full name</label>
            <input name="full_name" value="${esc(currentUser.full_name)}" required maxlength="80">
          </div>

          <div class="field">
            <label>Phone</label>
            <input name="phone" value="${esc(currentUser.phone)}" required>
          </div>

          <div class="form-grid">
            <div class="field">
              <label>City</label>
              <input name="city" value="${esc(currentUser.city)}" required>
            </div>

            <div class="field">
              <label>Area</label>
              <input name="area" value="${esc(currentUser.area || '')}">
            </div>
          </div>

          ${currentUser.role === 'donor' ? `
            <div class="field">
              <label>Blood group</label>
              <select name="blood_group">
                ${groupOptions(currentUser.blood_group)}
              </select>
            </div>
            <label class="checkline">
              <input type="checkbox" name="is_active" ${currentUser.is_active === false ? '' : 'checked'}>
              Keep my donor profile active (visible to requesters and matching)
            </label>
          ` : ''}

          <button class="btn btn-primary">Save changes</button>
        </form>
      </section>
    </div>`;
}

/* ================= NOTIFICATIONS ================= */

function renderNotifications() {
  const list = notificationsForMe();

  return pageIntro(
    'STAY IN THE LOOP',
    'Notifications.',
    'Updates about your account and blood requests.'
  ) + `
    <div class="panel">
      ${list.length
        ? list.map(notification => `
          <div class="toggle-row">
            <span>
              <b>${esc(notification.title)}</b><br>
              ${esc(notification.message)}<br>
              <small>${new Date(notification.created_at).toLocaleString()}</small>
            </span>

            ${notification.is_read
              ? '<span class="status">Read</span>'
              : `<button class="mini-btn" data-read="${esc(notification.id)}">Mark read</button>`
            }
          </div>
        `).join('')
        : '<div class="empty-state">You are all caught up.</div>'}
    </div>`;
}

/* ================= ADMIN USERS ================= */

function renderUsers() {
  return pageIntro(
    'COMMUNITY ADMIN',
    'User management.',
    'Search members and review donor profiles.'
  ) + `
    <div class="panel">
      <div class="toolbar">
        <input class="search-input" id="user-search" placeholder="Search name or city">
        <select class="search-input" id="user-role-filter">
          <option value="all">All roles</option>
          <option value="donor">Donors</option>
          <option value="requester">Requesters</option>
        </select>
      </div>
      <div id="user-table"></div>
    </div>`;
}

function renderUserTable() {
  let list = [...cache.profiles];

  const query = ($('#user-search')?.value || '').toLowerCase();
  const role = $('#user-role-filter')?.value || 'all';

  if (role !== 'all') {
    list = list.filter(profile => profile.role === role);
  }

  if (query) {
    list = list.filter(profile =>
      `${profile.full_name} ${profile.city}`.toLowerCase().includes(query)
    );
  }

  $('#user-table').innerHTML = `
    <div class="data-table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>NAME</th><th>ROLE</th><th>GROUP</th>
            <th>LOCATION</th><th>STATUS</th><th>ACTION</th>
          </tr>
        </thead>
        <tbody>
          ${list.map(profile => `
            <tr>
              <td class="table-strong">${esc(profile.full_name)}</td>
              <td>${esc(profile.role)}</td>
              <td>${esc(profile.blood_group || '—')}</td>
              <td>${esc(profile.city)}</td>
              <td>${profile.account_disabled ? badge('disabled') : badge(profile.verified ? 'verified' : 'pending')}</td>
              <td>
                <div class="inline-actions">
                  ${profile.role === 'donor' && !profile.verified
                    ? `<button class="mini-btn primary" data-verify="${esc(profile.id)}">Verify</button>`
                    : ''}
                  ${profile.id === currentUser.id ? '' : `
                    <button class="mini-btn ${profile.account_disabled ? '' : 'danger'}"
                      data-toggle-disabled="${esc(profile.id)}"
                      data-disabled="${profile.account_disabled ? 'false' : 'true'}">
                      ${profile.account_disabled ? 'Enable' : 'Disable'}
                    </button>`}
                </div>
              </td>
            </tr>
          `).join('') ||
          '<tr><td colspan="6" class="empty-row">No users found.</td></tr>'}
        </tbody>
      </table>
    </div>`;
}

/* ================= ADMIN REQUESTS ================= */

function renderAdminRequests() {
  return pageIntro(
    'REQUEST OVERSIGHT',
    'Request management.',
    'Review request records and update outcomes after confirmation.'
  ) + `
    <div class="panel">
      <div class="toolbar">
        <select class="search-input" id="request-status-filter">
          <option value="all">All statuses</option>
          <option>pending</option>
          <option>contacted</option>
          <option>fulfilled</option>
          <option>cancelled</option>
        </select>
        <input class="search-input" id="request-search"
          placeholder="Search group, city or hospital">
      </div>
      <div id="admin-request-table"></div>
    </div>`;
}

function renderAdminRequestTable() {
  let list = [...cache.requests];

  const status = $('#request-status-filter')?.value || 'all';
  const query = ($('#request-search')?.value || '').toLowerCase();

  if (status !== 'all') {
    list = list.filter(request => request.status === status);
  }

  if (query) {
    list = list.filter(request =>
      `${request.blood_group} ${request.city} ${request.hospital}`
        .toLowerCase().includes(query)
    );
  }

  $('#admin-request-table').innerHTML = `
    <div class="data-table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>GROUP</th><th>REQUESTER</th><th>FACILITY / CITY</th>
            <th>UNITS</th><th>STATUS</th><th>ACTIONS</th>
          </tr>
        </thead>
        <tbody>
          ${list.map(request => `
            <tr>
              <td class="table-strong">${esc(request.blood_group)}</td>
              <td>${esc(profileById(request.requester_id)?.full_name || 'Member')}</td>
              <td>${esc(request.hospital)}<br>${esc(request.city)}</td>
              <td>${request.units}</td>
              <td>${badge(request.status)}</td>
              <td>
                <div class="inline-actions">
                  ${statusActions(request)}
                </div>
              </td>
            </tr>
          `).join('') ||
          '<tr><td colspan="6" class="empty-row">No requests found.</td></tr>'}
        </tbody>
      </table>
    </div>`;
}

/* ================= REQUEST STATUS RULES ================= */

// FR-10: pending -> contacted | fulfilled | cancelled; contacted -> fulfilled | cancelled; terminal otherwise.
const STATUS_TRANSITIONS = {
  pending: ['contacted', 'fulfilled', 'cancelled'],
  contacted: ['fulfilled', 'cancelled'],
  fulfilled: [],
  cancelled: []
};

const STATUS_ACTION_LABELS = {
  contacted: ['Contacted', ''],
  fulfilled: ['Fulfilled', 'primary'],
  cancelled: ['Cancel', 'danger']
};

function allowedTransitions(status) {
  return STATUS_TRANSITIONS[status] || [];
}

function statusActions(request) {
  const next = allowedTransitions(request.status);
  if (!next.length) return '<span class="panel-desc">Closed</span>';
  return next.map(status => {
    const [label, tone] = STATUS_ACTION_LABELS[status];
    return `<button class="mini-btn ${tone}" data-set-status="${esc(request.id)}" data-status="${status}">${label}</button>`;
  }).join('');
}

function openDirectRequestTo(donorId) {
  return cache.requests.some(request =>
    request.requester_id === currentUser?.id &&
    request.target_donor_id === donorId &&
    allowedTransitions(request.status).length > 0
  );
}

/* ================= ANALYTICS ================= */

function renderAnalytics() {
  const donors = cache.profiles.filter(
    profile => profile.role === 'donor'
  );

  const counts = bloodGroups.map(group => ({
    group,
    count: donors.filter(
      profile => profile.blood_group === group
    ).length
  }));

  const max = Math.max(1, ...counts.map(item => item.count));

  return pageIntro(
    'PLATFORM INSIGHTS',
    'Analytics at a glance.',
    'Live counts calculated from the Supabase database.'
  ) + `
    <div class="dash-grid">
      ${metric('Total members', cache.profiles.length, '♙', 'Donors and requesters')}
      ${metric('Open requests',
        cache.requests.filter(r =>
          !['fulfilled', 'cancelled'].includes(r.status)
        ).length,
        '◷', 'Current requests')}
      ${metric('Fulfilled requests',
        cache.requests.filter(r => r.status === 'fulfilled').length,
        '✓', 'Marked fulfilled')}
      ${metric('Reviewed donors',
        donors.filter(p => p.verified).length,
        '♡', 'Admin-reviewed profiles')}
    </div>

    <div class="content-grid">
      ${panel(
        'Donors by blood group',
        `
          <div class="chart-bars">
            ${counts.map(item => `
              <div class="chart-bar"
                style="height:${Math.max(5, item.count / max * 100)}%">
                <span>${item.group}</span>
              </div>
            `).join('')}
          </div>
          <div class="chart-legend">Number of donor accounts · demo data</div>
        `
      )}

      ${panel(
        'Request status',
        `
          <div class="value-list">
            ${['pending', 'contacted', 'fulfilled', 'cancelled']
              .map(status => `
                <div class="toggle-row">
                  <span>${status[0].toUpperCase() + status.slice(1)}</span>
                  <b>${cache.requests.filter(
                    request => request.status === status
                  ).length}</b>
                </div>
              `).join('')}
          </div>
        `
      )}
    </div>

    ${panel(
      'Donation interval (FR-07)',
      `
        <form id="interval-form" class="toolbar">
          <label for="interval-days">Days between recorded donations</label>
          <input id="interval-days" name="days" class="search-input" type="number" min="1" max="365" required
            value="${esc(cache.settings.donation_interval_days ?? 56)}">
          <button class="mini-btn primary" type="submit">Save interval</button>
        </form>
        <p class="panel-desc">A preliminary platform filter based on self-reported donation history,
          not a medical eligibility rule. Donors inside the interval are hidden from search and matching.</p>
      `
    )}

    <button class="btn btn-outline" data-export-report>
      Download CSV report ↓
    </button>`;
}

/* ================= DATABASE OPERATIONS ================= */

async function createRequest(event) {
  event.preventDefault();

  const form = new FormData(event.currentTarget);

  const row = {
    requester_id: currentUser.id,
    blood_group: String(form.get('blood_group')),
    units: Number(form.get('units')),
    city: String(form.get('city')).trim(),
    area: String(form.get('area') || '').trim(),
    hospital: String(form.get('hospital')).trim(),
    needed_by: String(form.get('needed_by')),
    urgency: String(form.get('urgency')),
    contact: String(form.get('contact')).trim(),
    note: String(form.get('note') || '').trim(),
    public_visible: !!form.get('public_visible')
  };

  if (!row.city || !row.hospital || !row.contact ||
      row.units < 1 || row.units > 10 || !row.needed_by ||
      row.needed_by < today()) {
    toast('Please check all required fields.', 'error');
    return;
  }

  const { error } = await supabase
    .from('blood_requests')
    .insert(row);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  toast('Your blood request has been submitted.', 'success');
  renderPage('myrequests');
}

async function acceptRequest(requestId) {
  const { error } = await supabase.rpc('respond_to_request', {
    p_request_id: requestId
  });

  if (error) {
    toast(
      error.code === '23505'
        ? 'You have already responded to this request.'
        : error.message,
      'error'
    );
    return;
  }

  await refreshData();
  renderPage(activePage);
  toast('Your response has been sent.', 'success');
}

async function sendDonorRequest(donorId) {
  const donor = profileById(donorId);
  if (!donor) return;

  const { error } = await supabase
    .from('blood_requests')
    .insert({
      requester_id: currentUser.id,
      target_donor_id: donorId,
      blood_group: donor.blood_group,
      units: 1,
      city: currentUser.city,
      area: currentUser.area || '',
      hospital: 'To be confirmed with requester',
      needed_by: today(),
      urgency: 'Normal',
      contact: currentUser.phone,
      note: 'Direct donor connection request',
      public_visible: false
    });

  if (error) {
    if (error.code === '23505') {
      toast('You already have an open request with this donor.', 'error');
    } else {
      fail(error);
    }
    return;
  }

  await refreshData();
  toast('Connection request sent.', 'success');
  renderPage('find');
}

async function setRequestStatus(id, status) {
  const { error } = await supabase
    .from('blood_requests')
    .update({ status })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage(activePage);
  toast('Request status updated.', 'success');
}

async function verifyUser(id) {
  const { error } = await supabase
    .from('profiles')
    .update({ verified: true })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await addNotification(
    id,
    'Profile reviewed',
    'Your Blood Bridge profile has been reviewed by an administrator. This is not medical clearance.'
  );

  await refreshData();
  renderPage(activePage);
  toast('Donor profile reviewed.', 'success');
}

async function setAccountDisabled(id, disabled) {
  const { error } = await supabase
    .from('profiles')
    .update({ account_disabled: disabled })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage(activePage);
  toast(disabled ? 'Account disabled.' : 'Account enabled.', 'success');
}

async function saveInterval(event) {
  const days = Number(new FormData(event.currentTarget).get('days'));

  if (!Number.isInteger(days) || days < 1 || days > 365) {
    toast('Enter a whole number of days from 1 to 365.', 'error');
    return;
  }

  const { error } = await supabase
    .from('app_settings')
    .update({ value: days })
    .eq('key', 'donation_interval_days');

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage('analytics');
  toast('Donation interval saved.', 'success');
}

async function saveProfile(event) {
  event.preventDefault();

  const form = new FormData(event.currentTarget);

  const updates = {
    full_name: String(form.get('full_name')).trim(),
    phone: String(form.get('phone')).trim(),
    city: String(form.get('city')).trim(),
    area: String(form.get('area') || '').trim()
  };

  if (form.has('blood_group')) {
    updates.blood_group = String(form.get('blood_group'));
  }

  if (currentUser.role === 'donor') {
    updates.is_active = form.has('is_active');
  }

  const { error } = await supabase
    .from('profiles')
    .update(updates)
    .eq('id', currentUser.id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();

  $('#user-name').textContent = currentUser.full_name;
  $('#user-avatar').textContent = initials(currentUser.full_name);

  toast('Profile updated.', 'success');
  renderPage('profile');
}

async function markRead(id) {
  const { error } = await supabase
    .from('notifications')
    .update({ is_read: true })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage('notifications');
}

/* ================= DONATION MODAL ================= */

async function addDonation(event) {
  event.preventDefault();

  const form = new FormData(event.currentTarget);

  const { error } = await supabase
    .from('donation_history')
    .insert({
      donor_id: currentUser.id,
      donation_date: String(form.get('date')),
      facility: String(form.get('facility')).trim(),
      note: String(form.get('note') || '').trim()
    });

  if (error) {
    fail(error);
    return;
  }

  $('#modal').close();

  await refreshData();
  renderPage('history');

  toast('Donation record saved.', 'success');
}

function openDonationModal() {
  $('#modal-content').innerHTML = `
    <h2>Add confirmed donation</h2>
    <p>Only add a record after the donation has been confirmed by a healthcare facility.</p>

    <form id="donation-form" class="modal-form">
      <div class="field">
        <label>Date</label>
        <input name="date" type="date" max="${today()}" required>
      </div>

      <div class="field">
        <label>Facility</label>
        <input name="facility" required maxlength="120">
      </div>

      <div class="field">
        <label>Note (optional)</label>
        <input name="note" maxlength="150">
      </div>

      <button class="btn btn-primary">Save record</button>
    </form>`;

  $('#modal').showModal();

  $('#donation-form').addEventListener('submit', guardedSubmit(addDonation));
}

/* ================= HELP ================= */

function openHelp() {
  $('#modal-content').innerHTML = `
    <h2>Help centre</h2>
    <p>Frequently asked questions about using Blood Bridge.</p>
    <div class="faq-list">${$('#faq .faq-list').innerHTML}</div>
    <p class="panel-desc">For account or access problems, contact the platform administrator.
      Blood Bridge does not give medical advice.</p>`;
  $('#modal').showModal();
}

/* ================= CSV EXPORT ================= */

function downloadCSV(filename, rows) {
  const csv = toCsv(rows);

  const url = URL.createObjectURL(
    new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  );

  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();

  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportReport() {
  const rows = [
    [
      'Request ID', 'Blood group', 'City', 'Facility',
      'Units', 'Urgency', 'Status', 'Needed by', 'Created at'
    ],
    ...cache.requests.map(request => [
      request.id,
      request.blood_group,
      request.city,
      request.hospital,
      request.units,
      request.urgency,
      request.status,
      request.needed_by,
      request.created_at
    ])
  ];

  downloadCSV('blood-bridge-requests-report.csv', rows);
}

/* ================= PAGE EVENT BINDING ================= */

function bindPageEvents() {
  if (activePage === 'find') {
    ['filter-group', 'filter-city', 'filter-area',
      'filter-availability'].forEach(id => {
      const element = $('#' + id);

      element.addEventListener(
        id.startsWith('filter-') && id !== 'filter-group'
          ? 'input'
          : 'change',
        renderDonorResults
      );
    });

    renderDonorResults();
  }

  if (activePage === 'create') {
    $('#request-form').addEventListener('submit', guardedSubmit(createRequest));
  }

  if (activePage === 'profile') {
    $('#profile-form').addEventListener('submit', guardedSubmit(saveProfile));
  }

  if (activePage === 'analytics') {
    $('#interval-form').addEventListener('submit', guardedSubmit(saveInterval));
  }

  if (activePage === 'users') {
    renderUserTable();

    $('#user-search').addEventListener('input', renderUserTable);
    $('#user-role-filter').addEventListener('change', renderUserTable);
  }

  if (activePage === 'requests' && currentUser.role === 'admin') {
    renderAdminRequestTable();

    $('#request-status-filter').addEventListener(
      'change', renderAdminRequestTable
    );

    $('#request-search').addEventListener(
      'input', renderAdminRequestTable
    );
  }

  if (activePage === 'dashboard' && currentUser.role === 'donor') {
    $('#availability-toggle')?.addEventListener('change', event => runAction(event.target, async () => {
      const newValue = event.target.checked;

      const { error } = await supabase
        .from('profiles')
        .update({ availability: newValue })
        .eq('id', currentUser.id);

      if (error) {
        fail(error);
        event.target.checked = !newValue;
        return;
      }

      currentUser.availability = newValue;

      await refreshData();
      toast('Availability updated.', 'success');
    }));
  }
}

/* ================= CONTACT FORM ================= */

async function submitContact(event) {
  event.preventDefault();

  if (!ready()) return;

  const formElement = event.currentTarget;
  const form = new FormData(formElement);

  const row = {
    name: String(form.get('name')).trim(),
    email: String(form.get('email')).trim(),
    subject: String(form.get('subject')).trim(),
    message: String(form.get('message')).trim()
  };

  const { error } = await supabase
    .from('contact_messages')
    .insert(row);

  if (error) {
    $('#contact-feedback').textContent = error.message;
    return;
  }

  formElement.reset();

  $('#contact-feedback').textContent =
    'Thank you. Your message has been submitted.';
}

/* ================= GLOBAL EVENTS ================= */

function bindGlobal() {
  $('#contact-form').addEventListener('submit', guardedSubmit(submitContact));

  document.addEventListener('click', async event => {

    const open = event.target.closest('[data-open]');

    if (open) {
      showAuth(
        open.dataset.open,
        open.dataset.role || 'donor'
      );
      return;
    }

    const auth = event.target.closest('[data-auth-mode]');

    if (auth) {
      renderAuth(auth.dataset.authMode);
      return;
    }

    const role = event.target.closest('[data-role-choice]');

    if (role) {
      selectedRole = role.dataset.roleChoice;
      renderAuth('signup');
      return;
    }

    const page = event.target.closest('[data-page]');

    if (page) {
      if (currentUser) {
        renderPage(page.dataset.page);
        $('#sidebar').classList.remove('open');
      }
      return;
    }

    const group = event.target.closest('[data-public-group]');

    if (group) {
      selectedRole = 'requester';
      showAuth('signup', 'requester');
      return;
    }

    const accept = event.target.closest('[data-accept]');

    if (accept) {
      await runAction(accept, () => acceptRequest(accept.dataset.accept));
      return;
    }

    const contact = event.target.closest('[data-contact]');

    if (contact) {
      await runAction(contact, () => sendDonorRequest(contact.dataset.contact));
      return;
    }

    const verify = event.target.closest('[data-verify]');

    if (verify) {
      await runAction(verify, () => verifyUser(verify.dataset.verify));
      return;
    }

    const toggleDisabled = event.target.closest('[data-toggle-disabled]');

    if (toggleDisabled) {
      await runAction(toggleDisabled, () => setAccountDisabled(
        toggleDisabled.dataset.toggleDisabled,
        toggleDisabled.dataset.disabled === 'true'
      ));
      return;
    }

    const status = event.target.closest('[data-set-status]');

    if (status) {
      await runAction(status, () => setRequestStatus(
        status.dataset.setStatus,
        status.dataset.status
      ));
      return;
    }

    const fulfill = event.target.closest('[data-fulfill]');

    if (fulfill) {
      await runAction(fulfill, () => setRequestStatus(fulfill.dataset.fulfill, 'fulfilled'));
      return;
    }

    const cancel = event.target.closest('[data-cancel]');

    if (cancel) {
      await runAction(cancel, () => setRequestStatus(cancel.dataset.cancel, 'cancelled'));
      return;
    }

    const read = event.target.closest('[data-read]');

    if (read) {
      await runAction(read, () => markRead(read.dataset.read));
      return;
    }

    if (event.target.closest('[data-add-donation]')) {
      openDonationModal();
      return;
    }

    if (event.target.closest('[data-export-report]')) {
      exportReport();
      return;
    }
  });

  $('#mobile-menu').addEventListener('click', () => {
    $('#main-nav').classList.toggle('open');
  });

  $('#main-nav').addEventListener('click', event => {
    if (event.target.tagName === 'A') {
      $('#main-nav').classList.remove('open');
    }
  });

  $('#back-home').addEventListener('click', showPublic);

  $('#logout').addEventListener('click', async () => {
    const { error } = await supabase.auth.signOut();

    if (error) {
      fail(error);
      return;
    }

    currentUser = null;

    cache = {
      profiles: [],
      directory: [],
      requests: [],
      publicRequests: [],
      responses: [],
      donations: [],
      notifications: [],
      contacts: []
    };

    showPublic();
    toast('You have signed out.');
  });

  $('#app-menu').addEventListener('click', () => {
    $('#sidebar').classList.toggle('open');
  });

  $('#modal-close').addEventListener('click', () => {
    $('#modal').close();
  });

  $('#modal').addEventListener('click', event => {
    if (event.target === $('#modal')) {
      $('#modal').close();
    }
  });

  $('#notification-button').addEventListener('click', () => {
    renderPage('notifications');
  });

  $('#help-link').addEventListener('click', event => {
    event.preventDefault();
    openHelp();
  });
}

/* ================= APPLICATION INITIALIZATION ================= */

function currentView() {
  if (!$('#app-view').classList.contains('hidden')) return 'app';
  if (!$('#auth-view').classList.contains('hidden')) return 'auth';
  return 'public';
}

function markAppState(state) {
  document.documentElement.dataset.appState = state;
}

async function init() {
  markAppState('starting');
  bindGlobal();

  if (!isConfigured()) {
    showPublic();

    toast(
      'Setup required: add your Supabase URL and anon key in config.js.',
      'error'
    );

    markAppState('ready');
    return;
  }

  try {
    await loadPublicData();

    /*
      Register listener before checking the session.
    */

    supabase.auth.onAuthStateChange((event, session) => {

      if (event === 'PASSWORD_RECOVERY') {
        showAuth('reset');
      }

      if (event === 'SIGNED_OUT') {
        currentUser = null;
        showPublic();
      }
    });

    const isRecovery =
      location.hash.includes('type=recovery') ||
      location.search.includes('type=recovery');

    if (isRecovery) {
      showAuth('reset');
      return;
    }

    const {
      data: { session },
      error
    } = await supabase.auth.getSession();

    if (error) throw error;

    // The public view is already rendered by loadPublicData(). Never replace a view the visitor opened
    // while start-up requests were pending (DEF-01); only restore a saved session.
    if (session?.user && !currentUser) {
      await loadSessionProfile(session.user);
    }

  } catch (error) {
    fail(error, 'Blood Bridge could not initialize.');
    if (currentView() === 'public') showPublic();
  } finally {
    markAppState('ready');
  }
}

/* ================= START APPLICATION ================= */

window.addEventListener('unhandledrejection', event => {
  event.preventDefault();
  fail(event.reason);
});

document.addEventListener('DOMContentLoaded', init);
