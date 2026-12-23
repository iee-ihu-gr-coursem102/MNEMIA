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
  function setStatus(statusEl, msg, kind = 'err') {
    statusEl.textContent = msg;
    statusEl.className = `api-status-msg ${kind}`;
    statusEl.hidden = false;
  }

  /**
   * Δημιουργεί ετικέτα και πεδίο φόρμας.
   * @param {string} id
   * @param {string} labelText
   * @param {HTMLElement} control
   * @returns {HTMLElement}
   */
  function wrapField(id, labelText, control) {
    const wrap = el('div', 'field');
    const label = /** @type {HTMLLabelElement} */ (el('label', '', labelText));
    label.htmlFor = id;
    control.id = id;
    wrap.append(label, control);
    return wrap;
  }

  /**
   * @param {HTMLInputElement} checkbox
   * @param {string} labelText
   * @returns {HTMLElement}
   */
  function wrapCheckbox(checkbox, labelText) {
    const label = el('label', 'quiz-option-label');
    label.append(checkbox, document.createTextNode(` ${labelText}`));
    return label;
  }

  /**
   * Υποβάλλει συλλογή/δημόσια έκθεση και επισυνάπτει τα επιλεγμένα αγαπημένα.
   * @param {Object} payload
   * @param {Object | null} sidebar
   * @param {HTMLElement} statusEl
   * @param {HTMLButtonElement} submitBtn
   * @returns {Promise<void>}
   */
  async function submitCollection(payload, sidebar, statusEl, submitBtn) {
    submitBtn.disabled = true;
    try {
      const created = await window.MnemiaApi.sendJson('/api/v1/collections/', 'POST', payload);
      const selected = sidebar ? sidebar.getSelectedFavorites() : [];
      let failed = 0;
      for (const fav of selected) {
        try {
          await window.MnemiaApi.sendJson(`/api/v1/collections/${created.id}/items/`, 'POST', {
            record_id: fav.record_id,
            title: fav.title,
          });
        } catch (_itemErr) {
          failed += 1;
        }
      }
      if (failed > 0) {
        setStatus(statusEl, `Η συλλογή δημιουργήθηκε, αλλά ${failed} αγαπημένα δεν προστέθηκαν.`, 'err');
        const link = /** @type {HTMLAnchorElement} */ (el('a', '', ' Μετάβαση στη συλλογή →'));
        link.href = `/collections/${created.id}/`;
        statusEl.appendChild(link);
        return;
      }
      window.location.href = `/collections/${created.id}/`;
    } catch (err) {
      setStatus(statusEl, err instanceof Error ? err.message : 'Σφάλμα δημιουργίας συλλογής.');
      submitBtn.disabled = false;
    }
  }

  /**
   * Ρυθμίζει τη φόρμα δημιουργίας συλλογής / δημόσιας έκθεσης.
   * @param {HTMLElement} mount
   * @param {HTMLElement} statusEl
   * @param {Object} user
   * @param {HTMLElement} sidebarMount
   * @returns {void}
   */
  function initCollectionCreate(mount, statusEl, user, sidebarMount) {
    const perms = user.permissions || {};
    if (!perms.can_add_collection) {
      setStatus(statusEl, 'Δεν διαθέτεις δικαίωμα δημιουργίας συλλογής.');
      return;
    }
    const sidebar = window.MnemiaFavoritesSidebar.init(sidebarMount, {
      mode: 'select',
      note: 'Επίλεξε αγαπημένα για άμεση ένταξη στη συλλογή ή στη δημόσια έκθεση.',
    });
    const form = el('form');
    const title = /** @type {HTMLInputElement} */ (el('input'));
    title.type = 'text'; title.required = true; title.maxLength = 180;
    const desc = /** @type {HTMLTextAreaElement} */ (el('textarea'));
    desc.rows = 4; desc.maxLength = 5000;
    const kind = /** @type {HTMLSelectElement} */ (el('select'));
    const kindOpts = [['personal', 'Προσωπική']];
    if (perms.can_create_educational) kindOpts.push(['educational', 'Εκπαιδευτική']);
    if (perms.can_publish_exhibition) kindOpts.push(['exhibition', 'Δημόσια έκθεση']);
    for (const [val, txt] of kindOpts) {
      const opt = /** @type {HTMLOptionElement} */ (el('option', '', txt));
      opt.value = val;
      kind.appendChild(opt);
    }
    const isPub = /** @type {HTMLInputElement} */ (el('input'));
    isPub.type = 'checkbox';
    const syncPublic = () => {
      const isPersonal = kind.value === 'personal';
      if (isPersonal) isPub.checked = false;
      isPub.disabled = isPersonal;
    };
    kind.addEventListener('change', syncPublic);
    syncPublic();
    const submitBtn = /** @type {HTMLButtonElement} */ (el('button', 'account-button', 'Αποθήκευση'));
    submitBtn.type = 'submit';
    form.append(
      wrapField('id_title', 'Τίτλος', title),
      wrapField('id_description', 'Περιγραφή', desc),
      wrapField('id_kind', 'Τύπος συλλογής', kind),
      wrapCheckbox(isPub, 'Δημόσια ορατή'),
      submitBtn
    );
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      submitCollection(
        { title: title.value.trim(), description: desc.value.trim(), kind: kind.value, is_public: isPub.checked },
        sidebar, statusEl, submitBtn
      );
    });
    mount.replaceChildren(form);
  }

  /**
   * Αρχικοποιεί το editor view (Sprint 2: μόνο collection_create).
   * @returns {Promise<void>}
   */
  async function initEditor() {
    const root = document.getElementById('editor-root');
    const mount = document.getElementById('editor-form-mount');
    const statusEl = document.getElementById('editor-status');
    const sidebarMount = document.getElementById('favorites-sidebar-mount');
    if (!root || !mount || !statusEl || !sidebarMount) return;
    if (!window.MnemiaApi.getToken()) {
      root.classList.add('no-sidebar');
      statusEl.replaceChildren(document.createTextNode('Απαιτείται σύνδεση. '));
      const link = /** @type {HTMLAnchorElement} */ (el('a', '', 'Σύνδεση →'));
      link.href = `/login/?next=${encodeURIComponent(window.location.pathname)}`;
      statusEl.appendChild(link);
      statusEl.hidden = false;
      return;
    }
    const account = await window.MnemiaApi.fetchCurrentAccount();
    if (!account || !account.user) {
      root.classList.add('no-sidebar');
      setStatus(statusEl, 'Η συνεδρία έληξε. Παρακαλώ συνδεθείτε ξανά.');
      return;
    }
    if (root.dataset.mode === 'collection_create') {
      initCollectionCreate(mount, statusEl, account.user, sidebarMount);
    } else {
      root.classList.add('no-sidebar');
      setStatus(statusEl, 'Μη υποστηριζόμενη λειτουργία επεξεργαστή.');
    }
  }

  document.addEventListener('DOMContentLoaded', initEditor);
})();