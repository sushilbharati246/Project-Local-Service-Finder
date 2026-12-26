import unittest
from datetime import date, time, timedelta
from unittest.mock import MagicMock, PropertyMock, patch

from app.models.availability import AvailabilityModel
from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.schedule import Schedule, TimeRange, TimeOff

DAY = date(2030, 1, 15)


class AvailabilityRulesTest(unittest.TestCase):
    def setUp(self):
        self.hours = {DAY.weekday(): TimeRange('09:00', '17:00')}

    def test_only_working_hours_are_allowed(self):
        schedule = Schedule(self.hours, [])
        self.assertTrue(schedule.allows(DAY, time(9)))
        self.assertFalse(schedule.allows(DAY, time(17)))
        self.assertFalse(schedule.allows(DAY + timedelta(days=1), time(10)))

    def test_time_off_blocks(self):
        part = Schedule(self.hours, [TimeOff.create(DAY, '12:00', '13:00')])
        self.assertFalse(part.allows(DAY, time(12, 30)))
        self.assertTrue(part.allows(DAY, time(13)))
        whole = Schedule(self.hours, [TimeOff.create(DAY)])
        self.assertFalse(whole.allows(DAY, time(10)))
        self.assertTrue(whole.day_summary(DAY)['closed'])

    def test_provider_without_hours_stays_bookable(self):
        self.assertTrue(Schedule({}, []).allows(DAY, time(22)))

    def test_end_must_be_after_start(self):
        with self.assertRaises(ValueError):
            TimeRange('10:00', '09:00')


class BookingEnforcementTest(unittest.TestCase):
    def test_booking_outside_hours_is_not_saved(self):
        db = MagicMock(spec=Database)
        db.query.return_value = {'name': 'Cleaning', 'price': 500, 'user_id': 8}
        closed = Schedule({DAY.weekday(): TimeRange('09:00', '17:00')}, [])
        with patch.object(BookingModel, 'db', new_callable=PropertyMock, return_value=db), \
                patch.object(BookingModel, 'start_occupied', return_value=False), \
                patch.object(AvailabilityModel, 'schedule', return_value=closed):
            result = BookingModel().create(2, 3, 1, DAY, time(20), 'Address', '')
        self.assertIsNone(result)
        db.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
