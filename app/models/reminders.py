"""US 8.1 Parts 7-8. Find confirmed bookings that are due a reminder and send it once."""
import logging
from datetime import datetime, timedelta

from .base_model import BaseModel
from .booking_inbox import BookingInbox
from .cancellation_policy import CancellationPolicy

log = logging.getLogger(__name__)


class ReminderModel(BaseModel):
    # (kind stored with the reminder, starts later than now + after, starts by now + until)
    # The windows touch but never overlap, so one run never sends both kinds for
    # the same appointment time. A booking confirmed late simply skips the kinds
    # whose window has already passed.
    RULES = (
        ('24h', timedelta(hours=1), timedelta(hours=24)),
        ('1h', timedelta(0), timedelta(hours=1)),
    )
    BATCH = 200                        # bookings handled per kind and run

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

    @staticmethod
    def window(moment, rule):
        _, after, until = rule
        return moment + after, moment + until

    def send_due(self, moment=None):
        """Send every reminder that is due now. Returns how many reminders were sent."""
        moment = moment or datetime.now()
        return sum(self._send_rule(rule, moment) for rule in self.RULES)

    def _send_rule(self, rule, moment):
        kind = rule[0]
        low, high = self.window(moment, rule)
        ids = [row['id'] for row in self.db.query(
            self._DUE, (kind, f'{low:%Y-%m-%d %H:%M:%S}', f'{high:%Y-%m-%d %H:%M:%S}', self.BATCH))]
        sent = 0
        for booking_id in ids:
            try:
                sent += self._remind(booking_id, moment, rule)
            except Exception:
                # One failing booking must not block the others. Its claim was
                # rolled back, so the next run tries it again.
                log.exception('%s reminder for booking %s failed', kind, booking_id)
        return sent

    def _remind(self, booking_id, moment, rule):
        kind = rule[0]
        low, high = self.window(moment, rule)
        with self.db.transaction():
            # Same row lock the cancel, decision and reschedule flows use, so a
            # booking cancelled or moved a moment ago is not reminded.
            booking = self.db.query('SELECT * FROM bookings WHERE id=%s FOR UPDATE', (booking_id,), one=True)
            if not booking or booking['status'] != 'confirmed':
                return 0
            start = CancellationPolicy.scheduled_start(booking)
            if not low < start <= high:
                return 0
            if not self.db.execute(self._CLAIM, (booking_id, kind, f'{start:%Y-%m-%d %H:%M:%S}',
                                                 f'{moment:%Y-%m-%d %H:%M:%S}')):
                return 0                       # another run already sent this one
            provider = self.db.query('SELECT user_id FROM providers WHERE id=%s',
                                     (booking['provider_id'],), one=True)
            inbox = BookingInbox()
            inbox.notify_reminder(booking['customer_id'], booking, start, for_provider=False, kind=kind)
            if provider:
                inbox.notify_reminder(provider['user_id'], booking, start, for_provider=True, kind=kind)
            return 1
