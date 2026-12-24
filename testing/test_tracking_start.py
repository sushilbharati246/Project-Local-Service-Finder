"""US 8.2 Part 2. Test that a provider can start travelling to a confirmed booking."""
import sqlite3
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

import pymysql

from app.models.booking import BookingModel
from app.models.language import LanguageCatalog
from app.models.tracking import TrackingModel
from testing.test_booking_cancellation import booking_record
from testing.test_tracking import SqliteDb as TrackingDb

NOW = datetime(2030, 1, 15, 7, 0, 0)
TODAY = date(2030, 1, 15)


class SqliteDb(TrackingDb):
    def __init__(self):
        super().__init__()
        self.con.executescript('''
            CREATE TABLE providers (id INTEGER PRIMARY KEY, user_id INT);
            CREATE TABLE bookings (id INTEGER PRIMARY KEY, provider_id INT, status TEXT,
                service_date TEXT, service_time TEXT, customer_id INT DEFAULT 2,
                reference TEXT, service_name TEXT DEFAULT 'Cleaning');
            CREATE TABLE notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT, title TEXT,
                message TEXT, is_read INT DEFAULT 0, created_at TEXT);
            CREATE TABLE notification_preferences (user_id INT, category TEXT, enabled INT, updated_at TEXT,
                PRIMARY KEY (user_id, category));
            INSERT INTO providers VALUES (3, 8), (4, 9);''')

    def book(self, booking_id, status='confirmed', day=TODAY, clock='09:30:00', provider_id=3):
        self.con.execute('INSERT INTO bookings (id, provider_id, status, service_date, service_time, reference) '
                         'VALUES (?,?,?,?,?,?)', (booking_id, provider_id, status, f'{day}', clock, f'LSF-T-{booking_id}'))

    def alerts(self, user_id=None):
        sql = 'SELECT user_id, title, message FROM notifications'
        return self.query(sql + (' WHERE user_id=%s ORDER BY id' if user_id else ' ORDER BY id'),
                          (user_id,) if user_id else ())


class StartTests(unittest.TestCase):
    def setUp(self):
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = TrackingModel()

    def start(self, booking_id=1, user=8, now=NOW):
        return self.model.start_for_provider(booking_id, user, now)

    def test_confirmed_booking_today_starts_once(self):
        self.db.book(1)
        self.assertEqual(self.start(), 'started')
        snap = self.model.snapshot(1)
        self.assertEqual((snap['status'], snap['started_at']), ('travelling', '2030-01-15 07:00:00'))
        self.assertEqual(self.start(), 'already')
        self.assertEqual(len(self.db.query('SELECT * FROM booking_tracking')), 1)

    def test_only_the_bookings_own_provider(self):
        self.db.book(1)
        self.assertEqual(self.start(user=9), 'missing')
        self.assertEqual(self.start(booking_id=99), 'missing')
        self.assertIsNone(self.model.get(1))

    def test_only_confirmed_bookings(self):
        for number, status in enumerate(('pending', 'declined', 'cancelled'), start=1):
            self.db.book(number, status=status)
            self.assertEqual(self.start(number), 'not_confirmed', status)
            self.assertIsNone(self.model.get(number))

    def test_only_on_the_day_of_service(self):
        self.db.book(1, day=TODAY + timedelta(days=1))
        self.db.book(2, day=TODAY - timedelta(days=1))
        self.assertEqual(self.start(1), 'not_today')
        self.assertEqual(self.start(2), 'not_today')
        self.assertIsNone(self.model.get(1))

    def test_day_boundaries_and_late_start(self):
        self.db.book(1, clock='00:00:00')
        self.db.book(2, clock='23:59:00')
        self.assertEqual(self.start(1, now=datetime(2030, 1, 15, 23, 59, 59)), 'started')   # provider is late
        self.assertEqual(self.start(2, now=datetime(2030, 1, 15, 0, 0, 0)), 'started')
        self.assertEqual(self.start(1, now=datetime(2030, 1, 16, 0, 0, 0)), 'not_today')   # the day has ended

    def test_invalid_date_is_refused_not_crashed(self):
        self.db.book(1, clock='bad')
        self.assertEqual(self.start(), 'not_today')

    def test_parallel_insert_race_reports_already(self):
        self.db.book(1)
        real = self.db.execute

        def racing(sql, args=()):
            if sql.startswith('INSERT INTO booking_tracking'):
                raise pymysql.err.IntegrityError(1062, 'duplicate')
            return real(sql, args)
        with patch.object(self.db, 'execute', side_effect=racing):
            self.assertEqual(self.start(), 'already')

    def test_each_booking_has_its_own_session(self):
        self.db.book(1)
        self.db.book(2)
        self.assertEqual((self.start(1), self.start(2)), ('started', 'started'))
        self.model.arrive(1, NOW)
        self.assertEqual(self.model.statuses([1, 2, 3]), {1: 'arrived', 2: 'travelling'})
        self.assertEqual(self.model.statuses([]), {})

    def test_statuses_uses_placeholders_only(self):
        with patch.object(self.db, 'query', return_value=[]) as query:
            self.model.statuses([1, '2'])
        sql, args = query.call_args.args
        self.assertTrue(sql.endswith('IN (%s, %s)'))
        self.assertEqual(args, [1, 2])
        with self.assertRaises(ValueError):
            self.model.statuses(["1) OR (1=1"])


class AnnotateTests(unittest.TestCase):
    def setUp(self):
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = TrackingModel()

    def row(self, number, status='confirmed', day=TODAY):
        self.db.book(number, status=status, day=day)
        return {'id': number, 'status': status, 'service_date': day, 'service_time': timedelta(hours=9)}

    def test_flags_for_each_state(self):
        items = [self.row(1), self.row(2), self.row(3), self.row(4, 'pending'),
                 self.row(5, day=TODAY + timedelta(days=2))]
        self.model.start_for_provider(2, 8, NOW)
        self.model.start_for_provider(3, 8, NOW)
        self.model.arrive(3, NOW)
        got = {i['id']: (i['tracking_status'], i['can_start_travel']) for i in self.model.annotate(items, NOW)}
        self.assertEqual(got, {1: (None, True), 2: ('travelling', False), 3: ('arrived', False),
                               4: (None, False), 5: (None, False)})

    def test_no_query_when_nothing_is_confirmed(self):
        with patch.object(self.db, 'query') as query:
            items = self.model.annotate([{'id': 1, 'status': 'pending'}], NOW)
        query.assert_not_called()
        self.assertEqual((items[0]['tracking_status'], items[0]['can_start_travel']), (None, False))


class RouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        from app.models.user import UserModel
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        today = date.today()
        self.db.book(11, day=today)
        self.db.book(12, status='pending', day=today)
        for patcher in (patch('app.models.base_model.get_db', return_value=self.db),
                        patch.object(UserModel, 'get_by_id',
                                     return_value=dict(id=8, role='provider', status='active'))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=8, role='provider', csrf='token')

    def post(self, booking_id=11, **fields):
        return self.client.post(f'/provider/requests/{booking_id}/start-travel',
                                data=dict(csrf='token', **fields))

    def test_start_then_repeat(self):
        self.assertEqual(self.post().status_code, 302)
        self.assertEqual(TrackingModel().get(11)['status'], 'travelling')
        with self.client.session_transaction() as session:
            self.assertEqual(session['_flashes'][-1][1], 'You are now on the way. Tracking started for this booking.')
        self.post()
        with self.client.session_transaction() as session:
            self.assertEqual(session['_flashes'][-1][1], 'Tracking has already started for this booking.')

    def test_refused_cases_change_nothing(self):
        self.assertEqual(self.post(12).status_code, 302)          # pending
        self.assertIsNone(TrackingModel().get(12))
        self.assertEqual(self.post(99).status_code, 404)           # not found
        self.assertEqual(self.client.post('/provider/requests/11/start-travel', data={'csrf': 'wrong'}).status_code, 400)
        self.assertEqual(self.client.post('/provider/requests/11/start-travel').status_code, 400)
        self.assertIsNone(TrackingModel().get(11))

    def test_customer_and_anonymous_cannot_start(self):
        from app.models.user import UserModel
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active')):
            self.assertEqual(self.post().status_code, 302)
        self.assertIsNone(TrackingModel().get(11))
        self.client.get('/logout')
        with self.client.session_transaction() as session:
            session.clear()
        self.assertEqual(self.post().status_code, 302)
        self.assertIsNone(TrackingModel().get(11))

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get('/provider/requests/11/start-travel').status_code, 405)

    def test_requests_page_shows_button_then_status(self):
        items = [dict(booking_record('confirmed'), id=11, service_date=date.today()),
                 dict(booking_record('pending'), id=12, service_date=date.today()),
                 dict(booking_record('confirmed'), id=13, service_date=date.today() + timedelta(days=3))]
        self.db.book(13, day=date.today() + timedelta(days=3))
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
            self.assertEqual(html.count('Start travelling'), 1)
            self.assertIn('/provider/requests/11/start-travel', html)
            self.assertNotIn('/provider/requests/13/start-travel', html)
            self.assertIn('Travel tracking can be started on the day of the service.', html)
            self.post()
            html = self.client.get('/provider/requests').get_data(as_text=True)
            self.assertNotIn('Start travelling', html)
            self.assertIn('On the way', html)

    def test_page_in_nepali(self):
        self.client.set_cookie('lsf_language', 'ne')
        items = [dict(booking_record('confirmed'), id=11, service_date=date.today())]
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
        self.assertIn('यात्रा सुरु गर्नुहोस्', html)


class TranslationTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Start travelling', 'On the way', 'Arrived', 'Tracking stopped',
                     'Travel tracking can be started on the day of the service.',
                     'You are now on the way. Tracking started for this booking.',
                     'Tracking can only be started for a confirmed booking.',
                     'Tracking can only be started on the day of the service.',
                     'Tracking has already started for this booking.'):
            self.assertNotEqual(LanguageCatalog.system_message('ne', text), text, text)
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
