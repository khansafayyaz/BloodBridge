/* Blood request business rules. Pure functions, unit-tested in tests/unit/request-rules.test.mjs. */

// FR-10: pending -> contacted | fulfilled | cancelled; contacted -> fulfilled | cancelled; terminal otherwise.
export const STATUS_TRANSITIONS = {
  pending: ['contacted', 'fulfilled', 'cancelled'],
  contacted: ['fulfilled', 'cancelled'],
  fulfilled: [],
  cancelled: []
};

export function allowedTransitions(status) {
  return STATUS_TRANSITIONS[status] || [];
}

export function isOpen(request) {
  return allowedTransitions(request.status).length > 0;
}

/**
 * Whether an open request is relevant to a donor: same blood group and city (general request) or addressed to the
 * donor (direct request). Mirrors get_donor_requests() in the database, which remains the authority.
 */
export function isOpenMatchFor(request, donor) {
  if (!donor || !['pending', 'contacted'].includes(request.status)) return false;
  if (request.blood_group !== donor.blood_group) return false;
  if (request.target_donor_id) return request.target_donor_id === donor.id;
  return (request.city || '').toLowerCase() === (donor.city || '').toLowerCase();
}
