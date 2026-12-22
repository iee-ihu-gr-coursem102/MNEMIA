(function () {
  'use strict';

  /** @type {number} */
  const PAGE_SIZE = 12;
  /** @type {string[]} */
  const FILTER_KEYS = ['country', 'period', 'type', 'provider', 'rights'];

  /** @type {{ canAddFavorite: boolean }} */
  const authState = { canAddFavorite: false };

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
   * Ανακτά τις τρέχουσες παραμέτρους αναζήτησης από τη φόρμα και τα φίλτρα.
   * @param {number} [page=1]
   * @returns {{ query: string, filters: Record<string, string>, page: number }}
   */
  function readFormState(page = 1) {
    const qInput = /** @type {HTMLInputElement} */ (document.getElementById('q'));
    /** @type {Record<string, string>} */
    const filters = {};
    for (const key of FILTER_KEYS) {
      const field = /** @type {HTMLInputElement | HTMLSelectElement | null} */ (
        document.getElementById(`filter-${key}`)
      );
      filters[key] = field ? field.value.trim() : '';
    }
    return { query: qInput.value.trim(), filters, page: Math.max(1, page) };
  }

  /**
   * Ενημερώνει τα πεδία της φόρμας και την ένδειξη ενεργών φίλτρων.
   * @param {string} query
   * @param {Record<string, string>} filters
   * @returns {void}
   */
  function applyStateToForm(query, filters) {
    const qInput = /** @type {HTMLInputElement} */ (document.getElementById('q'));
    qInput.value = query;
    let active = false;
    for (const key of FILTER_KEYS) {
      const field = /** @type {HTMLInputElement | HTMLSelectElement | null} */ (
        document.getElementById(`filter-${key}`)
      );
      if (field) field.value = filters[key] || '';
      if (filters[key]) active = true;
    }
    const panel = /** @type {HTMLDetailsElement | null} */ (document.getElementById('filters-panel'));
    const label = document.getElementById('filters-summary-label');
    if (panel && active) panel.open = true;
    if (label) label.textContent = active ? '● Ενεργά φίλτρα' : 'Χώρα · Περίοδος · Τύπος · Δικαιώματα';
  }

  /**
   * Συγχρονίζει τις παραμέτρους με το URL του browser.
   * @param {string} query
   * @param {Record<string, string>} filters
   * @param {number} page
   * @returns {void}
   */
  function syncBrowserUrl(query, filters, page) {
    const params = new URLSearchParams();
    if (query) params.set('q', query);
    for (const key of FILTER_KEYS) {
      if (filters[key]) params.set(key, filters[key]);
    }
    if (page > 1) params.set('page', String(page));
    const qs = params.toString();
    window.history.replaceState(null, '', qs ? `?${qs}` : window.location.pathname);
  }

  /**
   * Εναλλάσσει την κατάσταση αγαπημένου μέσω POST / DELETE στο REST API.
   * @param {HTMLButtonElement} btn
   * @param {Object} item
   * @returns {Promise<void>}
   */
  async function toggleFavorite(btn, item) {
    btn.disabled = true;
    const errorEl = /** @type {HTMLElement} */ (document.getElementById('search-error'));
    errorEl.hidden = true;
    try {
      const existingId = btn.dataset.favoriteId;
      if (existingId) {
        await window.MnemiaApi.request(`/api/v1/favorites/${existingId}/`, { method: 'DELETE' });
        delete btn.dataset.favoriteId;
        btn.textContent = '♡ Στα αγαπημένα';
      } else {
        const created = await window.MnemiaApi.sendJson('/api/v1/favorites/', 'POST', {
          record_id: item.record_id,
          title: item.title,
          image: item.image || '',
          provider: item.provider || '',
        });
        btn.dataset.favoriteId = String(created.id);
        btn.textContent = '♥ Αφαίρεση αγαπημένου';
      }
    } catch (err) {
      if (err instanceof window.MnemiaApi.ApiClientError && err.status === 409) {
        const list = await window.MnemiaApi.request(
          `/api/v1/favorites/?record_id=${encodeURIComponent(item.record_id)}`,
          { method: 'GET' }
        );
        if (list.results && list.results.length) {
          btn.dataset.favoriteId = String(list.results[0].id);
          btn.textContent = '♥ Αφαίρεση αγαπημένου';
        }
      } else {
        errorEl.textContent = err instanceof Error ? err.message : 'Σφάλμα ενημέρωσης αγαπημένου.';
        errorEl.hidden = false;
      }
    } finally {
      btn.disabled = false;
    }
  }

  /**
   * Κατασκευάζει μια κάρτα αποτελέσματος Europeana.
   * @param {Object} item
   * @returns {HTMLElement}
   */
  function buildResultCard(item) {
    const card = el('article', 'result-card');
    const media = el('div', 'card-media');
    const fallback = el('div', 'media-fallback', 'MNEMIA');
    if (item.image && item.image.startsWith('https://')) {
      const img = document.createElement('img');
      img.src = item.image;
      img.alt = `Εικόνα: ${item.title}`;
      img.loading = 'lazy';
      fallback.hidden = true;
      img.addEventListener('error', () => { img.hidden = true; fallback.hidden = false; });
      media.appendChild(img);
    }
    media.appendChild(fallback);
    const body = el('div', 'card-body');
    body.appendChild(el('span', 'card-kicker', item.country || 'ΠΟΛΙΤΙΣΤΙΚΗ ΣΥΛΛΟΓΗ'));
    body.appendChild(el('h4', '', item.title));
    const desc = item.description ? item.description.slice(0, 145) : (item.provider || '');
    if (desc) body.appendChild(el('p', '', desc));
    if (item.record_id) {
      if (authState.canAddFavorite) {
        const idBox = el('p', 'record-id-box');
        idBox.appendChild(el('strong', '', 'Europeana ID: '));
        idBox.appendChild(el('code', '', item.record_id));
        body.appendChild(idBox);
        const favWrap = el('div', 'favorite-action');
        const favBtn = /** @type {HTMLButtonElement} */ (
          el('button', '', item.is_favorite ? '♥ Αφαίρεση αγαπημένου' : '♡ Στα αγαπημένα')
        );
        favBtn.type = 'button';
        if (item.favorite_id) favBtn.dataset.favoriteId = String(item.favorite_id);
        favBtn.addEventListener('click', () => toggleFavorite(favBtn, item));
        favWrap.appendChild(favBtn);
        body.appendChild(favWrap);
      } else {
        const loginLink = /** @type {HTMLAnchorElement} */ (el('a', 'favorite-login', '♡ Σύνδεση για αποθήκευση'));
        loginLink.href = `/login/?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
        body.appendChild(loginLink);
      }
    }
    if (item.url && item.url.startsWith('https://')) {
      const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Προβολή στη Europeana ↗'));
      link.href = item.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      body.appendChild(link);
    }
    card.append(media, body);
    return card;
  }

  /**
   * Αποδίδει τους συνδέσμους σελιδοποίησης.
   * @param {number} page
   * @param {number} total
   * @param {string} query
   * @param {Record<string, string>} filters
   * @returns {void}
   */
  function renderPagination(page, total, query, filters) {
    const nav = /** @type {HTMLElement} */ (document.getElementById('search-pagination'));
    const hasPrev = page > 1;
    const hasNext = page * PAGE_SIZE < total;
    nav.replaceChildren();
    nav.hidden = !(hasPrev || hasNext);
    if (!hasPrev && !hasNext) return;
    if (hasPrev) {
      const prev = /** @type {HTMLAnchorElement} */ (el('a', '', '← Προηγούμενη'));
      prev.href = '#discover';
      prev.addEventListener('click', (e) => { e.preventDefault(); executeSearch(query, filters, page - 1); });
      nav.appendChild(prev);
    }
    nav.appendChild(el('span', '', `Σελίδα ${page}`));
    if (hasNext) {
      const next = /** @type {HTMLAnchorElement} */ (el('a', '', 'Επόμενη →'));
      next.href = '#discover';
      next.addEventListener('click', (e) => { e.preventDefault(); executeSearch(query, filters, page + 1); });
      nav.appendChild(next);
    }
  }

  /**
   * Εκτελεί αναζήτηση μέσω GET /api/v1/search/ και ενημερώνει το DOM.
   * @param {string} query
   * @param {Record<string, string>} filters
   * @param {number} page
   * @returns {Promise<void>}
   */
  async function executeSearch(query, filters, page) {
    applyStateToForm(query, filters);
    syncBrowserUrl(query, filters, page);
    const intro = /** @type {HTMLElement} */ (document.getElementById('search-intro'));
    const wrapper = /** @type {HTMLElement} */ (document.getElementById('results-wrapper'));
    const emptyEl = /** @type {HTMLElement} */ (document.getElementById('search-empty'));
    const errorEl = /** @type {HTMLElement} */ (document.getElementById('search-error'));
    const loadingEl = /** @type {HTMLElement} */ (document.getElementById('search-loading'));
    errorEl.hidden = true;
    emptyEl.hidden = true;
    if (!query) {
      intro.hidden = false;
      wrapper.hidden = true;
      return;
    }
    document.title = `${query} · Αναζήτηση · MNEMIA`;
    intro.hidden = true;
    wrapper.hidden = true;
    loadingEl.hidden = false;
    const params = new URLSearchParams({
      q: query,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    });
    for (const key of FILTER_KEYS) {
      if (filters[key]) params.set(key, filters[key]);
    }
    try {
      const data = await window.MnemiaApi.request(`/api/v1/search/?${params.toString()}`, { method: 'GET' });
      const results = Array.isArray(data.results) ? data.results : [];
      const total = data.count || 0;
      const grid = /** @type {HTMLElement} */ (document.getElementById('results-grid'));
      grid.replaceChildren(...results.map(buildResultCard));
      const titleEl = document.getElementById('results-title');
      const countEl = document.getElementById('results-count');
      if (titleEl) titleEl.textContent = `Αποτελέσματα για «${query}»`;
      if (countEl) countEl.textContent = `${total} καταχωρίσεις στη Europeana`;
      wrapper.hidden = results.length === 0;
      emptyEl.hidden = results.length > 0;
      renderPagination(page, total, query, filters);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      errorEl.textContent = err instanceof Error ? err.message : 'Σφάλμα αναζήτησης.';
      errorEl.hidden = false;
    } finally {
      loadingEl.hidden = true;
    }
  }

  /**
   * Αρχικοποιεί τη σελίδα αναζήτησης και ελέγχει τα δικαιώματα αγαπημένων.
   * @returns {Promise<void>}
   */
  async function initSearchPage() {
    if (window.MnemiaApi.getToken()) {
      const account = await window.MnemiaApi.fetchCurrentAccount();
      authState.canAddFavorite = Boolean(
        account && account.user && account.user.permissions && account.user.permissions.can_add_favorite
      );
    }
    const searchForm = /** @type {HTMLFormElement} */ (document.getElementById('search-form'));
    const filtersForm = /** @type {HTMLFormElement} */ (document.getElementById('filters-form'));
    const clearBtn = /** @type {HTMLButtonElement} */ (document.getElementById('clear-filters-btn'));
    searchForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const s = readFormState(1);
      executeSearch(s.query, s.filters, 1);
    });
    filtersForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const s = readFormState(1);
      executeSearch(s.query, s.filters, 1);
    });
    clearBtn.addEventListener('click', () => {
      const s = readFormState(1);
      executeSearch(s.query, {}, 1);
    });
    for (const link of document.querySelectorAll('#search-suggestions a[data-suggest]')) {
      link.addEventListener('click', (e) => {
        e.preventDefault();
        const term = link.getAttribute('data-suggest') || '';
        executeSearch(term, readFormState(1).filters, 1);
      });
    }
    const params = new URLSearchParams(window.location.search);
    const query = (params.get('q') || '').trim();
    /** @type {Record<string, string>} */
    const filters = {};
    for (const key of FILTER_KEYS) filters[key] = (params.get(key) || '').trim();
    const page = Number.parseInt(params.get('page') || '1', 10) || 1;
    executeSearch(query, filters, page);
  }

  document.addEventListener('DOMContentLoaded', initSearchPage);
})();