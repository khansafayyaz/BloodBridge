// Unit tests for web/js/lib/format.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bloodGroups, esc, groupOptions, initials, roleLabel, today } from '../../web/js/lib/format.js';

test('esc neutralises HTML metacharacters (XSS prevention)', () => {
  assert.equal(esc('<img src=x onerror="alert(1)">'), '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;');
  assert.equal(esc("O'Brien & Co"), 'O&#39;Brien &amp; Co');
});

test('esc treats null/undefined as empty and stringifies numbers', () => {
  assert.equal(esc(null), '');
  assert.equal(esc(undefined), '');
  assert.equal(esc(5), '5');
});

for (const [name, expected] of [['Amina Shah', 'AS'], ['  hamza   ali khan ', 'HA'], ['Zoya', 'Z']]) {
  test(`initials(${JSON.stringify(name)}) = ${expected}`, () => assert.equal(initials(name), expected));
}

for (const [role, label] of [['admin', 'Administrator'], ['donor', 'Blood donor'], ['requester', 'Requester'], ['x', 'Requester']]) {
  test(`roleLabel(${role}) = ${label}`, () => assert.equal(roleLabel(role), label));
}

test('there are exactly the eight ABO/Rh groups', () => {
  assert.deepEqual(bloodGroups, ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']);
});

test('groupOptions marks only the selected group', () => {
  const html = groupOptions('AB-');
  assert.equal((html.match(/selected/g) || []).length, 1);
  assert.match(html, /value="AB-" selected/);
});

test('today() returns the local calendar date as YYYY-MM-DD', () => {
  assert.match(today(), /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(today(new Date(2026, 0, 31, 23, 59)), '2026-01-31');
});
