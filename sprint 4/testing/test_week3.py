"""Run python -m unittest -v test_week3 after installing requirements.
Route tests mock the database; the README gives the real MySQL walkthrough.
"""
import unittest
from unittest.mock import patch
from app import create_app


class Week3Tests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.user_lookup = patch('app.controllers.auth_controller.UserModel.get_by_id')
        self.lookup = self.user_lookup.start()
        self.addCleanup(self.user_lookup.stop)

    def login(self, role, uid):
        self.lookup.return_value = {'id': uid, 'role': role, 'status': 'active'}
        with self.client.session_transaction() as session:
            session['user_id'] = uid
            session['role'] = role
            session['csrf'] = 'test-token'

    def test_decline_reason_is_required(self):
        self.login('provider', 3)
        with patch('app.models.booking.BookingModel.decide') as decide:
            result = self.client.post('/provider/requests/1/decision', data={
                'csrf': 'test-token', 'action': 'decline', 'reason': '  '})
            self.assertEqual(result.status_code, 302)
            decide.assert_not_called()

    def test_accept_and_decline(self):
        self.login('provider', 3)
        with patch('app.models.booking.BookingModel.decide', return_value='updated') as decide:
            for action, reason, status in [('accept', '', 'confirmed'), ('decline', 'Unavailable', 'declined')]:
                result = self.client.post('/provider/requests/1/decision', data={
                    'csrf': 'test-token', 'action': action, 'reason': reason})
                self.assertEqual(result.status_code, 302)
                decide.assert_called_with(1, 3, status, reason)

    def test_other_provider_cannot_decide(self):
        self.login('provider', 3)
        with patch('app.models.booking.BookingModel.decide', return_value='missing'):
            result = self.client.post('/provider/requests/1/decision', data={'csrf': 'test-token', 'action': 'accept'})
            self.assertEqual(result.status_code, 404)

    def test_customer_cannot_decide(self):
        self.login('user', 2)
        with patch('app.models.booking.BookingModel.decide') as decide:
            result = self.client.post('/provider/requests/1/decision', data={'csrf': 'test-token', 'action': 'accept'})
            self.assertEqual(result.status_code, 302)
            decide.assert_not_called()

    def test_csrf_required(self):
        self.login('provider', 3)
        result = self.client.post('/provider/requests/1/decision', data={'action': 'accept'})
        self.assertEqual(result.status_code, 400)

    def test_customer_updates(self):
        self.login('user', 2)
        with patch('app.models.booking.BookingModel.customer_updates', return_value=[{'id': 1, 'status': 'declined', 'decline_reason': 'Unavailable'}]) as query, patch('app.models.provider.NotificationModel.unread_count', return_value=1):
            result = self.client.get('/booking/updates')
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json['bookings'][0]['reason'], 'Unavailable')
            query.assert_called_once_with(2)

    def test_provider_incoming_empty(self):
        self.login('provider', 3)
        with patch('app.models.booking.BookingModel.incoming', return_value=[]):
            result = self.client.get('/provider/requests')
            self.assertEqual(result.status_code, 200)
            self.assertIn(b'No incoming requests yet', result.data)


if __name__ == '__main__':
    unittest.main()
