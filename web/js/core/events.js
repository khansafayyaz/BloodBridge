/* BloodBridge: Document-level event delegation for data-* actions and shell controls. */
import { supabase } from './supabase.js';
import { $, fail, guardedSubmit, runAction, toast } from './ui.js';
import { showAuth, showPublic } from './views.js';
import { renderPage } from './router.js';
import { renderAuth } from '../features/auth.js';
import { openHelp, submitContact } from '../features/public.js';
import { openDonationModal } from '../features/donor.js';
import { exportReport } from '../features/admin.js';
import { acceptRequest, markRead, sendDonorRequest, setAccountDisabled, setRequestStatus, verifyUser } from '../features/actions.js';
import { emptyCache, state } from './state.js';

/* ---- Click actions ----
   Each entry maps a data-* attribute to its handler. The first matching ancestor of the click target wins,
   in table order (same precedence as the original if/else chain). Data-changing handlers run through
   runAction() so the control is disabled while the request is in flight (DEF-16). */
const CLICK_ACTIONS = [
  ['[data-open]', el => showAuth(el.dataset.open, el.dataset.role || 'donor')],
  ['[data-auth-mode]', el => renderAuth(el.dataset.authMode)],
  ['[data-role-choice]', el => {
    state.selectedRole = el.dataset.roleChoice;
    renderAuth('signup');
  }],
  ['[data-page]', el => {
    if (!state.currentUser) return;
    renderPage(el.dataset.page);
    toggleMenu('#app-menu', '#sidebar', false);
  }],
  ['[data-public-group]', () => {
    state.selectedRole = 'requester';
    showAuth('signup', 'requester');
  }],
  ['[data-accept]', el => runAction(el, () => acceptRequest(el.dataset.accept))],
  ['[data-contact]', el => runAction(el, () => sendDonorRequest(el.dataset.contact))],
  ['[data-verify]', el => runAction(el, () => verifyUser(el.dataset.verify))],
  ['[data-toggle-disabled]', el => runAction(el, () =>
    setAccountDisabled(el.dataset.toggleDisabled, el.dataset.disabled === 'true'))],
  ['[data-set-status]', el => runAction(el, () => setRequestStatus(el.dataset.setStatus, el.dataset.status))],
  ['[data-fulfill]', el => runAction(el, () => setRequestStatus(el.dataset.fulfill, 'fulfilled'))],
  ['[data-cancel]', el => runAction(el, () => setRequestStatus(el.dataset.cancel, 'cancelled'))],
  ['[data-read]', el => runAction(el, () => markRead(el.dataset.read))],
  ['[data-add-donation]', () => openDonationModal()],
  ['[data-export-report]', () => exportReport()]
];

async function handleActionClick(event) {
  for (const [selector, handler] of CLICK_ACTIONS) {
    const element = event.target.closest(selector);
    if (element) {
      await handler(element);
      return;
    }
  }
}

/* Opens/closes a menu and keeps aria-expanded in sync (DEF-17). */
function toggleMenu(buttonSelector, menuSelector, force) {
  const open = $(menuSelector).classList.toggle('open', force);
  $(buttonSelector).setAttribute('aria-expanded', String(open));
}

/* ---- Global Events ---- */
export function bindGlobal() {
  $('#contact-form').addEventListener('submit', guardedSubmit(submitContact));

  document.addEventListener('click', handleActionClick);

  $('#mobile-menu').addEventListener('click', () => toggleMenu('#mobile-menu', '#main-nav'));

  $('#main-nav').addEventListener('click', event => {
    if (event.target.tagName === 'A') toggleMenu('#mobile-menu', '#main-nav', false);
  });

  $('#back-home').addEventListener('click', showPublic);

  $('#logout').addEventListener('click', async () => {
    const { error } = await supabase.auth.signOut();

    if (error) {
      fail(error);
      return;
    }

    state.currentUser = null;

    state.cache = emptyCache();

    showPublic();
    toast('You have signed out.');
  });

  $('#app-menu').addEventListener('click', () => toggleMenu('#app-menu', '#sidebar'));

  $('#modal-close').addEventListener('click', () => {
    $('#modal').close();
  });

  $('#modal').addEventListener('click', event => {
    if (event.target === $('#modal')) {
      $('#modal').close();
    }
  });

  $('#notification-button').addEventListener('click', () => {
    renderPage('notifications');
  });

  $('#help-link').addEventListener('click', event => {
    event.preventDefault();
    openHelp();
  });
}
