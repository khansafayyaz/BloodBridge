/* Shared, mutable application state (single object so every module sees the same values). */

export function emptyCache() {
  return {
    profiles: [],
    directory: [],
    requests: [],
    publicRequests: [],
    responses: [],
    donations: [],
    notifications: [],
    contacts: [],
    donationStatus: null,
    settings: {}
  };
}

export const state = {
  currentUser: null,
  activePage: 'dashboard',
  selectedRole: 'donor',
  cache: emptyCache(),
  publicStats: { donor_count: 0, request_count: 0, fulfilled_count: 0 }
};
