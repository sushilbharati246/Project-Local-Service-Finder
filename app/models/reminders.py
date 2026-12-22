"""US 8.1 Part 7. Find confirmed bookings that are due a reminder and send it once."""
import logging
from datetime import datetime, timedelta

from .base_model import BaseModel
from .booking_inbox import BookingInbox
from .cancellation_policy import CancellationPolicy

log = logging.getLogger(__name__)


class ReminderModel(BaseModel):
    KIND = '24h'                       # stored with each reminder; Part 8 adds '1h'
    FROM_NOW = timedelta(hours=1)      # later than this: the 1-hour reminder takes over
    UNTIL_NOW = timedelta(hours=24)    # up to this far ahead
    BATCH = 200                        # bookings handled per run

    _DUE = (
        'SELECT b.id FROM bookings b '
        'LEFT JOIN booking_reminders r ON r.booking_id = b.id AND r.kind = %s '
        'AND r.starts_at = TIMESTAMP(b.service_date, b.service_time) '
        "WHERE b.status = 'confirmed' AND r.id IS NULL "
        'AND TIMESTAMP(b.service_date, b.service_time) > %s '
        'AND TIMESTAMP(b.service_date, b.service_time) <= %s '
        'ORDER BY b.service_date, b.service_time LIMIT %s')
    _CLAIM = ('INSERT IGNORE INTO booking_reminders (booking_id, kind, starts_at, sent_at) '
              'VALUES (%s, %s, %s, %s)')

    def window(self, moment):
        return moment + self.FROM_NOW, moment + self.UNTIL_NOW

    def send_due(self, moment=None):
        """Send every reminder that is due now. Returns how many bookings were reminded."""
        moment = moment or datetime.now()
        low, high = self.window(moment)
        ids = [row['id'] for row in self.db.query(
            self._DUE, (self.KIND, f'{low:%Y-%m-%d %H:%M:%S}', f'{high:%Y-%m-%d %H:%M:%S}', self.BATCH))]
        sent = 0
        for booking_id in ids:
            try:
                sent += self._remind(booking_id, moment)
            except Exception:
                # One failing booking must not block the others. Its claim was
                # rolled back, so the next run tries it again.
                log.exception('Reminder for booking %s failed', booking_id)
        return sent

    def _remind(self, booking_id, moment):
        low, high = self.window(moment)
        with self.db.transaction():
            # Same row lock the cancel, decision and reschedule flows use, so a
            # booking cancelled or moved a moment ago is not reminded.
            booking = self.db.query('SELECT * FROM bookings WHERE id=%s FOR UPDATE', (booking_id,), one=True)
            if not booking or booking['status'] != 'confirmed':
                return 0
            start = CancellationPolicy.scheduled_start(booking)
            if not low < start <= high:
                return 0
            if not self.db.execute(self._CLAIM, (booking_id, self.KIND, f'{start:%Y-%m-%d %H:%M:%S}',
                                                 f'{moment:%Y-%m-%d %H:%M:%S}')):
                return 0                       # another run already sent this one
            provider = self.db.query('SELECT user_id FROM providers WHERE id=%s',
                                     (booking['provider_id'],), one=True)
            inbox = BookingInbox()
            inbox.notify_reminder(booking['customer_id'], booking, start, for_provider=False)
            if provider:
                inbox.notify_reminder(provider['user_id'], booking, start, for_provider=True)
            return 1
