(function () {
  'use strict';

  /**
   * Εμφανίζει σφάλμα και προαιρετική λίστα λεπτομερειών επικύρωσης.
   * @param {HTMLElement} statusEl
   * @param {string} msg
   * @param {string[]} [messages=[]]
   * @returns {void}
   */
  function showErrors(statusEl, msg, messages = []) {
    statusEl.replaceChildren(document.createTextNode(msg));
    if (messages.length) {
      const ul = document.createElement('ul');
      for (const item of messages) {
        const li = document.createElement('li');
        li.textContent = item;
        ul.appendChild(li);
      }
      statusEl.appendChild(ul);
    }
    statusEl.className = 'api-status-msg err';
    statusEl.hidden = false;
  }

  /**
   * Αρχικοποιεί τη φόρμα εγγραφής μέσω REST API.
   * @returns {Promise<void>}
   */
  async function initRegister() {
    const form = /** @type {HTMLFormElement | null} */ (document.getElementById('register-form'));
    const statusEl = document.getElementById('register-status');
    const submitBtn = /** @type {HTMLButtonElement | null} */ (document.getElementById('register-submit'));
    if (!form || !statusEl || !submitBtn) return;

    if (window.MnemiaApi.getToken()) {
      const existing = await window.MnemiaApi.fetchCurrentAccount();
      if (existing && existing.user) {
        window.location.href = '/account/';
        return;
      }
    }

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      statusEl.hidden = true;
      const username = /** @type {HTMLInputElement} */ (document.getElementById('id_username')).value.trim();
      const email = /** @type {HTMLInputElement} */ (document.getElementById('id_email')).value.trim();
      const firstName = /** @type {HTMLInputElement} */ (document.getElementById('id_first_name')).value.trim();
      const p1 = /** @type {HTMLInputElement} */ (document.getElementById('id_password1')).value;
      const p2 = /** @type {HTMLInputElement} */ (document.getElementById('id_password2')).value;
      if (!username || !email || !p1) {
        showErrors(statusEl, 'Συμπλήρωσε όλα τα υποχρεωτικά πεδία.');
        return;
      }
      if (p1 !== p2) {
        showErrors(statusEl, 'Οι κωδικοί πρόσβασης δεν ταιριάζουν.');
        return;
      }
      submitBtn.disabled = true;
      try {
        const data = await window.MnemiaApi.sendJson(
          '/api/v1/auth/register/',
          'POST',
          { username, email, first_name: firstName, password: p1 },
          { auth: false }
        );
        window.MnemiaApi.setAuth(data.access_token, data.user);
        window.location.href = '/account/';
      } catch (err) {
        const details = err instanceof window.MnemiaApi.ApiClientError && err.details && Array.isArray(err.details.messages)
          ? err.details.messages
          : [];
        showErrors(statusEl, err instanceof Error ? err.message : 'Αποτυχία εγγραφής.', details);
        submitBtn.disabled = false;
      }
    });
  }

  document.addEventListener('DOMContentLoaded', initRegister);
})();