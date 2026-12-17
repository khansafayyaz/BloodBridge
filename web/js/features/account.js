/* BloodBridge: Profile and notification pages. */

import { notificationsForMe } from '../core/data.js';
import { pageIntro } from '../core/components.js';
import { esc, groupOptions, initials, roleLabel } from '../lib/format.js';
import { state } from '../core/state.js';

/* ---- Profile ---- */
export function renderProfile() {
  return pageIntro(
    'ACCOUNT DETAILS',
    'Your profile.',
    'Keep your contact and location details up to date.'
  ) + `
    <div class="profile-layout">

      <section class="panel profile-summary">
        <div class="profile-big-avatar">${initials(state.currentUser.full_name)}</div>
        <h3>${esc(state.currentUser.full_name)}</h3>

        <p>
          ${roleLabel(state.currentUser.role)} account ·
          ${state.currentUser.verified ? 'Reviewed' : 'Awaiting review'}
        </p>

        <div class="profile-detail">
          <div>
            <span>EMAIL</span>
            <b>${esc(state.currentUser.email || 'Managed by Supabase Auth')}</b>
          </div>
          <div>
            <span>PHONE</span>
            <b>${esc(state.currentUser.phone)}</b>
          </div>
          <div>
            <span>CITY</span>
            <b>${esc(state.currentUser.city)}</b>
          </div>
          <div>
            <span>BLOOD GROUP</span>
            <b>${esc(state.currentUser.blood_group || 'Not applicable')}</b>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-heading"><h3>Edit profile</h3></div>

        <form id="profile-form">
          <div class="field">
            <label>Full name</label>
            <input name="full_name" value="${esc(state.currentUser.full_name)}" required maxlength="80">
          </div>

          <div class="field">
            <label>Phone</label>
            <input name="phone" value="${esc(state.currentUser.phone)}" required>
          </div>

          <div class="form-grid">
            <div class="field">
              <label>City</label>
              <input name="city" value="${esc(state.currentUser.city)}" required>
            </div>

            <div class="field">
              <label>Area</label>
              <input name="area" value="${esc(state.currentUser.area || '')}">
            </div>
          </div>

          ${state.currentUser.role === 'donor' ? `
            <div class="field">
              <label>Blood group</label>
              <select name="blood_group">
                ${groupOptions(state.currentUser.blood_group)}
              </select>
            </div>
            <label class="checkline">
              <input type="checkbox" name="is_active" ${state.currentUser.is_active === false ? '' : 'checked'}>
              Keep my donor profile active (visible to requesters and matching)
            </label>
          ` : ''}

          <button class="btn btn-primary">Save changes</button>
        </form>
      </section>
    </div>`;
}

/* ---- Notifications ---- */
export function renderNotifications() {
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
