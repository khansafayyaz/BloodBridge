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
  // null until the statistics RPC answers: an unknown figure is never shown as 0.
  publicStats: null
};
