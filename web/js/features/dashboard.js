/* BloodBridge: Role-specific dashboards and account notices. */

import { responsesFor } from '../core/data.js';
import { metric, pageIntro, panel, requestTable } from '../core/components.js';
import { dateLabel, esc } from '../lib/format.js';
import { isOpenMatchFor } from '../lib/request-rules.js';
import { state } from '../core/state.js';

/* ---- Dashboard ---- */
export function renderDashboard() {
  if (state.currentUser.role === 'donor') {
    const incoming = state.cache.requests.filter(request => isOpenMatchFor(request, state.currentUser));

    const mine = state.cache.responses.filter(
      response => response.donor_id === state.currentUser.id
    );

    return pageIntro(
      'YOUR DONOR SPACE',
      `Hello, ${esc(state.currentUser.full_name.split(' ')[0])}.`,
      'Your willingness to help can make a meaningful difference.'
    ) + `
      <div class="notice">
        ${state.currentUser.verified
          ? 'Your profile has been reviewed by an administrator.'
          : 'Your profile is awaiting admin review.'}
        This is not medical clearance.
      </div>
      ${accountNotices()}

      <div class="dash-grid">
        ${metric('Your blood group', esc(state.currentUser.blood_group), '♥', 'Your registered blood group')}
        ${metric('Matching requests', incoming.length, '✚', 'Same group and city')}
        ${metric('Responses sent', mine.length, '✓', 'Potential donor connections')}
        ${metric('Availability', state.currentUser.availability ? 'On' : 'Off', '◉',
          state.currentUser.availability ? 'Visible in donor search' : 'Hidden from search')}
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
              <label for="availability-toggle">Show me as available</label>
              <input class="switch" type="checkbox" id="availability-toggle"
                ${state.currentUser.availability ? 'checked' : ''}>
            </div>
            <p class="panel-desc">Availability is not a guarantee of medical eligibility.</p>
          `
        )}
      </div>`;
  }

  if (state.currentUser.role === 'requester') {
    const mine = state.cache.requests.filter(
      request => request.requester_id === state.currentUser.id
    );

    const open = mine.filter(
      request => !['fulfilled', 'cancelled'].includes(request.status)
    );

    return pageIntro(
      'YOUR REQUEST SPACE',
      `Welcome, ${esc(state.currentUser.full_name.split(' ')[0])}.`,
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

  const donors = state.cache.profiles.filter(
    profile => profile.role === 'donor'
  );

  const pending = donors.filter(profile => !profile.verified);

  return pageIntro(
    'ADMINISTRATION',
    'Platform overview.',
    'Monitor the Blood Bridge demonstration platform and manage community activity.'
  ) + `
    <div class="dash-grid">
      ${metric('Registered users', state.cache.profiles.length, '♙', 'All member accounts')}
      ${metric('Donors', donors.length, '♡', 'Registered donor accounts')}
      ${metric('Blood requests', state.cache.requests.length, '✚', 'Total requests submitted')}
      ${metric('Awaiting review', pending.length, '◷', 'Donor profiles awaiting review')}
    </div>

    <div class="content-grid">
      ${panel(
        'Recent blood requests',
        requestTable(state.cache.requests.slice(0, 6)),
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

/* ---- Account Notices ---- */
export function accountNotices() {
  const notices = [];
  if (state.currentUser.account_disabled) {
    notices.push('Your account has been disabled by an administrator. Contact the platform administrator for help.');
  }
  if (state.currentUser.role === 'donor' && state.currentUser.is_active === false) {
    notices.push('Your donor profile is deactivated, so requesters cannot find you. Reactivate it from My profile.');
  }
  const status = state.cache.donationStatus;
  if (state.currentUser.role === 'donor' && status?.within_interval) {
    notices.push(`Your last recorded donation was on ${dateLabel(status.last_donation_date)}. ` +
      `This platform uses a preliminary ${Number(status.interval_days)}-day interval, so you are hidden from donor ` +
      `search and matching until ${dateLabel(status.next_eligible_date)}. This is not a medical eligibility decision.`);
  }
  return notices.map(text => `<div class="notice warning" data-account-notice>${esc(text)}</div>`).join('');
}
