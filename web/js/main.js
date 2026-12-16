/* BloodBridge: Application entry point: start-up sequence. */
import { supabase } from './core/supabase.js';
import { observeLabels, $, fail, isConfigured, toast } from './core/ui.js';
import { showAuth, showPublic } from './core/views.js';
import { loadPublicData } from './core/data.js';
import { bindGlobal } from './core/events.js';
import { loadSessionProfile } from './features/auth.js';
import { state } from './core/state.js';

/* ---- Application Initialization ---- */
function currentView() {
  if (!$('#app-view').classList.contains('hidden')) return 'app';
  if (!$('#auth-view').classList.contains('hidden')) return 'auth';
  return 'public';
}

function markAppState(state) {
  document.documentElement.dataset.appState = state;
}

async function init() {
  markAppState('starting');
  observeLabels();
  bindGlobal();

  if (!isConfigured()) {
    showPublic();

    toast(
      'Setup required: add your Supabase URL and anon key in config.js.',
      'error'
    );

    markAppState('ready');
    return;
  }

  try {
    await loadPublicData();

    /*
      Register listener before checking the session.
    */

    supabase.auth.onAuthStateChange(event => {

      if (event === 'PASSWORD_RECOVERY') {
        showAuth('reset');
      }

      if (event === 'SIGNED_OUT') {
        state.currentUser = null;
        showPublic();
      }
    });

    const isRecovery =
      location.hash.includes('type=recovery') ||
      location.search.includes('type=recovery');

    if (isRecovery) {
      showAuth('reset');
      return;
    }

    const {
      data: { session },
      error
    } = await supabase.auth.getSession();

    if (error) throw error;

    // The public view is already rendered by loadPublicData(). Never replace a view the visitor opened
    // while start-up requests were pending (DEF-01); only restore a saved session.
    if (session?.user && !state.currentUser) {
      await loadSessionProfile(session.user);
    }

  } catch (error) {
    fail(error, 'Blood Bridge could not initialize.');
    if (currentView() === 'public') showPublic();
  } finally {
    markAppState('ready');
  }
}

/* ---- Start Application ---- */
window.addEventListener('unhandledrejection', event => {
  event.preventDefault();
  fail(event.reason);
});

document.addEventListener('DOMContentLoaded', init);
