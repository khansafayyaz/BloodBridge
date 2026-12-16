/* Formatting helpers. Pure functions (no DOM access), unit-tested in tests/unit/format.test.mjs. */

export const bloodGroups = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];

const HTML_ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** Escape text for safe interpolation into HTML (element content and quoted attributes). */
export const esc = (value = '') => String(value ?? '').replace(/[&<>"']/g, char => HTML_ESCAPES[char]);

export const initials = (name = 'User') =>
  name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase();

/** Today's date as YYYY-MM-DD in the visitor's local time zone. */
export const today = (date = new Date()) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
};

export const dateLabel = value => value
  ? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
  : 'Not specified';

export const roleLabel = role =>
  role === 'admin' ? 'Administrator' : role === 'donor' ? 'Blood donor' : 'Requester';

export const groupOptions = selected =>
  `<option value="">Select blood group</option>
   ${bloodGroups.map(group =>
     `<option value="${group}" ${selected === group ? 'selected' : ''}>${group}</option>`
   ).join('')}`;
