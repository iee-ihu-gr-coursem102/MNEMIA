(function () {
  'use strict';

  /** @type {number} */
  const PAGE_SIZE = 12;

  /**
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
   * Εμφανίζει προτροπή σύνδεσης όταν λείπει Bearer token.
   * @param {HTMLElement} statusEl
   * @returns {void}
   */
  function showLoginPrompt(statusEl) {
    statusEl.replaceChildren();
    statusEl.appendChild(document.createTextNode('Απαιτείται σύνδεση για την προβολή των δημόσιων εκθέσεων. '));
    const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Σύνδεση →'));
    link.href = `/login/?next=${encodeURIComponent('/exhibitions/')}`;
    statusEl.appendChild(link);
    statusEl.hidden = false;
  }

  /**
   * Δημιουργεί κάρτα έκθεσης.
   * @param {Object} ex
   * @returns {HTMLElement}
   */
  function buildCard(ex) {
    const card = el('article', 'favorite-card');
    const body = el('div', 'favorite-details');
    body.appendChild(el('h3', '', ex.title));
    const desc = (ex.description || 'Δεν έχει προστεθεί περιγραφή.').slice(0, 160);
    body.appendChild(el('p', '', desc));
    const meta = el('p', 'exhibition-meta');
    meta.append(
      document.createTextNode('Επιμελητής: '),
      el('strong', '', ex.owner),
      document.createTextNode(' · Εκθέματα: '),
      el('strong', '', String(ex.items_count || 0))
    );
    body.appendChild(meta);
    const link = /** @type {HTMLAnchorElement} */ (el('a', 'account-button', 'Προβολή εκθεμάτων'));
    link.href = `/collections/${ex.id}/`;
    body.appendChild(link);
    card.appendChild(body);
    return card;
  }

  /**
   * Φορτώνει μια σελίδα εκθέσεων από το REST API.
   * @param {string} query
   * @param {string} sort
   * @param {number} page
   * @returns {Promise<void>}
   */
  async function loadExhibitions(query, sort, page) {
    const statusEl = /** @type {HTMLElement} */ (document.getElementById('exhibitions-status'));
    const countEl = /** @type {HTMLElement} */ (document.getElementById('exhibitions-count'));
    const grid = /** @type {HTMLElement} */ (document.getElementById('exhibitions-grid'));
    const emptyEl = /** @type {HTMLElement} */ (document.getElementById('exhibitions-empty'));
    const nav = /** @type {HTMLElement} */ (document.getElementById('exhibitions-pagination'));
    statusEl.hidden = true;
    const params = new URLSearchParams({
      sort,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    });
    if (query) params.set('q', query);
    try {
      const data = await window.MnemiaApi.request(`/api/v1/exhibitions/?${params.toString()}`, { method: 'GET' });
      const items = Array.isArray(data.results) ? data.results : [];
      const total = data.count || 0;
      countEl.replaceChildren(
        document.createTextNode('Βρέθηκαν '),
        el('strong', '', String(total)),
        document.createTextNode(' δημόσιες εκθέσεις.')
      );
      countEl.hidden = false;
      grid.replaceChildren(...items.map(buildCard));
      emptyEl.hidden = items.length > 0;
      const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
      nav.replaceChildren();
      nav.hidden = totalPages <= 1;
      if (page > 1) {
        const prev = /** @type {HTMLAnchorElement} */ (el('a', '', 'Προηγούμενη'));
        prev.href = '#';
        prev.addEventListener('click', (e) => { e.preventDefault(); loadExhibitions(query, sort, page - 1); });
        nav.appendChild(prev);
      }
      if (totalPages > 1) nav.appendChild(el('span', '', `Σελίδα ${page} από ${totalPages}`));
      if (page < totalPages) {
        const next = /** @type {HTMLAnchorElement} */ (el('a', '', 'Επόμενη'));
        next.href = '#';
        next.addEventListener('click', (e) => { e.preventDefault(); loadExhibitions(query, sort, page + 1); });
        nav.appendChild(next);
      }
    } catch (err) {
      if (err instanceof window.MnemiaApi.ApiClientError && err.status === 401) {
        showLoginPrompt(statusEl);
      } else {
        statusEl.textContent = err instanceof Error ? err.message : 'Σφάλμα φόρτωσης εκθέσεων.';
        statusEl.hidden = false;
      }
    }
  }

  /**
   * Αρχικοποιεί τη σελίδα δημόσιων εκθέσεων.
   * @returns {void}
   */
  function initExhibitions() {
    const statusEl = /** @type {HTMLElement} */ (document.getElementById('exhibitions-status'));
    const form = /** @type {HTMLFormElement} */ (document.getElementById('exhibitions-search-form'));
    if (!window.MnemiaApi.getToken()) {
      showLoginPrompt(statusEl);
      return;
    }
    form.hidden = false;
    const qInput = /** @type {HTMLInputElement} */ (document.getElementById('id_q'));
    const sortSel = /** @type {HTMLSelectElement} */ (document.getElementById('id_sort'));
    const resetBtn = /** @type {HTMLButtonElement} */ (document.getElementById('exhibitions-reset'));
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      loadExhibitions(qInput.value.trim(), sortSel.value, 1);
    });
    sortSel.addEventListener('change', () => loadExhibitions(qInput.value.trim(), sortSel.value, 1));
    resetBtn.addEventListener('click', () => {
      qInput.value = '';
      sortSel.value = '-created_at';
      loadExhibitions('', '-created_at', 1);
    });
    loadExhibitions('', '-created_at', 1);
  }

  document.addEventListener('DOMContentLoaded', initExhibitions);
})();