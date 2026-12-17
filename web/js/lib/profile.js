/* Profile construction rules. Pure functions, unit-tested in tests/unit/profile.test.mjs. */

/**
 * Builds the profile row created at sign-in when the signup trigger did not create one (DEF-07).
 * Never sends '' for constrained columns and never lets client metadata request an elevated role.
 */
export function profileFromMetadata(authUser) {
  const metadata = authUser.user_metadata || {};
  const isDonor = metadata.role === 'donor';
  return {
    id: authUser.id,
    full_name: metadata.full_name || metadata.name || authUser.email?.split('@')[0] || 'User',
    phone: metadata.phone || '',
    city: metadata.city || '',
    area: metadata.area || '',
    role: isDonor ? 'donor' : 'requester',
    blood_group: isDonor && metadata.blood_group ? metadata.blood_group : null,
    age: Number(metadata.age) || null,
    relationship: metadata.relationship || '',
    verified: false,
    availability: false
  };
}
