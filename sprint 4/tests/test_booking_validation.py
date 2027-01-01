
import unittest
from datetime import datetime, date, time

from app.models.booking_validation import validate_booking_datetime


class BookingValidationTests(unittest.TestCase):

    def setUp(self):
        self.fixed_now = datetime(2026, 12, 31, 10, 30, 0)

    def test_valid_future_booking(self):
        selected_date, selected_time = validate_booking_datetime(
            "2027-01-01",
            "10:00",
            self.fixed_now
        )

        self.assertEqual(selected_date, date(2027, 1, 1))
        self.assertEqual(selected_time, time(10, 0))

    def test_past_date_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "date in the past"
        ):
            validate_booking_datetime(
                "2026-12-30",
                "12:00",
                self.fixed_now
            )

    def test_past_time_today_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "future time"
        ):
            validate_booking_datetime(
                "2026-12-31",
                "10:00",
                self.fixed_now
            )

    def test_current_time_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "future time"
        ):
            validate_booking_datetime(
                "2026-12-31",
                "10:30",
                self.fixed_now
            )

    def test_future_time_today_is_accepted(self):
        selected_date, selected_time = validate_booking_datetime(
            "2026-12-31",
            "11:00",
            self.fixed_now
        )

        self.assertEqual(selected_date, date(2026, 12, 31))
        self.assertEqual(selected_time, time(11, 0))

    def test_invalid_date_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Invalid booking date or time"
        ):
            validate_booking_datetime(
                "invalid-date",
                "11:00",
                self.fixed_now
            )

    def test_invalid_time_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Invalid booking date or time"
        ):
            validate_booking_datetime(
                "2027-01-01",
                "invalid-time",
                self.fixed_now
            )


if __name__ == "__main__":
    unittest.main()
    