/* BloodBridge: Public homepage content, contact form and in-app help. */
import { supabase } from '../core/supabase.js';
import { $, ready } from '../core/ui.js';


import { bloodGroups, dateLabel, esc } from '../lib/format.js';
import { state } from '../core/state.js';

/* ---- Public Homepage ---- */
export function updatePublicStats() {
  $('#stat-donors').textContent =
    Number(state.publicStats.donor_count || 0).toLocaleString();

  $('#stat-requests').textContent =
    Number(state.publicStats.request_count || 0).toLocaleString();

  $('#stat-fulfilled').textContent =
    Number(state.publicStats.fulfilled_count || 0).toLocaleString();

  $('#public-blood-groups').innerHTML = bloodGroups.map(group =>
    `<button class="blood-type" data-public-group="${group}">
      <span class="blood-symbol">${group}</span>
      <span class="blood-caption">BLOOD GROUP</span>
    </button>`
  ).join('');
}

export function renderPublicRequests() {
  const list = state.cache.publicRequests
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

/* ---- Contact Form ---- */
export async function submitContact(event) {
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

/* ---- Help ---- */
export function openHelp() {
  $('#modal-content').innerHTML = `
    <h2>Help centre</h2>
    <p>Frequently asked questions about using Blood Bridge.</p>
    <div class="faq-list">${$('#faq .faq-list').innerHTML}</div>
    <p class="panel-desc">For account or access problems, contact the platform administrator.
      Blood Bridge does not give medical advice.</p>`;
  $('#modal').showModal();
}
