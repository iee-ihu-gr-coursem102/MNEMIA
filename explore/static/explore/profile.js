(function () {
  'use strict';

  /** @type {number} */
  const FAV_PAGE_SIZE = 24;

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
   * @param {HTMLElement} statusEl
   * @param {string} msg
   * @param {'ok'|'err'} kind
   * @returns {void}
   */
  function setStatus(statusEl, msg, kind = 'err') {
    statusEl.textContent = msg;
    statusEl.className = `api-status-msg ${kind}`;
    statusEl.hidden = false;
  }

  /**
   * Εμφανίζει προτροπή σύνδεσης όταν απουσιάζει έγκυρο token.
   * @param {HTMLElement} statusEl
   * @param {HTMLElement} mount
   * @returns {void}
   */
  function showLoginPrompt(statusEl, mount) {
    mount.replaceChildren();
    statusEl.replaceChildren(document.createTextNode('Απαιτείται σύνδεση για προβολή του λογαριασμού σου. '));
    const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Σύνδεση →'));
    link.href = `/login/?next=${encodeURIComponent('/account/')}`;
    statusEl.appendChild(link);
    statusEl.className = 'api-status-msg err';
    statusEl.hidden = false;
  }

  /**
   * Δημιουργεί την ενότητα συλλογών του χρήστη.
   * @param {Object} colsData
   * @param {Object} perms
   * @returns {HTMLElement}
   */
  function buildCollectionsSection(colsData, perms) {
    const colsSec = el('section');
    colsSec.appendChild(el('h2', '', 'Οι συλλογές μου'));
    if (perms.can_add_collection) {
      const newCol = /** @type {HTMLAnchorElement} */ (el('a', 'account-button', '+ Νέα συλλογή / έκθεση'));
      newCol.href = '/collections/new/';
      const newColWrap = el('p');
      newColWrap.appendChild(newCol);
      colsSec.appendChild(newColWrap);
    }
    const cols = Array.isArray(colsData.results) ? colsData.results : [];
    if (cols.length) {
      for (const c of cols) {
        const p = el('p');
        const a = /** @type {HTMLAnchorElement} */ (el('a', '', c.title));
        a.href = `/collections/${c.id}/`;
        p.append(a, document.createTextNode(` · ${c.kind_label}`));
        colsSec.appendChild(p);
      }
    } else {
      colsSec.appendChild(el('p', '', 'Δεν έχεις δημιουργήσει συλλογές.'));
    }
    return colsSec;
  }

  /**
   * Δημιουργεί κάρτα αγαπημένου με κουμπί διαγραφής (DELETE).
   * @param {Object} item
   * @param {HTMLElement} statusEl
   * @param {() => void} onRemoved
   * @returns {HTMLElement}
   */
  function buildFavoriteCard(item, statusEl, onRemoved) {
    const card = el('article', 'favorite-card');
    if (item.image && item.image.startsWith('https://')) {
      const img = document.createElement('img');
      img.src = item.image;
      img.alt = item.title;
      img.loading = 'lazy';
      img.addEventListener('error', () => { img.hidden = true; });
      card.appendChild(img);
    }
    const body = el('div', 'favorite-details');
    body.appendChild(el('h3', '', item.title));
    if (item.provider) body.appendChild(el('p', '', item.provider));
    const idBox = el('p', 'record-id-box');
    idBox.append(el('strong', '', 'ID: '), el('code', '', item.record_id));
    body.appendChild(idBox);
    if (item.url && item.url.startsWith('https://')) {
      const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Προβολή στη Europeana ↗'));
      link.href = item.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      body.appendChild(link);
    }
    const rmBtn = /** @type {HTMLButtonElement} */ (el('button', 'remove-favorite', 'Αφαίρεση από αγαπημένα'));
    rmBtn.type = 'button';
    rmBtn.addEventListener('click', async () => {
      rmBtn.disabled = true;
      try {
        await window.MnemiaApi.request(`/api/v1/favorites/${item.id}/`, { method: 'DELETE' });
        card.remove();
        onRemoved();
      } catch (err) {
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα αφαίρεσης αγαπημένου.');
        rmBtn.disabled = false;
      }
    });
    const rmWrap = el('div');
    rmWrap.appendChild(rmBtn);
    body.appendChild(rmWrap);
    card.appendChild(body);
    return card;
  }

  /**
   * Δημιουργεί την ενότητα αγαπημένων με σελιδοποίηση (limit/offset).
   * @param {Object} initialData
   * @param {HTMLElement} statusEl
   * @param {HTMLElement} favCountEl
   * @returns {HTMLElement}
   */
  function buildFavoritesSection(initialData, statusEl, favCountEl) {
    const wrap = el('section', 'profile-favorites-section');
    wrap.appendChild(el('h2', '', 'Τα αγαπημένα μου'));
    let total = initialData.count || 0;
    const items = Array.isArray(initialData.results) ? initialData.results : [];
    let offset = items.length;
    const grid = el('div', 'favorites-grid');
    const empty = el('div', 'empty-favorites', 'Δεν έχεις αποθηκεύσει ακόμη εκθέματα. Ξεκίνα την εξερεύνηση και πάτησε «♡ Στα αγαπημένα».');
    const moreBtn = /** @type {HTMLButtonElement} */ (el('button', 'account-button', 'Φόρτωση περισσότερων'));
    moreBtn.type = 'button';

    const syncCounts = () => {
      favCountEl.textContent = `${total} αγαπημένα εκθέματα`;
      empty.hidden = total > 0;
      grid.hidden = total === 0;
      moreBtn.hidden = offset >= total;
    };
    const handleRemoved = () => {
      total = Math.max(0, total - 1);
      offset = Math.max(0, offset - 1);
      syncCounts();
      setStatus(statusEl, 'Το έκθεμα αφαιρέθηκε από τα αγαπημένα.', 'ok');
    };
    for (const fav of items) grid.appendChild(buildFavoriteCard(fav, statusEl, handleRemoved));
    moreBtn.addEventListener('click', async () => {
      moreBtn.disabled = true;
      try {
        const next = await window.MnemiaApi.request(
          `/api/v1/favorites/?limit=${FAV_PAGE_SIZE}&offset=${offset}`,
          { method: 'GET' }
        );
        const batch = Array.isArray(next.results) ? next.results : [];
        for (const fav of batch) grid.appendChild(buildFavoriteCard(fav, statusEl, handleRemoved));
        offset += batch.length;
        total = next.count ?? total;
        syncCounts();
      } catch (err) {
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα φόρτωσης αγαπημένων.');
      } finally {
        moreBtn.disabled = false;
      }
    });
    syncCounts();
    wrap.append(grid, empty, moreBtn);
    return wrap;
  }

  /**
   * Φορτώνει και αποδίδει τον λογαριασμό χρήστη σε διάταξη δύο στηλών (Sprint 2).
   * @returns {Promise<void>}
   */
  async function loadProfile() {
    const statusEl = /** @type {HTMLElement} */ (document.getElementById('profile-status'));
    const mount = /** @type {HTMLElement} */ (document.getElementById('profile-content'));
    if (!window.MnemiaApi.getToken()) {
      showLoginPrompt(statusEl, mount);
      return;
    }
    try {
      const account = await window.MnemiaApi.request('/api/v1/account/', { method: 'GET' });
      const user = account.user;
      window.MnemiaApi.setCachedUser(user);
      const perms = user.permissions || {};
      const [colsData, favsData] = await Promise.all([
        window.MnemiaApi.request('/api/v1/collections/?scope=mine&limit=50', { method: 'GET' }),
        window.MnemiaApi.request(`/api/v1/favorites/?limit=${FAV_PAGE_SIZE}&offset=0`, { method: 'GET' }),
      ]);

      const container = el('div');
      const head = el('section', 'profile-heading');
      head.appendChild(el('span', 'account-kicker', 'Η ΠΡΟΣΩΠΙΚΗ ΣΟΥ ΣΥΛΛΟΓΗ'));
      const h1 = el('h1');
      h1.append(document.createTextNode('Καλώς ήρθες, '), el('em', '', `${user.first_name || user.username}.`));
      head.appendChild(h1);

      const metaP = el('p');
      const favCountSpan = el('span', '', `${account.counts.favorites} αγαπημένα εκθέματα`);
      metaP.append(document.createTextNode(`${user.email} · `), favCountSpan);

      const exploreLink = /** @type {HTMLAnchorElement} */ (el('a', 'account-button', 'Ανακάλυψε εκθέματα ↗'));
      exploreLink.href = '/search/#discover';
      const exploreWrap = el('p');
      exploreWrap.appendChild(exploreLink);

      const roleP = el('p');
      roleP.append(el('strong', '', 'Ρόλος λογαριασμού: '), document.createTextNode(user.role));

      const leftCol = el('div', 'profile-col profile-col-left');
      leftCol.append(metaP, exploreWrap, roleP);

      const rightCol = el('div', 'profile-col profile-col-right');
      rightCol.appendChild(buildCollectionsSection(colsData, perms));

      const columns = el('div', 'profile-columns');
      columns.append(leftCol, rightCol);

      container.append(head, columns, buildFavoritesSection(favsData, statusEl, favCountSpan));
      mount.replaceChildren(container);
    } catch (err) {
      if (err instanceof window.MnemiaApi.ApiClientError && err.status === 401) {
        showLoginPrompt(statusEl, mount);
      } else {
        mount.replaceChildren();
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα φόρτωσης λογαριασμού.');
      }
    }
  }

  document.addEventListener('DOMContentLoaded', loadProfile);
})();