"""US 8.2 Part 7. Test who may track what: confirmed bookings on the day of service only,
and tracking that ends when the booking is cancelled or moved."""
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pymysql

from app.models.booking import BookingModel
from app.models.language import LanguageCatalog
from app.models.tracking import TrackingModel
from app.models.tracking_policy import TrackingPolicy
from testing.test_booking_cancellation import booking_record
from testing.test_tracking_map import Base

NOW = datetime(2030, 1, 15, 8, 0, 0)
TODAY = date(2030, 1, 15)
STATIC = Path(__file__).resolve().parent.parent / 'app' / 'static'


def row(status='confirmed', day=TODAY, clock=timedelta(hours=9)):
    return {'status': status, 'service_date': day, 'service_time': clock}


class PolicyTests(unittest.TestCase):
    def test_confirmed_and_today_only(self):
        self.assertIsNone(TrackingPolicy.problem(row(), NOW))
        self.assertTrue(TrackingPolicy.allowed(row(), NOW))
        self.assertEqual(TrackingPolicy.problem(row(day=TODAY + timedelta(days=1)), NOW), 'not_today')
        self.assertEqual(TrackingPolicy.problem(row(day=TODAY - timedelta(days=1)), NOW), 'not_today')

    def test_other_statuses_are_not_confirmed(self):
        for status in ('pending', 'declined', 'cancelled', None):
            self.assertEqual(TrackingPolicy.problem(row(status), NOW), 'not_confirmed', status)

    def test_status_is_checked_before_the_date(self):
        self.assertEqual(TrackingPolicy.problem(row('cancelled', day=TODAY + timedelta(days=5)), NOW), 'not_confirmed')

    def test_time_types_and_day_edges(self):
        for clock in (timedelta(0), time(0, 0), '00:00:00', timedelta(hours=23, minutes=59), time(23, 59)):
            self.assertIsNone(TrackingPolicy.problem(row(clock=clock), datetime(2030, 1, 15, 0, 0, 1)), clock)
        self.assertEqual(TrackingPolicy.problem(row(), datetime(2030, 1, 16, 0, 0, 0)), 'not_today')

    def test_bad_dates_are_refused(self):
        for bad in (dict(row(), service_date=None), dict(row(), service_time='bad'), dict(row(), service_time=None)):
            self.assertEqual(TrackingPolicy.problem(bad, NOW), 'not_today')


class CustomerViewTests(Base):
    def snap(self, now=NOW):
        return self.model.snapshot_for_customer(1, 2, now)

    def test_available_on_the_day(self):
        snap = self.snap()
        self.assertEqual((snap['status'], snap['reason']), ('not_started', None))

    def test_unavailable_on_another_day(self):
        snap = self.snap(NOW + timedelta(days=1))
        self.assertEqual((snap['status'], snap['reason'], snap['latitude'], snap['destination']),
                         ('unavailable', 'not_today', None, None))

    def test_unavailable_when_not_confirmed(self):
        self.db.con.execute("UPDATE bookings SET status='pending' WHERE id=1")
        self.assertEqual((self.snap()['status'], self.snap()['reason']), ('unavailable', 'not_confirmed'))

    def test_destination_hidden_when_unavailable(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.assertIsNone(self.snap(NOW + timedelta(days=2))['destination'])

    def test_a_running_trip_survives_midnight(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=3))
        snap = self.snap(NOW + timedelta(hours=17))
        self.assertEqual(snap['status'], 'travelling')

    def test_finished_sessions_keep_their_status(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.arrive(1, NOW)
        self.assertEqual(self.snap(NOW + timedelta(days=3))['status'], 'arrived')

    def test_cancelled_trip_is_stopped_with_a_reason(self):
        self.model.start_for_provider(1, 8, NOW)
        self.db.con.execute("UPDATE bookings SET status='cancelled' WHERE id=1")
        snap = self.snap()
        self.assertEqual((snap['status'], snap['reason'], snap['latitude']), ('stopped', 'not_confirmed', None))


class DestinationRuleTests(Base):
    def save(self, now=NOW, booking_id=1):
        return self.model.set_destination_for_customer(booking_id, 2, 27.7, 85.3, now)

    def test_only_on_the_day(self):
        self.assertEqual(self.save(NOW + timedelta(days=1)), 'not_today')
        self.assertIsNone(self.model.destination(1))
        self.assertEqual(self.save(), 'saved')

    def test_not_confirmed_comes_first(self):
        self.db.con.execute("UPDATE bookings SET status='pending' WHERE id=1")
        self.assertEqual(self.save(NOW + timedelta(days=1)), 'not_confirmed')

    def test_a_running_trip_may_still_set_the_pin_after_midnight(self):
        self.model.start_for_provider(1, 8, NOW)
        self.assertEqual(self.save(NOW + timedelta(hours=17)), 'saved')


class ProviderStartRuleTests(Base):
    def test_start_uses_the_same_policy(self):
        self.assertEqual(self.model.start_for_provider(1, 8, NOW + timedelta(days=1)), 'not_today')
        self.db.con.execute("UPDATE bookings SET status='declined' WHERE id=1")
        self.assertEqual(self.model.start_for_provider(1, 8, NOW), 'not_confirmed')
        self.assertIsNone(self.model.get(1))


class CancelAndRescheduleTests(Base):
    def test_cancellation_stops_a_running_trip(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=3))
        self.model.end_for_cancellation(1, NOW + timedelta(seconds=9))
        row_ = self.model.get(1)
        self.assertEqual((row_['status'], row_['provider_lat'], row_['location_updated_at'], row_['ended_at']),
                         ('stopped', None, None, '2030-01-15 08:00:09'))
        self.assertEqual(self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=30)), 'stopped')

    def test_cancellation_leaves_finished_sessions_and_other_bookings_alone(self):
        self.db.book(3)
        self.model.start_for_provider(1, 8, NOW)
        self.model.start_for_provider(3, 8, NOW)
        self.model.arrive(1, NOW)
        self.model.end_for_cancellation(1, NOW + timedelta(hours=1))
        self.assertEqual((self.model.get(1)['status'], self.model.get(1)['ended_at']),
                         ('arrived', '2030-01-15 08:00:00'))
        self.model.end_for_cancellation(2, NOW)                      # no session: nothing happens
        self.assertEqual(self.model.get(3)['status'], 'travelling')

    def test_reschedule_forgets_the_old_session_and_allows_a_new_start(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.reset_for_reschedule(1)
        self.assertIsNone(self.model.get(1))
        self.assertEqual(self.model.start_for_provider(1, 8, NOW), 'started')

    def test_reschedule_keeps_the_customers_pin(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.model.reset_for_reschedule(1)
        self.assertEqual(self.model.destination(1), {'latitude': 27.7, 'longitude': 85.3})

    def test_missing_table_never_blocks_cancel_or_reschedule(self):
        for call in (self.model.end_for_cancellation, self.model.reset_for_reschedule):
            with patch.object(self.db, 'execute', side_effect=pymysql.err.ProgrammingError(1146, "no table")):
                call(1)                                               # does not raise
        with patch.object(self.db, 'execute', side_effect=pymysql.err.ProgrammingError(1064, "syntax")):
            with self.assertRaises(pymysql.err.ProgrammingError):
                self.model.reset_for_reschedule(1)

    def test_booking_cancel_calls_the_hook_inside_its_transaction(self):
        db = Mock()
        db.query.return_value = booking_record('confirmed')
        db.transaction.return_value.__enter__ = Mock()
        db.transaction.return_value.__exit__ = Mock(return_value=False)
        with patch('app.models.base_model.get_db', return_value=db), \
                patch.object(TrackingModel, 'end_for_cancellation') as hook:
            self.assertEqual(BookingModel().cancel(11, 2, 'Busy'), ('cancelled', None))
        self.assertEqual(hook.call_args.args[0], 11)


class RouteTests(Base):
    def setUp(self):
        super().setUp()
        from app import create_app
        from app.models.user import UserModel
        self.db.con.execute('UPDATE bookings SET service_date=? WHERE id=1', (date.today().isoformat(),))
        self.db.con.execute('UPDATE bookings SET service_date=? WHERE id=2',
                            ((date.today() + timedelta(days=3)).isoformat(),))
        patcher = patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active'))
        self.user = patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='token')

    def test_feed_says_unavailable_for_another_day(self):
        self.db.con.execute('UPDATE bookings SET customer_id=2 WHERE id=2')
        data = self.client.get('/my-bookings/2/tracking').get_json()
        self.assertEqual((data['status'], data['reason'], data['latitude']), ('unavailable', 'not_today', None))

    def test_destination_refused_for_another_day(self):
        self.db.con.execute('UPDATE bookings SET customer_id=2 WHERE id=2')
        result = self.client.post('/my-bookings/2/destination',
                                  data=dict(csrf='token', latitude='27.7', longitude='85.3'))
        self.assertEqual((result.status_code, result.get_json()['error']),
                         (409, 'Tracking is only available on the day of the service.'))
        self.assertIsNone(self.model.destination(2))

    def test_page_and_script_carry_the_unavailable_text(self):
        item = dict(booking_record('confirmed'), id=1)
        with patch.object(BookingModel, 'get_for_customer', return_value=item):
            html = self.client.get('/my-bookings/1/track').get_data(as_text=True)
        self.assertIn('data-msg-unavailable="Tracking is only available for confirmed bookings on the day of the service."', html)
        self.assertIn('msgUnavailable', (STATIC / 'tracking_map.js').read_text(encoding='utf-8'))

    def test_provider_cannot_start_a_future_booking_through_the_form(self):
        self.user.return_value = dict(id=9, role='provider', status='active')
        with self.client.session_transaction() as session:
            session.update(user_id=9, role='provider')
        result = self.client.post('/provider/requests/2/start-travel', data=dict(csrf='token'))
        self.assertEqual(result.status_code, 302)
        self.assertIsNone(self.model.get(2))


class TranslationTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Tracking is only available for confirmed bookings on the day of the service.',
                     'Tracking is only available on the day of the service.'):
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)
            self.assertNotEqual(LanguageCatalog.system_message('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
