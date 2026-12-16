/* BloodBridge: Requester workspace: donor search, request creation and tracking. */
import { $ } from '../core/ui.js';
import { responsesFor } from '../core/data.js';
import { badge, pageIntro, requestTable } from '../core/components.js';
import { dateLabel, esc, groupOptions, today } from '../lib/format.js';
import { allowedTransitions, isOpen } from '../lib/request-rules.js';
import { state } from '../core/state.js';

/* ---- Find Donors ---- */
export function renderFind() {
  return pageIntro(
    'DONOR DIRECTORY',
    'Find a donor connection.',
    'Search reviewed donor profiles by blood group and location.'
  ) + `
    <div class="toolbar">
      <select id="filter-group" class="search-input" aria-label="Blood group">${groupOptions()}</select>
      <input id="filter-city" class="search-input" placeholder="City" aria-label="City">
      <input id="filter-area" class="search-input" placeholder="Area" aria-label="Area">
      <select id="filter-availability" class="search-input" aria-label="Availability">
        <option value="available">Available only</option>
        <option value="all">All donors</option>
      </select>
    </div>
    <div id="donor-results" class="request-cards"></div>`;
}

export function renderDonorResults() {
  const group = $('#filter-group')?.value || '';
  const city = ($('#filter-city')?.value || '').toLowerCase().trim();
  const area = ($('#filter-area')?.value || '').toLowerCase().trim();
  const availability = $('#filter-availability')?.value || 'available';

  let list = state.cache.directory.filter(profile =>
    profile.verified && profile.id !== state.currentUser.id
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

/* ---- Create Request ---- */
export function renderCreate() {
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
            <input name="city" value="${esc(state.currentUser.city)}" required>
          </div>

          <div class="field">
            <label>Area / locality</label>
            <input name="area" value="${esc(state.currentUser.area || '')}">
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
            <input name="contact" value="${esc(state.currentUser.phone)}" required>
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

/* ---- My Requests ---- */
export function renderMyRequests() {
  const list = state.cache.requests.filter(
    request => request.requester_id === state.currentUser.id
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

          ${state.cache.contacts.filter(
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

/* ---- Request Status Rules ---- */
export const STATUS_ACTION_LABELS = {
  contacted: ['Contacted', ''],
  fulfilled: ['Fulfilled', 'primary'],
  cancelled: ['Cancel', 'danger']
};

export function statusActions(request) {
  const next = allowedTransitions(request.status);
  if (!next.length) return '<span class="panel-desc">Closed</span>';
  return next.map(status => {
    const [label, tone] = STATUS_ACTION_LABELS[status];
    return `<button class="mini-btn ${tone}" data-set-status="${esc(request.id)}" data-status="${status}">${label}</button>`;
  }).join('');
}

export function openDirectRequestTo(donorId) {
  return state.cache.requests.some(request =>
    request.requester_id === state.currentUser?.id &&
    request.target_donor_id === donorId &&
    isOpen(request)
  );
}
