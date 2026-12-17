/* BloodBridge: Workspace navigation: sidebar, page rendering and per-page event binding. */
import { supabase } from './supabase.js';
import { $, fail, guardedSubmit, runAction, toast } from './ui.js';
import { notificationsForMe, refreshData } from './data.js';
import { renderDashboard } from '../features/dashboard.js';
import { renderNotifications, renderProfile } from '../features/account.js';
import { renderDonorRequests, renderHistory } from '../features/donor.js';
import { renderCreate, renderDonorResults, renderFind, renderMyRequests } from '../features/requester.js';
import { renderAdminRequestTable, renderAdminRequests, renderAnalytics, renderUserTable, renderUsers } from '../features/admin.js';
import { createRequest, saveInterval, saveProfile } from '../features/actions.js';
import { state } from './state.js';

/* ---- Sidebar ---- */
export function renderSidebar() {
  const menus = {
    donor: [
      ['dashboard', '▦', 'Dashboard'],
      ['profile', '♙', 'My profile'],
      ['requests', '✚', 'Blood requests'],
      ['history', '◷', 'Donation history'],
      ['notifications', '✉', 'Notifications']
    ],

    requester: [
      ['dashboard', '▦', 'Dashboard'],
      ['find', '⌕', 'Find donors'],
      ['create', '＋', 'Create request'],
      ['myrequests', '▤', 'My requests'],
      ['notifications', '✉', 'Notifications'],
      ['profile', '♙', 'My profile']
    ],

    admin: [
      ['dashboard', '▦', 'Overview'],
      ['users', '♙', 'User management'],
      ['requests', '✚', 'Request management'],
      ['analytics', '▥', 'Analytics'],
      ['notifications', '✉', 'Notifications']
    ]
  };

  $('#side-nav').innerHTML =
    (menus[state.currentUser.role] || menus.requester)
      .map(([key, icon, label]) => `
        <button data-page="${key}" class="${state.activePage === key ? 'active' : ''}"
          ${state.activePage === key ? 'aria-current="page"' : ''}>
          <span aria-hidden="true">${icon}</span>${label}
        </button>
      `).join('');

  const unread = notificationsForMe().filter(notification => !notification.is_read).length;
  const badge = $('#notification-count');

  badge.textContent = unread > 99 ? '99+' : String(unread);
  badge.style.display = unread ? 'grid' : 'none';
  $('#notification-button').setAttribute('aria-label',
    unread ? `Notifications (${unread} unread)` : 'Notifications');
}

/* ---- Page Rendering ---- */
export function renderPage(page) {
  const allowed = {
    donor: ['dashboard', 'profile', 'requests', 'history', 'notifications'],
    requester: ['dashboard', 'profile', 'find', 'create', 'myrequests', 'notifications'],
    admin: ['dashboard', 'users', 'requests', 'analytics', 'notifications']
  };

  if (!allowed[state.currentUser.role]?.includes(page)) {
    page = 'dashboard';
  }

  state.activePage = page;
  renderSidebar();

  const pageNames = {
    dashboard: 'Dashboard',
    profile: 'My profile',
    requests: state.currentUser.role === 'admin' ? 'Request management' : 'Blood requests',
    history: 'Donation history',
    find: 'Find donors',
    create: 'Create request',
    myrequests: 'My requests',
    notifications: 'Notifications',
    users: 'User management',
    analytics: 'Analytics'
  };

  $('#page-name').textContent = pageNames[page] || 'Dashboard';

  const pages = {
    dashboard: renderDashboard,
    profile: renderProfile,
    requests: state.currentUser.role === 'admin'
      ? renderAdminRequests
      : renderDonorRequests,
    history: renderHistory,
    find: renderFind,
    create: renderCreate,
    myrequests: renderMyRequests,
    notifications: renderNotifications,
    users: renderUsers,
    analytics: renderAnalytics
  };

  $('#app-content').innerHTML =
    (pages[page] || renderDashboard)();

  bindPageEvents();
}

/* ---- Page Event Binding ---- */
export function bindPageEvents() {
  if (state.activePage === 'find') {
    ['filter-group', 'filter-city', 'filter-area',
      'filter-availability'].forEach(id => {
      const element = $('#' + id);

      element.addEventListener(
        id.startsWith('filter-') && id !== 'filter-group'
          ? 'input'
          : 'change',
        renderDonorResults
      );
    });

    renderDonorResults();
  }

  if (state.activePage === 'create') {
    $('#request-form').addEventListener('submit', guardedSubmit(createRequest));
  }

  if (state.activePage === 'profile') {
    $('#profile-form').addEventListener('submit', guardedSubmit(saveProfile));
  }

  if (state.activePage === 'analytics') {
    $('#interval-form').addEventListener('submit', guardedSubmit(saveInterval));
  }

  if (state.activePage === 'users') {
    renderUserTable();

    $('#user-search').addEventListener('input', renderUserTable);
    $('#user-role-filter').addEventListener('change', renderUserTable);
  }

  if (state.activePage === 'requests' && state.currentUser.role === 'admin') {
    renderAdminRequestTable();

    $('#request-status-filter').addEventListener(
      'change', renderAdminRequestTable
    );

    $('#request-search').addEventListener(
      'input', renderAdminRequestTable
    );
  }

  if (state.activePage === 'dashboard' && state.currentUser.role === 'donor') {
    $('#availability-toggle')?.addEventListener('change', event => runAction(event.target, async () => {
      const newValue = event.target.checked;

      const { error } = await supabase
        .from('profiles')
        .update({ availability: newValue })
        .eq('id', state.currentUser.id);

      if (error) {
        fail(error);
        event.target.checked = !newValue;
        return;
      }

      state.currentUser.availability = newValue;

      await refreshData();
      toast('Availability updated.', 'success');
    }));
  }
}
