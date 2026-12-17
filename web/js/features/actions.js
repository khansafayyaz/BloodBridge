/* BloodBridge: Data-changing operations triggered by forms and buttons. */
import { supabase } from '../core/supabase.js';
import { $, fail, toast } from '../core/ui.js';
import { addNotification, profileById, refreshData } from '../core/data.js';
import { renderPage } from '../core/router.js';
import { initials, today } from '../lib/format.js';
import { isValidRequest } from '../lib/validation.js';
import { state } from '../core/state.js';

/* ---- Database Operations ---- */
export async function createRequest(event) {
  event.preventDefault();

  const form = new FormData(event.currentTarget);

  const row = {
    requester_id: state.currentUser.id,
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

  if (!isValidRequest(row, today())) {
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

export async function acceptRequest(requestId) {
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
  renderPage(state.activePage);
  toast('Your response has been sent.', 'success');
}

export async function sendDonorRequest(donorId) {
  const donor = profileById(donorId);
  if (!donor) return;

  const { error } = await supabase
    .from('blood_requests')
    .insert({
      requester_id: state.currentUser.id,
      target_donor_id: donorId,
      blood_group: donor.blood_group,
      units: 1,
      city: state.currentUser.city,
      area: state.currentUser.area || '',
      hospital: 'To be confirmed with requester',
      needed_by: today(),
      urgency: 'Normal',
      contact: state.currentUser.phone,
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

export async function setRequestStatus(id, status) {
  const { error } = await supabase
    .from('blood_requests')
    .update({ status })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage(state.activePage);
  toast('Request status updated.', 'success');
}

export async function verifyUser(id) {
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
  renderPage(state.activePage);
  toast('Donor profile reviewed.', 'success');
}

export async function setAccountDisabled(id, disabled) {
  const { error } = await supabase
    .from('profiles')
    .update({ account_disabled: disabled })
    .eq('id', id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();
  renderPage(state.activePage);
  toast(disabled ? 'Account disabled.' : 'Account enabled.', 'success');
}

export async function saveInterval(event) {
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

export async function saveProfile(event) {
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

  if (state.currentUser.role === 'donor') {
    updates.is_active = form.has('is_active');
  }

  const { error } = await supabase
    .from('profiles')
    .update(updates)
    .eq('id', state.currentUser.id);

  if (error) {
    fail(error);
    return;
  }

  await refreshData();

  $('#user-name').textContent = state.currentUser.full_name;
  $('#user-avatar').textContent = initials(state.currentUser.full_name);

  toast('Profile updated.', 'success');
  renderPage('profile');
}

export async function markRead(id) {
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
