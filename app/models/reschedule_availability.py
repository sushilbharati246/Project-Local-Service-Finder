"""US 5.3 Part 4 — provider-published appointment starts for rescheduling only."""
import re
from datetime import datetime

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

        Part 5 adds booking conflict filtering; an unapproved/inactive provider
        or a provider with no published times yields an empty list.
        """
        return self.db.query(
            "SELECT s.id, s.starts_at FROM provider_reschedule_slots s "
            "JOIN providers p ON p.id=s.provider_id JOIN users u ON u.id=p.user_id "
            "WHERE s.provider_id=%s AND p.verification_status='approved' "
            "AND u.role='provider' AND u.status='active' AND s.starts_at>%s "
            "ORDER BY s.starts_at", (provider_id, datetime.now()))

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
