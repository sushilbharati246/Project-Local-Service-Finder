"""US 8.1 Parts 7-8. Test automatic 24-hour and 1-hour booking reminders."""
import sqlite3
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from app.models.reminders import ReminderModel
from app.scheduler import ReminderScheduler

NOW = datetime(2030, 1, 14, 9, 0, 0)
DAY, HOUR = ReminderModel.RULES


class SqliteDb:
    """Runs the real statements in SQLite (checks the logic, not MySQL syntax)."""

    def __init__(self):
        self.con = sqlite3.connect(':memory:', isolation_level=None)
        self.con.create_function('TIMESTAMP', 2, lambda day, clock: f'{day} {clock}')
        self.con.row_factory = sqlite3.Row
        self.con.executescript('''
            CREATE TABLE bookings (id INTEGER PRIMARY KEY, reference TEXT, customer_id INT, provider_id INT,
                service_name TEXT, service_date TEXT, service_time TEXT, status TEXT);
            CREATE TABLE providers (id INTEGER PRIMARY KEY, user_id INT);
            CREATE TABLE notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT, title TEXT,
                message TEXT, is_read INT, created_at TEXT);
            CREATE TABLE notification_preferences (user_id INT, category TEXT, enabled INT,
                PRIMARY KEY (user_id, category));
            CREATE TABLE booking_reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, booking_id INT NOT NULL,
                kind TEXT NOT NULL, starts_at TEXT NOT NULL, sent_at TEXT NOT NULL,
                UNIQUE (booking_id, kind, starts_at));
            INSERT INTO providers VALUES (3, 8);''')

    @staticmethod
    def _sql(sql):
        return sql.replace('%s', '?').replace('INSERT IGNORE', 'INSERT OR IGNORE').replace(' FOR UPDATE', '')

    def query(self, sql, args=(), one=False):
        cursor = self.con.execute(self._sql(sql), args)
        rows = [dict(row) for row in cursor.fetchall()]
        return (rows[0] if rows else None) if one else rows

    def execute(self, sql, args=()):
        cursor = self.con.execute(self._sql(sql), args)
        return 0 if cursor.rowcount == 0 else cursor.lastrowid    # MySQL: 0 when IGNOREd

    @contextmanager
    def transaction(self):
        self.con.execute('BEGIN')
        try:
            yield
            self.con.execute('COMMIT')
        except BaseException:
            self.con.execute('ROLLBACK')
            raise

    def book(self, booking_id, start, status='confirmed', service='Cleaning'):
        self.con.execute('INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?)',
                         (booking_id, f'LSF-T-{booking_id}', 2, 3, service,
                          f'{start:%Y-%m-%d}', f'{start:%H:%M:%S}', status))

    def alerts(self):
        return [tuple(row) for row in self.con.execute(
            'SELECT user_id, title, message FROM notifications ORDER BY id')]


class ReminderFlowTests(unittest.TestCase):
    def setUp(self):
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = ReminderModel()

    def test_customer_and_provider_each_get_one_reminder_with_the_details(self):
        self.db.book(1, NOW + timedelta(hours=23, minutes=15))     # 2030-01-15 08:15
        self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual(self.db.alerts(), [
            (2, 'Booking reminder', 'LSF-T-1: Reminder: your appointment starts within 24 hours, '
                                    'on 2030-01-15 at 08:15. Service: Cleaning'),
            (8, 'Booking reminder', 'LSF-T-1: Reminder: an appointment starts within 24 hours, '
                                    'on 2030-01-15 at 08:15. Service: Cleaning')])

    def test_running_again_or_twice_never_sends_a_second_reminder(self):
        self.db.book(1, NOW + timedelta(hours=10))
        for _ in range(3):
            self.model.send_due(NOW)
        self.model.send_due(NOW + timedelta(hours=5))
        self.assertEqual(len(self.db.alerts()), 2)
        self.assertEqual(self.db.query('SELECT COUNT(*) AS n FROM booking_reminders')[0]['n'], 1)

    def test_window_edges(self):
        cases = {1: timedelta(hours=24), 2: timedelta(hours=24, minutes=1),
                 3: timedelta(hours=1), 4: timedelta(hours=1, minutes=1),
                 5: timedelta(minutes=-5), 6: timedelta(days=3), 7: timedelta(hours=12),
                 8: timedelta(minutes=30), 9: timedelta(0), 10: timedelta(seconds=1)}
        for booking_id, offset in cases.items():
            self.db.book(booking_id, NOW + offset)
        self.model.send_due(NOW)
        reminded = {(row['booking_id'], row['kind']) for row in
                    self.db.query('SELECT booking_id, kind FROM booking_reminders')}
        # 24h: later than 1h and up to 24h. 1h: later than now and up to 1h. Nothing past or beyond.
        self.assertEqual(reminded, {(1, '24h'), (4, '24h'), (7, '24h'),
                                    (3, '1h'), (8, '1h'), (10, '1h')})

    def test_only_confirmed_bookings_are_reminded(self):
        for booking_id, status in enumerate(('pending', 'declined', 'cancelled', 'confirmed'), start=1):
            self.db.book(booking_id, NOW + timedelta(hours=6), status)
        self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual({a[2][:8] for a in self.db.alerts()}, {'LSF-T-4:'})

    def test_a_rescheduled_booking_is_reminded_again_for_the_new_time(self):
        self.db.book(1, NOW + timedelta(hours=20))
        self.model.send_due(NOW)
        self.db.con.execute("UPDATE bookings SET service_date='2030-01-15', service_time='06:30:00'")
        self.model.send_due(NOW + timedelta(hours=1))
        messages = [a[2] for a in self.db.alerts()]
        self.assertEqual(len(messages), 4)
        self.assertIn('on 2030-01-15 at 06:30', messages[-1])

    def test_booking_cancelled_or_moved_after_it_was_found_is_not_reminded(self):
        self.db.book(1, NOW + timedelta(hours=6))
        self.db.con.execute("UPDATE bookings SET status='cancelled'")
        self.assertEqual(self.model._remind(1, NOW, DAY), 0)
        self.db.con.execute("UPDATE bookings SET status='confirmed', service_date='2030-02-01'")
        self.assertEqual(self.model._remind(1, NOW, DAY), 0)
        self.assertEqual(self.model._remind(99, NOW, DAY), 0)            # deleted
        self.assertEqual(self.db.alerts(), [])
        self.assertEqual(self.db.query('SELECT COUNT(*) AS n FROM booking_reminders')[0]['n'], 0)

    def test_failed_alert_rolls_back_the_claim_so_the_next_run_retries(self):
        self.db.book(1, NOW + timedelta(hours=6))
        with patch.object(BookingInbox, 'add', side_effect=[None, RuntimeError('Insert failed')]), \
                self.assertLogs('app.models.reminders', level='ERROR'):
            self.assertEqual(self.model.send_due(NOW), 0)
        self.assertEqual(self.db.query('SELECT COUNT(*) AS n FROM booking_reminders')[0]['n'], 0)
        self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual(len(self.db.alerts()), 2)

    def test_one_failing_booking_does_not_block_the_others(self):
        self.db.book(1, NOW + timedelta(hours=5))
        self.db.book(2, NOW + timedelta(hours=6))
        real = BookingInbox.notify_reminder

        def flaky(inbox, user_id, booking, start, for_provider, kind='24h'):
            if booking['id'] == 1:
                raise RuntimeError('bad row')
            return real(inbox, user_id, booking, start, for_provider, kind)

        with patch.object(BookingInbox, 'notify_reminder', flaky), \
                self.assertLogs('app.models.reminders', level='ERROR'):
            self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual({a[2][:8] for a in self.db.alerts()}, {'LSF-T-2:'})

    def test_turned_off_reminders_are_skipped_for_that_account_only_and_not_retried(self):
        self.db.book(1, NOW + timedelta(hours=6))
        self.db.con.execute("INSERT INTO notification_preferences VALUES (2, 'reminders', 0)")
        self.assertEqual(self.model.send_due(NOW), 1)
        self.model.send_due(NOW + timedelta(hours=1))
        self.assertEqual([a[0] for a in self.db.alerts()], [8])    # only the provider

    def test_other_categories_turned_off_do_not_hide_reminders(self):
        self.db.book(1, NOW + timedelta(hours=6))
        for category in ('booking_requests', 'rescheduling', 'cancellations'):
            self.db.con.execute('INSERT INTO notification_preferences VALUES (2, ?, 0)', (category,))
        self.model.send_due(NOW)
        self.assertEqual(len(self.db.alerts()), 2)

    def test_batch_limit_is_applied(self):
        with patch.object(ReminderModel, 'BATCH', 2):
            for booking_id in range(1, 6):
                self.db.book(booking_id, NOW + timedelta(hours=booking_id))
            # +1h is a 1-hour reminder; +2h..+5h are 24-hour reminders, two per run.
            self.assertEqual([self.model.send_due(NOW) for _ in range(3)], [3, 2, 0])
        self.assertEqual(self.db.query('SELECT COUNT(*) AS n FROM booking_reminders')[0]['n'], 5)

    # ---- Part 8: 1-hour reminders -------------------------------------------------

    def kinds(self):
        return [(row['booking_id'], row['kind']) for row in
                self.db.query('SELECT booking_id, kind FROM booking_reminders ORDER BY id')]

    def test_one_hour_reminder_goes_to_both_sides_with_the_details(self):
        self.db.book(1, NOW + timedelta(minutes=50))                # 2030-01-14 09:50
        self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual(self.db.alerts(), [
            (2, 'Booking reminder', 'LSF-T-1: Reminder: your appointment starts within 1 hour, '
                                    'on 2030-01-14 at 09:50. Service: Cleaning'),
            (8, 'Booking reminder', 'LSF-T-1: Reminder: an appointment starts within 1 hour, '
                                    'on 2030-01-14 at 09:50. Service: Cleaning')])
        self.assertEqual(self.kinds(), [(1, '1h')])    # confirmed late: no 24-hour reminder

    def test_a_booking_gets_the_day_reminder_first_and_the_hour_reminder_later_once_each(self):
        self.db.book(1, NOW + timedelta(hours=20))                  # 2030-01-15 05:00
        self.assertEqual(self.model.send_due(NOW), 1)
        self.assertEqual(self.model.send_due(NOW + timedelta(hours=10)), 0)   # nothing new at T-10h
        later = NOW + timedelta(hours=19, minutes=10)                          # T-50 min
        for _ in range(3):
            self.model.send_due(later)
        self.model.send_due(NOW + timedelta(hours=19, minutes=59))            # still inside the hour
        self.assertEqual(self.kinds(), [(1, '24h'), (1, '1h')])
        texts = [a[2] for a in self.db.alerts()]
        self.assertEqual(len(texts), 4)
        self.assertIn('within 24 hours', texts[0])
        self.assertIn('within 1 hour', texts[2])
        self.assertEqual(self.model.send_due(NOW + timedelta(hours=20, minutes=1)), 0)   # already started

    def test_one_run_never_sends_both_kinds_for_the_same_appointment(self):
        self.db.book(1, NOW + timedelta(hours=1))                   # exactly on the boundary
        self.db.book(2, NOW + timedelta(hours=1, minutes=1))
        self.assertEqual(self.model.send_due(NOW), 2)
        self.assertEqual(self.kinds(), [(2, '24h'), (1, '1h')])

    def test_no_hour_reminder_after_cancellation_or_for_unconfirmed_bookings(self):
        self.db.book(1, NOW + timedelta(hours=20))
        self.model.send_due(NOW)
        self.db.con.execute("UPDATE bookings SET status='cancelled'")
        self.assertEqual(self.model.send_due(NOW + timedelta(hours=19, minutes=30)), 0)
        self.db.book(2, NOW + timedelta(minutes=30), status='pending')
        self.db.book(3, NOW + timedelta(minutes=30), status='declined')
        self.assertEqual(self.model.send_due(NOW), 0)
        self.assertEqual(self.kinds(), [(1, '24h')])

    def test_rescheduling_after_both_reminders_starts_the_cycle_again_for_the_new_time(self):
        self.db.book(1, NOW + timedelta(hours=20))
        self.model.send_due(NOW)
        self.model.send_due(NOW + timedelta(hours=19, minutes=30))
        self.assertEqual(len(self.kinds()), 2)
        self.db.con.execute("UPDATE bookings SET service_date='2030-01-16', service_time='02:00:00'")
        now = NOW + timedelta(hours=19, minutes=40)                  # new time is 2030-01-16 02:00, 21h20m away
        self.assertEqual(self.model.send_due(now), 1)                # 24-hour reminder for the new time
        self.assertEqual(self.model.send_due(now + timedelta(hours=20, minutes=50)), 1)   # then the 1-hour one, 30 min before
        self.assertEqual(len(self.kinds()), 4)
        self.assertIn('on 2030-01-16 at 02:00', self.db.alerts()[-1][2])

    def test_hour_reminder_respects_the_reminders_setting_and_is_not_retried(self):
        self.db.book(1, NOW + timedelta(minutes=40))
        self.db.con.execute("INSERT INTO notification_preferences VALUES (8, 'reminders', 0)")
        self.assertEqual(self.model.send_due(NOW), 1)
        self.model.send_due(NOW + timedelta(minutes=5))
        self.assertEqual([a[0] for a in self.db.alerts()], [2])      # the provider turned them off

    def test_failed_hour_reminder_is_retried_on_the_next_run(self):
        self.db.book(1, NOW + timedelta(minutes=40))
        with patch.object(BookingInbox, 'add', side_effect=[None, RuntimeError('Insert failed')]), \
                self.assertLogs('app.models.reminders', level='ERROR'):
            self.assertEqual(self.model.send_due(NOW), 0)
        self.assertEqual(self.kinds(), [])
        self.assertEqual(self.model.send_due(NOW + timedelta(minutes=2)), 1)
        self.assertEqual(len(self.db.alerts()), 2)

    def test_rules_cover_every_moment_up_to_24_hours_without_overlap(self):
        (_, a_after, a_until), (_, b_after, b_until) = ReminderModel.RULES
        self.assertEqual(b_after, timedelta(0))
        self.assertEqual(b_until, a_after)
        self.assertEqual(a_until, timedelta(hours=24))


class ReminderMessageTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.start = datetime(2030, 1, 15, 8, 15)

    def sent(self, for_provider=False, **changes):
        booking = dict(dict(reference='LSF-TEST-11', service_name='Cleaning'), **changes)
        BookingInbox().notify_reminder(2, booking, self.start, for_provider)
        return self.db.execute.call_args.args

    def test_reminders_use_the_reminder_category_gate(self):
        sql, args = self.sent()
        self.assertIn("p.category = 'reminders'", sql)
        self.assertEqual(args[:2], (2, 'Booking reminder'))

    def test_long_service_name_fits_the_message_column(self):
        reference = 'LSF-' + 'A' * 20
        _, args = self.sent(service_name='word ' * 200, reference=reference)
        self.assertLessEqual(len(args[2]), 500)
        self.assertTrue(args[2].endswith('…'))
        self.assertTrue(args[2].startswith(reference))

    def test_nepali_title_and_messages_keep_the_service_as_entered(self):
        for provider in (False, True):
            for service in ('Cleaning', 'सफाइ {A} & "B"', 'Fix. Service: tap'):
                _, args = self.sent(for_provider=provider, service_name=service)
                self.assertEqual(LanguageCatalog.system_message('ne', args[1]), 'बुकिङ सम्झना')
                self.assertEqual(LanguageCatalog.system_message('en', args[2]), args[2])
                ne = LanguageCatalog.system_message('ne', args[2])
                self.assertIn('सम्झना:', ne)
                self.assertTrue(ne.endswith(service), ne)
                for part in ('LSF-TEST-11', '2030-01-15', '08:15'):
                    self.assertIn(part, ne)

    def test_one_hour_message_text_and_the_unknown_kind_is_refused(self):
        booking = dict(reference='LSF-TEST-11', service_name='Cleaning')
        BookingInbox().notify_reminder(2, booking, self.start, False, kind='1h')
        self.assertEqual(self.db.execute.call_args.args[1][2],
                         'LSF-TEST-11: Reminder: your appointment starts within 1 hour, '
                         'on 2030-01-15 at 08:15. Service: Cleaning')
        with self.assertRaises(KeyError):
            BookingInbox().notify_reminder(2, booking, self.start, False, kind='2h')

    def test_nepali_one_hour_messages_keep_the_service_as_entered(self):
        for provider in (False, True):
            for service in ('Cleaning', 'सफाइ {A} & "B"'):
                booking = dict(reference='LSF-TEST-11', service_name=service)
                BookingInbox().notify_reminder(2, booking, self.start, provider, kind='1h')
                message = self.db.execute.call_args.args[1][2]
                self.assertEqual(LanguageCatalog.system_message('en', message), message)
                ne = LanguageCatalog.system_message('ne', message)
                self.assertIn('१ घण्टाभित्र', ne)
                self.assertTrue(ne.endswith(service), ne)
                for part in ('LSF-TEST-11', '2030-01-15', '08:15'):
                    self.assertIn(part, ne)

    def test_both_accounts_can_open_the_booking_from_the_reminder(self):
        for provider in (False, True):
            _, args = self.sent(for_provider=provider)
            item = dict(title=args[1], message=args[2])
            for role in ('user', 'provider'):
                self.assertEqual(BookingInbox.reference_for(role, item), 'LSF-TEST-11')
            self.assertIsNone(BookingInbox.reference_for('admin', item))

    def test_mysql_time_values_are_understood(self):
        # PyMySQL returns TIME columns as timedelta.
        db = Mock()
        db.query.side_effect = [dict(id=1, status='confirmed', customer_id=2, provider_id=3, reference='LSF-T-1',
                                     service_name='Cleaning', service_date=NOW.date() + timedelta(days=1),
                                     service_time=timedelta(hours=8, minutes=15)), dict(user_id=8)]
        db.execute.return_value = 5
        db.transaction = SqliteDb.transaction.__get__(SimpleNamespace(con=Mock()))
        with patch('app.models.base_model.get_db', return_value=db):
            self.assertEqual(ReminderModel()._remind(1, NOW, DAY), 1)
        self.assertIn('on 2030-01-15 at 08:15', db.execute.call_args_list[-1].args[1][2])


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        ReminderScheduler._started = False
        self.addCleanup(setattr, ReminderScheduler, '_started', False)
        self.config = dict(REMINDERS_ENABLED=True, REMINDER_INTERVAL_SECONDS=60)

    def app(self, **changes):
        return SimpleNamespace(config=dict(self.config), testing=False, debug=False, **changes)

    def test_starts_one_daemon_thread_per_process(self):
        with patch('app.scheduler.threading.Thread') as thread:
            self.assertIsNotNone(ReminderScheduler.start_for(self.app()))
            self.assertIsNone(ReminderScheduler.start_for(self.app()))
        self.assertEqual(thread.call_count, 1)
        self.assertTrue(thread.call_args.kwargs['daemon'])
        thread.return_value.start.assert_called_once_with()

    def test_not_started_in_tests_when_disabled_or_in_the_reloader_parent(self):
        with patch('app.scheduler.threading.Thread') as thread:
            testing = self.app(); testing.testing = True
            disabled = self.app(); disabled.config['REMINDERS_ENABLED'] = False
            parent = self.app(); parent.debug = True
            with patch.dict('os.environ', {}, clear=False):
                import os
                os.environ.pop('WERKZEUG_RUN_MAIN', None)
                for app in (testing, disabled, parent):
                    self.assertIsNone(ReminderScheduler.start_for(app))
            thread.assert_not_called()
            with patch.dict('os.environ', {'WERKZEUG_RUN_MAIN': 'true'}):
                self.assertIsNotNone(ReminderScheduler.start_for(parent))

    def test_default_app_in_tests_does_not_start_a_checker(self):
        from app import create_app
        with patch('app.scheduler.threading.Thread') as thread:
            create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        thread.assert_not_called()

    def test_run_once_checks_inside_an_app_context_and_logs_a_repeated_error_once(self):
        context = MagicMock()
        app = SimpleNamespace(config=self.config, app_context=Mock(return_value=context), logger=Mock())
        scheduler = ReminderScheduler(app, 60)
        with patch.object(ReminderModel, 'send_due', side_effect=RuntimeError("Table doesn't exist")):
            scheduler.run_once()
            scheduler.run_once()
        self.assertEqual(context.__enter__.call_count, 2)
        self.assertEqual(context.__exit__.call_count, 2)       # connection is closed each time
        app.logger.error.assert_called_once()
        with patch.object(ReminderModel, 'send_due', return_value=0) as ok:
            scheduler.run_once()
        ok.assert_called_once_with()
        self.assertIsNone(scheduler._last_error)

    def test_loop_waits_then_runs_until_stopped(self):
        scheduler = ReminderScheduler(SimpleNamespace(), 60)
        waits = []
        scheduler._stop = Mock()
        scheduler._stop.wait.side_effect = lambda delay: waits.append(delay) or len(waits) > 2
        with patch.object(scheduler, 'run_once') as run_once:
            scheduler.run()
        self.assertEqual(waits, [5, 60, 60])
        self.assertEqual(run_once.call_count, 2)

    def test_interval_has_a_safe_minimum(self):
        self.assertEqual(ReminderScheduler(SimpleNamespace(), 0).interval, 5)


class SendRemindersScriptTests(unittest.TestCase):
    def test_script_runs_once_without_a_background_checker(self):
        import send_reminders
        with patch.object(send_reminders, 'create_app') as create_app, \
                patch.object(ReminderModel, 'send_due', return_value=3) as send_due, \
                patch('builtins.print') as shown:
            self.assertEqual(send_reminders.main(), 3)
        create_app.assert_called_once_with({'REMINDERS_ENABLED': False})
        send_due.assert_called_once_with()
        shown.assert_called_once_with('Booking reminders sent: 3.')


if __name__ == '__main__':
    unittest.main()
