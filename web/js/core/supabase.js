/* BloodBridge: Supabase client created from the browser configuration (web/js/config.js). */

// supabase-js is self-hosted (web/js/vendor/supabase.js, version pinned by package-lock.json; DEF-13).
const { createClient } = window.supabase;

/* ---- Configuration ---- */
export const CONFIG = {
  url: window.BLOOD_BRIDGE_SUPABASE_URL || '',
  anonKey: window.BLOOD_BRIDGE_SUPABASE_ANON_KEY || ''
};

export const supabase = CONFIG.url && CONFIG.anonKey
  ? createClient(CONFIG.url, CONFIG.anonKey)
  : null;
