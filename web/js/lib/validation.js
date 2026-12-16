/* Client-side validation rules (the database enforces the same limits). Pure functions, unit-tested. */

export const PASSWORD_MIN_LENGTH = 8;
export const DONOR_AGE = { min: 18, max: 65 };
export const UNITS = { min: 1, max: 10 };

/** Returns an error message for the signup form, or '' when valid. */
export function signupProblem({ password = '', consent = false, role = 'donor', bloodGroup = '', age = 0 }) {
  if (password.length < PASSWORD_MIN_LENGTH) {
    return `Password must contain at least ${PASSWORD_MIN_LENGTH} characters.`;
  }
  if (!consent) return 'Please accept the platform terms.';
  if (role === 'donor' && (!bloodGroup || !(age >= DONOR_AGE.min && age <= DONOR_AGE.max))) {
    return `Donors must enter an age from ${DONOR_AGE.min} to ${DONOR_AGE.max} and select a blood group.`;
  }
  return '';
}

/** True when a blood request row satisfies the form's required-field and range rules. */
export function isValidRequest(row, todayIso) {
  return Boolean(row.city && row.hospital && row.contact && row.needed_by) &&
    Number.isInteger(row.units) && row.units >= UNITS.min && row.units <= UNITS.max &&
    row.needed_by >= todayIso;
}
