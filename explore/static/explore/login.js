(function () {
  'use strict';

  /**
   * Επικυρώνει ότι η διεύθυνση ανακατεύθυνσης είναι αυστηρά τοπική διαδρομή.
   * @returns {string}
   */
  function getSafeNextUrl() {
    const params = new URLSearchParams(window.location.search);
    const raw = (params.get('next') || '').trim();
    if (!raw || !raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) {
      return '/account/';
    }
    try {
      const resolved = new URL(raw, window.location.origin);
      if (resolved.origin !== window.location.origin) return '/account/';
      return `${resolved.pathname}${resolved.search}${resolved.hash}`;
    } catch (_err) {
      return '/account/';
    }
  }

  /**
   * @param {HTMLElement} statusEl
   * @param {string} msg
   * @returns {void}
   */
  function showError(statusEl, msg) {
    statusEl.textContent = msg;
    statusEl.className = 'api-status-msg err';
    statusEl.hidden = false;
  }

  /**
   * Αρχικοποιεί τη φόρμα σύνδεσης μέσω REST API.
   * @returns {Promise<void>}
   */
  async function initLogin() {
    const form = /** @type {HTMLFormElement | null} */ (document.getElementById('login-form'));
    const statusEl = document.getElementById('login-status');
    const submitBtn = /** @type {HTMLButtonElement | null} */ (document.getElementById('login-submit'));
    if (!form || !statusEl || !submitBtn) return;

    if (window.MnemiaApi.getToken()) {
      const existing = await window.MnemiaApi.fetchCurrentAccount();
      if (existing && existing.user) {
        window.location.href = getSafeNextUrl();
        return;
      }
    }

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      statusEl.hidden = true;
      const username = /** @type {HTMLInputElement} */ (document.getElementById('id_username')).value.trim();
      const password = /** @type {HTMLInputElement} */ (document.getElementById('id_password')).value;
      if (!username || !password) {
        showError(statusEl, 'Συμπλήρωσε όνομα χρήστη και κωδικό.');
        return;
      }
      submitBtn.disabled = true;
      try {
        const data = await window.MnemiaApi.sendJson(
          '/api/v1/auth/login/',
          'POST',
          { username, password },
          { auth: false }
        );
        window.MnemiaApi.setAuth(data.access_token, data.user);
        window.location.href = getSafeNextUrl();
      } catch (err) {
        showError(statusEl, err instanceof Error ? err.message : 'Αποτυχία σύνδεσης.');
        submitBtn.disabled = false;
      }
    });
  }

  document.addEventListener('DOMContentLoaded', initLogin);
})();