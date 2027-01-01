"""US 8.2 Part 7. The one rule for when a booking may be tracked: it must be confirmed and the
service must be today. Provider start, the customer's page and the destination pin all use it."""
from datetime import datetime

from .cancellation_policy import CancellationPolicy


class TrackingPolicy:
    NOT_CONFIRMED = 'not_confirmed'
    NOT_TODAY = 'not_today'

    @classmethod
    def problem(cls, booking, now=None):
        """None when the booking may be tracked now, otherwise 'not_confirmed' or 'not_today'."""
        if booking.get('status') != 'confirmed':
            return cls.NOT_CONFIRMED
        try:
            day = CancellationPolicy.scheduled_start(booking).date()
        except (ValueError, TypeError, OverflowError):
            return cls.NOT_TODAY
        return None if day == (now or datetime.now()).date() else cls.NOT_TODAY

    @classmethod
    def allowed(cls, booking, now=None):
        return cls.problem(booking, now) is None
