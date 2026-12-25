"""US 8.2 Part 4. Test the customer's tracking page, its JSON feed and the destination pin."""
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app.models.booking import BookingModel
from app.models.language import LanguageCatalog
from app.models.static_assets import StaticAssets
from app.models.tracking import TrackingModel
from testing.test_booking_cancellation import booking_record
from testing.fake_mysql import FakeDb

NOW = datetime(2030, 1, 15, 8, 0, 0)
STATIC = Path(__file__).resolve().parent.parent / 'app' / 'static'


class Base(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb()
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = TrackingModel()
        self.db.book(1)                                  # customer 2, provider user 8
        self.db.book(2, provider_id=4)
        self.db.update('bookings', {'id': 2}, customer_id=5)


class SnapshotTests(Base):
    def test_not_started(self):
        snap = self.model.snapshot_for_customer(1, 2, NOW)
        self.assertEqual((snap['status'], snap['latitude'], snap['age_seconds'], snap['destination']),
                         ('not_started', None, None, None))

    def test_only_the_bookings_own_customer(self):
        self.assertIsNone(self.model.snapshot_for_customer(1, 5, NOW))
        self.assertIsNone(self.model.snapshot_for_customer(99, 2, NOW))
        self.assertIsNone(self.model.snapshot_for_customer(2, 2, NOW))

    def test_position_and_age_while_travelling(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=3))
        snap = self.model.snapshot_for_customer(1, 2, NOW + timedelta(seconds=11))
        self.assertEqual((snap['status'], snap['latitude'], snap['longitude'], snap['age_seconds']),
                         ('travelling', 27.7, 85.3, 8))

    def test_no_position_after_arrival_or_stop(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=3))
        self.model.arrive(1, NOW)
        snap = self.model.snapshot_for_customer(1, 2, NOW)
        self.assertEqual((snap['status'], snap['latitude'], snap['age_seconds']), ('arrived', None, None))

    def test_trip_time_is_shown_after_arrival(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.arrive(1, NOW + timedelta(minutes=17, seconds=20))
        snap = self.model.snapshot_for_customer(1, 2, NOW + timedelta(minutes=18))
        self.assertEqual(snap['trip_minutes'], 17)

    def test_trip_time_is_at_least_one_minute(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.arrive(1, NOW + timedelta(seconds=5))
        self.assertEqual(self.model.snapshot_for_customer(1, 2, NOW)['trip_minutes'], 1)

    def test_no_trip_time_while_travelling_or_when_stopped(self):
        self.model.start_for_provider(1, 8, NOW)
        self.assertIsNone(self.model.snapshot_for_customer(1, 2, NOW)['trip_minutes'])
        self.model.stop(1, NOW + timedelta(minutes=5))
        self.assertIsNone(self.model.snapshot_for_customer(1, 2, NOW)['trip_minutes'])
        self.assertIsNone(self.model.snapshot_for_customer(2, 5, NOW)['trip_minutes'])

    def test_cancelled_booking_hides_the_position(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=3))
        self.db.update('bookings', {'id': 1}, status='cancelled')
        snap = self.model.snapshot_for_customer(1, 2, NOW)
        self.assertEqual((snap['status'], snap['latitude'], snap['longitude']), ('stopped', None, None))

    def test_age_is_never_negative(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.record_for_provider(1, 8, 27.7, 85.3, NOW + timedelta(seconds=30))
        self.assertEqual(self.model.snapshot_for_customer(1, 2, NOW)['age_seconds'], 0)


class DestinationTests(Base):
    def save(self, lat='27.7', lng='85.3', booking_id=1, user=2):
        return self.model.set_destination_for_customer(booking_id, user, lat, lng, NOW)

    def test_saved_and_replaced(self):
        self.assertEqual(self.save(), 'saved')
        self.assertEqual(self.save(28, 84), 'saved')
        self.assertEqual(self.model.destination(1), {'latitude': 28.0, 'longitude': 84.0})

    def test_other_customer_and_missing_booking(self):
        self.assertEqual(self.save(user=5), 'missing')
        self.assertEqual(self.save(booking_id=99), 'missing')
        self.assertIsNone(self.model.destination(1))

    def test_invalid_numbers(self):
        for lat, lng in (('x', 1), (91, 1), (1, 181), (None, None), ('', '')):
            self.assertEqual(self.save(lat, lng), 'invalid')
        self.assertIsNone(self.model.destination(1))

    def test_only_confirmed_bookings(self):
        for number, status in enumerate(('pending', 'declined', 'cancelled'), start=10):
            self.db.book(number, status=status)
            self.assertEqual(self.save(booking_id=number), 'not_confirmed')
            self.assertIsNone(self.model.destination(number))

    def test_not_after_tracking_ended(self):
        self.model.start_for_provider(1, 8, NOW)
        self.assertEqual(self.save(), 'saved')                       # while travelling is fine
        self.model.arrive(1, NOW)
        self.assertEqual(self.save(10, 10), 'ended')
        self.assertEqual(self.model.destination(1)['latitude'], 27.7)


class RouteTests(Base):
    def setUp(self):
        super().setUp()
        self.db.update('bookings', {'id': 1}, service_date=date.today().isoformat())
        from app import create_app
        from app.models.user import UserModel
        patcher = patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active'))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='token')

    def test_json_feed(self):
        self.model.start_for_provider(1, 8)
        self.model.record_for_provider(1, 8, 27.7, 85.3)
        self.model.set_destination(1, 27.8, 85.4)
        result = self.client.get('/my-bookings/1/tracking')
        data = result.get_json()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        self.assertEqual((data['ok'], data['status'], data['latitude'], data['longitude']),
                         (True, 'travelling', 27.7, 85.3))
        self.assertEqual(data['destination'], {'latitude': 27.8, 'longitude': 85.4})
        self.assertIn('age_seconds', data)

    def test_feed_is_private_to_the_customer(self):
        self.model.start_for_provider(1, 8)
        self.model.record_for_provider(1, 8, 27.7, 85.3)
        self.assertEqual(self.client.get('/my-bookings/2/tracking').status_code, 404)    # someone else's
        self.assertEqual(self.client.get('/my-bookings/99/tracking').status_code, 404)
        from app.models.user import UserModel
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=8, role='provider', status='active')):
            self.assertEqual(self.client.get('/my-bookings/1/tracking').status_code, 302)
        self.client.set_cookie('session', '')
        self.assertEqual(self.client.get('/my-bookings/1/tracking').status_code, 302)    # logged out

    def test_destination_post(self):
        result = self.client.post('/my-bookings/1/destination',
                                  data=dict(csrf='token', latitude='27.7172', longitude='85.324'))
        self.assertEqual((result.status_code, result.get_json()['destination']),
                         (200, {'latitude': 27.7172, 'longitude': 85.324}))

    def test_destination_refusals(self):
        post = lambda n=1, **f: self.client.post(f'/my-bookings/{n}/destination',
                                                  data=dict(dict(csrf='token', latitude='1', longitude='1'), **f))
        self.assertEqual(post(latitude='200').status_code, 400)
        self.assertEqual(post(2).status_code, 404)
        self.assertEqual(post(csrf='bad').status_code, 400)
        self.assertEqual(self.client.get('/my-bookings/1/destination').status_code, 405)
        self.model.start_for_provider(1, 8)
        self.model.arrive(1)
        self.assertEqual(post().status_code, 409)
        self.assertIsNone(self.model.destination(1))

    def test_page_renders_with_map_assets_and_urls(self):
        item = dict(booking_record('confirmed'), id=1)
        with patch.object(BookingModel, 'get_for_customer', return_value=item):
            html = self.client.get('/my-bookings/1/track').get_data(as_text=True)
        for part in ('data-snapshot-url="/my-bookings/1/tracking"', 'data-destination-url="/my-bookings/1/destination"',
                     'data-csrf="token"', 'vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css',
                     'tracking_map.js?v=', 'LSF-TEST-11', 'Example Provider', 'id="tracking-map"'):
            self.assertIn(part, html)
        self.assertNotIn('unpkg', html)                              # nothing loaded from a CDN

    def test_page_for_someone_elses_booking_is_404(self):
        with patch.object(BookingModel, 'get_for_customer', return_value=None) as lookup:
            self.assertEqual(self.client.get('/my-bookings/2/track').status_code, 404)
        self.assertEqual(lookup.call_args.args, (2, 2))               # the customer comes from the login

    def test_page_in_nepali(self):
        self.client.set_cookie('lsf_language', 'ne')
        item = dict(booking_record('confirmed'), id=1)
        with patch.object(BookingModel, 'get_for_customer', return_value=item):
            html = self.client.get('/my-bookings/1/track').get_data(as_text=True)
        self.assertIn('आफ्नो सेवा प्रदायक ट्र्याक गर्नुहोस्', html)
        self.assertIn('तपाईंको सेवा प्रदायक बाटोमा हुनुहुन्छ।', html)

    def test_my_bookings_links_only_confirmed_bookings_on_the_day(self):
        items = [dict(booking_record('confirmed'), id=1, service_date=date.today()),
                 dict(booking_record('pending'), id=2, service_date=date.today()),
                 dict(booking_record('cancelled'), id=3, service_date=date.today()),
                 dict(booking_record('confirmed'), id=4)]               # confirmed, but tomorrow
        for item in items:
            item['can_change'] = False
        with patch.object(BookingModel, 'for_customer', return_value=items), \
                patch.object(TrackingModel, 'statuses', return_value={}):
            html = self.client.get('/my-bookings').get_data(as_text=True)
        self.assertEqual(html.count('Track provider'), 1)
        self.assertIn('/my-bookings/1/track', html)
        for other in (2, 3, 4):
            self.assertNotIn(f'/my-bookings/{other}/track', html)

    def test_my_bookings_says_when_the_provider_is_on_the_way(self):
        items = [dict(booking_record('confirmed'), id=1, service_date=date.today()),
                 dict(booking_record('confirmed'), id=2, service_date=date.today()),
                 dict(booking_record('confirmed'), id=3)]               # tomorrow: not looked up
        for item in items:
            item['can_change'] = False
        with patch.object(BookingModel, 'for_customer', return_value=items), \
                patch.object(TrackingModel, 'statuses', return_value={1: 'travelling', 2: 'arrived'}) as found:
            html = self.client.get('/my-bookings').get_data(as_text=True)
        self.assertEqual(html.count('Provider is on the way'), 1)
        self.assertEqual(found.call_args.args, ([1, 2],))

    def test_no_lookup_when_nothing_can_be_tracked(self):
        items = [dict(booking_record('pending'), id=1, service_date=date.today())]
        items[0]['can_change'] = False
        with patch.object(BookingModel, 'for_customer', return_value=items), \
                patch.object(TrackingModel, 'statuses') as found:
            html = self.client.get('/my-bookings').get_data(as_text=True)
        found.assert_not_called()
        self.assertNotIn('Provider is on the way', html)

    def test_script_and_map_library_are_served(self):
        for path in ('vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css',
                     'vendor/leaflet/images/marker-icon.png', 'tracking_map.js'):
            self.assertEqual(self.client.get('/static/' + path).status_code, 200, path)


class AssetTests(unittest.TestCase):
    def test_versioned_script(self):
        self.assertIn('tracking_map.js', StaticAssets.FILES)

    def test_script_uses_text_not_html_and_no_storage(self):
        text = (STATIC / 'tracking_map.js').read_text(encoding='utf-8')
        for part in ('snapshotUrl', 'destinationUrl', 'dataset', 'document.hidden', 'inFlight', 'csrf'):
            self.assertIn(part, text)
        for banned in ('innerHTML', 'eval(', 'localStorage', 'document.write'):
            self.assertNotIn(banned, text)

    def test_leaflet_is_bundled_with_its_licence(self):
        self.assertIn('Leaflet 1.9.4', (STATIC / 'vendor/leaflet/leaflet.js').read_text(encoding='utf-8')[:200])
        self.assertIn('BSD 2-Clause', (STATIC / 'vendor/leaflet/LICENSE.txt').read_text(encoding='utf-8'))


class TranslationTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Track provider', 'Track your provider', 'Your provider has not started travelling yet.',
                     "Waiting for the provider's location…", 'Your provider is on the way.',
                     'Your provider has arrived. Tracking has stopped.', 'Tracking has ended for this booking.',
                     'Last location update:', 's ago', "The provider's location has not updated for a while.",
                     'Provider', 'You (destination)', 'Your destination was saved.',
                     'Could not save your destination.', 'The map could not load. Coordinates are shown instead.',
                     'Map', 'Use my current location as the destination',
                     'Or click the map to place the destination pin.'):
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
