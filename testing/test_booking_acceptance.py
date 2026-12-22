"""US 8.1 Part 2. Test booking acceptance and its customer notification."""
import unittest
from datetime import date, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from app.models.user import UserModel
from testing.test_booking_cancellation import booking_record


def pending():
    return dict(booking_record(), service_name='Home cleaning', service_date=date(2030, 1, 15),
                service_time=timedelta(hours=9, minutes=5))


class AcceptanceTests(unittest.TestCase):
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

    def test_one_alert_for_the_booking_customer(self):
        self.assertEqual(self.model.decide(11, 8, 'confirmed', ''), 'updated')
        query, args = self.db.query.call_args.args
        self.assertIn('b.id=%s AND p.user_id=%s', query)
        self.assertIn('FOR UPDATE', query)
        self.assertEqual(args, (11, 8))
        for field in ('service_date', 'service_time', 'service_name'):
            self.assertIn('b.' + field, query)
        update, alert = self.db.execute.call_args_list
        self.assertEqual(update.args[1][:2], ('confirmed', None))
        self.assertIn('INSERT INTO notifications', alert.args[0])
        self.assertEqual(alert.args[1][:3], (2, 'Booking accepted',
            'LSF-TEST-11: Confirmed for 2030-01-15 at 09:05. Service: Home cleaning'))
        self.connection.commit.assert_called_once_with()
        self.connection.rollback.assert_not_called()

    def test_retry_and_wrong_provider_do_not_send_again(self):
        self.db.query.side_effect = [pending(), booking_record('confirmed'), None, booking_record('cancelled')]
        for expected in ('updated', 'resolved', 'missing', 'resolved'):
            self.assertEqual(self.model.decide(11, 8, 'confirmed', ''), expected)
        self.assertEqual(self.db.execute.call_count, 2)

    def test_notification_failure_rolls_back_acceptance(self):
        self.db.execute.side_effect = [0, RuntimeError('Insert failed')]
        with self.assertRaises(RuntimeError):
            self.model.decide(11, 8, 'confirmed', '')
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_date_time_types_and_service_text_in_both_languages(self):
        for clock in (timedelta(minutes=5), time(0, 5), '00:05:00'):
            service = 'सफाइ {A} & B'
            BookingInbox().notify_accepted(dict(pending(), service_name=service, service_time=clock))
            _, title, message, _ = self.db.execute.call_args.args[1]
            self.assertEqual(LanguageCatalog.system_message('ne', title), 'बुकिङ स्वीकार भयो')
            for lang in ('en', 'ne'):
                text = LanguageCatalog.system_message(lang, message)
                for part in ('LSF-TEST-11', '2030-01-15', '00:05', service):
                    self.assertIn(part, text)
            self.assertIn('बुकिङ पुष्टि भयो', LanguageCatalog.system_message('ne', message))

    def test_link_for_customer_only_and_message_size(self):
        row = dict(pending(), service_name='A'*120, reference='LSF-' + 'A'*20)
        BookingInbox().notify_accepted(row)
        _, title, message, _ = self.db.execute.call_args.args[1]
        self.assertLessEqual(len(message), 500)
        item = dict(title=title, message=message)
        self.assertEqual(BookingInbox.reference_for('user', item), row['reference'])
        self.assertIsNone(BookingInbox.reference_for('provider', item))
        self.assertIsNone(BookingInbox.reference_for('admin', item))

    def test_decline_still_sends_exactly_one_customer_alert(self):
        # Part 3 replaced the generic text with a dedicated alert that has the reason.
        self.assertEqual(self.model.decide(11, 8, 'declined', 'Busy'), 'updated')
        self.assertEqual(self.db.execute.call_count, 2)
        self.assertEqual(self.db.execute.call_args.args[1][:3], (2, 'Booking declined',
            'LSF-TEST-11: Your request was declined. Reason: Busy'))


class AcceptanceRouteTests(unittest.TestCase):
    def test_accept_then_open_customer_inbox(self):
        from app import create_app
        client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with patch.object(UserModel, 'get_by_id') as user, patch('app.models.base_model.get_db') as get:
            db = get.return_value
            user.return_value = dict(id=8, role='provider', status='active')
            with client.session_transaction() as session:
                session.update(user_id=8, role='provider', csrf='test')
            db.query.return_value = dict(pending(), service_name='Home <cleaning>')
            result = client.post('/provider/requests/11/decision',
                                 data=dict(csrf='test', action='accept', customer_id='999'))
            self.assertEqual(result.status_code, 302)
            recipient, title, message, created_at = db.execute.call_args.args[1]
            self.assertEqual(recipient, 2)
            with client.session_transaction() as session:
                session.clear()
                session.update(user_id=2, role='user')
            user.return_value = dict(id=2, role='user', status='active')
            db.query.side_effect = [[dict(id=7, title=title, message=message,
                                          created_at=created_at, is_read=0)],
                                    [dict(id=11, reference='LSF-TEST-11')]]
            page = client.get('/notifications')
            self.assertEqual(page.status_code, 200)
            self.assertIn(b'Booking accepted', page.data)
            self.assertIn(b'Home &lt;cleaning&gt;', page.data)
            self.assertIn(b'href="/my-bookings/11"', page.data)
            self.assertIn(b'2030-01-15 at 09:05', page.data)


if __name__ == '__main__':
    unittest.main()
