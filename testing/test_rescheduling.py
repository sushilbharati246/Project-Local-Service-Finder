"""US 5.3 Part 7. Run with python -m unittest test_rescheduling -v."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.cancellation_policy import CancellationPolicy
from app.models.language import LanguageCatalog
from app.models.rescheduling import ReschedulingModel
from app.models.reschedule_availability import RescheduleAvailabilityModel
from app.models.user import UserModel
from testing.test_booking_cancellation import booking_record


from app.models.availability import AvailabilityModel
from app.models.schedule import Schedule


def setUpModule():
    # These tests cover other stories: give the provider no availability limits (US 1.4).
    patcher = patch.object(AvailabilityModel, 'schedule', return_value=Schedule({}, []))
    patcher.__enter__()  # not start(): patch.stopall() in other tests must not remove it
    unittest.addModuleCleanup(patcher.__exit__, None, None, None)


class ReschedulingTransactionTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock()
        self.db.execute = Mock()
        db = patch('app.models.base_model.get_db', return_value=self.db)
        db.start()
        self.addCleanup(db.stop)
        self.provider = {'user_id': 8}
        self.record = booking_record('confirmed')
        self.old = CancellationPolicy.scheduled_start(self.record)
        self.new = datetime.combine(date.today() + timedelta(days=2), time(14, 30))
        self.slot = {'starts_at': self.new}
        self.preview = dict(booking_id=11, customer_id=2, provider_id=3, status='confirmed',
                            current=self.old.isoformat(), proposed=self.new.isoformat(), slot_id=44)
        self.model = ReschedulingModel()

    def confirm(self, rows):
        self.db.query.side_effect = rows
        return self.model.confirm(11, 2, self.preview)

    def test_atomic_change_preserves_reference_and_status_and_notifies_owner(self):
        self.assertEqual(self.confirm([self.provider, self.record, self.slot, None]), 'rescheduled')
        reads = [call.args for call in self.db.query.call_args_list]
        self.assertTrue(all('FOR UPDATE' in sql for sql, args in reads))
        self.assertEqual([args for sql, args in reads],
                         [(3,), (11, 2, 3), (44, 3), (3, self.new.date(), self.new.time())])
        self.assertIn("status IN ('pending','confirmed')", reads[-1][0])
        self.assertIn("p.verification_status='approved'", reads[0][0])
        self.assertIn("u.status='active'", reads[0][0])
        update, consume, notify, confirm, tracking = [call.args for call in self.db.execute.call_args_list]
        self.assertEqual(tracking, ('DELETE FROM booking_tracking WHERE booking_id=%s', (11,)))   # US 8.2 Part 7
        self.assertIn('UPDATE bookings SET service_date=%s, service_time=%s', update[0])
        self.assertNotIn('status=', update[0])
        self.assertEqual(update[1], (self.new.date(), self.new.time(), 11, 2, 3))
        self.assertIn('DELETE FROM provider_reschedule_slots', consume[0])
        self.assertEqual(consume[1], (44, 3))
        self.assertIn('INSERT INTO notifications', notify[0])
        self.assertEqual(notify[1][:2], (8, 'Booking rescheduled'))
        message = notify[1][2]
        self.assertIn('LSF-TEST-11', message)
        translated = LanguageCatalog.system_message('ne', message)
        self.assertIn('ग्राहकले', translated)
        for start in (self.old, self.new):
            self.assertIn(start.strftime('%Y-%m-%d %H:%M'), translated)
        # US 8.1 Part 4: the customer receives a separate confirmation.
        self.assertEqual(confirm[1][:2], (2, 'Booking rescheduled'))
        self.assertIn('Your appointment was moved', confirm[1][2])
        self.connection.commit.assert_called_once_with()
        self.connection.rollback.assert_not_called()

    def test_pending_then_concurrent_repeat(self):
        self.record['status'] = self.preview['status'] = 'pending'
        self.assertEqual(self.confirm([self.provider, self.record, self.slot, None]), 'rescheduled')
        moved = dict(self.record, service_date=self.new.date(), service_time=self.new.time())
        self.assertEqual(self.confirm([self.provider, moved]), 'changed')
        self.assertEqual(self.db.execute.call_count, 5)    # + US 8.2 Part 7: reset tracking

    def test_unavailable_and_stale_choices_never_write(self):
        for rows, expected in [
            ([None], 'unavailable'), ([self.provider, None], 'missing'),
            ([self.provider, booking_record('pending')], 'changed'),
            ([self.provider, booking_record('cancelled')], 'changed'),
            ([self.provider, booking_record('declined')], 'changed'),
            ([self.provider, dict(self.record, service_date=date.today()-timedelta(days=1))], 'changed'),
            ([self.provider, self.record, None], 'unavailable'),
            ([self.provider, self.record, {'starts_at': self.new + timedelta(minutes=5)}], 'unavailable'),
            ([self.provider, self.record, self.slot, {'id': 55}], 'unavailable'),
        ]:
            with self.subTest(rows=rows):
                self.assertEqual(self.confirm(rows), expected)
        self.db.execute.assert_not_called()

    def test_elapsed_slot_and_same_time_are_rejected(self):
        for start in (self.old, self.old - timedelta(days=2)):
            self.preview['proposed'] = start.isoformat()
            self.assertEqual(self.confirm([self.provider, self.record, {'starts_at': start}, None]), 'unavailable')
        self.db.execute.assert_not_called()

    def test_wrong_customer_or_booking(self):
        self.assertEqual(self.model.confirm(11, 9, self.preview), 'missing')
        self.assertEqual(self.model.confirm(12, 2, self.preview), 'missing')
        self.db.query.assert_not_called()

    def test_failed_writes_roll_back(self):
        for index in range(4):
            with self.subTest(failed_write=index):
                self.connection.reset_mock()
                self.db.execute.side_effect = [0] * index + [RuntimeError('failed')]
                with self.assertRaises(RuntimeError):
                    self.confirm([self.provider, self.record, self.slot, None])
                self.connection.rollback.assert_called_once_with()
                self.connection.commit.assert_not_called()

    def test_new_request_cannot_take_an_occupied_start(self):
        self.db.query.side_effect = [dict(self.provider, name='Cleaning', price=10), {'id': 11}]
        result = BookingModel().create(4, 3, 1, self.new.date(), self.new.time(), 'Home', '')
        self.assertIsNone(result)
        self.db.execute.assert_not_called()

    def test_free_start_still_accepts_new_request(self):
        self.db.query.side_effect = [dict(self.provider, name='Cleaning', price=10), None]
        self.db.execute.side_effect = [19, 7]
        self.assertEqual(BookingModel().create(4, 3, 1, self.new.date(), self.new.time(), 'Home', ''), 19)
        self.assertEqual(self.db.execute.call_count, 2)


class RescheduleRouteTests(unittest.TestCase):
    url = '/my-bookings/11/reschedule'

    def setUp(self):
        from app import create_app
        app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='token')
        self.user = self.mock(UserModel, 'get_by_id', {'id': 2, 'role': 'user', 'status': 'active'})
        self.mock(BookingModel, 'get_for_customer', booking_record())
        self.mock(RescheduleAvailabilityModel, 'validate_slot', {
            'id': 44, 'starts_at': datetime.combine(date.today()+timedelta(days=2), time(14, 30))})
        self.save = self.mock(ReschedulingModel, 'confirm', 'rescheduled')

    def mock(self, model, method, result):
        target = patch.object(model, method, return_value=result)
        self.addCleanup(target.stop)
        return target.start()

    def preview(self):
        response = self.client.post(self.url + '-preview', data={'csrf': 'token', 'slot_id': '44'})
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            nonce = session['reschedule_preview']['nonce']
        self.assertIn(nonce.encode(), response.data)
        return {'csrf': 'token', 'confirm': 'yes', 'preview_token': nonce}

    def test_confirmation_uses_reviewed_values_once(self):
        data = self.preview()
        data.update(slot_id='999', customer_id='13', provider_id='99')
        response = self.client.post(self.url, data=data)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.location.endswith('/my-bookings/11'))
        self.client.post(self.url, data=data)
        self.save.assert_called_once()
        booking_id, customer_id, choice = self.save.call_args.args
        self.assertEqual((booking_id, customer_id, choice['provider_id'], choice['slot_id']), (11, 2, 3, 44))

    def test_post_only_with_csrf_confirmation_and_current_preview(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        data = self.preview()
        for fields in ({'csrf': ''}, {'csrf': 'bad'}, {'confirm': 'no'}, {'confirm': ['yes', 'yes']}):
            self.assertEqual(self.client.post(self.url, data={**data, **fields}).status_code, 400)
        self.client.post(self.url, data=dict(data, preview_token='wrong'))
        self.client.post('/my-bookings/12/reschedule', data=data)
        self.preview()
        self.client.post(self.url, data=data)
        self.user.return_value = {'id': 8, 'role': 'provider', 'status': 'active'}
        self.assertEqual(self.client.post(self.url, data=data).status_code, 302)
        self.save.assert_not_called()

    def test_taken_slot_redirects_for_fresh_choices(self):
        self.save.return_value = 'unavailable'
        page = self.client.post(self.url, data=self.preview())
        self.assertEqual(page.status_code, 303)
        self.assertTrue(page.location.endswith('/my-bookings/11/reschedule-times'))

    def test_other_customer_booking_is_hidden(self):
        self.save.return_value = 'missing'
        self.assertEqual(self.client.post(self.url, data=self.preview()).status_code, 404)


if __name__ == '__main__':
    unittest.main()
