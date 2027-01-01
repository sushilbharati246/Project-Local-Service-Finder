"""US 5.3 Part 7 and US 8.1 Part 4. Apply a reviewed appointment change in one MySQL transaction."""
from datetime import datetime

from .availability import AvailabilityModel
from .base_model import BaseModel
from .booking_inbox import BookingInbox
from .booking import BookingModel
from .cancellation_policy import CancellationPolicy
from .provider import NotificationModel
from .reschedule_availability import ReschedulingPolicy
from .tracking import TrackingModel


class ReschedulingModel(BaseModel):
    def confirm(self, booking_id, customer_id, preview):
        """The signed preview identifies the choice. Locked database rows decide if it can move."""
        if (preview['booking_id'], preview['customer_id']) != (booking_id, customer_id):
            return 'missing'
        provider_id = preview['provider_id']
        db = self.db
        with db.transaction():
            # Creation and slot management also lock the provider before writing.
            provider = db.query(
                """SELECT p.user_id FROM providers p JOIN users u ON u.id=p.user_id
                   WHERE p.id=%s AND p.verification_status='approved'
                   AND u.role='provider' AND u.status='active' FOR UPDATE""",
                (provider_id,), one=True)
            if provider is None:
                return 'unavailable'

            booking = db.query(
                """SELECT reference, service_name, status, service_date, service_time FROM bookings
                   WHERE id=%s AND customer_id=%s AND provider_id=%s FOR UPDATE""",
                (booking_id, customer_id, provider_id), one=True)
            if booking is None:
                return 'missing'
            if not ReschedulingPolicy.eligible(booking):
                return 'changed'
            old = CancellationPolicy.scheduled_start(booking)
            if old.isoformat() != preview['current'] or booking['status'] != preview['status']:
                return 'changed'

            slot = db.query(
                """SELECT starts_at FROM provider_reschedule_slots
                   WHERE id=%s AND provider_id=%s FOR UPDATE""",
                (preview['slot_id'], provider_id), one=True)
            if slot is None:
                return 'unavailable'
            new = slot['starts_at']
            if (new.isoformat() != preview['proposed'] or new == old
                    or new.second or new.microsecond):
                return 'unavailable'
            if (BookingModel().start_occupied(provider_id, new.date(), new.time())
                    or not AvailabilityModel().schedule(provider_id).allows(new.date(), new.time())):
            if BookingModel().start_occupied(provider_id, new.date(), new.time()):
                return 'unavailable'
            # A lock wait can take an appointment past its start.
            now = datetime.now()
            if old <= now:
                return 'changed'
            if new <= now:
                return 'unavailable'

            db.execute(
                """UPDATE bookings SET service_date=%s, service_time=%s
                   WHERE id=%s AND customer_id=%s AND provider_id=%s""",
                (new.date(), new.time(), booking_id, customer_id, provider_id))
            db.execute(
                'DELETE FROM provider_reschedule_slots WHERE id=%s AND provider_id=%s',
                (preview['slot_id'], provider_id))
            # All three writes share Flask's request-local database connection.
            NotificationModel().add(
                provider['user_id'], 'Booking rescheduled',
                f'{booking["reference"]}: The customer moved the appointment from '
                f'{old:%Y-%m-%d %H:%M} to {new:%Y-%m-%d %H:%M}.')
            # The customer gets their own confirmation in the same transaction.
            # If either alert fails, the move and slot change are rolled back too.
            BookingInbox().notify_rescheduled(customer_id, booking, old, new)
            TrackingModel().reset_for_reschedule(booking_id)       # US 8.2 Part 7
        return 'rescheduled'
