(function () {
  'use strict';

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
  function setStatus(statusEl, msg, kind = 'ok') {
    statusEl.textContent = msg;
    statusEl.className = `api-status-msg ${kind}`;
    statusEl.hidden = false;
  }

  /**
   * Κατασκευάζει λίστα μεταδεδομένων Europeana (dl).
   * @param {Object} meta
   * @returns {HTMLElement}
   */
  function buildMetadataList(meta) {
    const dl = el('dl', 'exhibit-meta-list');
    const pairs = [
      ['Θέμα', meta.subject || 'Μη διαθέσιμο'],
      ['Ημερομηνία', meta.date || 'Μη διαθέσιμη'],
      ['Δημιουργός', meta.creator || 'Άγνωστος δημιουργός'],
    ];
    for (const [label, value] of pairs) {
      const row = el('div');
      row.append(el('dt', '', label), el('dd', '', value));
      dl.appendChild(row);
    }
    return dl;
  }

  /**
   * Δημιουργεί κάρτα εκθέματος.
   * @param {Object} item
   * @param {boolean} isOwner
   * @param {string} colId
   * @param {() => Promise<void>} onChanged
   * @param {HTMLElement} statusEl
   * @returns {HTMLElement}
   */
  function buildItemCard(item, isOwner, colId, onChanged, statusEl) {
    const card = el('article', 'favorite-card');
    if (item.metadata && item.metadata.image && item.metadata.image.startsWith('https://')) {
      const img = document.createElement('img');
      img.src = item.metadata.image;
      img.alt = item.title;
      img.loading = 'lazy';
      card.appendChild(img);
    }
    const body = el('div', 'favorite-details');
    body.appendChild(el('h3', '', item.title));
    if (item.metadata) body.appendChild(buildMetadataList(item.metadata));
    if (item.url && item.url.startsWith('https://')) {
      const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Προβολή στη Europeana'));
      link.href = item.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      body.appendChild(link);
    }
    if (isOwner) {
      const delBtn = /** @type {HTMLButtonElement} */ (el('button', 'remove-favorite', 'Αφαίρεση'));
      delBtn.type = 'button';
      delBtn.addEventListener('click', async () => {
        if (!window.confirm('Να αφαιρεθεί το έκθεμα από τη συλλογή;')) return;
        try {
          await window.MnemiaApi.request(`/api/v1/collections/${colId}/items/${item.id}/`, { method: 'DELETE' });
          await onChanged();
        } catch (err) {
          setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα αφαίρεσης.', 'err');
        }
      });
      body.appendChild(el('div')).appendChild(delBtn);
    }
    card.appendChild(body);
    return card;
  }

  /**
   * Δημιουργεί την ενότητα προτεινόμενων εκθέσεων.
   * @param {Object} col
   * @returns {HTMLElement | null}
   */
  function buildRecommendations(col) {
    const recs = Array.isArray(col.recommended_exhibitions) ? col.recommended_exhibitions : [];
    if (!recs.length) return null;
    const sec = el('section', 'recommendations-section');
    sec.appendChild(el('h2', '', col.is_personalized ? 'Προτεινόμενες εκθέσεις βάσει των αγαπημένων σου' : 'Διαθέσιμες δημόσιες εκθέσεις'));
    const grid = el('div', 'favorites-grid');
    for (const r of recs) {
      const card = el('article', 'favorite-card');
      const body = el('div', 'favorite-details');
      body.appendChild(el('h3', '', r.title));
      body.appendChild(el('p', '', (r.description || 'Δεν έχει προστεθεί περιγραφή.').slice(0, 140)));
      const meta = el('p', 'exhibition-meta');
      meta.append(document.createTextNode('Επιμελητής: '), el('strong', '', r.owner), document.createTextNode(` · Εκθέματα: ${r.items_count || 0}`));
      const link = /** @type {HTMLAnchorElement} */ (el('a', 'account-button', 'Προβολή έκθεσης'));
      link.href = `/collections/${r.id}/`;
      body.append(meta, link);
      card.appendChild(body);
      grid.appendChild(card);
    }
    sec.appendChild(grid);
    return sec;
  }

  /**
   * Κατασκευάζει τη φόρμα επεξεργασίας (PUT), προσθήκης εκθέματος (POST) και διαγραφής (DELETE).
   * @param {Object} col
   * @param {Object} user
   * @param {() => Promise<void>} onChanged
   * @param {HTMLElement} statusEl
   * @returns {HTMLElement}
   */
  function buildOwnerControls(col, user, onChanged, statusEl) {
    const wrap = el('div');
    const perms = user.permissions || {};

    const addPanel = el('section', 'privacy-panel');
    addPanel.appendChild(el('h2', '', 'Προσθήκη εκθέματος Europeana'));
    const addForm = el('form');
    const recInput = /** @type {HTMLInputElement} */ (el('input'));
    recInput.type = 'text'; recInput.required = true; recInput.maxLength = 512; recInput.placeholder = '/123/abc';
    const titleInput = /** @type {HTMLInputElement} */ (el('input'));
    titleInput.type = 'text'; titleInput.maxLength = 500;
    const addBtn = /** @type {HTMLButtonElement} */ (el('button', 'account-button', 'Προσθήκη'));
    addBtn.type = 'submit';
    addForm.append(el('label', '', 'Europeana record ID'), recInput, el('label', '', 'Τίτλος'), titleInput, addBtn);
    addForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await window.MnemiaApi.sendJson(`/api/v1/collections/${col.id}/items/`, 'POST', {
          record_id: recInput.value.trim(), title: titleInput.value.trim(),
        });
        setStatus(statusEl, 'Το έκθεμα προστέθηκε στη συλλογή.', 'ok');
        await onChanged();
      } catch (err) {
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα προσθήκης.', 'err');
      }
    });
    addPanel.appendChild(addForm);

    const editDetails = el('details', 'privacy-panel');
    editDetails.appendChild(el('summary', '', 'Επεξεργασία στοιχείων συλλογής'));
    const editForm = el('form');
    const eTitle = /** @type {HTMLInputElement} */ (el('input'));
    eTitle.type = 'text'; eTitle.required = true; eTitle.maxLength = 180; eTitle.value = col.title;
    const eDesc = /** @type {HTMLTextAreaElement} */ (el('textarea'));
    eDesc.rows = 3; eDesc.value = col.description || '';
    const eKind = /** @type {HTMLSelectElement} */ (el('select'));
    const kinds = [['personal', 'Προσωπική']];
    if (perms.can_create_educational || col.kind === 'educational') kinds.push(['educational', 'Εκπαιδευτική']);
    if (perms.can_publish_exhibition || col.kind === 'exhibition') kinds.push(['exhibition', 'Δημόσια έκθεση']);
    for (const [val, txt] of kinds) {
      const opt = /** @type {HTMLOptionElement} */ (el('option', '', txt));
      opt.value = val; eKind.appendChild(opt);
    }
    eKind.value = col.kind;
    const ePub = /** @type {HTMLInputElement} */ (el('input'));
    ePub.type = 'checkbox'; ePub.checked = Boolean(col.is_public);
    const syncPub = () => { if (eKind.value === 'personal') ePub.checked = false; ePub.disabled = eKind.value === 'personal'; };
    eKind.addEventListener('change', syncPub); syncPub();
    const saveBtn = /** @type {HTMLButtonElement} */ (el('button', 'account-button', 'Αποθήκευση αλλαγών'));
    saveBtn.type = 'submit';
    const pubLabel = el('label', 'quiz-option-label');
    pubLabel.append(ePub, document.createTextNode(' Δημόσια ορατή'));
    editForm.append(el('label', '', 'Τίτλος'), eTitle, el('label', '', 'Περιγραφή'), eDesc, el('label', '', 'Τύπος'), eKind, pubLabel, saveBtn);
    editForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await window.MnemiaApi.sendJson(`/api/v1/collections/${col.id}/`, 'PUT', {
          title: eTitle.value.trim(), description: eDesc.value.trim(), kind: eKind.value, is_public: ePub.checked,
        });
        setStatus(statusEl, 'Η συλλογή ενημερώθηκε.', 'ok');
        await onChanged();
      } catch (err) {
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα ενημέρωσης.', 'err');
      }
    });
    editDetails.appendChild(editForm);

    const delBtn = /** @type {HTMLButtonElement} */ (el('button', 'remove-favorite', 'Διαγραφή συλλογής'));
    delBtn.type = 'button';
    delBtn.addEventListener('click', async () => {
      if (!window.confirm('Είστε σίγουροι για τη διαγραφή της συλλογής;')) return;
      try {
        await window.MnemiaApi.request(`/api/v1/collections/${col.id}/`, { method: 'DELETE' });
        window.location.href = '/account/';
      } catch (err) {
        setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα διαγραφής.', 'err');
      }
    });
    wrap.append(addPanel, editDetails, delBtn);
    return wrap;
  }

  /**
   * Φορτώνει και αποδίδει τη σελίδα συλλογής / έκθεσης.
   * @param {string} colId
   * @param {Object | null} user
   * @param {boolean} sidebarInitialized
   * @returns {Promise<void>}
   */
  async function loadCollection(colId, user, sidebarInitialized) {
    const root = /** @type {HTMLElement} */ (document.getElementById('collection-root'));
    const mount = /** @type {HTMLElement} */ (document.getElementById('collection-content'));
    const statusEl = /** @type {HTMLElement} */ (document.getElementById('collection-status'));
    const sidebarMount = /** @type {HTMLElement} */ (document.getElementById('favorites-sidebar-mount'));
    const reload = () => loadCollection(colId, user, true);
    try {
      const col = await window.MnemiaApi.request(`/api/v1/collections/${colId}/`, { method: 'GET' });
      document.title = `${col.title} · MNEMIA`;
      const isOwner = Boolean(user && (user.role === 'Admin' || user.username === col.owner));
      if (isOwner && !sidebarInitialized) {
        root.classList.remove('no-sidebar');
        window.MnemiaFavoritesSidebar.init(sidebarMount, {
          mode: 'add-to-collection',
          note: 'Πάτησε «+ Προσθήκη» για άμεση εισαγωγή εκθέματος στη συλλογή/έκθεση.',
          async onAdd(fav, btn) {
            btn.disabled = true;
            try {
              await window.MnemiaApi.sendJson(`/api/v1/collections/${colId}/items/`, 'POST', {
                record_id: fav.record_id, title: fav.title,
              });
              setStatus(statusEl, `Προστέθηκε: ${fav.title}`, 'ok');
              await reload();
            } catch (err) {
              setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα προσθήκης.', 'err');
            } finally {
              btn.disabled = false;
            }
          },
        });
      }
      const head = el('section', 'profile-heading');
      head.append(
        el('h1', '', col.title),
        el('p', '', `${col.kind_label} · ${col.is_public ? 'Δημόσια' : 'Ιδιωτική'}`),
        el('p', '', col.description || '')
      );
      const items = Array.isArray(col.items) ? col.items : [];
      const h2 = el('h2', '', `Εκθέματα (${items.length})`);
      const container = el('div');
      container.append(head, h2);
      if (items.length) {
        const grid = el('div', 'favorites-grid');
        for (const item of items) grid.appendChild(buildItemCard(item, isOwner, colId, reload, statusEl));
        container.appendChild(grid);
      } else {
        container.appendChild(el('div', 'empty-favorites', 'Η συλλογή δεν περιέχει ακόμη εκθέματα.'));
      }
      const recs = buildRecommendations(col);
      if (recs) container.appendChild(recs);
      if (isOwner && user) container.appendChild(buildOwnerControls(col, user, reload, statusEl));
      mount.replaceChildren(container);
    } catch (err) {
      mount.replaceChildren();
      setStatus(statusEl, err instanceof Error ? err.message : 'Αποτυχία φόρτωσης συλλογής.', 'err');
    }
  }

  /**
   * Αρχικοποιεί τη σελίδα λεπτομερειών συλλογής.
   * @returns {Promise<void>}
   */
  async function initCollectionDetail() {
    const root = document.getElementById('collection-root');
    if (!root) return;
    const colId = root.dataset.collectionId || '';
    let user = null;
    if (window.MnemiaApi.getToken()) {
      const account = await window.MnemiaApi.fetchCurrentAccount();
      user = account ? account.user : null;
    }
    await loadCollection(colId, user, false);
  }

  document.addEventListener('DOMContentLoaded', initCollectionDetail);
})();