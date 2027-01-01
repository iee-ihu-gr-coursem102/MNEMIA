(function () {
  'use strict';

  /**
   * @typedef {Object} MapPoint
   * @property {number} lat
   * @property {number} lon
   * @property {string} title
   * @property {string} [provider]
   * @property {string} [image]
   * @property {string} url
   */

  /**
   * @typedef {Object} MapPointsResponse
   * @property {number} [count]
   * @property {number} [checked]
   * @property {MapPoint[]} points
   * @property {string} [message]
   * @property {string} [error]
   */

  /**
   * @typedef {Object} MapContext
   * @property {Object} map
   * @property {Object} markers
   * @property {Object} pinIcon
   * @property {HTMLElement} statusEl
   * @property {HTMLFormElement} formEl
   */

  /** @type {string[]} */
  const LEAFLET_CDN_URLS = [
    'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',
    'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.js',
    'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js',
  ];

  /** @type {Array<{ url: string, opts: { maxZoom: number, attribution: string } }>} */
  const TILE_SOURCES = [
    {
      url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',
      opts: { maxZoom: 18, attribution: 'Tiles &copy; Esri; data &copy; OpenStreetMap contributors and other providers' },
    },
    {
      url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      opts: { maxZoom: 19, attribution: '&copy; OpenStreetMap contributors' },
    },
  ];

  /**
   * Δημιουργεί στοιχείο DOM με ασφαλές κείμενο.
   * @param {string} tag
   * @param {string} [text='']
   * @returns {HTMLElement}
   */
  function createNode(tag, text = '') {
    const element = document.createElement(tag);
    element.textContent = text || '';
    return element;
  }

  /**
   * Φορτώνει τη βιβλιοθήκη Leaflet από εναλλακτικά CDN σε περίπτωση αποκλεισμού.
   * @param {string[]} urls
   * @param {() => void} onReady
   * @returns {void}
   */
  function loadLeafletScript(urls, onReady) {
    if (window.L) {
      onReady();
      return;
    }
    if (!urls.length) {
      const status = document.getElementById('map-status');
      if (status) status.textContent = 'Δεν φορτώθηκε η βιβλιοθήκη χάρτη Leaflet. Έλεγξε τη σύνδεση ή κάποιον αποκλεισμό CDN.';
      return;
    }
    const script = document.createElement('script');
    script.src = urls.shift();
    script.onload = () => (window.L ? onReady() : loadLeafletScript(urls, onReady));
    script.onerror = () => loadLeafletScript(urls, onReady);
    document.head.appendChild(script);
  }

  /**
   * Ενεργοποιεί το υπόβαθρο χάρτη με αυτόματη μετάπτωση σε εναλλακτικό πάροχο.
   * @param {Object} map
   * @param {number} [index=0]
   * @param {Object | null} [prevLayer=null]
   * @returns {void}
   */
  function setTileLayer(map, index = 0, prevLayer = null) {
    if (prevLayer) map.removeLayer(prevLayer);
    let errors = 0;
    let successes = 0;
    const source = TILE_SOURCES[index];
    const layer = window.L.tileLayer(source.url, source.opts).addTo(map);
    layer.on('tileload', () => { successes += 1; });
    layer.on('tileerror', () => {
      errors += 1;
      if (errors >= 4 && successes === 0 && index < TILE_SOURCES.length - 1) {
        setTileLayer(map, index + 1, layer);
      } else if (errors >= 6 && successes === 0 && index === TILE_SOURCES.length - 1) {
        const warning = document.getElementById('tile-warning');
        if (warning) warning.hidden = false;
      }
    });
  }

  /**
   * Κατασκευάζει το περιεχόμενο του popup (εικόνα αριστερά, στοιχεία Europeana δεξιά).
   * @param {MapPoint} point
   * @returns {HTMLElement}
   */
  function buildPopupContent(point) {
    const hasImage = Boolean(point.image && point.image.startsWith('https://'));
    const container = createNode('div');
    container.className = hasImage ? 'map-popup' : 'map-popup map-popup--no-image';

    if (hasImage) {
      const media = createNode('div');
      media.className = 'map-popup-media';
      const img = document.createElement('img');
      img.src = point.image || '';
      img.alt = point.title || 'Προεπισκόπηση';
      img.loading = 'lazy';
      img.addEventListener('error', () => {
        media.remove();
        container.classList.add('map-popup--no-image');
      });
      media.appendChild(img);
      container.appendChild(media);
    }

    const body = createNode('div');
    body.className = 'map-popup-body';

    const titleEl = createNode('strong', point.title);
    titleEl.className = 'map-popup-title';
    body.appendChild(titleEl);

    if (point.provider) {
      const providerEl = createNode('p', point.provider);
      providerEl.className = 'map-popup-provider';
      body.appendChild(providerEl);
    }

    if (point.url && point.url.startsWith('https://')) {
      const link = /** @type {HTMLAnchorElement} */ (createNode('a', 'Προβολή στη Europeana ↗'));
      link.href = point.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      body.appendChild(link);
    }

    container.appendChild(body);
    return container;
  }

  

  /**
   * Ανακτά γεωγραφικά σημεία από το REST API endpoint.
   * @param {string} endpoint
   * @param {string} query
   * @returns {Promise<MapPointsResponse>}
   */
  function fetchMapPoints(endpoint, query) {
    const url = `${endpoint}?q=${encodeURIComponent(query)}`;
    return window.MnemiaApi.request(url, { method: 'GET', auth: false });
  }

  /**
   * Ενημερώνει τους δείκτες και το μήνυμα κατάστασης στον χάρτη.
   * @param {MapContext} ctx
   * @param {MapPointsResponse} data
   * @returns {void}
   */
  function renderMapPoints(ctx, data) {
    const points = Array.isArray(data.points) ? data.points : [];
    const checked = data.checked ?? 0;
    for (const point of points) {
      window.L.marker([point.lat, point.lon], { icon: ctx.pinIcon })
        .bindPopup(buildPopupContent(point), { maxWidth: 420 })
        .addTo(ctx.markers);
    }
    if (points.length) {
      ctx.map.fitBounds(ctx.markers.getBounds().pad(0.2), { maxZoom: 9 });
      ctx.statusEl.textContent = `${points.length} σημεία με συντεταγμένες από ${checked} αποτελέσματα.`;
    } else {
      ctx.statusEl.textContent = `Δεν βρέθηκαν γεωγραφικές συντεταγμένες στα ${checked} πρώτα αποτελέσματα. Δοκίμασε διαφορετικό όρο.`;
    }
  }

  /**
   * Εκτελεί αναζήτηση και φορτώνει τα σημεία στον χάρτη.
   * @param {MapContext} ctx
   * @returns {Promise<void>}
   */
  async function loadPoints(ctx) {
    const input = /** @type {HTMLInputElement | null} */ (ctx.formEl.elements.namedItem('q'));
    const query = input ? input.value.trim() : '';
    if (!query) return;
    ctx.markers.clearLayers();
    ctx.statusEl.textContent = 'Αναζήτηση γεωγραφικών σημείων…';
    window.history.replaceState(null, '', `?q=${encodeURIComponent(query)}`);
    try {
      const endpoint = ctx.formEl.dataset.pointsUrl || '/api/v1/map/points/';
      const data = await fetchMapPoints(endpoint, query);
      renderMapPoints(ctx, data);
    } catch (err) {
      ctx.statusEl.textContent = err instanceof Error ? err.message : 'Σφάλμα φόρτωσης.';
    }
  }

  /**
   * Αρχικοποιεί τον διαδραστικό χάρτη Leaflet και τους ακροατές συμβάντων.
   * @returns {void}
   */
  function initCulturalMap() {
    const map = window.L.map('cultural-map', { scrollWheelZoom: false }).setView([43, 18], 4);
    setTileLayer(map);
    const ctx = {
      map,
      markers: window.L.featureGroup().addTo(map),
      pinIcon: window.L.divIcon({
        className: '', html: '<div class="mnemia-pin"></div>',
        iconSize: [22, 22], iconAnchor: [11, 22], popupAnchor: [0, -22],
      }),
      statusEl: /** @type {HTMLElement} */ (document.getElementById('map-status')),
      formEl: /** @type {HTMLFormElement} */ (document.getElementById('map-search')),
    };
    ctx.formEl.addEventListener('submit', (e) => { e.preventDefault(); loadPoints(ctx); });
    window.addEventListener('load', () => map.invalidateSize());
    window.setTimeout(() => map.invalidateSize(), 300);
    loadPoints(ctx);
  }

  loadLeafletScript([...LEAFLET_CDN_URLS], initCulturalMap);
})();