
from datetime import date, datetime, time


def validate_booking_datetime(date_value, time_value, now=None):
    """
    Validate a booking date and time.

    Returns:
        tuple: (selected_date, selected_time)

    Raises:
        ValueError: If the date or time is invalid or in the past.
    """

    try:
        selected_date = date.fromisoformat(date_value)
        selected_time = time.fromisoformat(time_value)

    except (TypeError, ValueError):
        raise ValueError("Invalid booking date or time.")

    if now is None:
        now = datetime.now()

    if selected_date < now.date():
        raise ValueError("You cannot select a date in the past.")

    if (
        selected_date == now.date()
        and selected_time <= now.time().replace(
            second=0,
            microsecond=0
        )
    ):
        raise ValueError("Please select a future time.")

    return selected_date, selected_time
