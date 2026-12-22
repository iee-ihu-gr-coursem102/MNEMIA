(function () {
  'use strict';

  /**
   * Εμφανίζει ή αποκρύπτει ένα σύνολο στοιχείων DOM βάσει συνθήκης.
   * @param {string} selector
   * @param {boolean} visible
   * @returns {void}
   */
  function toggleNodes(selector, visible) {
    const nodes = document.querySelectorAll(selector);
    for (const node of nodes) {
      if (node instanceof HTMLElement) node.hidden = !visible;
    }
  }

  /**
   * Εφαρμόζει την κατάσταση αυθεντικοποίησης και RBAC στα στοιχεία πλοήγησης (Sprint 2).
   * @param {Object | null} user
   * @returns {void}
   */
  function applyNavbarState(user) {
    const isAuth = Boolean(user);
    const isAdminOrStaff = Boolean(isAuth && (user.role === 'Admin' || user.is_staff));
    toggleNodes('[data-auth-only]', isAuth);
    toggleNodes('[data-guest-only]', !isAuth);
    toggleNodes('[data-role="admin_or_staff"]', isAdminOrStaff);
  }

  /**
   * Εκτελεί ασύγχρονη αποσύνδεση μέσω REST API και ανακατευθύνει στην αρχική.
   * @param {HTMLButtonElement} button
   * @returns {Promise<void>}
   */
  async function handleLogout(button) {
    button.disabled = true;
    try {
      await window.MnemiaApi.logout();
    } finally {
      window.location.href = button.dataset.logoutRedirect || '/';
    }
  }

  /**
   * Αρχικοποιεί τη δυναμική γραμμή πλοήγησης.
   * @returns {Promise<void>}
   */
  async function initNavbar() {
    const logoutBtn = document.getElementById('mnemia-logout-btn');
    if (logoutBtn instanceof HTMLButtonElement) {
      logoutBtn.addEventListener('click', () => handleLogout(logoutBtn));
    }
    window.addEventListener(window.MnemiaApi.AUTH_EVENT, (event) => {
      applyNavbarState(event.detail ? event.detail.user : null);
    });
    if (!window.MnemiaApi.getToken()) {
      applyNavbarState(null);
      return;
    }
    applyNavbarState(window.MnemiaApi.getCachedUser());
    await window.MnemiaApi.fetchCurrentAccount();
  }

  document.addEventListener('DOMContentLoaded', initNavbar);
})();