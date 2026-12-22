"""Run locally: python -m unittest test_language test_auth_session -v.
No MySQL server is needed for these mocked authentication tests.
"""
import re
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from app import create_app
from app.models.language import LanguageCatalog


class LanguageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'language-test-only',
                               'UPLOAD_FOLDER': directory.name})
        self.client = self.app.test_client()

    def select_language(self, language):
        response = self.client.get('/settings/language')
        csrf = re.search(r'name="csrf" value="([^"]+)"', response.get_data(as_text=True)).group(1)
        return self.client.post('/settings/language', data={'csrf': csrf, 'language': language},
                                follow_redirects=True)

    def test_switch_both_ways(self):
        self.assertIn('<html lang="en">', self.client.get('/login').get_data(as_text=True))
        self.assertIn('सेटिङहरू', self.select_language('ne').get_data(as_text=True))
        self.assertIn('लगइन गर्नुहोस्', self.client.get('/login').get_data(as_text=True))
        cookie = self.client.get_cookie(LanguageCatalog.COOKIE_NAME)
        self.assertIsNotNone(cookie.expires)  # Part 3: persistent preference.
        self.assertTrue(cookie.http_only)
        self.assertIn('<html lang="en">', self.select_language('en').get_data(as_text=True))

    def test_language_survives_new_browser_session(self):
        self.select_language('ne')
        saved = self.client.get_cookie(LanguageCatalog.COOKIE_NAME)
        self.assertEqual(saved.max_age, 365 * 24 * 60 * 60)
        # Simulate restoring persistent cookies after a browser/server restart.
        restarted = create_app({'TESTING': True, 'SECRET_KEY': self.app.secret_key})
        browser = restarted.test_client()
        browser.set_cookie(saved.key, saved.value)
        self.assertIn('<html lang="ne">', browser.get('/login').get_data(as_text=True))
        self.assertEqual(browser.get('/login').headers['Content-Language'], 'ne')

    def test_invalid_cookie_falls_back_to_english(self):
        self.client.set_cookie(LanguageCatalog.COOKIE_NAME, 'unsupported')
        self.assertIn('<html lang="en">', self.client.get('/login').get_data(as_text=True))

    def test_invalid_language_and_csrf(self):
        self.assertEqual(self.client.post('/settings/language', data={'language': 'ne'}).status_code, 400)
        self.assertEqual(self.select_language('unsupported').status_code, 400)
        self.assertIsNone(self.client.get_cookie(LanguageCatalog.COOKIE_NAME))

    def test_login_survives_language_switch(self):
        user = {'id': 7, 'role': 'user', 'status': 'active', 'full_name': 'Sample User',
                'password_hash': generate_password_hash('test-only')}
        with patch('app.models.user.UserModel.get_by_email', return_value=user), \
             patch('app.models.user.UserModel.get_by_id', return_value=user):
            self.client.post('/login', data={'email': 'test@example.com', 'password': 'test-only'})
            self.select_language('ne')
            self.assertIn('स्वागत छ', self.client.get('/home').get_data(as_text=True))
            with self.client.session_transaction() as session:
                self.assertEqual(session['user_id'], 7)
                self.assertTrue(session.permanent)
            self.client.get('/logout')
            self.assertIn('लगइन गर्नुहोस्', self.client.get('/login').get_data(as_text=True))
            self.assertEqual(self.client.get('/home').status_code, 302)

    def test_message_data_preserved(self):
        self.assertIn('Sample User', LanguageCatalog.system_message('ne', 'Sample User was approved and notified.'))
        self.assertEqual(LanguageCatalog.system_message('ne', 'Customer-authored text'), 'Customer-authored text')


if __name__ == '__main__':
    unittest.main()
