"""US 8.1 Part 4. Test rescheduling notifications for the customer and provider."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking_inbox import BookingInbox
from app.models.cancellation_policy import CancellationPolicy
from app.models.language import LanguageCatalog
from app.models.rescheduling import ReschedulingModel
from testing.test_booking_cancellation import booking_record

OLD = datetime(2030, 1, 15, 9, 5)
NEW = datetime(2030, 1, 20, 14, 30)


def alerts(db):
    return [call.args[1] for call in db.execute.call_args_list
            if 'INSERT INTO notifications' in call.args[0]]


from app.models.availability import AvailabilityModel
from app.models.schedule import Schedule


def setUpModule():
    # These tests cover other stories: give the provider no availability limits (US 1.4).
    patcher = patch.object(AvailabilityModel, 'schedule', return_value=Schedule({}, []))
    patcher.__enter__()  # not start(): patch.stopall() in other tests must not remove it
    unittest.addModuleCleanup(patcher.__exit__, None, None, None)


class RescheduleAlertTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock()
        self.db.execute = Mock()
        db = patch('app.models.base_model.get_db', return_value=self.db)
        db.start()
        self.addCleanup(db.stop)
        self.record = booking_record('confirmed')
        self.old = CancellationPolicy.scheduled_start(self.record)
        self.new = datetime.combine(date.today() + timedelta(days=2), time(14, 30))
        self.preview = dict(booking_id=11, customer_id=2, provider_id=3, status='confirmed',
                            current=self.old.isoformat(), proposed=self.new.isoformat(), slot_id=44)

    def confirm(self, record=None):
        self.db.query.side_effect = [{'user_id': 8}, record or self.record,
                                     {'starts_at': self.new}, None]
        return ReschedulingModel().confirm(11, 2, self.preview)

    def test_provider_and_customer_each_get_one_alert_with_the_new_time(self):
        self.assertEqual(self.confirm(), 'rescheduled')
        provider, customer = alerts(self.db)
        self.assertEqual(provider[:2], (8, 'Booking rescheduled'))
        self.assertIn('The customer moved the appointment', provider[2])
        self.assertEqual(customer[:2], (2, 'Booking rescheduled'))
        self.assertEqual(customer[2], (
            f'LSF-TEST-11: Your appointment was moved from {self.old:%Y-%m-%d %H:%M} '
            f'to {self.new:%Y-%m-%d %H:%M}. Service: Cleaning'))
        self.connection.commit.assert_called_once_with()
        self.connection.rollback.assert_not_called()

    def test_customer_is_the_signed_in_owner_not_a_form_value(self):
        self.preview['customer_id'] = 99
        self.assertEqual(ReschedulingModel().confirm(11, 2, self.preview), 'missing')
        self.db.execute.assert_not_called()

    def test_no_alert_when_the_move_is_refused(self):
        for record in (booking_record('cancelled'), booking_record('declined')):
            self.assertEqual(self.confirm(record), 'changed')
        self.db.execute.assert_not_called()

    def test_repeat_confirmation_does_not_send_again(self):
        self.assertEqual(self.confirm(), 'rescheduled')
        moved = dict(self.record, service_date=self.new.date(), service_time=self.new.time())
        self.db.query.side_effect = [{'user_id': 8}, moved]
        self.assertEqual(ReschedulingModel().confirm(11, 2, self.preview), 'changed')
        self.assertEqual(len(alerts(self.db)), 2)

    def test_failed_customer_alert_rolls_back_the_move(self):
        self.db.execute.side_effect = [0, 0, 0, RuntimeError('Insert failed')]
        with self.assertRaises(RuntimeError):
            self.confirm()
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()


class RescheduleMessageTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def sent(self, **changes):
        BookingInbox().notify_rescheduled(2, dict(booking_record(), **changes), OLD, NEW)
        return self.db.execute.call_args.args[1]

    def test_nepali_title_and_message_keep_times_and_service_as_entered(self):
        for service in ('Cleaning', 'सफाइ {A} & "B"', 'Fix. Service: tap'):
            _, title, message, _ = self.sent(service_name=service)
            self.assertEqual(LanguageCatalog.system_message('ne', title), 'बुकिङको समय परिवर्तन भयो')
            self.assertEqual(LanguageCatalog.system_message('en', message), message)
            ne = LanguageCatalog.system_message('ne', message)
            self.assertIn('सारिएको छ', ne)
            self.assertTrue(ne.endswith(service), ne)
            for part in ('LSF-TEST-11', '2030-01-15 09:05', '2030-01-20 14:30'):
                self.assertIn(part, ne)

    def test_long_service_name_fits_the_message_column(self):
        reference = 'LSF-' + 'A' * 20
        _, _, message, _ = self.sent(service_name='word ' * 200, reference=reference)
        self.assertLessEqual(len(message), 500)
        self.assertTrue(message.endswith('…'))
        self.assertTrue(message.startswith(reference))

    def test_existing_provider_alert_text_still_translates(self):
        old = 'LSF-TEST-11: The customer moved the appointment from 2030-01-15 09:05 to 2030-01-20 14:30.'
        self.assertIn('ग्राहकले', LanguageCatalog.system_message('ne', old))

    def test_both_accounts_can_open_the_booking_only_if_they_own_it(self):
        _, title, message, _ = self.sent()
        item = dict(title=title, message=message)
        self.assertEqual(BookingInbox.reference_for('user', item), 'LSF-TEST-11')
        self.assertEqual(BookingInbox.reference_for('provider', item), 'LSF-TEST-11')
        self.assertIsNone(BookingInbox.reference_for('admin', item))


if __name__ == '__main__':
    unittest.main()
