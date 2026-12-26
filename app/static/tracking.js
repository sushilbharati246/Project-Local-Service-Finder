// US 8.2 Part 3 - the provider's browser sends its position while a booking is "On the way".
// One position watcher serves every travelling booking on the page. Plain JavaScript, no libraries.
// Browsers only allow location on HTTPS or on localhost.
document.addEventListener('DOMContentLoaded', () => {
  // US 8.2 Part 6: ask before the irreversible "I've arrived".
  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', event => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
  const boxes = Array.from(document.querySelectorAll('[data-track-send]'))
    .map(el => ({el, status: el.querySelector('[data-track-status]'), active: true, inFlight: false}));
  if (!boxes.length) return;

  const SEND_EVERY_MS = 5000;
  let latest = null;      // newest position from the browser
  let fresh = false;      // true when `latest` has not been sent yet
  let watchId = null;
  let timer = null;

  function say(box, key) {
    if (box.status) box.status.textContent = box.el.dataset[key] || '';
  }
  function stopAll(key) {
    if (watchId !== null) navigator.geolocation.clearWatch(watchId);
    window.clearInterval(timer);
    boxes.forEach(box => { box.active = false; say(box, key); });
  }
  function finish(box, key) {
    box.active = false;
    say(box, key);
    const form = box.el.querySelector('[data-arrive-form]');
    if (form) form.hidden = true;                       // nothing left to confirm
    if (!boxes.some(other => other.active)) stopAll(key);
  }

  async function send(box) {
    if (!box.active || box.inFlight || !latest) return;
    box.inFlight = true;
    try {
      const body = new URLSearchParams({
        csrf: box.el.dataset.csrf,
        latitude: String(latest.latitude),
        longitude: String(latest.longitude),
      });
      const response = await fetch(box.el.dataset.url, {
        method: 'POST', body, cache: 'no-store', credentials: 'same-origin',
        headers: {'Accept': 'application/json'},
      });
      if (response.ok) {
        const data = await response.json();
        if (data.arrived) finish(box, 'msgArrived');   // reached the destination: the server ended tracking
        else say(box, 'msgSharing');
      }
      else if (response.status === 404 || response.status === 409) finish(box, 'msgEnded');
      else if (response.status !== 429) say(box, 'msgError');
    } catch (error) {
      say(box, 'msgError');
    } finally {
      box.inFlight = false;
    }
  }

  function sendAll() {
    if (!fresh) return;
    fresh = false;
    boxes.forEach(send);
  }

  if (!('geolocation' in navigator)) {
    boxes.forEach(box => finish(box, 'msgUnsupported'));
    return;
  }
  watchId = navigator.geolocation.watchPosition(position => {
    const first = latest === null;
    latest = {latitude: position.coords.latitude, longitude: position.coords.longitude};
    fresh = true;
    if (first) sendAll();           // do not wait 5 seconds for the first position
  }, error => {
    if (error.code === 1) stopAll('msgDenied');            // permission denied
    else boxes.forEach(box => box.active && say(box, 'msgError'));
  }, {enableHighAccuracy: true, maximumAge: 5000, timeout: 20000});
  timer = window.setInterval(sendAll, SEND_EVERY_MS);
});
