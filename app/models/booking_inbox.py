"""US 8.1 Parts 1–8 and US 8.2 Part 8. Create booking alerts and resolve account-owned links."""
import re

from .provider import NotificationModel


class BookingInbox(NotificationModel):
    # Existing event messages begin with a unique booking reference and a colon.
    # Translate the display text only after looking up the original reference.
    _REFERENCE = re.compile(r'^(LSF-[A-Za-z0-9-]{1,20}):')
    ACCEPTED = 'Booking accepted'
    DECLINED = 'Booking declined'
    RESCHEDULED = 'Booking rescheduled'
    CANCELLED = 'Booking cancelled'
    REMINDER = 'Booking reminder'
    ON_THE_WAY = 'Provider on the way'      # US 8.2 Part 8
    PROVIDER_ARRIVED = 'Provider arrived'
    _MESSAGE_LIMIT = 500   # notifications.message is VARCHAR(500)
    _EVENTS = {
        'user': {ACCEPTED, DECLINED, 'Booking status updated', RESCHEDULED, CANCELLED, REMINDER,
                 ON_THE_WAY, PROVIDER_ARRIVED},
        'provider': {'New service request', RESCHEDULED, CANCELLED, REMINDER},
    }

    def notify_accepted(self, booking):
        """Use the service and time captured under the booking decision lock."""
        # The shared time normalizer handles PyMySQL timedelta and TIME strings.
        # Import locally because the policy itself uses BookingModel.
        from .cancellation_policy import CancellationPolicy

        start = CancellationPolicy.scheduled_start(booking)
        message = (f'{booking["reference"]}: Confirmed for {start:%Y-%m-%d} '
                   f'at {start:%H:%M}. Service: {booking["service_name"]}')
        self.add(booking['customer_id'], self.ACCEPTED, message)

    def notify_declined(self, booking, reason):
        """Tell the customer a request was declined, with the provider's reason."""
        # Show the reason on one line. The full text stays in My Bookings, so a
        # long reason is shortened to fit the 500-character message column.
        reason = ' '.join((reason or '').split())
        prefix = f'{booking["reference"]}: Your request was declined. Reason: '
        room = self._MESSAGE_LIMIT - len(prefix)
        if len(reason) > room:
            reason = reason[:room - 1].rstrip() + '…'
        self.add(booking['customer_id'], self.DECLINED, prefix + reason)

    def notify_rescheduled(self, customer_id, booking, old, new):
        """Confirm the new appointment time to the customer who moved it.

        old and new are datetimes read under the reschedule transaction locks.
        """
        prefix = (f'{booking["reference"]}: Your appointment was moved from '
                  f'{old:%Y-%m-%d %H:%M} to {new:%Y-%m-%d %H:%M}. Service: ')
        service = booking['service_name'] or ''
        room = self._MESSAGE_LIMIT - len(prefix)
        if len(service) > room:
            service = service[:room - 1].rstrip() + '…'
        self.add(customer_id, self.RESCHEDULED, prefix + service)

    def notify_cancelled(self, booking, reason):
        """Give the customer a cancellation receipt (US 8.1 Part 5).

        The provider's own notice is created separately by BookingModel.cancel
        and is not changed here. Both alerts are written in the cancellation
        transaction, so neither exists unless the cancellation was saved.
        """
        from .cancellation_policy import CancellationPolicy

        start = CancellationPolicy.scheduled_start(booking)   # the appointment that was cancelled
        reason = ' '.join((reason or '').split())
        prefix = (f'{booking["reference"]}: You cancelled this booking. '
                  f'Appointment was {start:%Y-%m-%d} at {start:%H:%M}. '
                  f'Service: {booking["service_name"]}. Reason: ')
        room = self._MESSAGE_LIMIT - len(prefix)
        if len(reason) > room:
            reason = reason[:room - 1].rstrip() + '…'
        self.add(booking['customer_id'], self.CANCELLED, prefix + reason)

    _REMINDER_LEAD = {'24h': 'within 24 hours', '1h': 'within 1 hour'}

    def notify_reminder(self, user_id, booking, start, for_provider, kind='24h'):
        """Reminder for one side of a confirmed booking (US 8.1 Parts 7-8)."""
        who = 'an appointment starts' if for_provider else 'your appointment starts'
        prefix = (f'{booking["reference"]}: Reminder: {who} {self._REMINDER_LEAD[kind]}, '
                  f'on {start:%Y-%m-%d} at {start:%H:%M}. Service: ')
        service = booking['service_name'] or ''
        room = self._MESSAGE_LIMIT - len(prefix)
        if len(service) > room:
            service = service[:room - 1].rstrip() + '…'
        self.add(user_id, self.REMINDER, prefix + service)

    # US 8.2 Part 8 - live tracking alerts for the customer, written in the tracking transaction.
    def _tracking_alert(self, title, sentence, booking):
        prefix = f'{booking["reference"]}: {sentence} Service: '
        service = booking['service_name'] or ''
        room = self._MESSAGE_LIMIT - len(prefix)
        if len(service) > room:
            service = service[:room - 1].rstrip() + '…'
        self.add(booking['customer_id'], title, prefix + service)

    def notify_on_the_way(self, booking):
        self._tracking_alert(self.ON_THE_WAY, 'Your provider is on the way.', booking)

    def notify_provider_arrived(self, booking):
        self._tracking_alert(self.PROVIDER_ARRIVED, 'Your provider has arrived.', booking)

    @classmethod
    def reference_for(cls, role, item):
        if item['title'] not in cls._EVENTS.get(role, ()):
            return None
        match = cls._REFERENCE.match(item['message'] or '')
        return match.group(1) if match else None

    def _owned_references(self, user_id, role, references):
        if not references:
            return {}
        if role == 'user':
            sql = 'SELECT b.id, b.reference FROM bookings b WHERE b.customer_id=%s'
        elif role == 'provider':
            sql = ('SELECT b.id, b.reference FROM bookings b '
                   'JOIN providers p ON p.id=b.provider_id WHERE p.user_id=%s')
        else:
            return {}
        # Only SQL placeholders are generated here. All values are bound separately.
        placeholders = ','.join(['%s'] * len(references))
        rows = self.db.query(sql + ' AND b.reference IN (' + placeholders + ')',
                             (user_id, *references))
        return {row['reference']: row['id'] for row in rows}

    def for_account(self, user_id, role):
        items = self.for_user(user_id)
        keys = [self.reference_for(role, item) for item in items]
        references = sorted({key for key in keys if key})
        owned = self._owned_references(user_id, role, references)
        return [dict(item, booking_id=owned.get(key)) for item, key in zip(items, keys)]

    def mark_displayed_read(self, user_id, items):
        # A new alert may arrive after SELECT. Leave it unread until it is shown.
        ids = [item['id'] for item in items if not item['is_read']]
        if ids:
            placeholders = ','.join(['%s'] * len(ids))
            self.db.execute('UPDATE notifications SET is_read=1 WHERE user_id=%s '
                            'AND is_read=0 AND id IN (' + placeholders + ')', (user_id, *ids))
