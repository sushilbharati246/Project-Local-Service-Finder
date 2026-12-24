"""US 8.2 Part 3. Test that the provider's browser can send its position while travelling."""
import json
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app.models.booking import BookingModel
from app.models.language import LanguageCatalog
from app.models.static_assets import StaticAssets
from app.models.tracking import TrackingModel
from testing.test_booking_cancellation import booking_record
from testing.test_tracking_start import SqliteDb

NOW = datetime(2030, 1, 15, 8, 0, 0)
LATER = NOW + timedelta(seconds=5)


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = TrackingModel()
        self.db.book(1)
        self.model.start_for_provider(1, 8, NOW)

    def send(self, lat=27.7, lng=85.3, now=LATER, user=8, booking_id=1):
        return self.model.record_for_provider(booking_id, user, lat, lng, now)

    def test_saved_position_is_readable(self):
        self.assertEqual(self.send('27.71', '85.31'), 'saved')
        snap = self.model.snapshot(1)
        self.assertEqual((snap['latitude'], snap['longitude'], snap['updated_at']),
                         (27.71, 85.31, '2030-01-15 08:00:05'))

    def test_only_the_bookings_own_provider(self):
        self.assertEqual(self.send(user=9), 'missing')
        self.assertEqual(self.send(booking_id=99), 'missing')
        self.assertIsNone(self.model.snapshot(1)['latitude'])

    def test_bad_coordinates_are_invalid_and_change_nothing(self):
        for lat, lng in ((91, 0), ('abc', 1), (None, None), (0, 181), ('', ''), ('nan', 1)):
            self.assertEqual(self.send(lat, lng), 'invalid', (lat, lng))
        self.assertIsNone(self.model.snapshot(1)['latitude'])

    def test_no_session_means_missing(self):
        self.db.book(2)
        self.assertEqual(self.send(booking_id=2), 'missing')

    def test_ended_tracking_refuses_positions(self):
        self.send()
        self.model.arrive(1, LATER)
        self.assertEqual(self.send(now=LATER + timedelta(seconds=9)), 'stopped')
        self.assertIsNone(self.model.snapshot(1)['latitude'])

    def test_stopped_session_refuses_positions(self):
        self.model.stop(1, NOW)
        self.assertEqual(self.send(), 'stopped')

    def test_cancelled_booking_refuses_positions(self):
        self.db.con.execute("UPDATE bookings SET status='cancelled' WHERE id=1")
        self.assertEqual(self.send(), 'stopped')

    def test_rate_limit(self):
        self.assertEqual(self.send(now=NOW + timedelta(seconds=3)), 'saved')
        self.assertEqual(self.send(27.8, 85.4, now=NOW + timedelta(seconds=4)), 'too_fast')
        self.assertEqual(self.model.snapshot(1)['latitude'], 27.7)             # not overwritten
        self.assertEqual(self.send(27.8, 85.4, now=NOW + timedelta(seconds=5)), 'saved')
        self.assertEqual(self.model.snapshot(1)['latitude'], 27.8)

    def test_clock_set_back_does_not_lock_the_provider_out(self):
        self.send(now=NOW + timedelta(hours=1))
        self.assertEqual(self.send(now=NOW + timedelta(seconds=10)), 'saved')

    def test_mysql_datetime_value_in_rate_limit(self):
        row = {'tracking_status': 'travelling', 'booking_status': 'confirmed', 'location_updated_at': LATER}
        with patch.object(self.db, 'query', return_value=row):
            self.assertEqual(self.send(now=LATER + timedelta(seconds=1)), 'too_fast')

    def test_row_lock_covers_only_the_tracking_row(self):
        with patch.object(self.db, 'query', return_value=None) as query:
            self.send()
        sql, args = query.call_args.args
        self.assertIn('FOR UPDATE OF t', sql)
        self.assertIn('p.user_id=%s', sql)
        self.assertEqual(args, (1, 8))


class RouteTests(unittest.TestCase):
    def setUp(self):
        from app import create_app
        from app.models.user import UserModel
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        self.db.book(11, day=date.today())
        self.db.book(12, day=date.today())
        for patcher in (patch('app.models.base_model.get_db', return_value=self.db),
                        patch.object(UserModel, 'get_by_id',
                                     return_value=dict(id=8, role='provider', status='active'))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=8, role='provider', csrf='token')
        TrackingModel().start_for_provider(11, 8)
        # Pretend the previous position was sent a while ago so the first request is not "too fast".
        self.db.con.execute("UPDATE booking_tracking SET location_updated_at='2000-01-01 00:00:00'")

    def post(self, booking_id=11, **fields):
        data = dict(csrf='token', latitude='27.7172', longitude='85.3240')
        data.update(fields)
        return self.client.post(f'/provider/requests/{booking_id}/location', data=data)

    def test_saved(self):
        result = self.post()
        self.assertEqual((result.status_code, result.get_json()), (200, {'ok': True, 'arrived': False}))
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        snap = TrackingModel().snapshot(11)
        self.assertEqual((snap['latitude'], snap['longitude']), (27.7172, 85.324))

    def test_rapid_second_request_is_429(self):
        self.assertEqual(self.post().status_code, 200)
        again = self.post(latitude='28')
        self.assertEqual(again.status_code, 429)
        self.assertEqual(again.get_json()['ok'], False)
        self.assertEqual(TrackingModel().snapshot(11)['latitude'], 27.7172)

    def test_status_codes(self):
        self.assertEqual(self.post(latitude='500').status_code, 400)
        self.assertEqual(self.post(12).status_code, 404)           # never started
        self.assertEqual(self.post(99).status_code, 404)
        TrackingModel().arrive(11)
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.post(12).get_json()['error'], 'Tracking has not started.')

    def test_csrf_is_required(self):
        self.assertEqual(self.post(csrf='wrong').status_code, 400)
        self.assertEqual(self.client.post('/provider/requests/11/location',
                                          data={'latitude': '1', 'longitude': '1'}).status_code, 400)
        self.assertIsNone(TrackingModel().snapshot(11)['latitude'])

    def test_sql_text_is_just_rejected_as_a_number(self):
        self.assertEqual(self.post(latitude="1'; DROP TABLE booking_tracking;--").status_code, 400)
        self.assertEqual(len(self.db.query('SELECT * FROM booking_tracking')), 1)

    def test_customer_and_get_cannot_use_it(self):
        from app.models.user import UserModel
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active')):
            self.assertEqual(self.post().status_code, 302)
        self.assertIsNone(TrackingModel().snapshot(11)['latitude'])
        self.assertEqual(self.client.get('/provider/requests/11/location').status_code, 405)

    def test_page_sends_script_and_data_only_for_travelling_bookings(self):
        items = [dict(booking_record('confirmed'), id=11, service_date=date.today()),
                 dict(booking_record('confirmed'), id=12, service_date=date.today())]
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
        self.assertEqual(html.count('data-track-send'), 1)
        self.assertIn('data-url="/provider/requests/11/location"', html)
        self.assertIn('data-csrf="token"', html)
        self.assertIn('tracking.js?v=', html)
        self.assertEqual(html.count('Start travelling'), 1)         # booking 12 is not started yet

    def test_page_without_travelling_bookings_loads_no_script(self):
        TrackingModel().stop(11)
        items = [dict(booking_record('confirmed'), id=11, service_date=date.today())]
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
        self.assertNotIn('tracking.js', html)
        self.assertNotIn('data-track-send', html)

    def test_script_is_served_with_a_version(self):
        from app import create_app
        items = [dict(booking_record('confirmed'), id=11, service_date=date.today())]
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
        url = html.split('src="')[-1].split('"')[0]
        result = self.client.get(url.replace('&amp;', '&'))
        self.assertEqual(result.status_code, 200)
        self.assertIn('immutable', result.headers['Cache-Control'])


class ScriptTests(unittest.TestCase):
    SCRIPT = Path(__file__).resolve().parent.parent / 'app' / 'static' / 'tracking.js'

    def test_script_is_a_versioned_static_asset(self):
        self.assertIn('tracking.js', StaticAssets.FILES)
        self.assertTrue(self.SCRIPT.is_file())

    def test_script_uses_the_browser_location_api_and_the_csrf_token(self):
        text = self.SCRIPT.read_text(encoding='utf-8')
        for part in ('watchPosition', 'clearWatch', 'dataset.csrf', "method: 'POST'", 'msgDenied'):
            self.assertIn(part, text)
        for banned in ('eval(', 'innerHTML', 'localStorage', 'document.write'):
            self.assertNotIn(banned, text)


class TranslationTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Waiting for your location…', 'Sharing your location with the customer.',
                     'Location access was denied. Allow location in your browser to share it.',
                     'This browser cannot share location.', 'Could not send your location. Retrying…',
                     'Location sharing has ended for this booking.', 'Keep this page open while you travel.'):
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
