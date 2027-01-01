"""US 5.3 Parts 4–5 — provider-published starts and conflict-checked rescheduling."""
import re
from datetime import datetime

from .availability import AvailabilityModel
from .base_model import BaseModel
from .booking import BookingModel
from .cancellation_policy import CancellationPolicy


class ReschedulingPolicy:
    @staticmethod
    def eligible(booking, current_time=None):
        """Rescheduling has its own status/time gate, independent of cancellation fees."""
        if not BookingModel.has_manageable_status(booking.get('status')):
            return False
        try:
            start = CancellationPolicy.scheduled_start(booking)
        except (ValueError, TypeError, OverflowError):
            return False
        return start > (current_time if current_time is not None else datetime.now())

    @staticmethod
    def parse_future_start(date_value, time_value, current_time=None):
        """Only accept explicit local date and minute-precision time from a form."""
        if (not isinstance(date_value, str) or not isinstance(time_value, str)
                or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', date_value)
                or not re.fullmatch(r'[0-9]{2}:[0-9]{2}', time_value)):
            raise ValueError('Choose a valid future date and time.')
        try:
            start = datetime.strptime(date_value + ' ' + time_value, '%Y-%m-%d %H:%M')
        except ValueError:
            raise ValueError('Choose a valid future date and time.') from None
        if start <= (current_time if current_time is not None else datetime.now()):
            raise ValueError('Choose a valid future date and time.')
        return start


class RescheduleAvailabilityModel(BaseModel):
    """Minimal explicit time source; not a recurring working-days scheduler."""

    @staticmethod
    def _owner_profile(db, user_id, lock=False):
        # A provider can only publish slots for their own active profile.
        sql = ("SELECT p.id FROM providers p JOIN users u ON u.id=p.user_id "
               "WHERE p.user_id=%s AND u.role='provider' AND u.status='active' "
               "ORDER BY p.id LIMIT 1")
        return db.query(sql + (" FOR UPDATE" if lock else ""), (user_id,), one=True)

    def for_owner(self, user_id):
        db = self.db
        provider = self._owner_profile(db, user_id)
        if provider is None:
            return None
        return db.query(
            "SELECT id, starts_at FROM provider_reschedule_slots "
            "WHERE provider_id=%s AND starts_at>%s ORDER BY starts_at",
            (provider['id'], datetime.now()))

    def published_for_provider(self, provider_id):
        """Read provider-declared future starts, not a free-slot or booking guarantee.

        Retained as the raw published-time source. Customer rescheduling must
        use available_for_booking or validate_slot instead.
        """
        return self.db.query(
            "SELECT s.id, s.starts_at FROM provider_reschedule_slots s "
            "JOIN providers p ON p.id=s.provider_id JOIN users u ON u.id=p.user_id "
            "WHERE s.provider_id=%s AND p.verification_status='approved' "
            "AND u.role='provider' AND u.status='active' AND s.starts_at>%s "
            "ORDER BY s.starts_at", (provider_id, datetime.now()))

    def _available(self, booking, current_time=None, slot_id=None):
        """One conflict predicate for the list and later selection validation.

        Callers must first load the booking using its authenticated customer's
        ID. A slot is a proposed start, not a reservation. The final write
        (Part 7) must lock and recheck availability.
        """
        current_time = datetime.now() if current_time is None else current_time
        one = slot_id is not None
        if not ReschedulingPolicy.eligible(booking, current_time):
            return None if one else []

        current_start = CancellationPolicy.scheduled_start(booking)
        # Both pending and confirmed bookings occupy the provider's exact
        # appointment start. Declined and cancelled bookings do not.
        # The baseline has no duration; no working hours are invented here.
        sql = """SELECT s.id, s.starts_at
            FROM provider_reschedule_slots s
            JOIN providers p ON p.id=s.provider_id
            JOIN users u ON u.id=p.user_id
            WHERE s.provider_id=%s
              AND p.verification_status='approved'
              AND u.role='provider' AND u.status='active'
              AND s.starts_at>%s AND s.starts_at<>%s
              AND SECOND(s.starts_at)=0
              AND NOT EXISTS (
                  SELECT 1 FROM bookings occupied
                  WHERE occupied.provider_id=s.provider_id
                    AND occupied.status IN ('pending','confirmed')
                    AND occupied.service_date=DATE(s.starts_at)
                    AND occupied.service_time=TIME(s.starts_at)
              )"""
        args = (booking['provider_id'], current_time, current_start)
        if one:
            sql += " AND s.id=%s"
            args += (slot_id,)
        sql += " ORDER BY s.starts_at"
        found = self.db.query(sql, args, one=one)
        if not found:
            return found
        # US 1.4: hide published times that fall outside the provider's availability.
        schedule = AvailabilityModel().schedule(booking['provider_id'])
        allowed = lambda slot: schedule.allows(slot['starts_at'].date(), slot['starts_at'].time())
        if one:
            return found if allowed(found) else None
        return [slot for slot in found if allowed(slot)]
        return self.db.query(sql, args, one=one)

    def available_for_booking(self, booking, current_time=None):
        """Return only future, different, unoccupied starts for this provider."""
        return self._available(booking, current_time)

    def validate_slot(self, booking, slot_id, current_time=None):
        """Return one still-available, owned-provider slot or None; never write.

        Used by the selection/confirmation workflow in the next increments.
        IDs cannot bypass any of the list's eligibility or conflict rules.
        """
        if type(slot_id) is not int or not 1 <= slot_id <= 2147483647:
            return None
        return self._available(booking, current_time, slot_id)

    def add(self, user_id, date_value, time_value):
        try:
            start = ReschedulingPolicy.parse_future_start(date_value, time_value)
        except ValueError:
            return 'invalid'
        db = self.db
        with db.transaction():
            owner = self._owner_profile(db, user_id, lock=True)
            if owner is None:
                return 'missing'
            # Recheck after waiting for the provider lock.
            if start <= datetime.now():
                return 'invalid'
            present = db.query(
                "SELECT id FROM provider_reschedule_slots WHERE provider_id=%s AND starts_at=%s FOR UPDATE",
                (owner['id'], start), one=True)
            if present is not None:
                return 'duplicate'
            db.execute(
                "INSERT INTO provider_reschedule_slots (provider_id, starts_at, created_at) VALUES (%s,%s,%s)",
                (owner['id'], start, datetime.now()))
            return 'added'

    def remove(self, user_id, slot_id):
        db = self.db
        with db.transaction():
            owner = self._owner_profile(db, user_id, lock=True)
            if owner is None:
                return 'missing'
            slot = db.query(
                "SELECT id FROM provider_reschedule_slots WHERE id=%s AND provider_id=%s FOR UPDATE",
                (slot_id, owner['id']), one=True)
            if slot is None:
                return 'missing'
            # Removing an offered start does not delete or change any booking.
            db.execute("DELETE FROM provider_reschedule_slots WHERE id=%s AND provider_id=%s",
                       (slot_id, owner['id']))
            return 'removed'
