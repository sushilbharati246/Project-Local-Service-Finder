"""US 8.2 Part 8. Test the tracking alerts and the whole track-provider journey end to end."""
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from app.models.booking import BookingModel
from app.models.booking_inbox import BookingInbox
from app.models.language import LanguageCatalog
from app.models.notification_preferences import NotificationPreferences
from app.models.tracking import TrackingModel
from testing.test_tracking_map import Base

NOW = datetime(2030, 1, 15, 8, 0, 0)
DEST = (27.7, 85.3)
ON_THE_WAY = 'LSF-T-1: Your provider is on the way. Service: Cleaning'
ARRIVED = 'LSF-T-1: Your provider has arrived. Service: Cleaning'


class AlertTests(Base):
    def titles(self, user=2):
        return [(row['title'], row['message']) for row in self.db.alerts(user)]

    def test_start_alerts_the_customer_once(self):
        self.assertEqual(self.model.start_for_provider(1, 8, NOW), 'started')
        self.assertEqual(self.titles(), [('Provider on the way', ON_THE_WAY)])
        self.model.start_for_provider(1, 8, NOW)                                   # second press: no new alert
        self.assertEqual(len(self.titles()), 1)
        self.assertEqual(self.db.alerts(8), [])                                    # nothing for the provider

    def test_no_alert_when_the_start_is_refused(self):
        self.model.start_for_provider(1, 9, NOW)                                   # not their booking
        self.model.start_for_provider(1, 8, NOW + timedelta(days=1))               # wrong day
        self.assertEqual(self.db.alerts(), [])

    def test_button_arrival_alerts_once(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.arrive_for_provider(1, 8, NOW)
        self.model.arrive_for_provider(1, 8, NOW)
        self.assertEqual(self.titles()[1:], [('Provider arrived', ARRIVED)])

    def test_automatic_arrival_alerts_once(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.set_destination(1, *DEST, NOW)
        self.assertEqual(self.model.record_for_provider(1, 8, 27.7001, 85.3, NOW + timedelta(seconds=3)), 'arrived')
        self.assertEqual(self.model.record_for_provider(1, 8, 27.7001, 85.3, NOW + timedelta(seconds=9)), 'stopped')
        self.assertEqual([t for t, _ in self.titles()], ['Provider on the way', 'Provider arrived'])

    def test_normal_positions_send_no_alert(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.set_destination(1, *DEST, NOW)
        self.model.record_for_provider(1, 8, 27.8, 85.3, NOW + timedelta(seconds=3))
        self.assertEqual(len(self.titles()), 1)

    def test_cancellation_stop_sends_no_arrival_alert(self):
        self.model.start_for_provider(1, 8, NOW)
        self.model.end_for_cancellation(1, NOW)
        self.assertEqual([t for t, _ in self.titles()], ['Provider on the way'])

    def test_alert_and_start_roll_back_together(self):
        with patch.object(BookingInbox, 'notify_on_the_way', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                self.model.start_for_provider(1, 8, NOW)
        self.assertIsNone(self.model.get(1))                                        # no session without its alert

    def test_arrival_and_alert_roll_back_together(self):
        self.model.start_for_provider(1, 8, NOW)
        with patch.object(BookingInbox, 'notify_provider_arrived', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                self.model.arrive_for_provider(1, 8, NOW)
        self.assertEqual(self.model.get(1)['status'], 'travelling')

    def test_category_off_skips_the_alert_but_not_the_trip(self):
        self.db.con.execute("INSERT INTO notification_preferences VALUES (2, 'tracking', 0, 'x')")
        self.assertEqual(self.model.start_for_provider(1, 8, NOW), 'started')
        self.model.arrive_for_provider(1, 8, NOW)
        self.assertEqual(self.db.alerts(2), [])
        self.assertEqual(self.model.get(1)['status'], 'arrived')

    def test_other_categories_do_not_switch_tracking_off(self):
        self.db.con.execute("INSERT INTO notification_preferences VALUES (2, 'reminders', 0, 'x')")
        self.model.start_for_provider(1, 8, NOW)
        self.assertEqual(len(self.db.alerts(2)), 1)

    def test_long_service_name_is_shortened_to_fit(self):
        self.db.con.execute("UPDATE bookings SET service_name=? WHERE id=1", ('S' * 900,))
        self.model.start_for_provider(1, 8, NOW)
        message = self.db.alerts(2)[0]['message']
        self.assertLessEqual(len(message), 500)
        self.assertTrue(message.endswith('…'))
        self.assertTrue(message.startswith('LSF-T-1: Your provider is on the way.'))

    def test_titles_belong_to_the_tracking_category(self):
        for title in (BookingInbox.ON_THE_WAY, BookingInbox.PROVIDER_ARRIVED):
            self.assertEqual(NotificationPreferences.category_for(title), 'tracking')
            self.assertIn(title, BookingInbox._EVENTS['user'])
            self.assertNotIn(title, BookingInbox._EVENTS['provider'])
        self.assertIn('tracking', NotificationPreferences.CATEGORIES)
        self.assertIn('tracking', NotificationPreferences.INFO)


class Journey(Base):
    """The whole feature through the real web routes, one person after the other."""

    def setUp(self):
        super().setUp()
        from app import create_app
        from app.models.user import UserModel
        self.today = date.today()
        self.db.con.execute('UPDATE bookings SET service_date=? WHERE id=1', (self.today.isoformat(),))
        users = {2: dict(id=2, role='user', status='active'), 8: dict(id=8, role='provider', status='active')}
        patcher = patch.object(UserModel, 'get_by_id', side_effect=lambda uid: users[uid])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()

    def sign_in(self, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_id=user_id, role='user' if user_id == 2 else 'provider', csrf='token')

    def post(self, url, **data):
        return self.client.post(url, data=dict(csrf='token', **data))

    def feed(self):
        self.sign_in(2)
        return self.client.get('/my-bookings/1/tracking').get_json()

    def clear_rate_limit(self):
        self.db.con.execute("UPDATE booking_tracking SET location_updated_at='2000-01-01 00:00:00' "
                            "WHERE provider_lat IS NOT NULL")


class JourneyTests(Journey):
    def test_full_trip(self):
        # 1. Before the provider starts: nothing to see, no position.
        self.assertEqual(self.feed()['status'], 'not_started')
        # 2. The customer drops a destination pin.
        self.assertEqual(self.post('/my-bookings/1/destination', latitude='27.7', longitude='85.3').status_code, 200)
        # 3. The provider starts travelling.
        self.sign_in(8)
        self.assertEqual(self.post('/provider/requests/1/start-travel').status_code, 302)
        feed = self.feed()
        self.assertEqual((feed['status'], feed['latitude'], feed['eta']), ('travelling', None, None))
        # 4. The provider's browser sends positions; the customer sees them and an ETA that shrinks.
        etas = []
        for lat in ('27.80', '27.75', '27.71'):
            self.sign_in(8)
            self.clear_rate_limit()
            self.assertEqual(self.post('/provider/requests/1/location', latitude=lat, longitude='85.3').get_json(),
                             {'ok': True, 'arrived': False})
            feed = self.feed()
            self.assertEqual((feed['status'], feed['latitude']), ('travelling', float(lat)))
            etas.append(feed['eta']['minutes'])
        self.assertEqual(etas, sorted(etas, reverse=True))
        self.assertGreater(etas[0], etas[-1])
        # 5. The provider reaches the destination: tracking ends by itself and the position disappears.
        self.sign_in(8)
        self.clear_rate_limit()
        self.assertEqual(self.post('/provider/requests/1/location', latitude='27.7001', longitude='85.3').get_json(),
                         {'ok': True, 'arrived': True})
        feed = self.feed()
        self.assertEqual((feed['status'], feed['latitude'], feed['eta']), ('arrived', None, None))
        self.assertIsNone(self.model.get(1)['provider_lat'])
        # 6. Nothing more is accepted.
        self.sign_in(8)
        self.assertEqual(self.post('/provider/requests/1/location', latitude='27.7', longitude='85.3').status_code, 409)
        self.assertEqual(self.post('/provider/requests/1/start-travel').status_code, 302)
        self.assertEqual(self.model.get(1)['status'], 'arrived')
        # 7. The customer got exactly two alerts, newest first on the notifications page.
        self.assertEqual([row['title'] for row in self.db.alerts(2)], ['Provider on the way', 'Provider arrived'])
        self.assertEqual(self.db.alerts(8), [])

    def test_customer_notifications_page_links_and_translates(self):
        self.sign_in(8)
        self.post('/provider/requests/1/start-travel')
        self.post('/provider/requests/1/arrived')
        self.sign_in(2)
        html = self.client.get('/notifications').get_data(as_text=True)
        self.assertIn('Provider on the way', html)
        self.assertIn('Provider arrived', html)
        self.assertIn('href="/my-bookings/1/track"', html)           # "on the way" opens the map
        self.assertIn('href="/my-bookings/1"', html)                 # "arrived" opens the booking
        self.sign_in(2)
        self.client.set_cookie('lsf_language', 'ne')
        nepali = self.client.get('/notifications').get_data(as_text=True)
        self.assertIn('सेवा प्रदायक बाटोमा', nepali)
        self.assertIn('तपाईंको सेवा प्रदायक आइपुग्नुभयो। सेवा: Cleaning', nepali)

    def test_cancel_while_travelling_ends_the_trip(self):
        self.sign_in(8)
        self.post('/provider/requests/1/start-travel')
        self.clear_rate_limit()
        self.post('/provider/requests/1/location', latitude='27.8', longitude='85.3')
        TrackingModel().end_for_cancellation(1)
        self.db.con.execute("UPDATE bookings SET status='cancelled' WHERE id=1")
        self.sign_in(8)
        self.assertEqual(self.post('/provider/requests/1/location', latitude='27.8', longitude='85.3').status_code, 409)
        feed = self.feed()
        self.assertEqual((feed['status'], feed['latitude']), ('stopped', None))

    def test_another_customer_and_another_provider_see_and_change_nothing(self):
        self.sign_in(8)
        self.post('/provider/requests/1/start-travel')
        from app.models.user import UserModel
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=5, role='user', status='active')):
            self.sign_in(5)
            self.assertEqual(self.client.get('/my-bookings/1/tracking').status_code, 404)
            self.assertEqual(self.post('/my-bookings/1/destination', latitude='1', longitude='1').status_code, 404)
        with patch.object(UserModel, 'get_by_id', return_value=dict(id=9, role='provider', status='active')):
            self.sign_in(9)
            self.assertEqual(self.post('/provider/requests/1/location', latitude='1', longitude='1').status_code, 404)
            self.assertEqual(self.post('/provider/requests/1/arrived').status_code, 404)
        self.assertEqual(self.model.get(1)['status'], 'travelling')


class TextTests(unittest.TestCase):
    def test_every_new_text_is_translated(self):
        for text in ('Provider on the way', 'Provider arrived', 'Provider tracking',
                     'When your provider starts travelling to you or arrives.',
                     'LSF-AB12: Your provider is on the way. Service: Plumbing',
                     'LSF-AB12: Your provider has arrived. Service: Plumbing'):
            self.assertNotEqual(LanguageCatalog.system_message('ne', text), text, text)
        self.assertNotEqual(LanguageCatalog.translate('ne', 'Provider tracking'), 'Provider tracking')


if __name__ == '__main__':
    unittest.main()
