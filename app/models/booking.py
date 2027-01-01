
"""US 5.2 - MySQL booking requests and atomic notifications."""
from datetime import datetime
from uuid import uuid4
from .availability import AvailabilityModel
from .base_model import BaseModel
from .booking_inbox import BookingInbox
from .provider import NotificationModel
from .user import now

_DETAILS = """SELECT b.id, b.reference, b.customer_id, b.provider_id, b.service_id,
 b.service_name, b.price, b.service_date, b.service_time, b.address, b.notes,
 b.photo_name, b.status, b.decline_reason, b.created_at, b.decided_at,
 b.cancellation_reason, b.cancelled_at,
 c.full_name AS customer_name, c.email AS customer_email, c.phone AS customer_phone,
 u.full_name AS provider_name
 FROM bookings b JOIN users c ON c.id=b.customer_id
 JOIN providers p ON p.id=b.provider_id JOIN users u ON u.id=p.user_id"""


class BookingModel(BaseModel):
    def start_occupied(self, provider_id, day, clock):
        """Call after locking the provider in the current transaction."""
        return self.db.query(
            """SELECT id FROM bookings WHERE provider_id=%s
               AND status IN ('pending','confirmed') AND service_date=%s
               AND service_time=%s LIMIT 1 FOR UPDATE""",
            (provider_id, day, clock), one=True) is not None

    def create(self, customer_id, provider_id, service_id, date, time, address, notes,
               photo=None):
        # Lock the provider and service during creation; never trust client prices.
        with self.db.transaction():
            service = self.db.query("""SELECT s.name, s.price, p.user_id FROM provider_services s
                JOIN providers p ON p.id=s.provider_id JOIN users u ON u.id=p.user_id
                WHERE s.id=%s AND p.id=%s AND p.verification_status='approved'
                AND u.status='active' FOR UPDATE""", (service_id, provider_id), one=True)
            if (not service or self.start_occupied(provider_id, date, time)
                    or not AvailabilityModel().schedule(provider_id).allows(date, time)):  # US 1.4
            if not service or self.start_occupied(provider_id, date, time):
                return None
            ref = 'LSF-' + uuid4().hex[:16].upper()
            name, mime, data = photo or (None, None, None)
            booking_id = self.db.execute("""INSERT INTO bookings
                (reference, customer_id, provider_id, service_id, service_name, price,
                 service_date, service_time, address, notes, photo_name, photo_mime, photo_data, created_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (ref, customer_id, provider_id, service_id, service['name'], service['price'],
                 date, time, address, notes, name, mime, data, now()))
            NotificationModel().add(service['user_id'], 'New service request',
                                    f'{ref}: {service["name"]}. Open Incoming Requests to respond.')
            return booking_id

    def incoming(self, provider_user_id):
        return self.db.query(_DETAILS + " WHERE p.user_id=%s ORDER BY (b.status='pending') DESC, b.id DESC",
                             (provider_user_id,))

    def for_customer(self, customer_id):
        return self.db.query(_DETAILS + ' WHERE b.customer_id=%s ORDER BY b.id DESC', (customer_id,))

    # US 5.3 Part 1 — customer-owned booking review.
    def get_for_customer(self, booking_id, customer_id):
        """Fetch one booking only if it belongs to the signed-in customer."""
        return self.db.query(
            _DETAILS + " WHERE b.id=%s AND b.customer_id=%s",
            (booking_id, customer_id), one=True)

    @staticmethod
    def has_manageable_status(status):
        """Status eligibility only; cancellation policy comes in Part 2."""
        return status in ('pending', 'confirmed')

    def customer_updates(self, customer_id):
        return self.db.query(
            "SELECT id, status, decline_reason, cancellation_reason, cancelled_at, service_date, service_time FROM bookings "
            "WHERE customer_id=%s ORDER BY id DESC",
            (customer_id,))

    def provider_updates(self, provider_user_id):
        return self.db.query(
            "SELECT b.id, b.status, b.decline_reason, b.cancellation_reason, b.cancelled_at, b.service_date, b.service_time FROM bookings b "
            "JOIN providers p ON p.id=b.provider_id WHERE p.user_id=%s "
            "ORDER BY (b.status='pending') DESC, b.id DESC", (provider_user_id,))

    def decide(self, booking_id, provider_user_id, decision, reason):
        if decision not in ('confirmed', 'declined') or (decision == 'declined' and not reason.strip()) or len(reason) > 500:
            raise ValueError('Invalid booking decision')
        # Lock a single owned request: a second click cannot overwrite a decision.
        with self.db.transaction():
            item = self.db.query("""SELECT b.status, b.customer_id, b.reference,
                b.service_name, b.service_date, b.service_time FROM bookings b
                JOIN providers p ON p.id=b.provider_id WHERE b.id=%s AND p.user_id=%s
                FOR UPDATE""", (booking_id, provider_user_id), one=True)
            if not item:
                return 'missing'
            if item['status'] != 'pending':
                return 'resolved'
            reason = reason if decision == 'declined' else None
            self.db.execute("UPDATE bookings SET status=%s, decline_reason=%s, decided_at=%s WHERE id=%s",
                            (decision, reason, now(), booking_id))
            # Emit exactly one customer alert in the decision transaction.
            if decision == 'confirmed':
                BookingInbox().notify_accepted(item)
            else:
                BookingInbox().notify_declined(item, reason)
            return 'updated'

    def complete(self, booking_id, provider_user_id):
        """Allow only the owning provider to complete a confirmed booking."""
        with self.db.transaction():
            item = self.db.query(
                """SELECT b.status, b.customer_id, b.reference, b.service_name
                   FROM bookings b
                   JOIN providers p ON p.id = b.provider_id
                   WHERE b.id = %s AND p.user_id = %s
                   FOR UPDATE""",
                (booking_id, provider_user_id),
                one=True
            )

            if not item:
                return 'missing'

            if item['status'] != 'confirmed':
                return 'invalid'

            self.db.execute(
                "UPDATE bookings SET status = %s WHERE id = %s",
                ('completed', booking_id)
            )

            NotificationModel().add(
                item['customer_id'],
                'Service completed',
                f'{item["reference"]}: Your {item["service_name"]} service has been marked completed. You can now leave a review.'
            )

            return 'completed'

    def cancel(self, booking_id, customer_id, reason, *, reviewed=None):
        """Re-check policy under a row lock; save cancellation and notification atomically."""
        # Local import avoids a circular import: the policy uses status eligibility above.
        from .cancellation_policy import CancellationPolicy

        db = self.db
        with db.transaction():
            item = db.query("""SELECT b.id, b.status, b.reference, b.service_date,
                b.service_time, b.provider_id, b.customer_id, b.service_name,
                p.user_id AS provider_user_id FROM bookings b
                JOIN providers p ON p.id=b.provider_id
                WHERE b.id=%s AND b.customer_id=%s FOR UPDATE""",
                (booking_id, customer_id), one=True)
            if item is None:
                return 'missing', None
            if item['status'] == 'cancelled':
                return 'invalid', 'This booking has already been cancelled.'
            current_time = datetime.now()
            normalized_reason, error = CancellationPolicy().validate(item, reason, current_time)
            if error:
                return 'invalid', error

            # Compare under the same lock as the write. A preview can become
            # stale if another browser reschedules or a provider responds.
            if reviewed is not None and (
                    reviewed['booking_id'] != booking_id or reviewed['customer_id'] != customer_id
                    or reviewed['provider_id'] != item['provider_id']
                    or reviewed['status'] != item['status']
                    or reviewed['current'] != CancellationPolicy.scheduled_start(item).isoformat()):
                return 'invalid', 'This appointment changed. Review it before cancelling.'

            db.execute("""UPDATE bookings SET status=%s, cancellation_reason=%s, cancelled_at=%s
                WHERE id=%s AND customer_id=%s""",
                ('cancelled', normalized_reason, current_time, booking_id, customer_id))
            # NotificationModel uses the same request-local database connection.
            # If either insertion fails, the transaction rolls back every write.
            NotificationModel().add(
                item['provider_user_id'], 'Booking cancelled',
                f'{item["reference"]}: The customer cancelled this booking. See Incoming Requests for details.')
            # US 8.1 Part 5: the customer's receipt uses the locked row and the
            # validated reason, never values taken from the form or the preview.
            BookingInbox().notify_cancelled(item, normalized_reason)
            from .tracking import TrackingModel     # US 8.2 Part 7: a cancelled trip stops tracking
            TrackingModel().end_for_cancellation(booking_id, current_time)
            return 'cancelled', None

    def photo(self, booking_id, user_id, role):
        clause = {'provider': 'p.user_id', 'user': 'b.customer_id'}.get(role)
        if not clause:
            return None
        return self.db.query('SELECT b.photo_name,b.photo_mime,b.photo_data FROM bookings b '
                             'JOIN providers p ON p.id=b.provider_id WHERE b.id=%s AND '
                             + clause + '=%s', (booking_id, user_id), one=True)
