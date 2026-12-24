"""US 8.2 Part 5. Test the estimated arrival time."""
import math
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app.models.booking import BookingModel
from app.models.eta import EtaCalculator
from app.models.language import LanguageCatalog
from app.models.tracking import TrackingModel
from testing.test_booking_cancellation import booking_record
from testing.test_tracking_map import Base

NOW = datetime(2030, 1, 15, 8, 0, 0)
STATIC = Path(__file__).resolve().parent.parent / 'app' / 'static'


def point(lat, lng):
    return {'latitude': lat, 'longitude': lng}


class DistanceTests(unittest.TestCase):
    def test_known_distances(self):
        self.assertAlmostEqual(EtaCalculator.distance_km(27.7172, 85.3240, 28.2096, 83.9856), 142.4, delta=0.5)  # Kathmandu-Pokhara
        self.assertAlmostEqual(EtaCalculator.distance_km(0, 0, 1, 0), 111.19, delta=0.05)         # one degree of latitude
        self.assertAlmostEqual(EtaCalculator.distance_km(0, 0, 0, 1), 111.19, delta=0.05)         # one degree on the equator

    def test_zero_and_symmetry(self):
        self.assertEqual(EtaCalculator.distance_km(27.7, 85.3, 27.7, 85.3), 0)
        a = EtaCalculator.distance_km(27.7, 85.3, 27.9, 85.1)
        self.assertAlmostEqual(a, EtaCalculator.distance_km(27.9, 85.1, 27.7, 85.3))

    def test_edges_of_the_globe_do_not_crash(self):
        self.assertAlmostEqual(EtaCalculator.distance_km(90, 0, -90, 0), math.pi * EtaCalculator.EARTH_RADIUS_KM, delta=1)
        self.assertAlmostEqual(EtaCalculator.distance_km(0, 180, 0, -180), 0, delta=0.001)


class EstimateTests(unittest.TestCase):
    def test_minutes_use_detour_factor_and_speed(self):
        # 1 degree of latitude = 111.19 km; x1.3 / 25 km/h = 5.78 h
        result = EtaCalculator.estimate(point(0, 0), point(1, 0), NOW)
        self.assertEqual(result['minutes'], math.ceil(111.19 * 1.3 / 25 * 60))
        self.assertEqual(result['distance_km'], 111.2)
        self.assertFalse(result['arriving'])

    def test_arrival_clock_time(self):
        result = EtaCalculator.estimate(point(27.7, 85.3), point(27.72, 85.33), NOW)
        self.assertEqual(result['arrival_time'], f"{NOW + timedelta(minutes=result['minutes']):%H:%M}")

    def test_arrival_time_rolls_over_midnight(self):
        result = EtaCalculator.estimate(point(0, 0), point(0, 0.5), datetime(2030, 1, 15, 23, 30))
        self.assertTrue(result['minutes'] > 30)
        self.assertLess(result['arrival_time'], '23:30')

    def test_very_close_means_arriving(self):
        result = EtaCalculator.estimate(point(27.7, 85.3), point(27.70020, 85.3), NOW)      # about 22 m
        self.assertEqual((result['arriving'], result['minutes']), (True, 0))
        self.assertEqual(EtaCalculator.estimate(point(1, 1), point(1, 1), NOW)['minutes'], 0)

    def test_just_outside_arriving_is_at_least_one_minute(self):
        result = EtaCalculator.estimate(point(27.7, 85.3), point(27.7007, 85.3), NOW)       # about 78 m
        self.assertEqual((result['arriving'], result['minutes']), (False, 1))

    def test_missing_or_bad_points_give_none(self):
        for provider, destination in ((None, point(1, 1)), (point(1, 1), None), ({}, point(1, 1)),
                                      (point(None, 1), point(1, 1)), (point('x', 1), point(1, 1)),
                                      (point(float('nan'), 1), point(1, 1)), (point(1, float('inf')), point(1, 1))):
            self.assertIsNone(EtaCalculator.estimate(provider, destination, NOW))

    def test_eta_shrinks_as_the_provider_gets_closer(self):
        destination = point(27.7, 85.3)
        minutes = [EtaCalculator.estimate(point(27.7 + step * 0.01, 85.3), destination, NOW)['minutes']
                   for step in (8, 4, 2, 1, 0)]
        self.assertEqual(minutes, sorted(minutes, reverse=True))
        self.assertEqual(minutes[-1], 0)

    def test_accepts_decimal_values_from_mysql(self):
        from decimal import Decimal
        result = EtaCalculator.estimate(point(Decimal('27.700000'), Decimal('85.300000')),
                                        point(Decimal('27.720000'), Decimal('85.330000')), NOW)
        self.assertEqual(result['distance_km'], 3.7)


class SnapshotEtaTests(Base):
    def setUp(self):
        super().setUp()
        self.model.start_for_provider(1, 8, NOW)

    def feed(self, lat, lng, seconds):
        self.model.record_for_provider(1, 8, lat, lng, NOW + timedelta(seconds=seconds))
        return self.model.snapshot_for_customer(1, 2, NOW + timedelta(seconds=seconds))

    def test_eta_needs_both_position_and_destination(self):
        self.assertIsNone(self.feed(27.7, 85.3, 3)['eta'])                    # no destination yet
        self.model.set_destination(1, 27.72, 85.33, NOW)
        self.assertIsNotNone(self.model.snapshot_for_customer(1, 2, NOW + timedelta(seconds=4))['eta'])

    def test_no_eta_without_a_position(self):
        self.model.set_destination(1, 27.72, 85.33, NOW)
        self.assertIsNone(self.model.snapshot_for_customer(1, 2, NOW)['eta'])

    def test_eta_updates_with_every_new_position(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        far = self.feed(27.8, 85.3, 3)['eta']['minutes']
        near = self.feed(27.71, 85.3, 6)['eta']['minutes']
        arrived_at_door = self.feed(27.70036, 85.3, 9)['eta']       # about 40 m, still travelling
        self.assertGreater(far, near)
        self.assertTrue(arrived_at_door['arriving'])

    def test_no_eta_once_tracking_has_ended(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.feed(27.8, 85.3, 3)
        self.model.arrive(1, NOW)
        self.assertIsNone(self.model.snapshot_for_customer(1, 2, NOW)['eta'])

    def test_no_eta_for_a_cancelled_booking(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.feed(27.8, 85.3, 3)
        self.db.con.execute("UPDATE bookings SET status='cancelled' WHERE id=1")
        self.assertIsNone(self.model.snapshot_for_customer(1, 2, NOW)['eta'])

    def test_the_other_customer_gets_nothing(self):
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.assertIsNone(self.model.snapshot_for_customer(1, 5, NOW))


class RouteTests(Base):
    def setUp(self):
        super().setUp()
        from app import create_app
        from app.models.user import UserModel
        self.db.con.execute('UPDATE bookings SET service_date=? WHERE id=1', (date.today().isoformat(),))
        patcher = patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active'))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='token')

    def test_json_feed_carries_the_eta(self):
        self.model.start_for_provider(1, 8)
        self.model.record_for_provider(1, 8, 27.7, 85.3)
        self.client.post('/my-bookings/1/destination', data=dict(csrf='token', latitude='27.72', longitude='85.33'))
        data = self.client.get('/my-bookings/1/tracking').get_json()
        self.assertEqual(set(data['eta']), {'distance_km', 'minutes', 'arrival_time', 'arriving'})
        self.assertEqual(data['eta']['distance_km'], 3.7)

    def test_feed_has_null_eta_without_destination(self):
        self.model.start_for_provider(1, 8)
        self.model.record_for_provider(1, 8, 27.7, 85.3)
        self.assertIsNone(self.client.get('/my-bookings/1/tracking').get_json()['eta'])

    def test_page_has_eta_line_and_texts_in_both_languages(self):
        item = dict(booking_record('confirmed'), id=1)
        with patch.object(BookingModel, 'get_for_customer', return_value=item):
            html = self.client.get('/my-bookings/1/track').get_data(as_text=True)
            self.client.set_cookie('lsf_language', 'ne')
            nepali = self.client.get('/my-bookings/1/track').get_data(as_text=True)
        for part in ('data-track-eta', 'data-msg-eta="Estimated arrival:"', 'data-msg-km-away="km away"',
                     'Set your destination to see the estimated arrival time.'):
            self.assertIn(part, html)
        self.assertIn('data-msg-eta="अनुमानित आगमन:"', nepali)
        self.assertIn('data-msg-km-away="कि.मि. टाढा"', nepali)

    def test_script_formats_the_eta(self):
        text = (STATIC / 'tracking_map.js').read_text(encoding='utf-8')
        for part in ('etaText', 'data.eta', 'msgEta', 'msgKmAway', 'msgArriving', 'msgSetDestination'):
            self.assertIn(part, text)


class TranslationTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Estimated arrival:', 'min', 'h', 'km away', 'around', 'Your provider is arriving now.',
                     'Set your destination to see the estimated arrival time.'):
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
