"""US 8.1 Part 5. Test the customer cancellation receipt and the preserved provider notice."""
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from testing.test_booking_cancellation import booking_record

TOMORROW = date.today() + timedelta(days=1)
PROVIDER_NOTICE = 'LSF-TEST-11: The customer cancelled this booking. See Incoming Requests for details.'
RECEIPT = (f'LSF-TEST-11: You cancelled this booking. Appointment was {TOMORROW:%Y-%m-%d} '
           'at 11:00. Service: Cleaning. Reason: ')


def inserts(db):
    return [call.args[1] for call in db.execute.call_args_list
            if 'INSERT INTO notifications' in call.args[0]]


class CancellationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock(return_value=booking_record('confirmed'))
        self.db.execute = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = BookingModel()

    def test_customer_gets_one_receipt_and_provider_keeps_the_original_notice(self):
        self.assertEqual(self.model.cancel(11, 2, '  Change of plans  '), ('cancelled', None))
        provider, customer = inserts(self.db)
        self.assertEqual(provider[:3], (8, 'Booking cancelled', PROVIDER_NOTICE))
        self.assertEqual(customer[:3], (2, 'Booking cancelled', RECEIPT + 'Change of plans'))
        self.assertEqual(self.db.execute.call_count, 4)   # update + two alerts + stop tracking (US 8.2 Part 7)
        self.connection.commit.assert_called_once_with()
        self.connection.rollback.assert_not_called()

    def test_receipt_uses_the_locked_booking_not_the_request(self):
        self.db.query.return_value = dict(booking_record('pending'), customer_id=2, service_name='Deep clean')
        self.model.cancel(11, 2, 'Busy')
        customer = inserts(self.db)[1]
        self.assertEqual(customer[0], 2)
        self.assertIn('Service: Deep clean. Reason: Busy', customer[2])

    def test_either_notice_failing_rolls_back_the_cancellation(self):
        for failing_write in (1, 2):
            with self.subTest(failing_write=failing_write):
                self.connection.reset_mock()
                self.db.execute.reset_mock()
                self.db.execute.side_effect = [0] * failing_write + [RuntimeError('Insert failed')]
                with self.assertRaises(RuntimeError):
                    self.model.cancel(11, 2, 'Busy')
                self.connection.rollback.assert_called_once_with()
                self.connection.commit.assert_not_called()
        # A failure on the provider notice stops before the receipt is attempted.
        self.assertEqual(self.db.execute.call_count, 3)

    def test_no_receipt_when_nothing_was_cancelled(self):
        cases = [('missing', None), ('already cancelled', booking_record('cancelled')),
                 ('declined', booking_record('declined')), ('past', dict(booking_record(
                     'confirmed'), service_date=date.today() - timedelta(days=1)))]
        for label, row in cases:
            with self.subTest(label):
                self.db.query.return_value = row
                self.assertNotEqual(self.model.cancel(11, 2, 'Busy')[0], 'cancelled')
        for reason in ('', '   ', 'x' * 501, None):
            self.assertEqual(self.model.cancel(11, 2, reason)[0], 'invalid')
        self.db.execute.assert_not_called()

    def test_repeat_confirmation_cannot_create_a_second_receipt(self):
        self.model.cancel(11, 2, 'Busy')
        self.db.query.return_value = booking_record('cancelled')
        self.assertEqual(self.model.cancel(11, 2, 'Busy')[0], 'invalid')
        self.assertEqual(len(inserts(self.db)), 2)

    def test_stale_preview_sends_no_receipt(self):
        stale = dict(booking_id=11, customer_id=2, provider_id=3, status='confirmed',
                     current='2000-01-01T09:00:00')
        self.assertEqual(self.model.cancel(11, 2, 'Busy', reviewed=stale)[0], 'invalid')
        self.db.execute.assert_not_called()


class ReceiptTextTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def message(self, reason, **changes):
        BookingInbox().notify_cancelled(dict(booking_record('confirmed'), **changes), reason)
        return self.db.execute.call_args.args[1][2]

    def test_line_breaks_and_markup_are_stored_as_plain_one_line_text(self):
        self.assertEqual(self.message(' Not <b>free</b>\r\n  that   day \n'),
                         RECEIPT + 'Not <b>free</b> that day')

    def test_long_reason_is_cut_to_the_500_character_column(self):
        text = self.message('word ' * 200, reference='LSF-' + 'A' * 20, service_name='S' * 120)
        self.assertLessEqual(len(text), 500)
        self.assertTrue(text.endswith('…'))
        self.assertIn('Reason: word word', text)

    def test_reason_that_exactly_fits_is_not_shortened(self):
        room = 500 - len(RECEIPT)
        text = self.message('y' * room)
        self.assertEqual(len(text), 500)
        self.assertNotIn('…', text)
        self.assertTrue(self.message('y' * (room + 1)).endswith('…'))

    def test_time_comes_from_mysql_timedelta_or_time_text(self):
        for value in (timedelta(hours=9, minutes=5), '09:05:00'):
            self.assertIn('at 09:05.', self.message('Busy', service_time=value))


class ReceiptTranslationAndLinkTests(unittest.TestCase):
    def test_nepali_receipt_keeps_the_reason_and_service_as_entered(self):
        message = RECEIPT.replace('Cleaning', 'सफाइ {A} & "B"') + 'Not free. Reason: x…'
        ne = LanguageCatalog.system_message('ne', message)
        self.assertIn('तपाईंले यो बुकिङ रद्द गर्नुभयो', ne)
        self.assertIn('LSF-TEST-11', ne)
        self.assertIn('सफाइ {A} & "B"', ne)
        self.assertTrue(ne.endswith('Not free. Reason: x…'), ne)
        self.assertEqual(LanguageCatalog.system_message('en', message), message)
        self.assertEqual(LanguageCatalog.system_message('ne', 'Booking cancelled'), 'बुकिङ रद्द भयो')

    def test_provider_notice_still_translates(self):
        ne = LanguageCatalog.system_message('ne', PROVIDER_NOTICE)
        self.assertIn('ग्राहकले', ne)

    def test_receipt_links_only_to_the_customers_own_booking(self):
        item = dict(id=1, title='Booking cancelled', is_read=0, message=RECEIPT + 'Busy')
        self.assertEqual(BookingInbox.reference_for('user', item), 'LSF-TEST-11')
        self.assertIsNone(BookingInbox.reference_for('admin', item))
        db = Mock()
        with patch('app.models.base_model.get_db', return_value=db), \
                patch.object(BookingInbox, 'for_user', return_value=[item]):
            db.query.return_value = [dict(id=11, reference='LSF-TEST-11')]
            self.assertEqual(BookingInbox().for_account(2, 'user')[0]['booking_id'], 11)
            self.assertEqual(db.query.call_args.args[1], (2, 'LSF-TEST-11'))
            db.query.return_value = []   # another customer owns nothing with this reference
            self.assertIsNone(BookingInbox().for_account(5, 'user')[0]['booking_id'])


class ReceiptPageTests(unittest.TestCase):
    def open_notifications(self, language=None):
        from app import create_app
        from app.models.user import UserModel
        client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        if language:
            client.set_cookie('lsf_language', language)
        item = dict(id=7, title='Booking cancelled', is_read=0, created_at='2026-12-20 12:00:00',
                    message=RECEIPT + 'Plans changed')
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active')), \
                patch('app.models.base_model.get_db') as get:
            get.return_value.query.side_effect = [[item], [dict(id=11, reference='LSF-TEST-11')]]
            with client.session_transaction() as session:
                session.update(user_id=2, role='user')
            page = client.get('/notifications')
            return page, get.return_value

    def test_customer_sees_a_clickable_receipt_and_it_is_marked_read(self):
        page, db = self.open_notifications()
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('href="/my-bookings/11"', html)
        self.assertIn('Booking cancelled', html)
        self.assertIn('You cancelled this booking.', html)
        self.assertIn('Reason: Plans changed', html)
        self.assertEqual(db.execute.call_args.args[1], (2, 7))

    def test_receipt_page_in_nepali(self):
        html = self.open_notifications('ne')[0].get_data(as_text=True)
        self.assertIn('बुकिङ रद्द भयो', html)
        self.assertIn('तपाईंले यो बुकिङ रद्द गर्नुभयो', html)
        self.assertIn('Plans changed', html)


if __name__ == '__main__':
    unittest.main()
