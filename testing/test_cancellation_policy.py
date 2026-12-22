"""US 5.3 Part 2: policy, ownership, input and preview-only regression tests."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.cancellation_policy import CancellationPolicy


class CancellationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = CancellationPolicy()
        self.now = datetime(2030, 1, 1, 10, 0)

    def booking(self, status='pending', day=date(2030, 1, 1), clock=time(11, 0)):
        return {'status': status, 'service_date': day, 'service_time': clock}

    def test_status(self):
        for status in ('pending', 'confirmed'):
            self.assertIsNone(self.policy.eligibility_error(self.booking(status), self.now))
        for status in ('declined', 'cancelled', 'completed', None, 'unknown'):
            self.assertIsNotNone(self.policy.eligibility_error(self.booking(status), self.now))

    def test_mysql_date_and_time_types(self):
        for day in ('2030-01-01', date(2030, 1, 1)):
            for clock in ('11:00:00', time(11, 0), timedelta(hours=11)):
                with self.subTest(day=day, clock=clock):
                    self.assertEqual(self.policy.validate(self.booking(day=day, clock=clock),
                                                         '  change of plan  ', self.now),
                                     ('change of plan', None))

    def test_exact_time_and_past(self):
        for clock in (time(9, 59, 59), time(10, 0), timedelta(hours=10)):
            self.assertIsNotNone(self.policy.eligibility_error(self.booking(clock=clock), self.now))
        self.assertIsNone(self.policy.eligibility_error(self.booking(clock=time(10, 0, 1)), self.now))

    def test_invalid_date_and_time(self):
        for clock in (None, 'bad', timedelta(days=1), timedelta(seconds=-1), 11, '10:00+05:45'):
            self.assertIsNotNone(self.policy.eligibility_error(self.booking(clock=clock), self.now))
        for day in (None, '2030-02-30', 20300101):
            self.assertIsNotNone(self.policy.eligibility_error(self.booking(day=day), self.now))

    def test_reason_trim_and_length(self):
        for reason in ('', '  \t\n ', None, 'x'*501):
            self.assertIsNotNone(self.policy.validate(self.booking(), reason, self.now)[1])
        for reason in ('x', 'x'*500, 'समय नमिलेकाले'):
            self.assertEqual(self.policy.validate(self.booking(), ' '+reason+' ', self.now), (reason, None))

    def test_reason_cannot_override_ineligible_booking(self):
        self.assertIsNotNone(self.policy.validate(self.booking('declined'), 'change', self.now)[1])


class CancellationPreviewTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        from app.models.booking import BookingModel
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.lookup = patch('app.controllers.auth_controller.UserModel.get_by_id').start()
        self.record = {'id': 11, 'customer_id': 2, 'provider_id': 3, 'reference': 'LSF-TEST-11',
                       'provider_name': 'Provider', 'service_name': 'Cleaning', 'price': 1000,
                       'service_date': date.today() + timedelta(days=1),
                       'service_time': timedelta(hours=11), 'status': 'pending', 'address': 'Kathmandu',
                       'notes': '', 'photo_name': None, 'decline_reason': None, 'created_at': '2026-12-17'}
        self.query = patch.object(BookingModel, 'get_for_customer', side_effect=lambda *args: self.record.copy()).start()
        self.db = patch('app.models.base_model.get_db', return_value=Mock()).start()
        self.addCleanup(patch.stopall)
        self.url = '/my-bookings/11/cancellation-preview'

    def login(self, role='user', uid=2):
        self.lookup.return_value = {'id': uid, 'role': role, 'status': 'active'}
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_id=uid, role=role, csrf='test-csrf')

    def post(self, reason, csrf='test-csrf'):
        return self.client.post(self.url, data={'reason': reason, 'csrf': csrf, 'customer_id': 999,
                                                'status': 'cancelled'})

    def test_valid_preview_is_read_only(self):
        self.login()
        page = self.post('  <script>alert(1)</script>  ')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'Cancellation request passed validation.', page.data)
        self.assertIn(b'&lt;script&gt;alert(1)&lt;/script&gt;', page.data)
        self.assertIn(b'Your booking remains unchanged.', page.data)
        self.query.assert_called_once_with(11, 2)
        self.assertEqual(self.record['status'], 'pending')
        self.db.assert_not_called()

    def test_invalid_reasons(self):
        self.login()
        for reason in ('', '    ', 'x'*501):
            page = self.post(reason)
            self.assertEqual(page.status_code, 400)
            self.assertIn(b'Enter a cancellation reason', page.data)
        self.db.assert_not_called()

    def test_ineligible_and_past(self):
        self.login()
        self.record['status'] = 'declined'
        page = self.client.get('/my-bookings/11')
        self.assertNotIn(b'name="reason"', page.data)
        self.assertEqual(self.post('change').status_code, 400)
        self.record['status'] = 'confirmed'
        self.record['service_date'] = date.today() - timedelta(days=1)
        self.assertEqual(self.post('change').status_code, 400)
        self.db.assert_not_called()

    def test_missing_booking(self):
        self.login(uid=99)
        self.query.side_effect = None
        self.query.return_value = None
        self.assertEqual(self.post('change').status_code, 404)
        self.query.assert_called_once_with(11, 99)

    def test_role_and_csrf(self):
        self.assertEqual(self.post('change').status_code, 302)
        self.login('provider')
        self.assertEqual(self.post('change').status_code, 302)
        self.login()
        for token in ('', 'bad', 'अमान्य'):
            self.assertEqual(self.post('change', token).status_code, 400)
        with self.client.session_transaction() as session:
            session.pop('csrf')
        self.assertEqual(self.post('change', 'x').status_code, 400)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.query.assert_not_called()

    def test_nepali(self):
        self.login()
        self.client.set_cookie('lsf_language', 'ne')
        page = self.client.get('/my-bookings/11')
        self.assertIn('बुकिङ रद्द गर्ने नियम', page.get_data(as_text=True))
        preview = self.post('समय नमिलेकाले')
        self.assertIn('बुकिङ रद्द गर्ने अनुरोध नियमअनुसार मान्य छ।', preview.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
