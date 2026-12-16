// Unit tests for web/js/lib/validation.js (equivalence partitioning and boundary values)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isValidRequest, signupProblem } from '../../web/js/lib/validation.js';

const donor = { password: 'Secret123', consent: true, role: 'donor', bloodGroup: 'A+', age: 30 };

for (const [password, ok] of [['1234567', false], ['12345678', true], ['', false]]) {
  test(`password length ${password.length} -> ${ok ? 'valid' : 'invalid'}`, () => {
    assert.equal(signupProblem({ ...donor, password }) === '', ok);
  });
}
for (const [age, ok] of [[17, false], [18, true], [65, true], [66, false], [0, false], [Number.NaN, false]]) {
  test(`donor age ${age} -> ${ok ? 'valid' : 'invalid'}`, () => {
    assert.equal(signupProblem({ ...donor, age }) === '', ok);
  });
}
test('donor without blood group is rejected', () => assert.notEqual(signupProblem({ ...donor, bloodGroup: '' }), ''));
test('consent is required', () => assert.match(signupProblem({ ...donor, consent: false }), /terms/));
test('requesters need no blood group or age', () => {
  assert.equal(signupProblem({ password: 'Secret123', consent: true, role: 'requester' }), '');
});

const TODAY = '2026-12-16';
const row = { city: 'Lahore', hospital: 'H', contact: '0300', units: 1, needed_by: TODAY };
for (const [units, ok] of [[0, false], [1, true], [10, true], [11, false], [2.5, false], [Number.NaN, false]]) {
  test(`units ${units} -> ${ok ? 'valid' : 'invalid'}`, () => assert.equal(isValidRequest({ ...row, units }, TODAY), ok));
}
for (const [needed_by, ok] of [['2026-12-15', false], ['2026-12-16', true], ['2026-12-17', true], ['', false]]) {
  test(`needed_by ${needed_by || '(empty)'} -> ${ok ? 'valid' : 'invalid'}`, () => {
    assert.equal(isValidRequest({ ...row, needed_by }, TODAY), ok);
  });
}
for (const field of ['city', 'hospital', 'contact']) {
  test(`missing ${field} is invalid`, () => assert.equal(isValidRequest({ ...row, [field]: '' }, TODAY), false));
}
