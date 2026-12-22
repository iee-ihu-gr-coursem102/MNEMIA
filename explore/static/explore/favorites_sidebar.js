(function (global) {
  'use strict';

  /** @type {number} */
  const PAGE_LIMIT = 20;

  /**
   * @typedef {Object} FavoriteItem
   * @property {number} id
   * @property {string} record_id
   * @property {string} title
   * @property {string} [image]
   * @property {string} [provider]
   */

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
   * Αντιγράφει ένα Europeana ID στο πρόχειρο με προσωρινή ένδειξη.
   * @param {HTMLButtonElement} btn
   * @param {string} recordId
   * @returns {Promise<void>}
   */
  async function copyRecordId(btn, recordId) {
    if (!navigator.clipboard) return;
    const prev = btn.textContent || '';
    try {
      await navigator.clipboard.writeText(recordId);
      btn.textContent = 'Αντιγράφηκε!';
    } catch (_err) {
      btn.textContent = 'Αποτυχία';
    }
    window.setTimeout(() => { btn.textContent = prev; }, 1600);
  }

  /**
   * Δημιουργεί το στοιχείο μικρογραφίας με εφεδρικό placeholder.
   * @param {FavoriteItem} fav
   * @returns {HTMLElement}
   */
  function buildThumb(fav) {
    const wrap = el('div', 'fav-sidebar-thumb');
    const fallback = el('div', 'fav-sidebar-fallback', 'MNEMIA');
    if (fav.image && fav.image.startsWith('https://')) {
      const img = document.createElement('img');
      img.src = fav.image;
      img.alt = fav.title;
      img.loading = 'lazy';
      fallback.hidden = true;
      img.addEventListener('error', () => {
        img.hidden = true;
        fallback.hidden = false;
      });
      wrap.appendChild(img);
    }
    wrap.appendChild(fallback);
    return wrap;
  }

  /**
   * Δημιουργεί τα κουμπιά ενεργειών ανά λειτουργία σελίδας (Sprint 2).
   * @param {FavoriteItem} fav
   * @param {Object} state
   * @returns {HTMLElement}
   */
  function buildActions(fav, state) {
    const row = el('div', 'fav-sidebar-actions');
    if (state.mode === 'select') {
      const isSelected = state.selected.has(fav.record_id);
      const toggle = /** @type {HTMLButtonElement} */ (
        el('button', `fav-sidebar-btn${isSelected ? ' is-active' : ''}`, isSelected ? '✓ Επιλεγμένο' : '+ Επιλογή')
      );
      toggle.type = 'button';
      toggle.addEventListener('click', () => state.onToggleSelect(fav, toggle));
      row.appendChild(toggle);
    } else if (state.mode === 'add-to-collection' && state.onAdd) {
      const add = /** @type {HTMLButtonElement} */ (el('button', 'fav-sidebar-btn', '+ Προσθήκη'));
      add.type = 'button';
      add.addEventListener('click', () => state.onAdd(fav, add));
      row.appendChild(add);
    }
    const copy = /** @type {HTMLButtonElement} */ (el('button', 'fav-sidebar-btn secondary', 'Αντιγραφή ID'));
    copy.type = 'button';
    copy.addEventListener('click', () => copyRecordId(copy, fav.record_id));
    row.appendChild(copy);
    return row;
  }

  /**
   * Δημιουργεί κάρτα αγαπημένου (φωτογραφία, τίτλος, Europeana ID).
   * @param {FavoriteItem} fav
   * @param {Object} state
   * @returns {HTMLElement}
   */
  function buildFavoriteCard(fav, state) {
    const card = el('article', `fav-sidebar-item${state.selected.has(fav.record_id) ? ' is-selected' : ''}`);
    const body = el('div', 'fav-sidebar-body');
    body.appendChild(el('p', 'fav-sidebar-title', fav.title));
    body.appendChild(el('code', 'fav-sidebar-id', fav.record_id));
    body.appendChild(buildActions(fav, state));
    card.appendChild(buildThumb(fav));
    card.appendChild(body);
    return card;
  }

  /**
   * Ανακτά μια σελίδα αγαπημένων από το REST API.
   * @param {Object} state
   * @param {boolean} append
   * @returns {Promise<void>}
   */
  async function loadFavorites(state, append) {
    if (!append) state.offset = 0;
    const params = new URLSearchParams({
      limit: String(PAGE_LIMIT),
      offset: String(state.offset),
    });
    if (state.query) params.set('q', state.query);
    state.metaEl.textContent = 'Φόρτωση αγαπημένων…';
    try {
      const data = await global.MnemiaApi.request(`/api/v1/favorites/?${params.toString()}`, {
        method: 'GET',
      });
      const results = Array.isArray(data.results) ? data.results : [];
      if (!append) state.listEl.replaceChildren();
      for (const fav of results) state.listEl.appendChild(buildFavoriteCard(fav, state));
      state.loadedCount = append ? state.loadedCount + results.length : results.length;
      state.totalCount = data.count || 0;
      state.offset += results.length;
      state.metaEl.textContent = state.totalCount
        ? `Εμφανίζονται ${state.loadedCount} από ${state.totalCount} αγαπημένα.`
        : (state.query ? 'Δεν βρέθηκαν αγαπημένα με αυτόν τον όρο.' : 'Δεν έχεις ακόμη αποθηκευμένα αγαπημένα.');
      state.moreBtn.hidden = state.loadedCount >= state.totalCount;
    } catch (err) {
      state.listEl.replaceChildren();
      state.moreBtn.hidden = true;
      state.metaEl.textContent = err instanceof Error ? err.message : 'Σφάλμα φόρτωσης αγαπημένων.';
    }
  }

  /**
   * Δημιουργεί το σταθερό κέλυφος της αριστερής στήλης.
   * @param {HTMLElement} mount
   * @param {Object} opts
   * @returns {Object}
   */
  function buildSidebarShell(mount, opts) {
    const aside = el('aside', 'favorites-sidebar');
    aside.setAttribute('aria-label', 'Τα αγαπημένα μου');
    aside.appendChild(el('h3', '', 'Τα αγαπημένα μου'));
    if (opts.note) aside.appendChild(el('p', 'fav-sidebar-note', opts.note));
    const search = /** @type {HTMLInputElement} */ (el('input', 'fav-sidebar-search'));
    search.type = 'search';
    search.placeholder = 'Αναζήτηση σε τίτλο ή Europeana ID…';
    search.setAttribute('aria-label', 'Αναζήτηση μέσα στα αγαπημένα');
    const selectedBar = el('div', 'fav-sidebar-selected-bar');
    selectedBar.hidden = opts.mode !== 'select';
    selectedBar.textContent = 'Επιλεγμένα: 0';
    const metaEl = el('p', 'fav-sidebar-meta');
    const listEl = el('div', 'fav-sidebar-list');
    const moreBtn = /** @type {HTMLButtonElement} */ (el('button', 'fav-sidebar-btn secondary', 'Φόρτωση περισσότερων'));
    moreBtn.type = 'button';
    moreBtn.hidden = true;
    aside.append(search, selectedBar, metaEl, listEl, moreBtn);
    mount.replaceChildren(aside);
    return { search, selectedBar, metaEl, listEl, moreBtn };
  }

  /**
   * Αρχικοποιεί την αριστερή στήλη αγαπημένων εντός του mount element.
   * @param {HTMLElement} mount
   * @param {{ mode?: 'select'|'copy'|'add-to-collection', note?: string, onAdd?: (fav: FavoriteItem, btn: HTMLButtonElement) => Promise<void> }} opts
   * @returns {{ getSelectedFavorites: () => FavoriteItem[], clearSelection: () => void, refresh: () => Promise<void> } | null}
   */
  function init(mount, opts = {}) {
    if (!global.MnemiaApi.getToken()) return null;
    const shell = buildSidebarShell(mount, opts);
    /** @type {Map<string, FavoriteItem>} */
    const selected = new Map();
    const state = {
      mode: opts.mode || 'copy',
      query: '',
      offset: 0,
      loadedCount: 0,
      totalCount: 0,
      selected,
      metaEl: shell.metaEl,
      listEl: shell.listEl,
      moreBtn: shell.moreBtn,
      onAdd: opts.onAdd || null,
      onToggleSelect(fav, btn) {
        const card = btn.closest('.fav-sidebar-item');
        if (selected.has(fav.record_id)) {
          selected.delete(fav.record_id);
          btn.textContent = '+ Επιλογή';
          btn.classList.remove('is-active');
          if (card) card.classList.remove('is-selected');
        } else {
          selected.set(fav.record_id, fav);
          btn.textContent = '✓ Επιλεγμένο';
          btn.classList.add('is-active');
          if (card) card.classList.add('is-selected');
        }
        shell.selectedBar.textContent = `Επιλεγμένα: ${selected.size}`;
      },
    };
    let timer = 0;
    shell.search.addEventListener('input', () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        state.query = shell.search.value.trim();
        loadFavorites(state, false);
      }, 250);
    });
    shell.moreBtn.addEventListener('click', () => loadFavorites(state, true));
    loadFavorites(state, false);
    return {
      getSelectedFavorites: () => Array.from(selected.values()),
      clearSelection: () => {
        selected.clear();
        shell.selectedBar.textContent = 'Επιλεγμένα: 0';
        loadFavorites(state, false);
      },
      refresh: () => loadFavorites(state, false),
    };
  }

  global.MnemiaFavoritesSidebar = { init };
})(window);