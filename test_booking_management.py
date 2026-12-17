"""US 5.3 Part 1 regression tests. No live MySQL required."""
import unittest
from unittest.mock import Mock, patch

from app import create_app
from app.models.booking import BookingModel


class BookingManagementTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.lookup = patch('app.controllers.auth_controller.UserModel.get_by_id').start()
        self.addCleanup(patch.stopall)

    def login(self, role='user', uid=2, status='active'):
        self.lookup.return_value = {'id': uid, 'role': role, 'status': status}
        with self.client.session_transaction() as session:
            session.update(user_id=uid, role=role)

    @staticmethod
    def record(status='pending'):
        return {
            'id': 11, 'customer_id': 2, 'provider_id': 3,
            'reference': 'LSF-TEST-11', 'provider_name': 'Example Provider',
            'service_name': 'Home cleaning', 'price': 1500,
            'service_date': '2030-01-01', 'service_time': '10:00:00',
            'address': 'Kathmandu', 'notes': 'Test booking', 'photo_name': None,
            'created_at': '2026-12-17', 'status': status,
            'decline_reason': 'Unavailable' if status == 'declined' else None,
        }

    def test_status_eligibility(self):
        for status in ('pending', 'confirmed'):
            self.assertTrue(BookingModel.has_manageable_status(status))
        for status in ('declined', 'cancelled', 'completed', None, 'unknown'):
            self.assertFalse(BookingModel.has_manageable_status(status))

    def test_owned_query_is_parameterized_and_read_only(self):
        db = Mock()
        db.query.return_value = self.record()
        with patch('app.models.base_model.get_db', return_value=db):
            self.assertEqual(BookingModel().get_for_customer(11, 2), self.record())
        sql, args = db.query.call_args.args
        self.assertIn('WHERE b.id=%s AND b.customer_id=%s', sql)
        self.assertEqual(args, (11, 2))
        self.assertTrue(db.query.call_args.kwargs['one'])
        db.execute.assert_not_called()

    def test_list_includes_management_link(self):
        self.login()
        with patch.object(BookingModel, 'for_customer', return_value=[self.record()]):
            page = self.client.get('/my-bookings')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'href="/my-bookings/11"', page.data)

    def test_eligible_bookings_display_details(self):
        self.login()
        for status in ('pending', 'confirmed'):
            with self.subTest(status=status):
                with patch.object(BookingModel, 'get_for_customer', return_value=self.record(status)) as query:
                    page = self.client.get('/my-bookings/11?customer_id=999')
                self.assertEqual(page.status_code, 200)
                self.assertIn(b'LSF-TEST-11', page.data)
                self.assertIn(b'data-booking-eligibility="eligible"', page.data)
                self.assertIn(b'read-only booking review', page.data)
                query.assert_called_once_with(11, 2)

    def test_declined_bookings_are_read_only(self):
        self.login()
        with patch.object(BookingModel, 'get_for_customer', return_value=self.record('declined')):
            page = self.client.get('/my-bookings/11')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'data-booking-eligibility="ineligible"', page.data)
        self.assertIn(b'Unavailable', page.data)

    def test_missing_or_other_customer_booking_not_found(self):
        self.login(uid=99)
        with patch.object(BookingModel, 'get_for_customer', return_value=None) as query:
            page = self.client.get('/my-bookings/11')
        self.assertEqual(page.status_code, 404)
        query.assert_called_once_with(11, 99)

    def test_logged_out_and_non_customer_cannot_read(self):
        with patch.object(BookingModel, 'get_for_customer') as query:
            self.assertEqual(self.client.get('/my-bookings/11').status_code, 302)
            self.login(role='provider')
            self.assertEqual(self.client.get('/my-bookings/11').status_code, 302)
            self.login(role='admin')
            self.assertEqual(self.client.get('/my-bookings/11').status_code, 302)
            self.login(status='suspended')
            self.assertEqual(self.client.get('/my-bookings/11').status_code, 302)
            query.assert_not_called()

    def test_post_cannot_change_booking(self):
        self.login()
        with patch.object(BookingModel, 'get_for_customer') as query:
            self.assertEqual(self.client.post('/my-bookings/11', data={'status': 'cancelled'}).status_code, 405)
            query.assert_not_called()

    def test_nepali_details(self):
        self.login()
        self.client.set_cookie('lsf_language', 'ne')
        with patch.object(BookingModel, 'get_for_customer', return_value=self.record()):
            page = self.client.get('/my-bookings/11')
        self.assertEqual(page.status_code, 200)
        self.assertIn('बुकिङ व्यवस्थापन', page.get_data(as_text=True))
        self.assertIn('योग्य बुकिङ स्थिति', page.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
