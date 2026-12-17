/* BloodBridge: Administrator workspace: users, request oversight, analytics and reports. */
import { $ } from '../core/ui.js';
import { profileById } from '../core/data.js';
import { badge, metric, pageIntro, panel } from '../core/components.js';
import { statusActions } from './requester.js';
import { toCsv } from '../lib/csv.js';
import { bloodGroups, esc } from '../lib/format.js';
import { state } from '../core/state.js';

/* ---- Admin Users ---- */
export function renderUsers() {
  return pageIntro(
    'COMMUNITY ADMIN',
    'User management.',
    'Search members and review donor profiles.'
  ) + `
    <div class="panel">
      <div class="toolbar">
        <input class="search-input" id="user-search" placeholder="Search name or city" aria-label="Search members by name or city">
        <select class="search-input" id="user-role-filter" aria-label="Filter members by role">
          <option value="all">All roles</option>
          <option value="donor">Donors</option>
          <option value="requester">Requesters</option>
        </select>
      </div>
      <div id="user-table"></div>
    </div>`;
}

export function renderUserTable() {
  let list = [...state.cache.profiles];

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
                  ${profile.id === state.currentUser.id ? '' : `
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

/* ---- Admin Requests ---- */
export function renderAdminRequests() {
  return pageIntro(
    'REQUEST OVERSIGHT',
    'Request management.',
    'Review request records and update outcomes after confirmation.'
  ) + `
    <div class="panel">
      <div class="toolbar">
        <select class="search-input" id="request-status-filter" aria-label="Filter requests by status">
          <option value="all">All statuses</option>
          <option>pending</option>
          <option>contacted</option>
          <option>fulfilled</option>
          <option>cancelled</option>
        </select>
        <input class="search-input" id="request-search" aria-label="Search requests by group, city or hospital"
          placeholder="Search group, city or hospital">
      </div>
      <div id="admin-request-table"></div>
    </div>`;
}

export function renderAdminRequestTable() {
  let list = [...state.cache.requests];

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

/* ---- Analytics ---- */
export function renderAnalytics() {
  const donors = state.cache.profiles.filter(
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
      ${metric('Total members', state.cache.profiles.length, '♙', 'Donors and requesters')}
      ${metric('Open requests',
        state.cache.requests.filter(r =>
          !['fulfilled', 'cancelled'].includes(r.status)
        ).length,
        '◷', 'Current requests')}
      ${metric('Fulfilled requests',
        state.cache.requests.filter(r => r.status === 'fulfilled').length,
        '✓', 'Marked fulfilled')}
      ${metric('Reviewed donors',
        donors.filter(p => p.verified).length,
        '♡', 'Admin-reviewed profiles')}
    </div>

    <div class="content-grid">
      ${panel(
        'Donors by blood group',
        `
          <div class="chart-bars" role="img"
            aria-label="Donors by blood group: ${counts.map(item => `${item.group} ${item.count}`).join(', ')}">
            ${counts.map(item => `
              <div class="chart-col">
                <span class="chart-value">${item.count}</span>
                <div class="chart-bar" style="height:${Math.max(4, item.count / max * 100)}%"></div>
                <span class="chart-label">${item.group}</span>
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
                  <b>${state.cache.requests.filter(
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
            value="${esc(state.cache.settings.donation_interval_days ?? 56)}">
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

/* ---- Csv Export ---- */
export function downloadCSV(filename, rows) {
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

export function exportReport() {
  const rows = [
    [
      'Request ID', 'Blood group', 'City', 'Facility',
      'Units', 'Urgency', 'Status', 'Needed by', 'Created at'
    ],
    ...state.cache.requests.map(request => [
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
