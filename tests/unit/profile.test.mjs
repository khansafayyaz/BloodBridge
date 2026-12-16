// Unit tests for web/js/lib/profile.js (DEF-07 fallback profile; decision table over role metadata)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { profileFromMetadata } from '../../web/js/lib/profile.js';

const user = (meta, email = 'amina@example.test') => ({ id: 'u1', email, user_metadata: meta });

test('requester metadata gives null blood group (not the empty string rejected by the database)', () => {
  const p = profileFromMetadata(user({ role: 'requester', blood_group: '' }));
  assert.equal(p.role, 'requester');
  assert.equal(p.blood_group, null);
});

test('donor keeps its blood group and numeric age', () => {
  const p = profileFromMetadata(user({ role: 'donor', blood_group: 'O-', age: '30' }));
  assert.deepEqual([p.role, p.blood_group, p.age], ['donor', 'O-', 30]);
});

for (const role of ['admin', 'ADMIN', '', undefined, 'superuser']) {
  test(`metadata role ${JSON.stringify(role)} never yields an elevated role`, () => {
    assert.equal(profileFromMetadata(user({ role })).role, 'requester');
  });
}

test('blood group is ignored for non-donors', () => {
  assert.equal(profileFromMetadata(user({ role: 'requester', blood_group: 'A+' })).blood_group, null);
});

test('name falls back to metadata.name, then the e-mail local part, then "User"', () => {
  assert.equal(profileFromMetadata(user({ name: 'Hamza' })).full_name, 'Hamza');
  assert.equal(profileFromMetadata(user({})).full_name, 'amina');
  assert.equal(profileFromMetadata({ id: 'x', user_metadata: {} }).full_name, 'User');
});

test('new fallback profiles are unverified and unavailable', () => {
  const p = profileFromMetadata(user({ role: 'donor', blood_group: 'B+' }));
  assert.equal(p.verified, false);
  assert.equal(p.availability, false);
});

test('missing or invalid age becomes null', () => {
  assert.equal(profileFromMetadata(user({ age: '' })).age, null);
  assert.equal(profileFromMetadata(user({ age: 'abc' })).age, null);
});
