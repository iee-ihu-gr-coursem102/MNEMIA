(function () {
  'use strict';

  /** @type {string} */
  const API_URL = '/api/v1/role-applications/';

  /**
   * Δημιουργεί DOM στοιχείο με προαιρετική κλάση και κείμενο.
   * @param {string} tag
   * @param {string} [className='']
   * @param {string} [text='']
   * @returns {HTMLElement}
   */
  function el(tag, className = '', text = '') {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  /**
   * Εμφανίζει μήνυμα κατάστασης στο #role-app-status.
   * @param {HTMLElement} statusEl
   * @param {string} msg
   * @param {'ok'|'err'} [kind='err']
   * @returns {void}
   */
  function setStatus(statusEl, msg, kind = 'err') {
    statusEl.textContent = msg;
    statusEl.className = `api-status-msg ${kind}`;
    statusEl.hidden = false;
  }

  /**
   * Εμφανίζει προτροπή σύνδεσης όταν απουσιάζει έγκυρο Bearer token.
   * @param {HTMLElement} statusEl
   * @param {HTMLFormElement} formEl
   * @returns {void}
   */
  function showLoginPrompt(statusEl, formEl) {
    formEl.hidden = true;
    statusEl.replaceChildren(document.createTextNode('Απαιτείται σύνδεση για υποβολή αίτησης ρόλου. '));
    const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Σύνδεση →'));
    link.href = `/login/?next=${encodeURIComponent('/account/role-application/')}`;
    statusEl.appendChild(link);
    statusEl.className = 'api-status-msg err';
    statusEl.hidden = false;
  }

  /**
   * Μορφοποιεί αναλυτικά σφάλματα πεδίων από την απόκριση του REST API.
   * @param {unknown} err
   * @returns {string}
   */
  function formatApiError(err) {
    if (err instanceof window.MnemiaApi.ApiClientError && err.details && err.details.fields) {
      const entries = Object.entries(/** @type {Record<string, string[]>} */ (err.details.fields));
      const parts = entries.map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(' ') : msgs}`);
      if (parts.length) return `${err.message} (${parts.join(' | ')})`;
    }
    return err instanceof Error ? err.message : 'Παρουσιάστηκε σφάλμα επικοινωνίας.';
  }

  /**
   * Εκτελεί ανάκληση εκκρεμούς αίτησης (DELETE) και επαναφορτώνει τη λίστα.
   * @param {number} appId
   * @param {HTMLButtonElement} btn
   * @param {HTMLElement} statusEl
   * @param {() => Promise<void>} reloadFn
   * @returns {Promise<void>}
   */
  async function handleWithdrawClick(appId, btn, statusEl, reloadFn) {
    btn.disabled = true;
    try {
      await window.MnemiaApi.request(`${API_URL}${appId}/`, { method: 'DELETE' });
      setStatus(statusEl, 'Η εκκρεμής αίτηση ανακλήθηκε.', 'ok');
      await reloadFn();
    } catch (err) {
      setStatus(statusEl, formatApiError(err), 'err');
      btn.disabled = false;
    }
  }

  /**
   * Κατασκευάζει κουμπί ανάκλησης για εκκρεμή αίτηση ρόλου.
   * @param {number} appId
   * @param {HTMLElement} statusEl
   * @param {() => Promise<void>} reloadFn
   * @returns {HTMLButtonElement}
   */
  function buildWithdrawButton(appId, statusEl, reloadFn) {
    const btn = /** @type {HTMLButtonElement} */ (el('button', 'exhibition-reset', 'Ανάκληση αίτησης'));
    btn.type = 'button';
    btn.addEventListener('click', () => handleWithdrawClick(appId, btn, statusEl, reloadFn));
    return btn;
  }

  /**
   * Δημιουργεί κάρτα προβολής για μία υποβληθείσα αίτηση ρόλου.
   * @param {Object} app
   * @param {HTMLElement} statusEl
   * @param {() => Promise<void>} reloadFn
   * @returns {HTMLElement}
   */
  function buildApplicationItem(app, statusEl, reloadFn) {
    const row = el('article', 'favorite-card');
    const body = el('div', 'favorite-details');
    body.appendChild(el('h3', '', `${app.requested_role} · ${app.status_label}`));
    const meta = app.organization ? `${app.full_name} — ${app.organization}` : app.full_name;
    body.appendChild(el('p', '', meta));
    if (app.review_note) body.appendChild(el('p', '', `Σημείωση διαχειριστή: ${app.review_note}`));
    const docText = app.has_document ? 'Βεβαίωση αποθηκευμένη με ασφάλεια.' : 'Το αρχείο έχει αφαιρεθεί.';
    body.appendChild(el('p', '', docText));
    if (app.status === 'pending') body.appendChild(buildWithdrawButton(app.id, statusEl, reloadFn));
    row.appendChild(body);
    return row;
  }

  /**
   * Ανακτά και αποδίδει τη λίστα αιτήσεων του συνδεδεμένου χρήστη.
   * @param {HTMLElement} listEl
   * @param {HTMLElement} statusEl
   * @param {HTMLFormElement} formEl
   * @returns {Promise<void>}
   */
  async function loadApplications(listEl, statusEl, formEl) {
    try {
      const data = await window.MnemiaApi.request(`${API_URL}?scope=mine&limit=50`, { method: 'GET' });
      const items = Array.isArray(data.results) ? data.results : [];
      const reloadFn = () => loadApplications(listEl, statusEl, formEl);
      const nodes = items.map((app) => buildApplicationItem(app, statusEl, reloadFn));
      listEl.replaceChildren(...(nodes.length ? nodes : [el('p', '', 'Δεν έχεις υποβάλει ακόμη αιτήσεις.')]));
    } catch (err) {
      if (err instanceof window.MnemiaApi.ApiClientError && err.status === 401) {
        showLoginPrompt(statusEl, formEl);
      } else {
        setStatus(statusEl, formatApiError(err), 'err');
      }
    }
  }

  /**
   * Υποβάλλει τη φόρμα ως multipart/form-data μέσω window.MnemiaApi.
   * @param {SubmitEvent} event
   * @param {HTMLFormElement} formEl
   * @param {HTMLButtonElement} submitBtn
   * @param {HTMLElement} statusEl
   * @param {HTMLElement} listEl
   * @returns {Promise<void>}
   */
  async function handleFormSubmit(event, formEl, submitBtn, statusEl, listEl) {
    event.preventDefault();
    submitBtn.disabled = true;
    try {
      await window.MnemiaApi.request(API_URL, { method: 'POST', body: new FormData(formEl) });
      formEl.reset();
      setStatus(statusEl, 'Η αίτηση υποβλήθηκε και βρίσκεται σε αναμονή ελέγχου.', 'ok');
      await loadApplications(listEl, statusEl, formEl);
    } catch (err) {
      setStatus(statusEl, formatApiError(err), 'err');
    } finally {
      submitBtn.disabled = false;
    }
  }

  /**
   * Αρχικοποιεί τη σελίδα αιτήσεων αναβάθμισης ρόλου.
   * @returns {void}
   */
  function initRoleApplicationPage() {
    const formEl = /** @type {HTMLFormElement | null} */ (document.getElementById('role-app-form'));
    const statusEl = /** @type {HTMLElement | null} */ (document.getElementById('role-app-status'));
    const listEl = /** @type {HTMLElement | null} */ (document.getElementById('role-app-list'));
    const submitBtn = /** @type {HTMLButtonElement | null} */ (document.getElementById('role-app-submit'));
    if (!formEl || !statusEl || !listEl || !submitBtn) return;
    if (!window.MnemiaApi.getToken()) {
      showLoginPrompt(statusEl, formEl);
      return;
    }
    formEl.addEventListener('submit', (e) => handleFormSubmit(e, formEl, submitBtn, statusEl, listEl));
    loadApplications(listEl, statusEl, formEl);
  }

  document.addEventListener('DOMContentLoaded', initRoleApplicationPage);
})();