/* BloodBridge: Reusable HTML fragments for workspace pages. */

import { responsesFor } from './data.js';
import { esc } from '../lib/format.js';
import { state } from './state.js';

/* ---- Page Helpers ---- */
export const pageIntro = (key, title, description, action = '') => `
  <div class="page-intro">
    <div>
      <div class="eyebrow">${key}</div>
      <h1>${title}</h1>
      <p>${description}</p>
    </div>
    ${action}
  </div>`;

export const metric = (label, value, icon, footer = '') => `
  <div class="metric-card">
    <div class="metric-top">
      <span>${label}</span><span class="metric-icon">${icon}</span>
    </div>
    <div class="metric-value">${value}</div>
    <div class="metric-foot">${footer}</div>
  </div>`;

export const panel = (title, body, extra = '') => `
  <section class="panel">
    <div class="panel-heading">
      <h3>${title}</h3>${extra}
    </div>
    ${body}
  </section>`;

export const badge = status => `
  <span class="status ${esc(status)}">
    ${esc(String(status || 'pending').replace(/^./, char => char.toUpperCase()))}
  </span>`;

/* ---- Request Table ---- */
export function requestTable(items, donorActions = false) {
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
                    response => response.donor_id === state.currentUser.id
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
