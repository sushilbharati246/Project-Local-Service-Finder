"""US 5.3 Part 3: cancellation transaction, routes and notification regression tests.

Run with the project's existing Flask/PyMySQL dependencies. No live DB is
required by these tests; the manual MySQL walkthrough is in US53_PART3.md.
"""
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import ANY, Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.language import LanguageCatalog


def booking_record(status='pending'):
    return {
        'id': 11, 'customer_id': 2, 'provider_id': 3, 'provider_user_id': 8,
        'reference': 'LSF-TEST-11', 'provider_name': 'Example Provider',
        'service_name': 'Cleaning', 'price': 1000, 'customer_name': 'Customer',
        'customer_email': 'customer@example.com', 'customer_phone': None,
        'service_date': date.today() + timedelta(days=1), 'service_time': timedelta(hours=11),
        'address': 'Kathmandu', 'notes': '', 'photo_name': None,
        'status': status, 'decline_reason': None, 'created_at': '2026-12-17',
        'cancellation_reason': 'Changed plans' if status == 'cancelled' else None,
        'cancelled_at': datetime(2026, 12, 17, 10, 0) if status == 'cancelled' else None,
    }


class CancellationTransactionTests(unittest.TestCase):
    def setUp(self):
        # Exercise the real transaction context but mock the MySQL connection
        # and the queries to observe commit/rollback and exact bound values.
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock(return_value=booking_record())
        self.db.execute = Mock()
        self.model = BookingModel()
        self.db_patch = patch('app.models.base_model.get_db', return_value=self.db)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

    def test_pending_and_confirmed_cancel_notify_and_preserve_history(self):
        for status in ('pending', 'confirmed'):
            with self.subTest(status=status):
                self.db.query.return_value = booking_record(status)
                self.db.query.reset_mock()
                self.db.execute.reset_mock()
                self.connection.reset_mock()
                self.assertEqual(self.model.cancel(11, 2, '  Change of plans  '), ('cancelled', None))
                query, args = self.db.query.call_args.args
                self.assertIn('WHERE b.id=%s AND b.customer_id=%s FOR UPDATE', query)
                self.assertEqual(args, (11, 2))
                self.assertTrue(self.db.query.call_args.kwargs['one'])
                # Status update, provider notice, and (US 8.1 Part 5) customer receipt.
                self.assertEqual(self.db.execute.call_count, 4)    # + US 8.2 Part 7: stop tracking
                (sql, args), (notification_sql, notification_args), (receipt_sql, receipt_args), tracking = [
                    call.args for call in self.db.execute.call_args_list]
                self.assertIn('UPDATE booking_tracking SET status=%s', tracking[0])        # US 8.2 Part 7
                self.assertEqual(tracking[1][2:], (11, 'travelling'))
                self.assertIn('UPDATE bookings SET status=%s, cancellation_reason=%s, cancelled_at=%s', sql)
                self.assertNotIn('decline_reason=', sql)
                self.assertNotIn('decided_at=', sql)
                self.assertEqual(args[:2], ('cancelled', 'Change of plans'))
                self.assertIsInstance(args[2], datetime)
                self.assertEqual(args[3:], (11, 2))
                self.assertIn('INSERT INTO notifications', notification_sql)
                self.assertEqual(notification_args[:3], (8, 'Booking cancelled',
                    'LSF-TEST-11: The customer cancelled this booking. See Incoming Requests for details.'))
                self.assertIn('INSERT INTO notifications', receipt_sql)
                self.assertEqual(receipt_args[:3], (2, 'Booking cancelled',
                    'LSF-TEST-11: You cancelled this booking. Appointment was '
                    f'{booking_record()["service_date"]:%Y-%m-%d} at 11:00. Service: Cleaning. '
                    'Reason: Change of plans'))
                self.connection.begin.assert_called_once_with()
                self.connection.commit.assert_called_once_with()
                self.connection.rollback.assert_not_called()

    def test_missing_or_foreign_booking_never_writes(self):
        self.db.query.return_value = None
        self.assertEqual(self.model.cancel(11, 999, 'change'), ('missing', None))
        self.db.execute.assert_not_called()

    def test_declined_cancelled_and_past_are_rejected(self):
        for status in ('declined', 'cancelled', 'completed'):
            self.db.query.return_value = booking_record(status)
            self.assertEqual(self.model.cancel(11, 2, 'change')[0], 'invalid')
        self.db.query.return_value = dict(booking_record(), service_date=date.today() - timedelta(days=1))
        self.assertEqual(self.model.cancel(11, 2, 'change')[0], 'invalid')
        self.db.execute.assert_not_called()

    def test_blank_or_overlong_reason_never_writes(self):
        for reason in ('', '  ', 'x'*501, None):
            self.assertEqual(self.model.cancel(11, 2, reason)[0], 'invalid')
        self.db.execute.assert_not_called()

    def test_repeated_confirmation_does_not_send_second_notification(self):
        self.assertEqual(self.model.cancel(11, 2, 'change')[0], 'cancelled')
        self.db.query.return_value = booking_record('cancelled')
        self.assertEqual(self.model.cancel(11, 2, 'change')[0], 'invalid')
        self.assertEqual(self.db.execute.call_count, 4)    # + US 8.2 Part 7: stop tracking

    def test_notification_failure_rolls_back(self):
        self.db.execute.side_effect = [0, RuntimeError('Notification insert failed')]
        with self.assertRaisesRegex(RuntimeError, 'Notification insert failed'):
            self.model.cancel(11, 2, 'change')
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_update_failure_rolls_back_without_notification(self):
        self.db.execute.side_effect = RuntimeError('Update failed')
        with self.assertRaisesRegex(RuntimeError, 'Update failed'):
            self.model.cancel(11, 2, 'change')
        self.db.execute.assert_called_once()
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_provider_cannot_accept_or_decline_a_cancelled_booking(self):
        self.db.query.return_value = booking_record('cancelled')
        self.assertEqual(self.model.decide(11, 8, 'confirmed', ''), 'resolved')
        self.assertEqual(self.model.decide(11, 8, 'declined', 'Unavailable'), 'resolved')
        self.db.execute.assert_not_called()

    def test_nepali_notification(self):
        title = LanguageCatalog.translate('ne', 'Booking cancelled')
        message = LanguageCatalog.system_message('ne',
            'LSF-TEST-11: The customer cancelled this booking. See Incoming Requests for details.')
        self.assertNotEqual(title, 'Booking cancelled')
        self.assertIn('LSF-TEST-11', message)
        self.assertIn('ग्राहकले', message)


class CancellationRouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.user = patch('app.controllers.auth_controller.UserModel.get_by_id').start()
        self.cancel = patch.object(BookingModel, 'cancel', return_value=('cancelled', None)).start()
        self.addCleanup(patch.stopall)
        self.url = '/my-bookings/11/cancel'

    def login(self, role='user', uid=2):
        self.user.return_value = {'id': uid, 'role': role, 'status': 'active'}
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_id=uid, role=role, csrf='test-token')

    def review(self, reason='Changed plans'):
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record()):
            result = self.client.post('/my-bookings/11/cancellation-preview',
                                      data={'csrf': 'test-token', 'reason': reason})
        self.assertEqual(result.status_code, 200)
        with self.client.session_transaction() as session:
            token = session['cancellation_preview']['nonce']
        self.assertIn(token.encode(), result.data)
        return token

    def post(self, **changes):
        data = {'csrf': 'test-token', 'confirm': 'yes', 'reason': 'Changed plans',
                'customer_id': 999, 'provider_user_id': 999}
        data.update(changes)
        return self.client.post(self.url, data=data)

    def test_confirmation_uses_authenticated_customer(self):
        self.login()
        result = self.post(cancellation_token=self.review())
        self.assertEqual(result.status_code, 303)
        self.assertTrue(result.location.endswith('/my-bookings/11'))
        self.cancel.assert_called_once_with(11, 2, 'Changed plans', reviewed=ANY)
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record('cancelled')):
            page = self.client.get(result.location)
        self.assertIn(b'Booking cancelled. The provider has been notified.', page.data)
        self.assertIn(b'Changed plans', page.data)
        self.assertIn(b'Cancelled at', page.data)
        self.assertNotIn(b'name="confirm"', page.data)

    def test_unreviewed_replaced_and_tampered_requests_do_not_cancel(self):
        self.login()
        self.assertEqual(self.post().status_code, 303)
        first = self.review()
        second = self.review()
        self.post(cancellation_token=first)
        self.post(cancellation_token=second, reason='Different reason')
        self.post(cancellation_token=[second, first])
        self.post(cancellation_token=second, reason=['Changed plans', 'Other'])
        self.cancel.assert_not_called()
        self.post(cancellation_token=second)
        self.post(cancellation_token=second)
        self.cancel.assert_called_once()
        reviewed = self.cancel.call_args.kwargs['reviewed']
        self.assertEqual((reviewed['customer_id'], reviewed['booking_id']), (2, 11))

    def test_get_never_cancels_and_confirmation_required(self):
        self.login()
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.post(confirm='').status_code, 400)
        self.cancel.assert_not_called()

    def test_invalid_token_or_role_rejected(self):
        self.assertEqual(self.post().status_code, 302)
        self.login(role='provider', uid=8)
        self.assertEqual(self.post().status_code, 302)
        self.login(role='admin')
        self.assertEqual(self.post().status_code, 302)
        self.login()
        for csrf in ('', 'wrong', 'अमान्य'):
            self.assertEqual(self.post(csrf=csrf).status_code, 400)
        self.cancel.assert_not_called()

    def test_missing_booking_returns_404(self):
        self.login(uid=99)
        self.cancel.return_value = ('missing', None)
        self.assertEqual(self.post(cancellation_token=self.review()).status_code, 404)
        self.cancel.assert_called_once_with(11, 99, 'Changed plans', reviewed=ANY)

    def test_invalid_policy_result_redirects_with_error(self):
        self.login()
        self.cancel.return_value = ('invalid', 'This booking has already been cancelled.')
        result = self.post(cancellation_token=self.review())
        self.assertEqual(result.status_code, 303)
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record('cancelled')):
            page = self.client.get(result.location)
        self.assertIn(b'This booking has already been cancelled.', page.data)

    def test_preview_only_shows_explicit_confirm_button(self):
        self.login()
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record()):
            get_page = self.client.get('/my-bookings/11')
            page = self.client.post('/my-bookings/11/cancellation-preview',
                data={'csrf': 'test-token', 'reason': 'Changed plans'})
        self.assertNotIn(b'name="confirm"', get_page.data)
        self.assertIn(b'action="/my-bookings/11/cancel"', page.data)
        self.assertIn(b'name="confirm" value="yes"', page.data)
        self.cancel.assert_not_called()

    def test_cancelled_booking_provider_view_has_no_decision(self):
        self.login('provider', 8)
        with patch.object(BookingModel, 'incoming', return_value=[booking_record('cancelled')]):
            page = self.client.get('/provider/requests')
        self.assertIn(b'Cancelled', page.data)
        self.assertIn(b'Changed plans', page.data)
        self.assertNotIn(b'Accept request', page.data)
        self.assertNotIn(b'Decline request', page.data)

    def test_customer_polling_reports_cancelled_details(self):
        self.login()
        with patch.object(BookingModel, 'customer_updates', return_value=[booking_record('cancelled')]), \
             patch('app.models.provider.NotificationModel.unread_count', return_value=0):
            result = self.client.get('/booking/updates')
        self.assertEqual(result.status_code, 200)
        item = result.json['bookings'][0]
        self.assertEqual(item['status'], 'cancelled')
        self.assertEqual(item['cancellation_reason'], 'Changed plans')
        self.assertEqual(item['cancelled_at'], '2026-12-17 10:00:00')

    def test_nepali_cancelled_status(self):
        self.login()
        self.client.set_cookie('lsf_language', 'ne')
        with patch.object(BookingModel, 'get_for_customer', return_value=booking_record('cancelled')):
            page = self.client.get('/my-bookings/11')
        self.assertIn('रद्द भएको', page.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
