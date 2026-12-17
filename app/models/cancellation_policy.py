"""US 5.3 Part 2 — read-only cancellation policy and reason validation."""
from datetime import date, datetime, time, timedelta

from .booking import BookingModel


class CancellationPolicy:
    # Keep the policy in one place so the cancellation transaction in Part 3
    # can re-evaluate the same rules rather than trusting the preview.
    MAX_REASON_LENGTH = 500

    @staticmethod
    def _scheduled_start(booking):
        """Normalize MySQL DATE/TIME (PyMySQL TIME is typically timedelta)."""
        day = booking.get('service_date')
        clock = booking.get('service_time')
        if isinstance(day, str):
            day = date.fromisoformat(day)
        if not isinstance(day, date) or isinstance(day, datetime):
            raise ValueError('Invalid service date')
        if isinstance(clock, str):
            clock = time.fromisoformat(clock)
        elif isinstance(clock, timedelta):
            if not timedelta(0) <= clock < timedelta(days=1):
                raise ValueError('Invalid service time')
            return datetime.combine(day, time.min) + clock
        if not isinstance(clock, time) or clock.tzinfo is not None:
            raise ValueError('Invalid service time')
        return datetime.combine(day, clock)

    def eligibility_error(self, booking, current_time=None):
        if not BookingModel.has_manageable_status(booking.get('status')):
            return 'Only pending or confirmed bookings can be cancelled.'
        try:
            start = self._scheduled_start(booking)
        except (ValueError, TypeError, OverflowError):
            return 'The booking date or time is invalid.'
        # Match the existing booking controller's local server clock.
        if start <= (current_time if current_time is not None else datetime.now()):
            return 'Cancellation is unavailable once the appointment starts.'
        return None

    def validate(self, booking, reason, current_time=None):
        """Return (normalized reason, error). Never modify any booking."""
        error = self.eligibility_error(booking, current_time)
        if error:
            return '', error
        reason = reason.strip() if isinstance(reason, str) else ''
        if not reason or len(reason) > self.MAX_REASON_LENGTH:
            return '', 'Enter a cancellation reason (1–500 characters).'
        return reason, None
