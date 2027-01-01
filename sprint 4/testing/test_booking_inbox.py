"""US 8.1 Part 1 — read existing booking notifications without changing their contents."""
import unittest
from unittest.mock import Mock, patch

from app.models.booking_inbox import BookingInbox
from app.models.booking import BookingModel
from app.models.user import UserModel
from testing.test_booking_cancellation import booking_record


def notice(identifier=7, title='Booking status updated', reference='LSF-TEST-11', read=0):
    return dict(id=identifier, title=title, is_read=read, created_at='2026-12-19 12:00:00',
                message=reference + ': Your request was confirmed. See My Bookings for details.')


class BookingInboxTests(unittest.TestCase):
    def setUp(self):
        self.inbox = BookingInbox()
        self.db = Mock()
        db = patch('app.models.base_model.get_db', return_value=self.db)
        db.start()
        self.addCleanup(db.stop)

    def test_resolves_only_owned_references_in_one_query(self):
        rows = [notice(), notice(6, read=1), notice(5, reference='LSF-OTHER'),
                notice(4, title='Account reactivated')]
        self.db.query.side_effect = [rows, [dict(id=11, reference='LSF-TEST-11')]]
        items = self.inbox.for_account(2, 'user')
        self.assertEqual([row['booking_id'] for row in items], [11, 11, None, None])
        self.assertEqual(self.db.query.call_count, 2)
        first, second = self.db.query.call_args_list
        self.assertIn('WHERE user_id = %s', first.args[0])
        self.assertEqual(first.args[1], (2,))
        self.assertIn('b.customer_id=%s', second.args[0])
        self.assertNotIn('LSF-TEST-11', second.args[0])
        self.assertEqual(second.args[1], (2, 'LSF-OTHER', 'LSF-TEST-11'))
        self.db.execute.assert_not_called()

    def test_provider_is_scoped_by_account(self):
        rows = [notice(i, title) for i, title in enumerate(
            ['New service request', 'Booking cancelled', 'Booking rescheduled', 'Booking status updated'], 1)]
        self.db.query.side_effect = [rows, [dict(id=11, reference='LSF-TEST-11')]]
        items = self.inbox.for_account(8, 'provider')
        self.assertEqual([row['booking_id'] for row in items], [11, 11, 11, None])
        sql, args = self.db.query.call_args.args
        self.assertIn('p.user_id=%s', sql)
        self.assertEqual(args, (8, 'LSF-TEST-11'))

    def test_no_link_for_bad_references_and_account_messages(self):
        for role, row in [('admin', notice()), ('provider', notice(title='Account suspended')),
                          ('user', notice(reference='https://example.invalid')),
                          ('user', notice(reference='LSF-11?user=88'))]:
            self.db.query.reset_mock()
            self.db.query.return_value = [row]
            self.assertIsNone(self.inbox.for_account(8, role)[0]['booking_id'])
            self.db.query.assert_called_once()

    def test_only_displayed_unread_ids_are_updated(self):
        self.inbox.mark_displayed_read(2, [notice(8), notice(7, read=1), notice(6)])
        sql, args = self.db.execute.call_args.args
        self.assertIn('user_id=%s', sql)
        self.assertIn('id IN (%s,%s)', sql)
        self.assertEqual(args, (2, 8, 6))
        self.inbox.mark_displayed_read(2, [])
        self.inbox.mark_displayed_read(2, [notice(read=1)])
        self.db.execute.assert_called_once()

    def test_empty_list(self):
        self.db.query.return_value = []
        self.assertEqual(self.inbox.for_account(2, 'user'), [])
        self.db.query.assert_called_once()
        self.db.execute.assert_not_called()


class InboxRouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        lookup = patch.object(UserModel, 'get_by_id')
        self.lookup = lookup.start()
        self.addCleanup(lookup.stop)
        db = patch('app.models.base_model.get_db')
        self.db = db.start().return_value
        self.addCleanup(db.stop)

    def login(self, role, uid):
        self.lookup.return_value = dict(id=uid, role=role, status='active')
        with self.client.session_transaction() as session:
            session.update(user_id=uid, role=role)

    def test_customer_link_and_nepali_label(self):
        self.login('user', 2)
        self.client.set_cookie('lsf_language', 'ne')
        self.db.query.side_effect = [[notice()], [dict(id=11, reference='LSF-TEST-11')]]
        page = self.client.get('/notifications')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'href="/my-bookings/11"', page.data)
        self.assertIn('बुकिङको विवरण खोल्नुहोस्', page.get_data(as_text=True))
        with patch.object(BookingModel, 'get_for_customer', return_value=None) as owned:
            self.assertEqual(self.client.get('/my-bookings/11').status_code, 404)
            owned.assert_called_once_with(11, 2)

    def test_provider_link_has_matching_target(self):
        self.login('provider', 8)
        self.db.query.side_effect = [[notice(title='New service request')],
                                     [dict(id=11, reference='LSF-TEST-11')]]
        page = self.client.get('/notifications')
        self.assertIn(b'href="/provider/requests#booking-11"', page.data)
        with patch.object(BookingModel, 'incoming', return_value=[booking_record()]):
            self.assertIn(b'id="booking-11"', self.client.get('/provider/requests').data)

    def test_plain_text_fallback_and_escaping(self):
        self.login('user', 2)
        self.db.query.side_effect = [[dict(notice(), message='LSF-MISSING: <script>abc</script>')], []]
        page = self.client.get('/notifications')
        self.assertIn(b'&lt;script&gt;abc&lt;/script&gt;', page.data)
        self.assertNotIn(b'class="booking-alert"', page.data)

    def test_login_required(self):
        self.assertEqual(self.client.get('/notifications').status_code, 302)
        self.db.query.assert_not_called()


if __name__ == '__main__':
    unittest.main()
