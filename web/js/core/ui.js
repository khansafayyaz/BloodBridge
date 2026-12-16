/* BloodBridge: DOM helpers, toasts, error reporting and the guarded action runner. */
import { supabase } from './supabase.js';

/* ---- Helpers ---- */
export const $ = (selector, root = document) => root.querySelector(selector);

/* ---- Accessible form labels (DEF-15) ----
   Templates render <div class="field"><label>Text</label><input ...></div>. Link each label to its control so
   assistive technology announces the field name. Runs for every rendered subtree via a MutationObserver. */
let labelSequence = 0;

export function associateLabels(root = document) {
  root.querySelectorAll?.('.field').forEach(field => {
    const label = field.querySelector(':scope > label');
    const control = field.querySelector(':scope > input, :scope > select, :scope > textarea');
    if (!label || !control || label.htmlFor) return;
    if (!control.id) {
      labelSequence += 1;
      control.id = `field-${control.name || 'input'}-${labelSequence}`;
    }
    label.htmlFor = control.id;
  });
}

export function observeLabels() {
  associateLabels(document);
  new MutationObserver(records => {
    for (const record of records) {
      record.addedNodes.forEach(node => {
        if (node.nodeType === Node.ELEMENT_NODE) associateLabels(node.parentElement || node);
      });
    }
  }).observe(document.body, { childList: true, subtree: true });
}


export const isConfigured = () => !!supabase;

export function toast(message, type = '') {
  const region = $('#toast-region');
  if (!region) {
    console.log(message);
    return;
  }

  const element = document.createElement('div');
  element.className = `toast ${type}`;
  element.setAttribute('role', type === 'error' ? 'alert' : 'status');
  element.textContent = message;
  region.append(element);

  setTimeout(() => element.remove(), 3600);
}

export function fail(error, fallback = 'Something went wrong. Please try again.') {
  console.error(error);
  toast(error?.message || fallback, 'error');
}

/*
  Runs a user action with in-flight protection (DEF-16) and error reporting (DEF-08).
  The triggering control (or every button of a form) is disabled until the action settles.
*/
export async function runAction(trigger, action, fallback) {
  const controls = !trigger ? [] :
    trigger.tagName === 'FORM' ? [...trigger.querySelectorAll('button')] : [trigger];

  if (controls.some(control => control.dataset.busy === 'true')) return undefined;

  const previous = controls.map(control => control.disabled);
  controls.forEach(control => {
    control.dataset.busy = 'true';
    control.disabled = true;
    control.setAttribute('aria-busy', 'true');
  });

  try {
    return await action();
  } catch (error) {
    fail(error, fallback);
    return undefined;
  } finally {
    controls.forEach((control, index) => {
      delete control.dataset.busy;
      control.disabled = previous[index];
      control.removeAttribute('aria-busy');
    });
  }
}

// Wraps a submit handler so the form cannot be submitted twice and failures are reported.
export const guardedSubmit = handler => event => {
  event.preventDefault();
  return runAction(event.currentTarget, () => handler(event));
};

export function ready() {
  if (!isConfigured()) {
    toast('Please configure Supabase in config.js first.', 'error');
    return false;
  }
  return true;
}
