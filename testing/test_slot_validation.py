"""US 5.3 Part 5 — conflict-checked rescheduling list and selection validation.

The model tests assert the exact MySQL predicates and bound values. They mock
the DB connection so the tests do not write to the student's MySQL database.
For real MySQL verification use the manual walkthrough in US53_PART5.md.
"""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.reschedule_availability import RescheduleAvailabilityModel
from testing.test_booking_cancellation import booking_record


from app.models.availability import AvailabilityModel
from app.models.schedule import Schedule


def setUpModule():
    # These tests cover other stories: give the provider no availability limits (US 1.4).
    patcher = patch.object(AvailabilityModel, 'schedule', return_value=Schedule({}, []))
    patcher.__enter__()  # not start(): patch.stopall() in other tests must not remove it
    unittest.addModuleCleanup(patcher.__exit__, None, None, None)


class SlotValidationTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock(spec=Database)
        self.patcher = patch('app.models.base_model.get_db', return_value=self.db)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.model = RescheduleAvailabilityModel()
        self.now = datetime(2030, 1, 2, 9, 0)
        self.booking = dict(booking_record('confirmed'),
            provider_id=3, service_date=date(2030, 1, 3),
            service_time=timedelta(hours=11))
        self.current_start = datetime(2030, 1, 3, 11, 0)
        self.free = {'id': 44, 'starts_at': datetime(2030, 1, 3, 14, 0)}

    def assert_conflict_query(self, sql):
        # The query itself filters actual occupancy, not the browser/template.
        sql = ' '.join(sql.split())
        self.assertIn('FROM provider_reschedule_slots s', sql)
        self.assertIn('JOIN providers p ON p.id=s.provider_id', sql)
        self.assertIn('JOIN users u ON u.id=p.user_id', sql)
        self.assertIn('s.provider_id=%s', sql)
        self.assertIn("p.verification_status='approved'", sql)
        self.assertIn("u.role='provider' AND u.status='active'", sql)
        self.assertIn('s.starts_at>%s AND s.starts_at<>%s', sql)
        self.assertIn('SECOND(s.starts_at)=0', sql)
        self.assertIn("AND NOT EXISTS ( SELECT 1 FROM bookings occupied "
                      "WHERE occupied.provider_id=s.provider_id "
                      "AND occupied.status IN ('pending','confirmed') "
                      "AND occupied.service_date=DATE(s.starts_at) "
                      "AND occupied.service_time=TIME(s.starts_at) )", sql)
        self.assertIn('ORDER BY s.starts_at', sql)

    def test_list_filters_provider_future_current_and_occupied(self):
        self.db.query.return_value = [self.free]
        self.assertEqual(self.model.available_for_booking(self.booking, self.now), [self.free])
        sql, args = self.db.query.call_args.args
        self.assert_conflict_query(sql)
        self.assertEqual(args, (3, self.now, self.current_start))
        self.assertEqual(self.db.query.call_args.kwargs, {'one': False})
        self.db.execute.assert_not_called()
        self.db.transaction.assert_not_called()

    def test_validation_uses_same_conflict_predicates_and_id(self):
        self.db.query.return_value = self.free
        self.assertEqual(self.model.validate_slot(self.booking, 44, self.now), self.free)
        sql, args = self.db.query.call_args.args
        self.assert_conflict_query(sql)
        self.assertIn('AND s.id=%s', sql)
        self.assertEqual(args, (3, self.now, self.current_start, 44))
        self.assertTrue(self.db.query.call_args.kwargs['one'])
        self.db.execute.assert_not_called()

    def test_no_available_time_and_removed_or_occupied_slot(self):
        self.db.query.return_value = []
        self.assertEqual(self.model.available_for_booking(self.booking, self.now), [])
        self.db.query.return_value = None
        self.assertIsNone(self.model.validate_slot(self.booking, 44, self.now))
        self.db.execute.assert_not_called()

    def test_pending_and_confirmed_booking_eligible(self):
        self.db.query.return_value = [self.free]
        for status in ('pending','confirmed'):
            with self.subTest(status=status):
                self.assertEqual(self.model.available_for_booking(dict(self.booking,status=status),self.now),[self.free])
        self.assertEqual(self.db.query.call_count, 2)

    def test_ineligible_current_past_and_invalid_bookings_never_query(self):
        for b in (
            dict(self.booking, status='declined'), dict(self.booking, status='cancelled'),
            dict(self.booking, status='completed'), dict(self.booking, status=None),
            dict(self.booking, service_date=self.now.date(), service_time=self.now.time()),
            dict(self.booking, service_date='invalid'),
            dict(self.booking, service_date=date(2029,1,1)),
        ):
            with self.subTest(booking=b):
                self.assertEqual(self.model.available_for_booking(b, self.now), [])
                self.assertIsNone(self.model.validate_slot(b, 44, self.now))
        self.db.query.assert_not_called()
        self.db.execute.assert_not_called()

    def test_invalid_id_rejected_before_query(self):
        for slot_id in (None, 0, -1, True, 44.0, '44', '1 OR 1=1', 2147483648):
            with self.subTest(slot_id=slot_id):
                self.assertIsNone(self.model.validate_slot(self.booking, slot_id, self.now))
        self.db.query.assert_not_called()

    def test_mysql_time_types_bind_same_current_appointment(self):
        self.db.query.return_value = []
        for day in (date(2030, 1, 3), '2030-01-03'):
            for clock in (time(11), timedelta(hours=11), '11:00:00'):
                self.model.available_for_booking(dict(self.booking,service_date=day,service_time=clock),self.now)
                self.assertEqual(self.db.query.call_args.args[1],(3,self.now,self.current_start))


class SlotValidationRouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.lookup = patch('app.controllers.auth_controller.UserModel.get_by_id').start()
        self.addCleanup(patch.stopall)
        self.lookup.return_value = {'id': 2, 'role': 'user', 'status': 'active'}
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='test-token')
        self.record = booking_record('confirmed')
        self.slot = {'id':44, 'starts_at':datetime.combine(date.today()+timedelta(days=2),time(14))}

    def test_page_uses_validated_source_not_raw_source(self):
        with patch.object(BookingModel,'get_for_customer',return_value=self.record) as owned, \
             patch.object(RescheduleAvailabilityModel,'available_for_booking',return_value=[self.slot]) as available, \
             patch.object(RescheduleAvailabilityModel,'published_for_provider') as raw:
            page = self.client.get('/my-bookings/11/reschedule-times?provider_id=999&slot_id=999')
        self.assertEqual(page.status_code,200)
        self.assertIn(b'Available rescheduling times',page.data)
        self.assertIn(b'data-slot-id="44"',page.data)
        self.assertNotIn(b'data-slot-id="999"',page.data)
        self.assertIn(b'action="/my-bookings/11/reschedule-preview"', page.data)
        self.assertIn(b'name="slot_id"', page.data)
        owned.assert_called_once_with(11,2)
        available.assert_called_once_with(self.record)
        raw.assert_not_called()

    def test_empty_filtered_result(self):
        with patch.object(BookingModel,'get_for_customer',return_value=self.record), \
             patch.object(RescheduleAvailabilityModel,'available_for_booking',return_value=[]):
            page = self.client.get('/my-bookings/11/reschedule-times')
        self.assertIn(b'No available rescheduling times. Please check again later.',page.data)
        self.assertNotIn(b'data-slot-id=',page.data)

    def test_list_endpoint_remains_get_only(self):
        with patch.object(RescheduleAvailabilityModel,'validate_slot') as validate:
            self.assertEqual(self.client.post('/my-bookings/11/reschedule-times',
                data={'slot_id':44,'csrf':'test-token'}).status_code,405)
            validate.assert_not_called()


if __name__ == '__main__':
    unittest.main()
