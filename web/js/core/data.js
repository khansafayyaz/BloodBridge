/* BloodBridge: Loading data from Supabase into the shared state cache. */
import { supabase } from './supabase.js';
import { renderPublicRequests, updatePublicStats } from '../features/public.js';
import { state } from './state.js';

/* ---- Database Data ---- */
/* Statistics are informative only: a failure here must not block the workspace. */
async function loadPublicStats() {
  const stats = await supabase.rpc('public_stats');
  if (!stats.error && stats.data?.[0]) {
    state.publicStats = stats.data[0];
  }
}

async function loadDonorStatus() {
  const status = await supabase.rpc('my_donation_status');
  if (status.error) throw status.error;
  state.cache.donationStatus = status.data?.[0] || null;
}

async function loadAdminSettings() {
  const settings = await supabase.from('app_settings').select('*');
  if (settings.error) throw settings.error;
  state.cache.settings = Object.fromEntries((settings.data || []).map(row => [row.key, row.value]));
}

/* Donor phone numbers are disclosed per request, only after that donor has responded. */
async function loadRequesterContacts() {
  const ownRequests = state.cache.requests.filter(
    request => request.requester_id === state.currentUser.id
  );
  const results = await Promise.all(
    ownRequests.map(request => supabase.rpc('get_request_donor_contacts', { p_request_id: request.id }))
  );
  state.cache.contacts = results.flatMap(result => (result.error ? [] : (result.data || [])));
}

const ROLE_LOADERS = {
  donor: loadDonorStatus,
  admin: loadAdminSettings,
  requester: loadRequesterContacts
};

export async function refreshData() {
  if (!state.currentUser) return;

  const requestLoad = state.currentUser.role === 'donor'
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

  const email = state.currentUser.email;

  state.cache = {
    profiles: profiles.data || [],
    directory: directory.data || [],
    requests: requests.data || [],
    publicRequests: state.cache.publicRequests || [],
    responses: responses.data || [],
    donations: donations.data || [],
    notifications: notifications.data || [],
    contacts: [],
    donationStatus: null,
    settings: {}
  };

  state.currentUser = state.cache.profiles.find(
    profile => profile.id === state.currentUser.id
  ) || state.currentUser;

  state.currentUser.email = email;

  await loadPublicStats();
  await ROLE_LOADERS[state.currentUser.role]?.();

  updatePublicStats();
  renderPublicRequests();
}

export async function loadPublicData() {
  if (!supabase) return;

  const [stats, requests] = await Promise.all([
    supabase.rpc('public_stats'),
    supabase.rpc('get_public_requests')
  ]);

  if (!stats.error && stats.data?.[0]) {
    state.publicStats = stats.data[0];
  }

  if (!requests.error) {
    state.cache.publicRequests = requests.data || [];
  }

  updatePublicStats();
  renderPublicRequests();
}

export function profileById(id) {
  return state.cache.profiles.find(profile => profile.id === id)
    || state.cache.directory.find(profile => profile.id === id);
}

export function responsesFor(requestId) {
  return state.cache.responses.filter(
    response => response.request_id === requestId
  );
}

export function notificationsForMe() {
  return state.cache.notifications.filter(
    notification => notification.user_id === state.currentUser?.id
  );
}

export async function addNotification(userId, title, message) {
  if (!userId) return;

  const { error } = await supabase
    .from('notifications')
    .insert({ user_id: userId, title, message });

  if (error) console.warn('Notification:', error.message);
}
