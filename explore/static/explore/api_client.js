(function (global) {
  'use strict';

  /** @type {string} */
  const TOKEN_KEY = 'mnemia_access_token';
  /** @type {string} */
  const USER_KEY = 'mnemia_user';
  /** @type {string} */
  const AUTH_EVENT = 'mnemia:auth-changed';

  /**
   * @typedef {Object} ApiErrorPayload
   * @property {string} [error]
   * @property {Object} [details]
   */

  /**
   * Τυποποιημένο σφάλμα από κλήση προς το MNEMIA REST API.
   */
  class ApiClientError extends Error {
    /**
     * @param {string} message
     * @param {number} status
     * @param {Object | null} [details=null]
     */
    constructor(message, status, details = null) {
      super(message);
      this.name = 'ApiClientError';
      this.status = status;
      this.details = details;
    }
  }

  /**
   * Ενημερώνει τα components της σελίδας για αλλαγή κατάστασης αυθεντικοποίησης.
   * @param {Object | null} user
   * @returns {void}
   */
  function emitAuthChange(user) {
    global.dispatchEvent(new CustomEvent(AUTH_EVENT, { detail: { user } }));
  }

  /**
   * Ανακτά το ενεργό Bearer token από το sessionStorage.
   * @returns {string | null}
   */
  function getToken() {
    return global.sessionStorage.getItem(TOKEN_KEY);
  }

  /**
   * Ανακτά τα αποθηκευμένα στοιχεία χρήστη από το sessionStorage.
   * @returns {Object | null}
   */
  function getCachedUser() {
    const raw = global.sessionStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (_err) {
      return null;
    }
  }

  /**
   * Αποθηκεύει το token και τον χρήστη μετά από login ή register.
   * @param {string} token
   * @param {Object} user
   * @returns {void}
   */
  function setAuth(token, user) {
    global.sessionStorage.setItem(TOKEN_KEY, token);
    global.sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    emitAuthChange(user);
  }

  /**
   * Αποθηκεύει ανανεωμένα στοιχεία προφίλ χωρίς να αλλάζει το token.
   * @param {Object} user
   * @returns {void}
   */
  function setCachedUser(user) {
    global.sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    emitAuthChange(user);
  }

  /**
   * Διαγράφει τα τοπικά στοιχεία συνεδρίας Bearer.
   * @returns {void}
   */
  function clearAuth() {
    global.sessionStorage.removeItem(TOKEN_KEY);
    global.sessionStorage.removeItem(USER_KEY);
    emitAuthChange(null);
  }

  /**
   * Κατασκευάζει τα HTTP headers για JSON ή multipart αιτήματα.
   * @param {RequestInit} options
   * @param {string | null} token
   * @returns {Headers}
   */
  function buildHeaders(options, token) {
    const headers = new Headers(options.headers || {});
    headers.set('Accept', 'application/json');
    const isFormData = options.body instanceof FormData;
    if (options.body && !isFormData && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    return headers;
  }

  /**
   * Αναλύει ασφαλώς ένα σφάλμα HTTP σε ApiClientError.
   * @param {Response} response
   * @returns {Promise<ApiClientError>}
   */
  async function parseApiError(response) {
    const type = response.headers.get('Content-Type') || '';
    if (type.includes('application/json')) {
      try {
        const body = /** @type {ApiErrorPayload} */ (await response.json());
        return new ApiClientError(
          body.error || `HTTP Error: ${response.status}`,
          response.status,
          body.details || null
        );
      } catch (_err) {
        return new ApiClientError(`HTTP Error: ${response.status}`, response.status);
      }
    }
    return new ApiClientError(`HTTP Error: ${response.status}`, response.status);
  }

  /**
   * Εκτελεί ασύγχρονο αίτημα Fetch προς το REST API.
   * @param {string} url
   * @param {RequestInit & { auth?: boolean }} [options={}]
   * @returns {Promise<any>}
   */
  async function request(url, options = {}) {
    const useAuth = options.auth !== false;
    const token = useAuth ? getToken() : null;
    const headers = buildHeaders(options, token);
    const { auth: _auth, ...fetchOptions } = options;
    const response = await fetch(url, { ...fetchOptions, headers });
    if (!response.ok) {
      if (response.status === 401 && token) clearAuth();
      throw await parseApiError(response);
    }
    if (response.status === 204) return null;
    return await response.json();
  }

  /**
   * Εκτελεί JSON POST/PUT αίτημα μετατρέποντας αυτόματα το body σε JSON string.
   * @param {string} url
   * @param {string} method
   * @param {Object} data
   * @param {{ auth?: boolean }} [options={}]
   * @returns {Promise<any>}
   */
  function sendJson(url, method, data, options = {}) {
    return request(url, { ...options, method, body: JSON.stringify(data) });
  }

  /**
   * Ανακτά το πλήρες προφίλ και τα δικαιώματα του χρήστη από το API.
   * @returns {Promise<Object | null>}
   */
  async function fetchCurrentAccount() {
    if (!getToken()) return null;
    try {
      const data = await request('/api/v1/account/', { method: 'GET' });
      if (data && data.user) setCachedUser(data.user);
      return data;
    } catch (_err) {
      return null;
    }
  }

  /**
   * Ανακαλεί το ενεργό Bearer token στον server και καθαρίζει την τοπική κατάσταση.
   * @returns {Promise<void>}
   */
  async function logout() {
    try {
      if (getToken()) {
        await request('/api/v1/auth/logout/', { method: 'POST' });
      }
    } finally {
      clearAuth();
    }
  }

  global.MnemiaApi = {
    AUTH_EVENT,
    ApiClientError,
    getToken,
    getCachedUser,
    setAuth,
    setCachedUser,
    clearAuth,
    request,
    sendJson,
    fetchCurrentAccount,
    logout,
  };
})(window);