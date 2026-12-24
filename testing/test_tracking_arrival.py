"""US 8.2 Part 6. Test arrival: the provider's button and automatic arrival near the destination."""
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
DEST = (27.7, 85.3)


class ButtonTests(Base):
    def setUp(self):
        super().setUp()
        self.model.start_for_provider(1, 8, NOW)

    def test_arrive_ends_tracking_and_clears_the_position(self):
        self.model.record_for_provider(1, 8, 27.8, 85.3, NOW + timedelta(seconds=3))
        self.assertEqual(self.model.arrive_for_provider(1, 8, NOW + timedelta(seconds=9)), 'arrived')
        row = self.model.get(1)
        self.assertEqual((row['status'], row['provider_lat'], row['ended_at']),
                         ('arrived', None, '2030-01-15 08:00:09'))

    def test_only_the_bookings_own_provider(self):
        self.assertEqual(self.model.arrive_for_provider(1, 9, NOW), 'missing')
        self.assertEqual(self.model.arrive_for_provider(99, 8, NOW), 'missing')
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_not_started_is_missing(self):
        self.assertEqual(self.model.arrive_for_provider(2, 9, NOW), 'missing')

    def test_second_press_and_stopped_sessions(self):
        self.assertEqual(self.model.arrive_for_provider(1, 8, NOW), 'arrived')
        self.assertEqual(self.model.arrive_for_provider(1, 8, NOW), 'stopped')
        self.db.book(3)
        self.model.start_for_provider(3, 8, NOW)
        self.model.stop(3, NOW)
        self.assertEqual(self.model.arrive_for_provider(3, 8, NOW), 'stopped')
        self.assertEqual(self.model.get(3)['status'], 'stopped')

    def test_no_position_is_accepted_after_arrival(self):
        self.model.arrive_for_provider(1, 8, NOW)
        self.assertEqual(self.model.record_for_provider(1, 8, 27.8, 85.3, NOW + timedelta(seconds=9)), 'stopped')

    def test_customer_sees_arrived(self):
        self.model.arrive_for_provider(1, 8, NOW)
        snap = self.model.snapshot_for_customer(1, 2, NOW)
        self.assertEqual((snap['status'], snap['latitude'], snap['eta']), ('arrived', None, None))


class AutomaticArrivalTests(Base):
    def setUp(self):
        super().setUp()
        self.model.start_for_provider(1, 8, NOW)

    def send(self, lat, lng, seconds):
        return self.model.record_for_provider(1, 8, lat, lng, NOW + timedelta(seconds=seconds))

    def test_arrives_when_within_30_metres(self):
        self.model.set_destination(1, *DEST, NOW)
        self.assertEqual(self.send(27.7 + 0.0002, 85.3, 3), 'arrived')           # about 22 m
        row = self.model.get(1)
        self.assertEqual((row['status'], row['provider_lat'], row['location_updated_at']), ('arrived', None, None))
        self.assertEqual(row['ended_at'], '2030-01-15 08:00:03')

    def test_does_not_arrive_when_still_away(self):
        self.model.set_destination(1, *DEST, NOW)
        self.assertEqual(self.send(27.7 + 0.0005, 85.3, 3), 'saved')              # about 56 m
        self.assertEqual(self.send(27.7 + 0.0004, 85.3, 6), 'saved')              # about 44 m
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_never_arrives_without_a_destination(self):
        self.assertEqual(self.send(*DEST, 3), 'saved')
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_radius_is_smaller_than_the_arriving_message_distance(self):
        self.assertLess(TrackingModel.ARRIVAL_RADIUS_KM, EtaCalculator.ARRIVING_KM)

    def test_destination_belongs_to_the_same_booking(self):
        self.db.book(3)
        self.model.start_for_provider(3, 8, NOW)
        self.model.set_destination(3, *DEST, NOW)                                  # only booking 3 has a pin
        self.assertEqual(self.send(*DEST, 3), 'saved')                             # booking 1 unaffected
        self.assertEqual(self.model.get(3)['status'], 'travelling')

    def test_arrival_and_position_save_are_one_transaction(self):
        self.model.set_destination(1, *DEST, NOW)
        real = self.db.execute

        def failing(sql, args=()):
            if sql.startswith('UPDATE booking_tracking SET status'):
                raise RuntimeError('boom')
            return real(sql, args)
        with patch.object(self.db, 'execute', side_effect=failing):
            with self.assertRaises(RuntimeError):
                self.send(27.7 + 0.0001, 85.3, 3)
        self.assertEqual(self.model.get(1)['status'], 'travelling')


class RouteTests(Base):
    def setUp(self):
        super().setUp()
        from app import create_app
        from app.models.user import UserModel
        self.db.con.execute('UPDATE bookings SET service_date=? WHERE id=1', (date.today().isoformat(),))
        self.model.start_for_provider(1, 8)
        self.db.con.execute("UPDATE booking_tracking SET location_updated_at='2000-01-01 00:00:00'")
        patcher = patch.object(UserModel, 'get_by_id', return_value=dict(id=8, role='provider', status='active'))
        self.user = patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=8, role='provider', csrf='token')

    def arrive(self, booking_id=1, **fields):
        return self.client.post(f'/provider/requests/{booking_id}/arrived', data=dict(dict(csrf='token'), **fields))

    def flash(self):
        with self.client.session_transaction() as session:
            return session['_flashes'][-1][1]

    def test_button_post(self):
        self.assertEqual(self.arrive().status_code, 302)
        self.assertEqual(self.model.get(1)['status'], 'arrived')
        self.assertEqual(self.flash(), 'You have arrived. Tracking has stopped.')
        self.arrive()
        self.assertEqual(self.flash(), 'Tracking is not active for this booking.')

    def test_refusals(self):
        self.assertEqual(self.arrive(99).status_code, 404)
        self.assertEqual(self.arrive(2).status_code, 404)
        self.assertEqual(self.arrive(csrf='bad').status_code, 400)
        self.assertEqual(self.client.get('/provider/requests/1/arrived').status_code, 405)
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_customer_cannot_use_it(self):
        self.user.return_value = dict(id=2, role='user', status='active')
        self.assertEqual(self.arrive().status_code, 302)
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_location_post_near_destination_reports_arrival(self):
        self.model.set_destination(1, *DEST)
        result = self.client.post('/provider/requests/1/location',
                                  data=dict(csrf='token', latitude='27.7001', longitude='85.3'))
        self.assertEqual((result.status_code, result.get_json()), (200, {'ok': True, 'arrived': True}))
        self.assertEqual(self.model.get(1)['status'], 'arrived')
        again = self.client.post('/provider/requests/1/location',
                                 data=dict(csrf='token', latitude='27.7001', longitude='85.3'))
        self.assertEqual(again.status_code, 409)

    def test_page_shows_button_only_while_travelling(self):
        items = [dict(booking_record('confirmed'), id=1, service_date=date.today())]
        with patch.object(BookingModel, 'incoming', return_value=items):
            html = self.client.get('/provider/requests').get_data(as_text=True)
            self.assertEqual(html.count('data-arrive-form'), 1)
            self.assertIn('action="/provider/requests/1/arrived"', html)
            self.assertIn('data-confirm="Are you sure you have arrived? Tracking will stop."', html)
            self.assertIn('data-msg-arrived="You have arrived. Tracking has stopped."', html)
            self.arrive()
            html = self.client.get('/provider/requests').get_data(as_text=True)
        self.assertNotIn('data-arrive-form', html)
        self.assertIn('Arrived', html)

    def test_customer_page_stops_after_arrival(self):
        from app.models.user import UserModel
        self.arrive()
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=2, role='user', status='active')):
            with self.client.session_transaction() as session:
                session.update(user_id=2, role='user')
            data = self.client.get('/my-bookings/1/tracking').get_json()
        self.assertEqual((data['status'], data['latitude'], data['eta']), ('arrived', None, None))


class ScriptAndTextTests(unittest.TestCase):
    def test_script_handles_arrival_and_confirmation(self):
        text = (STATIC / 'tracking.js').read_text(encoding='utf-8')
        for part in ('data.arrived', 'msgArrived', 'form[data-confirm]', 'window.confirm', 'data-arrive-form'):
            self.assertIn(part, text)

    def test_every_new_text_is_translated(self):
        for text in ("I've arrived", 'Are you sure you have arrived? Tracking will stop.',
                     'You have arrived. Tracking has stopped.', 'Tracking is not active for this booking.'):
            self.assertNotEqual(LanguageCatalog.translate('ne', text), text, text)
            self.assertNotEqual(LanguageCatalog.system_message('ne', text), text, text)


if __name__ == '__main__':
    unittest.main()
