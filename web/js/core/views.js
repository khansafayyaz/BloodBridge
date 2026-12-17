/* BloodBridge: Switching between the public, authentication and signed-in views. */
import { $ } from './ui.js';
import { renderPage, renderSidebar } from './router.js';
import { renderAuth } from '../features/auth.js';
import { renderPublicRequests, updatePublicStats } from '../features/public.js';
import { initials, roleLabel } from '../lib/format.js';
import { state } from './state.js';

/* ---- View Management ---- */
export function setView(view) {
  $('#public-view').classList.toggle('hidden', view !== 'public');
  $('#auth-view').classList.toggle('hidden', view !== 'auth');
  $('#app-view').classList.toggle('hidden', view !== 'app');
  $('.site-footer').classList.toggle('hidden', view !== 'public');
  // The public site header belongs to the public view only (DEF-23).
  $('.site-header').classList.toggle('hidden', view !== 'public');

  window.scrollTo(0, 0);
}

export function showPublic() {
  setView('public');
  updatePublicStats();
  renderPublicRequests();
}

export function showAuth(mode = 'login', role = 'donor') {
  state.selectedRole = role;
  setView('auth');
  renderAuth(mode);
}

export function showApp() {
  setView('app');

  $('#user-name').textContent = state.currentUser.full_name;
  $('#user-role').textContent = roleLabel(state.currentUser.role);
  $('#user-avatar').textContent = initials(state.currentUser.full_name);

  $('#today-date').textContent = new Date().toLocaleDateString(
    undefined,
    { weekday: 'short', month: 'short', day: 'numeric' }
  );

  renderSidebar();
  renderPage('dashboard');
}
