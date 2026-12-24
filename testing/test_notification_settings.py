"""US 8.1 Part 6. Test notification category settings and delivery."""
import re
import sqlite3
import unittest
from unittest.mock import Mock, patch

import pymysql

from app.models.base_model import Database
from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from app.models.notification_preferences import NotificationPreferences
from app.models.provider import NotificationModel
from app.models.user import UserModel


class CategoryMappingTests(unittest.TestCase):
    def test_every_booking_alert_title_has_one_category(self):
        expected = {
            'New service request': 'booking_requests', BookingInbox.ACCEPTED: 'booking_requests',
            BookingInbox.DECLINED: 'booking_requests', 'Booking status updated': 'booking_requests',
            BookingInbox.RESCHEDULED: 'rescheduling', BookingInbox.CANCELLED: 'cancellations',
            BookingInbox.REMINDER: 'reminders',
            BookingInbox.ON_THE_WAY: 'tracking', BookingInbox.PROVIDER_ARRIVED: 'tracking'}
        for title, category in expected.items():
            self.assertEqual(NotificationPreferences.category_for(title), category)
            self.assertIn(category, NotificationPreferences.CATEGORIES)

    def test_account_and_unknown_titles_are_never_switchable(self):
        for title in ('Profile approved', 'Profile rejected', 'Account suspended',
                      'Account reactivated', 'Something new', ''):
            self.assertIsNone(NotificationPreferences.category_for(title))

    def test_each_category_has_a_label_and_a_nepali_translation(self):
        for key in NotificationPreferences.CATEGORIES:
            for text in NotificationPreferences.INFO[key]:
                self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)

    def test_unknown_category_never_reaches_sql(self):
        for bad in ("x' OR '1'='1", '', None, 'Booking_requests'):
            with self.assertRaises(ValueError):
                NotificationPreferences.delivery_sql(bad)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_booking_alert_uses_the_conditional_insert_with_four_values(self):
        NotificationModel().add(2, 'Booking declined', 'LSF-TEST-11: Your request was declined. Reason: Busy')
        sql, args = self.db.execute.call_args.args
        self.assertEqual(self.db.execute.call_count, 1)
        self.assertIn('INSERT INTO notifications', sql)
        self.assertIn('NOT EXISTS', sql)
        self.assertIn("p.category = 'booking_requests'", sql)
        self.assertEqual(sql.count('%s'), 4)
        self.assertEqual(args[:3], (2, 'Booking declined', 'LSF-TEST-11: Your request was declined. Reason: Busy'))
        self.assertEqual(len(args), 4)

    def test_title_and_message_text_never_enter_the_sql_string(self):
        NotificationModel().add(2, 'Booking cancelled', "x'); DROP TABLE users; --")
        sql, args = self.db.execute.call_args.args
        self.assertNotIn('DROP', sql)
        self.assertIn("p.category = 'cancellations'", sql)

    def test_account_notices_use_the_plain_insert(self):
        NotificationModel().add(5, 'Account suspended', 'Reason: spam')
        sql, args = self.db.execute.call_args.args
        self.assertNotIn('notification_preferences', sql)
        self.assertEqual(args[:3], (5, 'Account suspended', 'Reason: spam'))

    def test_missing_table_falls_back_to_the_plain_insert(self):
        self.db.execute.side_effect = [pymysql.err.ProgrammingError(1146, "Table doesn't exist"), 0]
        NotificationModel().add(2, 'Booking accepted', 'LSF-TEST-11: Confirmed')
        self.assertEqual(self.db.execute.call_count, 2)
        self.assertNotIn('notification_preferences', self.db.execute.call_args.args[0])

    def test_other_database_errors_are_not_hidden(self):
        for error in (pymysql.err.ProgrammingError(1064, 'syntax'), RuntimeError('down')):
            self.db.execute.side_effect = [error]
            with self.assertRaises(type(error)):
                NotificationModel().add(2, 'Booking accepted', 'LSF-TEST-11: Confirmed')

    def test_booking_inbox_alerts_use_the_same_gate(self):
        BookingInbox().add(2, BookingInbox.RESCHEDULED, 'LSF-TEST-11: moved')
        self.assertIn("p.category = 'rescheduling'", self.db.execute.call_args.args[0])


class DeliverySqlBehaviourTests(unittest.TestCase):
    """Run the real statement text in SQLite to check the on/off logic (not MySQL syntax)."""

    def setUp(self):
        self.sql = sqlite3.connect(':memory:')
        self.addCleanup(self.sql.close)
        self.sql.executescript('''
            CREATE TABLE notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT, title TEXT,
                message TEXT, is_read INT, created_at TEXT);
            CREATE TABLE notification_preferences (user_id INT, category TEXT, enabled INT,
                PRIMARY KEY (user_id, category));''')

    def send(self, user_id, title, message='LSF-1: x'):
        category = NotificationPreferences.category_for(title)
        statement = NotificationPreferences.delivery_sql(category).replace('%s', '?')
        self.sql.execute(statement, (user_id, title, message, '2030-01-01 00:00:00'))

    def stored(self, user_id):
        return [row[0] for row in self.sql.execute(
            'SELECT title FROM notifications WHERE user_id=? ORDER BY id', (user_id,))]

    def test_default_on_and_only_the_chosen_category_and_account_are_muted(self):
        self.send(2, 'Booking cancelled')
        self.sql.execute("INSERT INTO notification_preferences VALUES (2, 'cancellations', 0)")
        self.sql.execute("INSERT INTO notification_preferences VALUES (2, 'rescheduling', 1)")
        self.send(2, 'Booking cancelled')              # muted
        self.send(2, 'Booking rescheduled')            # explicitly on
        self.send(2, 'Booking accepted')               # no row: on
        self.send(3, 'Booking cancelled')              # another account is unaffected
        self.assertEqual(self.stored(2), ['Booking cancelled', 'Booking rescheduled', 'Booking accepted'])
        self.assertEqual(self.stored(3), ['Booking cancelled'])

    def test_saved_values_are_kept_and_unread(self):
        self.send(2, 'Booking declined', 'LSF-1: Your request was declined. Reason: Busy')
        row = self.sql.execute('SELECT user_id, title, message, is_read, created_at FROM notifications').fetchone()
        self.assertEqual(row, (2, 'Booking declined', 'LSF-1: Your request was declined. Reason: Busy',
                               0, '2030-01-01 00:00:00'))

    def test_turning_it_back_on_delivers_again(self):
        self.sql.execute("INSERT INTO notification_preferences VALUES (2, 'cancellations', 0)")
        self.send(2, 'Booking cancelled')
        self.sql.execute("UPDATE notification_preferences SET enabled=1")
        self.send(2, 'Booking cancelled')
        self.assertEqual(self.stored(2), ['Booking cancelled'])


class PreferenceModelTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.db = Database.__new__(Database)
        self.db._Database__connection = self.connection
        self.db.query = Mock(return_value=[])
        self.db.execute = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = NotificationPreferences()

    def test_new_accounts_have_everything_on(self):
        self.assertEqual(self.model.for_user(2), dict(booking_requests=True, rescheduling=True,
                                                      cancellations=True, reminders=True, tracking=True))
        self.assertEqual(self.db.query.call_args.args[1], (2,))

    def test_saved_rows_override_and_unknown_rows_are_ignored(self):
        self.db.query.return_value = [dict(category='cancellations', enabled=0),
                                      dict(category='rescheduling', enabled=1),
                                      dict(category='old_category', enabled=0)]
        self.assertEqual(self.model.for_user(2), dict(booking_requests=True, rescheduling=True,
                                                      cancellations=False, reminders=True, tracking=True))

    def test_save_writes_every_category_in_one_transaction(self):
        self.model.save(2, ['rescheduling', 'bogus', "x'; DROP TABLE users; --"])
        writes = [call.args for call in self.db.execute.call_args_list]
        self.assertEqual([(args[1][0], args[1][1], args[1][2]) for args in writes],
                         [(2, 'booking_requests', 0), (2, 'rescheduling', 1), (2, 'cancellations', 0),
                          (2, 'reminders', 0), (2, 'tracking', 0)])
        for sql, args in writes:
            self.assertIn('ON DUPLICATE KEY UPDATE', sql)
            self.assertEqual(args[2], args[4])
        self.connection.commit.assert_called_once_with()

    def test_failed_save_rolls_back(self):
        self.db.execute.side_effect = [0, RuntimeError('failed')]
        with self.assertRaises(RuntimeError):
            self.model.save(2, ['rescheduling'])
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()


class SettingsPageTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        self.account = dict(id=2, role='user', status='active')
        user = patch.object(UserModel, 'get_by_id', side_effect=lambda uid: self.account)
        user.start()
        self.addCleanup(user.stop)
        db = patch('app.models.base_model.get_db')
        self.db = db.start().return_value
        self.addCleanup(db.stop)
        self.db.query.return_value = []

    def sign_in(self, role='user', user_id=2):
        self.account = dict(id=user_id, role=role, status='active')
        with self.client.session_transaction() as session:
            session.update(user_id=user_id, role=role, csrf='token')

    def test_signed_out_visitor_is_sent_to_log_in(self):
        response = self.client.get('/settings/notifications')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.location)
        self.assertEqual(self.client.post('/settings/notifications', data={'csrf': 'x'}).status_code, 302)
        self.db.execute.assert_not_called()

    def test_administrator_has_no_booking_alert_settings(self):
        self.sign_in('admin', 1)
        self.assertEqual(self.client.get('/settings/notifications').status_code, 404)
        self.assertEqual(self.client.post('/settings/notifications',
                                          data={'csrf': 'token', 'categories': 'cancellations'}).status_code, 404)
        self.db.execute.assert_not_called()
        self.assertNotIn(b'settings/notifications', self.client.get('/settings/language').data)

    def test_page_shows_saved_choices_for_customers_and_providers(self):
        self.db.query.return_value = [dict(category='cancellations', enabled=0)]
        for role in ('user', 'provider'):
            self.sign_in(role)
            html = self.client.get('/settings/notifications').get_data(as_text=True)
            self.assertEqual(html.count('type="checkbox"'), 5)
            self.assertRegex(html, r'id="category-booking_requests"[^>]*checked')
            self.assertRegex(html, r'id="category-rescheduling"[^>]*checked')
            self.assertNotRegex(html, r'id="category-cancellations"[^>]*checked')
            self.assertRegex(html, r'id="category-reminders"[^>]*checked')
            self.assertRegex(html, r'id="category-tracking"[^>]*checked')
            self.assertIn('Account and verification notices are always on.', html)
            self.assertIn('name="csrf" value="', html)

    def test_saving_stores_only_the_ticked_known_categories(self):
        self.sign_in()
        response = self.client.post('/settings/notifications', data={
            'csrf': 'token', 'categories': ['rescheduling', 'hacked'], 'user_id': '99'})
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.location.endswith('/settings/notifications'))
        writes = [call.args[1][:3] for call in self.db.execute.call_args_list]
        self.assertEqual(writes, [(2, 'booking_requests', 0), (2, 'rescheduling', 1), (2, 'cancellations', 0),
                                  (2, 'reminders', 0), (2, 'tracking', 0)])

    def test_saving_everything_off_is_allowed_and_confirmed(self):
        self.sign_in()
        page = self.client.post('/settings/notifications', data={'csrf': 'token'}, follow_redirects=True)
        self.assertIn('Notification settings saved.', page.get_data(as_text=True))
        self.assertEqual([call.args[1][2] for call in self.db.execute.call_args_list], [0, 0, 0, 0, 0])

    def test_csrf_is_required(self):
        self.sign_in()
        for data in ({}, {'csrf': ''}, {'csrf': 'wrong', 'categories': 'rescheduling'}):
            self.assertEqual(self.client.post('/settings/notifications', data=data).status_code, 400)
        self.db.execute.assert_not_called()

    def test_nepali_page_and_confirmation(self):
        self.sign_in()
        self.client.set_cookie('lsf_language', 'ne')
        html = self.client.get('/settings/notifications').get_data(as_text=True)
        for text in ('सूचना सेटिङहरू', 'बुकिङ अनुरोध र निर्णयहरू', 'बुकिङ रद्द', 'सूचना सेटिङ सुरक्षित गर्नुहोस्'):
            self.assertIn(text, html)
        page = self.client.post('/settings/notifications', data={'csrf': 'token'}, follow_redirects=True)
        self.assertIn('सूचना सेटिङ सुरक्षित भयो।', page.get_data(as_text=True))

    def test_language_tab_links_both_ways_for_signed_in_accounts_only(self):
        anonymous = self.client.get('/settings/language').get_data(as_text=True)
        self.assertNotIn('settings-tabs', anonymous)
        self.sign_in()
        html = self.client.get('/settings/language').get_data(as_text=True)
        self.assertIn('href="/settings/notifications"', html)
        self.assertRegex(html, r'href="/settings/language" aria-current="page"')
        html = self.client.get('/settings/notifications').get_data(as_text=True)
        self.assertRegex(html, r'href="/settings/notifications" aria-current="page"')


if __name__ == '__main__':
    unittest.main()
