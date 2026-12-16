/* BloodBridge: Donor workspace: matching requests and donation history. */
import { supabase } from '../core/supabase.js';
import { $, fail, guardedSubmit, toast } from '../core/ui.js';
import { refreshData } from '../core/data.js';
import { pageIntro, requestTable } from '../core/components.js';
import { renderPage } from '../core/router.js';
import { dateLabel, esc, today } from '../lib/format.js';
import { isOpenMatchFor } from '../lib/request-rules.js';
import { state } from '../core/state.js';

/* ---- Donor Requests ---- */
export function renderDonorRequests() {
  const list = state.cache.requests.filter(request => isOpenMatchFor(request, state.currentUser));

  return pageIntro(
    'DONOR REQUESTS',
    'Requests that may match you.',
    'Showing open requests with your registered blood group and city.'
  ) + `
    <div class="notice warning">
      A search match is not a clinical compatibility decision.
    </div>
    ${requestTable(list, true)}`;
}

/* ---- Donation History ---- */
export function renderHistory() {
  const list = state.cache.donations.filter(
    donation => donation.donor_id === state.currentUser.id
  );

  return pageIntro(
    'YOUR CONTRIBUTION',
    'Donation history.',
    'Only add a record after a donation has been confirmed by the healthcare facility.'
  ) + `
    <div class="panel">
      <div class="panel-heading">
        <h3>Confirmed donation records</h3>
        <button data-add-donation>＋ Add record</button>
      </div>

      ${list.length ? `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>DATE</th><th>FACILITY</th><th>NOTE</th></tr>
            </thead>
            <tbody>
              ${list.map(donation => `
                <tr>
                  <td>${dateLabel(donation.donation_date)}</td>
                  <td>${esc(donation.facility)}</td>
                  <td>${esc(donation.note || '—')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      ` : '<div class="empty-state">No donation records yet.</div>'}
    </div>`;
}

/* ---- Donation Modal ---- */
export async function addDonation(event) {
  event.preventDefault();

  const form = new FormData(event.currentTarget);

  const { error } = await supabase
    .from('donation_history')
    .insert({
      donor_id: state.currentUser.id,
      donation_date: String(form.get('date')),
      facility: String(form.get('facility')).trim(),
      note: String(form.get('note') || '').trim()
    });

  if (error) {
    fail(error);
    return;
  }

  $('#modal').close();

  await refreshData();
  renderPage('history');

  toast('Donation record saved.', 'success');
}

export function openDonationModal() {
  $('#modal-content').innerHTML = `
    <h2>Add confirmed donation</h2>
    <p>Only add a record after the donation has been confirmed by a healthcare facility.</p>

    <form id="donation-form" class="modal-form">
      <div class="field">
        <label>Date</label>
        <input name="date" type="date" max="${today()}" required>
      </div>

      <div class="field">
        <label>Facility</label>
        <input name="facility" required maxlength="120">
      </div>

      <div class="field">
        <label>Note (optional)</label>
        <input name="note" maxlength="150">
      </div>

      <button class="btn btn-primary">Save record</button>
    </form>`;

  $('#modal').showModal();

  $('#donation-form').addEventListener('submit', guardedSubmit(addDonation));
}
