"""US 5.3 Part 6. Flask route tests with mocked database lookups."""
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from app.models.booking import BookingModel
from app.models.reschedule_availability import RescheduleAvailabilityModel
from app.models.user import UserModel
from testing.test_booking_cancellation import booking_record


class ReschedulePreviewTests(unittest.TestCase):
    url = '/my-bookings/11/reschedule-preview'
    listing = '/my-bookings/11/reschedule-times'

    def setUp(self):
        from app import create_app
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'}).test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=2, role='user', csrf='test-token')
        self.record = booking_record('confirmed')
        self.slot = {'id': 44, 'starts_at': datetime.combine(date.today() + timedelta(days=2), time(14, 30))}
        self.user = self.mock_method(UserModel, 'get_by_id', {'id': 2, 'role': 'user', 'status': 'active'})
        self.owned = self.mock_method(BookingModel, 'get_for_customer', self.record)
        self.validate = self.mock_method(RescheduleAvailabilityModel, 'validate_slot', self.slot)
        self.available = self.mock_method(RescheduleAvailabilityModel, 'available_for_booking', [self.slot])
        db = patch('app.models.base_model.get_db')
        self.db = db.start()
        self.addCleanup(db.stop)

    def mock_method(self, model, name, result):
        target = patch.object(model, name, return_value=result)
        self.addCleanup(target.stop)
        return target.start()

    def tearDown(self):
        # Once these reads are mocked, preview must need no other DB access.
        self.db.assert_not_called()

    def preview(self, **fields):
        return self.client.post(self.url, data={'csrf': 'test-token', 'slot_id': '44', **fields})

    def test_shows_real_times_and_ignores_submitted_provider_and_date(self):
        page = self.preview(provider_id='88', customer_id='99', starts_at='1999-01-01 12:00')
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('Compare appointment times', html)
        self.assertIn(self.record['service_date'].isoformat() + 'T11:00', html)
        self.assertIn(self.slot['starts_at'].isoformat(timespec='minutes'), html)
        self.assertIn('Keep current appointment', html)
        self.assertIn('Choose another time', html)
        self.assertNotIn('1999-01-01', html)
        self.assertIn('action="/my-bookings/11/reschedule"', html)
        self.assertIn('name="preview_token"', html)
        self.assertIn('Confirm reschedule', html)
        self.assertNotIn('name="slot_id"', html)
        self.owned.assert_called_once_with(11, 2)
        self.validate.assert_called_once_with(self.record, 44)

    def test_pending_and_nepali(self):
        self.record['status'] = 'pending'
        self.client.set_cookie('lsf_language', 'ne')
        page = self.preview()
        self.assertEqual(page.status_code, 200)
        self.assertIn('प्रस्तावित समय', page.get_data(as_text=True))

    def test_stale_selection_gets_fresh_options(self):
        self.validate.return_value = None
        self.available.return_value = [dict(self.slot, id=45)]
        page = self.preview()
        self.assertEqual(page.status_code, 409)
        self.assertIn(b'That time is no longer available', page.data)
        self.assertNotIn(b'data-slot-id="44"', page.data)
        self.assertIn(b'data-slot-id="45"', page.data)
        self.available.assert_called_once_with(self.record)
        self.available.return_value = []
        page = self.preview()
        self.assertEqual(page.status_code, 409)
        self.assertIn(b'Check availability again', page.data)
        self.assertNotIn(b'name="slot_id"', page.data)

    def test_one_positive_mysql_id_required(self):
        for value in ([], ['44', '45'], '', '0', '-1', '4.4', '४४', '2147483648', '1' * 5000):
            with self.subTest(value=str(value)[:12]):
                self.assertEqual(self.preview(slot_id=value).status_code, 400)
        self.validate.assert_not_called()

    def test_token_required_before_access(self):
        for token in ('', 'wrong', 'अमान्य'):
            self.assertEqual(self.preview(csrf=token).status_code, 400)
        self.owned.assert_not_called()
        self.validate.assert_not_called()

    def test_ownership_and_status_rechecked(self):
        self.owned.return_value = None
        self.assertEqual(self.preview().status_code, 404)
        for record in (booking_record('declined'), booking_record('cancelled'),
                       dict(self.record, service_date=date.today() - timedelta(days=1))):
            self.owned.return_value = record
            self.assertEqual(self.preview().status_code, 403)
        self.validate.assert_not_called()
        self.available.assert_not_called()

    def test_method_and_role_limits(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.listing).status_code, 405)
        self.user.return_value = {'id': 8, 'role': 'provider', 'status': 'active'}
        self.assertEqual(self.preview().status_code, 302)
        self.owned.assert_not_called()


if __name__ == '__main__':
    unittest.main()
