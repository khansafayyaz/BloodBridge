// Unit tests for web/js/lib/request-rules.js (state transition table and donor-matching decision table)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowedTransitions, isOpen, isOpenMatchFor } from '../../web/js/lib/request-rules.js';

const table = {
  pending: ['contacted', 'fulfilled', 'cancelled'],
  contacted: ['fulfilled', 'cancelled'],
  fulfilled: [],
  cancelled: []
};
for (const [from, to] of Object.entries(table)) {
  test(`transitions from ${from}`, () => assert.deepEqual(allowedTransitions(from), to));
}
test('unknown status has no transitions', () => assert.deepEqual(allowedTransitions('archived'), []));
test('isOpen only for non-terminal statuses', () => {
  assert.equal(isOpen({ status: 'pending' }), true);
  assert.equal(isOpen({ status: 'fulfilled' }), false);
});

const donor = { id: 'd1', blood_group: 'O+', city: 'Lahore' };
const base = { status: 'pending', blood_group: 'O+', city: 'Lahore', target_donor_id: null };
const cases = [
  ['general request, same group and city', {}, true],
  ['city comparison ignores case', { city: 'LAHORE' }, true],
  ['different city', { city: 'Karachi' }, false],
  ['different blood group', { blood_group: 'A+' }, false],
  ['contacted is still open', { status: 'contacted' }, true],
  ['fulfilled is closed', { status: 'fulfilled' }, false],
  ['cancelled is closed', { status: 'cancelled' }, false],
  ['direct request to this donor, other city', { target_donor_id: 'd1', city: 'Karachi' }, true],
  ['direct request to another donor, same city', { target_donor_id: 'd2' }, false],
  ['direct request to this donor, different group', { target_donor_id: 'd1', blood_group: 'B+' }, false]
];
for (const [name, change, expected] of cases) {
  test(`isOpenMatchFor: ${name}`, () => assert.equal(isOpenMatchFor({ ...base, ...change }, donor), expected));
}
test('isOpenMatchFor without a donor is false', () => assert.equal(isOpenMatchFor(base, null), false));
