"""US 5.3 Part 4 regression tests (mock DB; live walkthrough in US53_PART4.md)."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.reschedule_availability import RescheduleAvailabilityModel, ReschedulingPolicy
from testing.test_booking_cancellation import booking_record


class ReschedulingPolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2030, 1, 2, 12, 0)

    def test_future_minute_parsing(self):
        self.assertEqual(ReschedulingPolicy.parse_future_start('2030-01-02', '12:01', self.now),
                         datetime(2030, 1, 2, 12, 1))

    def test_invalid_past_and_current_rejected(self):
        for day, clock in (
            ('2030-01-02', '12:00'), ('2030-01-01', '23:59'),
            ('2030-02-30', '11:00'), ('2030-01-03', '24:00'),
            ('2030-01-03', '11:00:30'), ('2030-1-3', '11:00'),
            ('', ''), ('2030-01-03', '11:60'), (None, '10:00'),
        ):
            with self.subTest(day=day, clock=clock), self.assertRaises(ValueError):
                ReschedulingPolicy.parse_future_start(day, clock, self.now)

    def test_booking_gate(self):
        for status in ('pending', 'confirmed', 'declined', 'cancelled', 'completed'):
            for future in (True, False):
                b = dict(booking_record(status), service_date=date(2030, 1, 2),
                         service_time=timedelta(hours=13 if future else 12))
                self.assertEqual(ReschedulingPolicy.eligible(b, self.now),
                                 status in ('pending', 'confirmed') and future)

    def test_invalid_stored_schedule(self):
        b = dict(booking_record(), service_date='bad', service_time=time(10, 0))
        self.assertFalse(ReschedulingPolicy.eligible(b, self.now))


class AvailabilityModelTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock()
        self.db.execute = Mock()
        self.model = RescheduleAvailabilityModel()
        self.patcher = patch('app.models.base_model.get_db', return_value=self.db)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.tomorrow = (date.today() + timedelta(days=1)).isoformat()

    def test_add_owned_slot_with_lock(self):
        self.db.query.side_effect = [{'id': 3}, None]
        self.assertEqual(self.model.add(8, self.tomorrow, '10:30'), 'added')
        own_sql, own_args = self.db.query.call_args_list[0].args
        self.assertIn("p.user_id=%s", own_sql)
        self.assertIn('FOR UPDATE', own_sql)
        self.assertEqual(own_args, (8,))
        sql, args = self.db.execute.call_args.args
        self.assertIn('INSERT INTO provider_reschedule_slots', sql)
        self.assertEqual(args[0], 3)
        self.assertEqual(args[1], datetime.fromisoformat(self.tomorrow + 'T10:30'))
        self.connection.commit.assert_called_once_with()

    def test_duplicate_no_insert(self):
        self.db.query.side_effect = [{'id': 3}, {'id': 22}]
        self.assertEqual(self.model.add(8, self.tomorrow, '10:30'), 'duplicate')
        self.db.execute.assert_not_called()

    def test_invalid_or_missing_profile_no_insert(self):
        self.assertEqual(self.model.add(8, self.tomorrow, '25:00'), 'invalid')
        self.db.query.assert_not_called()
        self.db.query.return_value = None
        self.assertEqual(self.model.add(8, self.tomorrow, '10:30'), 'missing')
        self.db.execute.assert_not_called()

    def test_removal_is_owned_and_does_not_touch_bookings(self):
        self.db.query.side_effect = [{'id': 3}, {'id': 22}]
        self.assertEqual(self.model.remove(8, 22), 'removed')
        self.assertEqual(self.db.query.call_args.args[1], (22, 3))
        sql, args = self.db.execute.call_args.args
        self.assertEqual(sql, 'DELETE FROM provider_reschedule_slots WHERE id=%s AND provider_id=%s')
        self.assertEqual(args, (22, 3))
        self.connection.commit.assert_called_once_with()

    def test_foreign_slot_not_removed(self):
        self.db.query.side_effect = [{'id': 3}, None]
        self.assertEqual(self.model.remove(8, 22), 'missing')
        self.db.execute.assert_not_called()

    def test_owner_list_only_own_future_times(self):
        slots = [{'id': 22, 'starts_at': datetime.fromisoformat(self.tomorrow + 'T10:30')}]
        self.db.query.side_effect = [{'id': 3}, slots]
        self.assertEqual(self.model.for_owner(8), slots)
        sql, args = self.db.query.call_args.args
        self.assertIn('provider_id=%s AND starts_at>%s ORDER BY starts_at', sql)
        self.assertEqual(args[0], 3)
        self.db.execute.assert_not_called()

    def test_customer_source_reads_only_matching_active_approved_provider_future_times(self):
        self.db.query.return_value = []
        self.assertEqual(self.model.published_for_provider(3), [])
        sql, args = self.db.query.call_args.args
        self.assertEqual(args[0], 3)
        self.assertIn("p.verification_status='approved'", sql)
        self.assertIn("u.status='active'", sql)
        self.assertIn("s.starts_at>%s", sql)
        self.assertIn('ORDER BY s.starts_at', sql)
        self.db.execute.assert_not_called()

    def test_failed_insert_rolls_back(self):
        self.db.query.side_effect = [{'id': 3}, None]
        self.db.execute.side_effect = RuntimeError('DB insert failed')
        with self.assertRaisesRegex(RuntimeError, 'DB insert failed'):
            self.model.add(8, self.tomorrow, '10:30')
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()


class AvailabilityRouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.lookup = patch('app.controllers.auth_controller.UserModel.get_by_id').start()
        self.addCleanup(patch.stopall)
        self.slots = [{'id': 22, 'starts_at': datetime.combine(date.today()+timedelta(days=1), time(11))}]

    def login(self, role='provider', uid=8):
        self.lookup.return_value = {'id': uid, 'role': role, 'status': 'active'}
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_id=uid, role=role, csrf='test-token')

    def test_provider_lists_and_publishes(self):
        self.login()
        with patch.object(RescheduleAvailabilityModel, 'for_owner', return_value=self.slots) as query:
            page = self.client.get('/provider/reschedule-slots')
            self.assertEqual(page.status_code, 200)
            self.assertIn(b'Publish time', page.data)
            self.assertIn(b'data-slot-id="22"', page.data)
            query.assert_called_once_with(8)
        with patch.object(RescheduleAvailabilityModel, 'add', return_value='added') as add:
            result = self.client.post('/provider/reschedule-slots/add',
                data={'csrf': 'test-token', 'date': '2030-01-03', 'time': '11:00', 'provider_id': 999})
            self.assertEqual(result.status_code, 303)
            add.assert_called_once_with(8, '2030-01-03', '11:00')

    def test_removal_foreign_not_found_and_own_redirect(self):
        self.login()
        with patch.object(RescheduleAvailabilityModel, 'remove', return_value='missing') as remove:
            result = self.client.post('/provider/reschedule-slots/22/remove', data={'csrf':'test-token'})
            self.assertEqual(result.status_code, 404)
            remove.assert_called_once_with(8, 22)
            remove.return_value = 'removed'
            self.assertEqual(self.client.post('/provider/reschedule-slots/22/remove',
                             data={'csrf':'test-token'}).status_code, 303)

    def test_provider_actions_protected(self):
        url = '/provider/reschedule-slots/add'
        with patch.object(RescheduleAvailabilityModel, 'add') as add:
            self.assertEqual(self.client.post(url).status_code, 302)
            self.login('user', 2)
            self.assertEqual(self.client.post(url, data={'csrf':'test-token'}).status_code, 302)
            self.login()
            for csrf in ('', 'wrong', 'अमान्य'):
                self.assertEqual(self.client.post(url, data={'csrf':csrf}).status_code, 400)
            self.assertEqual(self.client.get(url).status_code, 405)
            add.assert_not_called()

    def test_customer_preview_uses_booking_provider_not_query_parameter(self):
        self.login('user', 2)
        b = booking_record('confirmed')
        with patch.object(BookingModel, 'get_for_customer', return_value=b) as query, \
             patch.object(RescheduleAvailabilityModel, 'available_for_booking', return_value=self.slots) as available:
            result = self.client.get('/my-bookings/11/reschedule-times?provider_id=999')
            self.assertEqual(result.status_code, 200)
            self.assertIn(b'Available rescheduling times', result.data)
            self.assertIn(b'Availability may change.', result.data)
            self.assertIn(b'data-slot-id="22"', result.data)
            self.assertIn(b'action="/my-bookings/11/reschedule-preview"', result.data)
            self.assertIn(b'name="slot_id"', result.data)
            query.assert_called_once_with(11, 2)
            available.assert_called_once_with(b)

    def test_customer_other_booking_ineligible_and_role(self):
        self.login('user', 99)
        with patch.object(BookingModel, 'get_for_customer', return_value=None) as query, \
             patch.object(RescheduleAvailabilityModel, 'available_for_booking') as available:
            self.assertEqual(self.client.get('/my-bookings/11/reschedule-times').status_code, 404)
            query.assert_called_once_with(11, 99)
            query.return_value = booking_record('cancelled')
            self.assertEqual(self.client.get('/my-bookings/11/reschedule-times').status_code, 403)
            query.return_value = dict(booking_record(), service_date=date.today()-timedelta(days=1))
            self.assertEqual(self.client.get('/my-bookings/11/reschedule-times').status_code, 403)
            self.login('provider')
            self.assertEqual(self.client.get('/my-bookings/11/reschedule-times').status_code, 302)
            available.assert_not_called()

    def test_management_link_only_for_future_eligible_booking(self):
        self.login('user', 2)
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record()) as query:
            page = self.client.get('/my-bookings/11')
            self.assertIn(b'href="/my-bookings/11/reschedule-times"', page.data)
            query.return_value = booking_record('cancelled')
            page = self.client.get('/my-bookings/11')
            self.assertNotIn(b'href="/my-bookings/11/reschedule-times"', page.data)

    def test_nepali_and_empty_availability(self):
        self.login('user', 2)
        self.client.set_cookie('lsf_language', 'ne')
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record()), \
             patch.object(RescheduleAvailabilityModel, 'available_for_booking', return_value=[]):
            page = self.client.get('/my-bookings/11/reschedule-times')
        self.assertIn('बुकिङको समय बदल्न उपलब्ध समयहरू', page.get_data(as_text=True))
        self.assertIn('बुकिङको समय बदल्न कुनै समय उपलब्ध छैन', page.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
