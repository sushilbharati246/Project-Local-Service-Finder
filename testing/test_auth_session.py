"""Persistent-login regression tests; database calls are mocked."""
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash

from app import create_app
from config import Config


class PersistentLoginTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.user = {'id': 2, 'role': 'user', 'status': 'active',
                     'full_name': 'Test Customer',
                     'password_hash': generate_password_hash('test-password')}
        self.email = patch('app.models.user.UserModel.get_by_email', return_value=self.user)
        self.lookup = patch('app.models.user.UserModel.get_by_id', return_value=self.user)
        self.email.start()
        self.lookup.start()
        self.addCleanup(self.email.stop)
        self.addCleanup(self.lookup.stop)

    def sign_in(self):
        return self.client.post('/login', data={'email': 'user@example.com',
                                                'password': 'test-password'})

    def test_login_cookie_persists_and_home_redirects(self):
        result = self.sign_in()
        self.assertTrue(result.location.endswith('/home'))
        cookie = self.client.get_cookie(self.app.config['SESSION_COOKIE_NAME'])
        self.assertIsNotNone(cookie.expires)
        self.assertTrue(cookie.http_only)
        with self.client.session_transaction() as session:
            self.assertTrue(session.permanent)
        self.assertEqual(self.client.get('/home').status_code, 200)
        self.assertTrue(self.client.get('/login').location.endswith('/home'))
        self.assertEqual(self.client.get('/', follow_redirects=True).status_code, 200)

    def test_saved_cookie_works_with_restarted_app(self):
        self.sign_in()
        cookie = self.client.get_cookie(self.app.config['SESSION_COOKIE_NAME'])
        new_app = create_app({'TESTING': True, 'SECRET_KEY': self.app.secret_key})
        browser = new_app.test_client()
        browser.set_cookie(cookie.key, cookie.value)
        self.assertEqual(browser.get('/home').status_code, 200)

    def test_logout_clears_authenticated_session(self):
        self.sign_in()
        self.client.get('/logout')
        self.assertTrue(self.client.get('/home').location.endswith('/login'))
        self.assertEqual(self.client.get('/login').status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn('user_id', session)

    def test_role_specific_redirects(self):
        for role, endpoint in [('admin', '/admin'), ('provider', '/provider/requests')]:
            self.user['role'] = role
            self.client.get('/logout')
            self.assertIn(endpoint, self.sign_in().location)
            self.assertIn(endpoint, self.client.get('/login').location)

    def test_suspension_invalidates_session(self):
        self.sign_in()
        self.user['status'] = 'suspended'
        self.assertTrue(self.client.get('/home').location.endswith('/login'))
        with self.client.session_transaction() as session:
            self.assertNotIn('user_id', session)

    def test_secret_key_saved_between_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Config.load_secret_key(directory)
            second = Config.load_secret_key(directory)
            self.assertEqual(first, second)
            self.assertEqual(len(first), 64)


if __name__ == '__main__':
    unittest.main()
