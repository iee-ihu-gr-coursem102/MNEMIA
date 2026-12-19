'use strict';

/** @type {string} */
const SCROLL_KEY = 'mnemia_search_scroll_y';

/**
 * Αποκρύπτει μια εικόνα που απέτυχε να φορτώσει και εμφανίζει το εφεδρικό στοιχείο.
 * @param {HTMLImageElement} img
 * @returns {void}
 */
function showMediaFallback(img) {
  img.style.display = 'none';
  const fallback = img.nextElementSibling;
  if (fallback instanceof HTMLElement) {
    fallback.style.display = 'flex';
  }
}

/**
 * Συνδέει τον χειριστή σφάλματος φόρτωσης στις εικόνες των καρτών αποτελεσμάτων.
 * @returns {void}
 */
function initMediaFallbacks() {
  /** @type {NodeListOf<HTMLImageElement>} */
  const images = document.querySelectorAll('.card-media img[data-fallback]');
  for (const img of images) {
    img.addEventListener('error', () => showMediaFallback(img));
    if (img.complete && img.naturalWidth === 0) {
      showMediaFallback(img);
    }
  }
}

/**
 * Αποθηκεύει την τρέχουσα κατακόρυφη θέση κύλισης στο sessionStorage.
 * @returns {void}
 */
function saveScrollPosition() {
  window.sessionStorage.setItem(SCROLL_KEY, String(window.scrollY));
}

/**
 * Επαναφέρει την αποθηκευμένη θέση κύλισης μετά από αναζήτηση ή αλλαγή φίλτρων.
 * @returns {void}
 */
function restoreScrollPosition() {
  const saved = window.sessionStorage.getItem(SCROLL_KEY);
  if (saved === null) return;
  window.sessionStorage.removeItem(SCROLL_KEY);
  const y = Number.parseInt(saved, 10);
  if (!Number.isNaN(y) && y > 0) {
    window.scrollTo({ top: y, behavior: 'instant' });
  }
}

/**
 * Συνδέει την αποθήκευση θέσης κύλισης στις φόρμες αναζήτησης και φίλτρων.
 * @returns {void}
 */
function bindScrollPreservation() {
  const forms = document.querySelectorAll('.search-form, .filters-form');
  for (const form of forms) {
    form.addEventListener('submit', saveScrollPosition);
  }
  const links = document.querySelectorAll('.suggestions a, .pagination a');
  for (const link of links) {
    link.addEventListener('click', saveScrollPosition);
  }
}

/**
 * Υποβάλλει ασύγχρονα την εναλλαγή αγαπημένου χωρίς επαναφόρτωση σελίδας.
 * @param {SubmitEvent} event
 * @returns {Promise<void>}
 */
async function handleFavoriteSubmit(event) {
  event.preventDefault();
  const form = /** @type {HTMLFormElement} */ (event.currentTarget);
  const button = form.querySelector('button[type="submit"]');
  if (!(button instanceof HTMLButtonElement)) return;
  button.disabled = true;
  try {
    const resp = await fetch(form.action, {
      method: 'POST',
      body: new FormData(form),
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
    });
    if (!resp.ok) throw new Error('Request failed');
    const data = /** @type {{ is_favorite: boolean }} */ (await resp.json());
    button.textContent = data.is_favorite ? '♥ Αφαίρεση αγαπημένου' : '♡ Στα αγαπημένα';
  } catch (_err) {
    form.submit();
  } finally {
    button.disabled = false;
  }
}

/**
 * Ενεργοποιεί την ασύγχρονη υποβολή σε όλες τις φόρμες αγαπημένων.
 * @returns {void}
 */
function initFavoriteAjax() {
  /** @type {NodeListOf<HTMLFormElement>} */
  const forms = document.querySelectorAll('form.favorite-action');
  for (const form of forms) {
    form.addEventListener('submit', handleFavoriteSubmit);
  }
}

/**
 * Αρχικοποιεί όλες τις λειτουργίες της σελίδας αναζήτησης.
 * @returns {void}
 */
function initSearchPage() {
  initMediaFallbacks();
  restoreScrollPosition();
  bindScrollPreservation();
  initFavoriteAjax();
}

document.addEventListener('DOMContentLoaded', initSearchPage);