"""US 8.1 Part 3. Test the booking decline notification and its reason."""
import unittest
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from testing.test_booking_acceptance import pending


def alert_args(db):
    return db.execute.call_args.args[1]


class DeclineTests(unittest.TestCase):
    def setUp(self):
        self.model = BookingModel()
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock(return_value=pending())
        self.db.execute = Mock()
        db = patch('app.models.base_model.get_db', return_value=self.db)
        db.start()
        self.addCleanup(db.stop)

    def test_decline_saves_reason_and_sends_one_alert_to_the_customer(self):
        self.assertEqual(self.model.decide(11, 8, 'declined', 'Fully booked that day'), 'updated')
        update, alert = self.db.execute.call_args_list
        self.assertEqual(update.args[1][:2], ('declined', 'Fully booked that day'))
        self.assertIn('INSERT INTO notifications', alert.args[0])
        self.assertEqual(alert.args[1][:3], (2, 'Booking declined',
            'LSF-TEST-11: Your request was declined. Reason: Fully booked that day'))
        self.connection.commit.assert_called_once_with()
        self.connection.rollback.assert_not_called()

    def test_customer_comes_from_the_locked_booking_not_the_request(self):
        self.model.decide(11, 8, 'declined', 'Busy')
        self.assertEqual(alert_args(self.db)[0], pending()['customer_id'])

    def test_retry_and_wrong_provider_do_not_send_again(self):
        self.db.query.side_effect = [pending(), dict(pending(), status='declined'), None,
                                     dict(pending(), status='confirmed')]
        for expected in ('updated', 'resolved', 'missing', 'resolved'):
            self.assertEqual(self.model.decide(11, 8, 'declined', 'Busy'), expected)
        self.assertEqual(self.db.execute.call_count, 2)

    def test_empty_or_oversized_reason_is_rejected_before_any_write(self):
        for reason in ('', '   ', 'x' * 501):
            with self.assertRaises(ValueError):
                self.model.decide(11, 8, 'declined', reason)
        self.db.execute.assert_not_called()

    def test_notification_failure_rolls_back_the_decline(self):
        self.db.execute.side_effect = [0, RuntimeError('Insert failed')]
        with self.assertRaises(RuntimeError):
            self.model.decide(11, 8, 'declined', 'Busy')
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_acceptance_is_unchanged_and_has_no_reason(self):
        self.model.decide(11, 8, 'confirmed', '')
        self.assertEqual(alert_args(self.db)[1], 'Booking accepted')

    def test_long_reason_fits_the_message_column_and_keeps_the_start(self):
        row = dict(pending(), reference='LSF-' + 'A' * 20)
        BookingInbox().notify_declined(row, 'word ' * 120)
        _, title, message, _ = alert_args(self.db)
        self.assertEqual(title, 'Booking declined')
        self.assertLessEqual(len(message), 500)
        self.assertTrue(message.endswith('…'))
        self.assertIn('Reason: word word', message)
        # An exactly-fitting reason is not shortened.
        prefix = f'{row["reference"]}: Your request was declined. Reason: '
        BookingInbox().notify_declined(row, 'y' * (500 - len(prefix)))
        self.assertEqual(len(alert_args(self.db)[2]), 500)
        self.assertNotIn('…', alert_args(self.db)[2])

    def test_line_breaks_and_markup_in_reason_are_stored_as_plain_text(self):
        BookingInbox().notify_declined(pending(), ' Not <b>free</b>\r\n  on that   day \n')
        self.assertEqual(alert_args(self.db)[2],
                         'LSF-TEST-11: Your request was declined. Reason: Not <b>free</b> on that day')

    def test_nepali_title_and_message_keep_the_reason_as_entered(self):
        for reason in ('Busy', 'सफाइ {A} & "B". Reason: x', 'Out of town… back 5th'):
            BookingInbox().notify_declined(pending(), reason)
            _, title, message, _ = alert_args(self.db)
            self.assertEqual(LanguageCatalog.system_message('ne', title), 'बुकिङ अस्वीकृत भयो')
            self.assertEqual(LanguageCatalog.system_message('en', message), message)
            ne = LanguageCatalog.system_message('ne', message)
            self.assertIn('अस्वीकृत गरिएको छ', ne)
            self.assertTrue(ne.endswith(reason), ne)
            self.assertIn('LSF-TEST-11', ne)

    def test_old_decline_alerts_keep_their_text_and_still_translate(self):
        old = 'LSF-TEST-11: Your request was declined. See My Bookings for details.'
        self.assertIn('अस्वीकृत', LanguageCatalog.system_message('ne', old))
        self.assertEqual(LanguageCatalog.system_message('en', old), old)

    def test_link_only_for_the_booking_customer(self):
        BookingInbox().notify_declined(pending(), 'Busy')
        _, title, message, _ = alert_args(self.db)
        item = dict(title=title, message=message)
        self.assertEqual(BookingInbox.reference_for('user', item), 'LSF-TEST-11')
        self.assertIsNone(BookingInbox.reference_for('provider', item))
        self.assertIsNone(BookingInbox.reference_for('admin', item))

    def test_link_resolves_only_a_booking_the_account_owns(self):
        item = dict(id=1, title='Booking declined', is_read=0,
                    message='LSF-TEST-11: Your request was declined. Reason: Busy')
        inbox = BookingInbox()
        with patch.object(BookingInbox, 'for_user', return_value=[item]):
            self.db.query.return_value = [dict(id=11, reference='LSF-TEST-11')]
            self.assertEqual(inbox.for_account(2, 'user')[0]['booking_id'], 11)
            self.assertEqual(self.db.query.call_args.args[1], (2, 'LSF-TEST-11'))
            self.db.query.return_value = []   # another customer's account owns nothing
            self.assertIsNone(inbox.for_account(5, 'user')[0]['booking_id'])
            self.assertIsNone(inbox.for_account(8, 'provider')[0]['booking_id'])


class DeclineRouteTests(unittest.TestCase):
    def test_provider_declines_through_the_form(self):
        from app import create_app
        from app.models.user import UserModel
        client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with patch.object(UserModel, 'get_by_id') as user, patch('app.models.base_model.get_db') as get:
            db = get.return_value
            user.return_value = dict(id=8, role='provider', status='active')
            with client.session_transaction() as session:
                session.update(user_id=8, role='provider', csrf='test')
            db.query.return_value = pending()
            result = client.post('/provider/requests/11/decision', data=dict(
                csrf='test', action='decline', reason='  Too far away  ', customer_id='999'))
            self.assertEqual(result.status_code, 302)
            self.assertEqual(db.execute.call_args_list[0].args[1][:2], ('declined', 'Too far away'))
            self.assertEqual(db.execute.call_args.args[1][:3], (2, 'Booking declined',
                'LSF-TEST-11: Your request was declined. Reason: Too far away'))
            self.assertEqual(db.execute.call_count, 2)

    def test_missing_reason_sends_nothing(self):
        from app import create_app
        from app.models.user import UserModel
        client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with patch.object(UserModel, 'get_by_id') as user, patch('app.models.base_model.get_db') as get:
            db = get.return_value
            user.return_value = dict(id=8, role='provider', status='active')
            with client.session_transaction() as session:
                session.update(user_id=8, role='provider', csrf='test')
            client.post('/provider/requests/11/decision', data=dict(csrf='test', action='decline', reason='  '))
            db.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
