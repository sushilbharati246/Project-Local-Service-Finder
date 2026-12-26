"""US 5.3 Part 8. Test both actions with the same booking and provider."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import Mock, patch

from app.models.base_model import Database
from app.models.booking import BookingModel
from app.models.cancellation_policy import CancellationPolicy
from app.models.rescheduling import ReschedulingModel
from app.models.user import UserModel
from testing.test_booking_cancellation import booking_record


from app.models.availability import AvailabilityModel
from app.models.schedule import Schedule


def setUpModule():
    # These tests cover other stories: give the provider no availability limits (US 1.4).
    patcher = patch.object(AvailabilityModel, 'schedule', return_value=Schedule({}, []))
    patcher.__enter__()  # not start(): patch.stopall() in other tests must not remove it
    unittest.addModuleCleanup(patcher.__exit__, None, None, None)


class BookingJourneyTests(unittest.TestCase):
    """Run both transaction methods, mocking just the connection and SQL results."""

    def setUp(self):
        self.db = Database.__new__(Database)
        self.connection = Mock()
        self.db._Database__connection = self.connection
        self.db.query = Mock()
        self.db.execute = Mock()
        target = patch('app.models.base_model.get_db', return_value=self.db)
        target.start()
        self.addCleanup(target.stop)
        self.original = booking_record('confirmed')
        self.new = datetime.combine(date.today() + timedelta(days=3), time(14, 30))
        self.moved = dict(self.original, service_date=self.new.date(), service_time=self.new.time())
        self.choice = dict(booking_id=11, customer_id=2, provider_id=3, status='confirmed',
                           current=CancellationPolicy.scheduled_start(self.original).isoformat(),
                           slot_id=44, proposed=self.new.isoformat())

    def test_move_blocks_old_cancellation_then_fresh_review_succeeds(self):
        self.db.query.side_effect = [
            {'user_id': 8}, self.original, {'starts_at': self.new}, None,
            self.moved, self.moved,
        ]
        self.assertEqual(ReschedulingModel().confirm(11, 2, self.choice), 'rescheduled')
        model = BookingModel()
        stale = model.cancel(11, 2, 'Changed plans', reviewed=self.choice)
        self.assertEqual(stale[0], 'invalid')
        self.assertEqual(self.db.execute.call_count, 5)
        fresh = dict(self.choice, current=self.new.isoformat())
        self.assertEqual(model.cancel(11, 2, 'Changed plans', reviewed=fresh), ('cancelled', None))
        notices = [call.args[1][:2] for call in self.db.execute.call_args_list
                   if 'INSERT INTO notifications' in call.args[0]]
        self.assertEqual(notices, [(8, 'Booking rescheduled'), (2, 'Booking rescheduled'),
                                   (8, 'Booking cancelled'), (2, 'Booking cancelled')])
        self.connection.rollback.assert_not_called()

    def test_cancel_blocks_old_reschedule(self):
        self.db.query.side_effect = [self.original, {'user_id': 8}, booking_record('cancelled')]
        self.assertEqual(BookingModel().cancel(11, 2, 'Busy', reviewed=self.choice)[0], 'cancelled')
        self.assertEqual(ReschedulingModel().confirm(11, 2, self.choice), 'changed')
        self.assertEqual(self.db.execute.call_count, 4)   # update, provider notice, customer receipt, stop tracking (US 8.2 Part 7)
        self.assertEqual(self.db.execute.call_args_list[-2].args[1][:2], (2, 'Booking cancelled'))   # last write: stop tracking

    def test_changed_status_provider_or_owner_requires_new_review(self):
        self.db.query.return_value = self.original
        for change in (dict(status='pending'), dict(provider_id=99), dict(customer_id=99),
                       dict(booking_id=99)):
            with self.subTest(change=change):
                result = BookingModel().cancel(11, 2, 'Busy', reviewed=dict(self.choice, **change))
                self.assertEqual(result[0], 'invalid')
        self.db.execute.assert_not_called()


class BookingJourneyRouteTests(unittest.TestCase):
    """Exercise Flask forms, redirects, locked reads and both notifications."""

    def setUp(self):
        from app import create_app
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='csrf-test')
        user = patch.object(UserModel, 'get_by_id', return_value={'id': 2, 'role': 'user', 'status': 'active'})
        user.start()
        self.addCleanup(user.stop)
        db = patch('app.models.base_model.get_db')
        self.db = db.start().return_value
        self.addCleanup(db.stop)
        self.url = '/my-bookings/11'
        self.original = booking_record('confirmed')

    def form(self, suffix, **fields):
        return self.client.post(self.url + suffix, data=dict(csrf='csrf-test', **fields))

    def test_reschedule_then_cancel_in_two_tabs(self):
        new = datetime.combine(date.today()+timedelta(days=3), time(14, 30))
        moved = dict(self.original, service_date=new.date(), service_time=new.time())
        slot = dict(id=44, starts_at=new)
        self.db.query.side_effect = [
            self.original, self.original, slot, {'user_id': 8}, self.original, slot, None,
            moved, moved, moved,
        ]
        def review():
            page = self.form('/cancellation-preview', reason='Busy')
            self.assertEqual(page.status_code, 200)
            with self.client.session_transaction() as session:
                token = session['cancellation_preview']['nonce']
            self.assertIn(token.encode(), page.data)
            return token

        old_token = review()
        self.assertEqual(self.form('/reschedule-preview', slot_id='44').status_code, 200)
        with self.client.session_transaction() as session:
            move_token = session['reschedule_preview']['nonce']
        self.assertEqual(self.form('/reschedule', confirm='yes', preview_token=move_token).status_code, 303)
        self.assertEqual(self.form('/cancel', confirm='yes', cancellation_token=old_token, reason='Busy').status_code, 303)
        self.assertEqual(self.db.execute.call_count, 5)
        self.assertEqual(self.form('/cancel', confirm='yes', cancellation_token=review(), reason='Busy').status_code, 303)
        self.assertEqual(self.db.execute.call_count, 9)
        self.assertEqual(self.db.execute.call_args_list[-2].args[1][:2], (2, 'Booking cancelled'))   # last write: stop tracking

    def test_list_and_poll_agree(self):
        records = [self.original, dict(self.original, id=12, status='pending'),
                   dict(self.original, id=13, status='declined'),
                   dict(self.original, id=14, status='cancelled'),
                   dict(self.original, id=15, service_date=date.today()-timedelta(days=1))]
        self.db.query.side_effect = [records, records, {'c': 0}]
        page = self.client.get('/my-bookings')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data.count(b'data-change-action hidden'), 6)
        self.assertEqual(page.data.count(b'data-change-action'), 10)
        self.assertIn(b'/my-bookings/11#cancel-booking', page.data)
        feed = self.client.get('/booking/updates').get_json()['bookings']
        self.assertEqual([item['can_change'] for item in feed], [True, True, False, False, False])


if __name__ == '__main__':
    unittest.main()
