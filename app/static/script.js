document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', event => {
      const button = event.submitter;
      if (button && button.hasAttribute('data-confirm-account') && !window.confirm(document.body.dataset.confirmAccountMessage)) event.preventDefault();
    });
  });
});

// US 5.2 — poll authenticated MySQL-backed status; never reload a decline form.
document.addEventListener('DOMContentLoaded', () => {
  const count = document.querySelector('#notification-count');
  if (!count) return;
  const labels = JSON.parse(document.body.dataset.bookingLabels || '{}');
  const list = document.querySelector('[data-booking-list]');
  const cards = list ? Array.from(list.querySelectorAll('[data-booking-id]')) : [];
  const known = new Map(cards.map(card => [Number(card.dataset.bookingId), card]));
  // Allow the initial page to load first. Poll only while visible and never
  // start another request until the previous one has finished.
  const pollInterval = 3000;
  let timer = null;
  let inFlight = false;
  function schedule() {
    window.clearTimeout(timer);
    if (!document.hidden && !inFlight) timer = window.setTimeout(refresh, pollInterval);
  }
  async function refresh() {
    if (document.hidden || inFlight) return;
    inFlight = true;
    try {
      const response = await fetch(count.dataset.updatesUrl, {cache: 'no-store', headers: {'Accept':'application/json'}});
      if (!response.ok || response.redirected) return;
      const data = await response.json();
      count.textContent = data.unread;
      count.hidden = !data.unread;
      if (!list) return;
      // Rescheduling can change the appointment without changing the status.
      // Refresh dates in place so a provider's unfinished decline form survives.
      data.bookings.forEach(b => {
        const card = known.get(b.id);
        if (!card) return;
        const day = card.querySelector('[data-service-date]');
        const clock = card.querySelector('[data-service-time]');
        if (day && b.service_date) day.textContent = b.service_date;
        if (clock && b.service_time) clock.textContent = b.service_time;
      });
      if (list.dataset.bookingList === 'provider') {
        const changed = data.bookings.length !== known.size || data.bookings.some(b => !known.has(b.id) || known.get(b.id).dataset.status !== b.status);
        document.querySelector('#new-requests').hidden = !changed;
      } else {
        data.bookings.forEach(b => {
          const card = known.get(b.id);
          if (!card) return;
          // Server eligibility includes appointment time as well as status.
          if (typeof b.can_change === 'boolean') {
            card.querySelectorAll('[data-change-action]').forEach(action => {
              action.hidden = !b.can_change;
            });
          }
          const badge = card.querySelector('[data-booking-status]');
          if (card.dataset.status !== b.status) {
            card.dataset.status = b.status;
            badge.className = 'badge ' + b.status;
            badge.textContent = labels[b.status] || b.status.charAt(0).toUpperCase() + b.status.slice(1);
          }
          card.querySelector('[data-decline-line]').hidden = b.status !== 'declined';
          card.querySelector('[data-decline-reason]').textContent = b.reason || '';
          card.querySelectorAll('[data-cancel-detail]').forEach(el => {
            el.hidden = b.status !== 'cancelled';
          });
          const cancellationReason = card.querySelector('[data-cancellation-reason]');
          if (cancellationReason) cancellationReason.textContent = b.cancellation_reason || '';
          const cancelledAt = card.querySelector('[data-cancelled-at]');
          if (cancelledAt) cancelledAt.textContent = b.cancelled_at || '';
        });
      }
    } catch (_) { /* next polling cycle retries; ordinary refresh still works */ }
    finally {
      inFlight = false;
      schedule();
    }
  }
  document.addEventListener('visibilitychange', () => {
    window.clearTimeout(timer);
    if (!document.hidden && !inFlight) refresh();
  });
  schedule();
});
