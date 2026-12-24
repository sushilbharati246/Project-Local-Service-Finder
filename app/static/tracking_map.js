// US 8.2 Part 4 - the customer's live map. Leaflet (bundled in static/vendor/leaflet) draws the
// OpenStreetMap tiles and two markers. The page asks the server for the state every 5 seconds.
document.addEventListener('DOMContentLoaded', () => {
  const root = document.querySelector('#tracking');
  if (!root) return;
  const t = root.dataset;
  const headline = root.querySelector('[data-track-headline]');
  const updated = root.querySelector('[data-track-updated]');
  const etaLine = root.querySelector('[data-track-eta]');
  const coords = root.querySelector('[data-track-coords]');
  const note = root.querySelector('[data-track-message]');
  const useButton = root.querySelector('[data-use-my-location]');
  const POLL_MS = 5000, STALE_SECONDS = 30;

  let map = null, provider = null, destination = null, fitted = false;
  let timer = null, inFlight = false, finished = false;

  if (window.L) {
    map = L.map('tracking-map').setView([28.3949, 84.124], 7);       // Nepal until a position is known
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    map.on('click', event => saveDestination(event.latlng.lat, event.latlng.lng));
  } else {
    root.querySelector('#tracking-map').hidden = true;
    coords.hidden = false;
    coords.textContent = t.msgNomap;
  }

  function marker(current, point, color, label) {
    if (!point) {
      if (current && map) map.removeLayer(current);
      return null;
    }
    if (!map) return null;
    if (!current) {
      current = L.circleMarker([point.latitude, point.longitude], {
        radius: 10, color, fillColor: color, fillOpacity: 0.6, weight: 3,
      }).addTo(map).bindTooltip(label);
    } else {
      current.setLatLng([point.latitude, point.longitude]);
    }
    return current;
  }

  function fit() {
    if (!map || fitted) return;
    const points = [provider, destination].filter(Boolean).map(m => m.getLatLng());
    if (!points.length) return;
    fitted = true;
    if (points.length === 1) map.setView(points[0], 15);
    else map.fitBounds(L.latLngBounds(points), {padding: [40, 40], maxZoom: 16});
  }

  // US 8.2 Part 5 - "Estimated arrival: 1 h 5 min - 12.3 km away - around 08:12"
  function etaText(data) {
    if (!data.eta) return t.msgSetDestination;
    if (data.eta.arriving) return t.msgArriving;
    const m = data.eta.minutes;
    const span = m >= 60 ? Math.floor(m / 60) + ' ' + t.msgHour + ' ' + (m % 60) + ' ' + t.msgMin : m + ' ' + t.msgMin;
    return t.msgEta + ' ' + span + ' - ' + data.eta.distance_km + ' ' + t.msgKmAway +
      ' - ' + t.msgAround + ' ' + data.eta.arrival_time;
  }

  function render(data) {
    const live = data.status === 'travelling';
    const hasPosition = live && data.latitude !== null && data.longitude !== null;
    headline.textContent = {
      not_started: t.msgNotStarted,
      travelling: hasPosition ? t.msgTravelling : t.msgWaiting,
      arrived: t.msgArrived,
      stopped: t.msgStopped,
      unavailable: t.msgUnavailable,
    }[data.status] || '';
    if (hasPosition && data.age_seconds !== null) {
      updated.textContent = t.msgUpdated + ' ' + data.age_seconds + ' ' + t.msgSecondsAgo +
        (data.age_seconds > STALE_SECONDS ? ' - ' + t.msgStale : '');
    } else {
      updated.textContent = '';
    }
    etaLine.textContent = hasPosition ? etaText(data) : '';
    provider = marker(provider, hasPosition ? data : null, '#1d4ed8', t.msgProvider);
    destination = marker(destination, data.destination, '#15803d', t.msgYou);
    if (!map) {
      const parts = [];
      if (hasPosition) parts.push(t.msgProvider + ': ' + data.latitude + ', ' + data.longitude);
      if (data.destination) parts.push(t.msgYou + ': ' + data.destination.latitude + ', ' + data.destination.longitude);
      coords.hidden = false;
      coords.textContent = parts.join(' | ') || t.msgNomap;
    }
    fit();
    if (data.status === 'arrived' || data.status === 'stopped' || data.reason === 'not_confirmed') finished = true;   // nothing more will change
  }

  function schedule() {
    window.clearTimeout(timer);
    if (!finished && !document.hidden && !inFlight) timer = window.setTimeout(refresh, POLL_MS);
  }

  async function refresh() {
    if (document.hidden || inFlight || finished) return;
    inFlight = true;
    try {
      const response = await fetch(t.snapshotUrl, {cache: 'no-store', credentials: 'same-origin',
                                                   headers: {'Accept': 'application/json'}});
      if (response.ok && !response.redirected) render(await response.json());
      else if (response.status === 404) finished = true;
    } catch (error) {
      // keep the last picture; try again on the next tick
    } finally {
      inFlight = false;
      schedule();
    }
  }

  async function saveDestination(latitude, longitude) {
    try {
      const response = await fetch(t.destinationUrl, {
        method: 'POST', cache: 'no-store', credentials: 'same-origin',
        headers: {'Accept': 'application/json'},
        body: new URLSearchParams({csrf: t.csrf, latitude: String(latitude), longitude: String(longitude)}),
      });
      if (!response.ok) throw new Error('rejected');
      const data = await response.json();
      destination = marker(destination, data.destination, '#15803d', t.msgYou);
      note.textContent = t.msgDestSaved;
      if (map && destination) map.panTo(destination.getLatLng());
    } catch (error) {
      note.textContent = t.msgDestError;
    }
  }

  useButton.addEventListener('click', () => {
    if (!('geolocation' in navigator)) { note.textContent = t.msgUnsupported; return; }
    navigator.geolocation.getCurrentPosition(
      position => saveDestination(position.coords.latitude, position.coords.longitude),
      error => { note.textContent = error.code === 1 ? t.msgDenied : t.msgDestError; },
      {enableHighAccuracy: true, timeout: 20000});
  });

  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  refresh();
});
