"""Part 3 regression checks. No live MySQL required; query calls are mocked."""
import re
import unittest
from unittest.mock import Mock, patch
from app import create_app
from app.models.booking import BookingModel
from app.models.static_assets import StaticAssets


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()

    def test_versioned_assets_and_private_html(self):
        page = self.client.get('/login')
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        urls = re.findall(r'(?:href|src)="(/static/[^" ]+\?v=[a-f0-9]{16})"', page.get_data(as_text=True))
        self.assertEqual(len(urls), 4)
        for url in urls:
            asset = self.client.get(url)
            self.assertEqual(asset.status_code, 200)
            self.assertIn('max-age=31536000', asset.headers['Cache-Control'])
            self.assertIn('private', asset.headers['Cache-Control'])
            cached = self.client.get(url, headers={'If-None-Match': asset.headers['ETag']})
            self.assertEqual(cached.status_code, 304)
        self.assertNotIn('immutable', self.client.get('/static/style.css?v=bad').headers.get('Cache-Control', ''))

    def test_authenticated_asset_caching_does_not_cache_html(self):
        with self.client.session_transaction() as session:
            session['user_id'] = 7
            session['role'] = 'user'
            session.permanent = True
        version = StaticAssets(self.app.static_folder).version('style.css')
        asset = self.client.get('/static/style.css?v=' + version)
        self.assertIn('immutable', asset.headers['Cache-Control'])
        with patch('app.models.user.UserModel.get_by_id', return_value={'id': 7, 'role': 'user', 'status': 'active', 'full_name': 'Test'}):
            self.assertEqual(self.client.get('/home').headers['Cache-Control'], 'no-store')

    def test_polling_queries_only_select_needed_fields(self):
        model = BookingModel()
        db = Mock()
        with patch('app.models.base_model.get_db', return_value=db):
            model.customer_updates(7)
            sql, args = db.query.call_args.args
            self.assertIn('SELECT id, status, decline_reason', sql)
            self.assertEqual(args, (7,))
            model.provider_updates(8)
            sql, args = db.query.call_args.args
            self.assertIn('SELECT b.id, b.status, b.decline_reason', sql)
            self.assertIn('p.user_id=%s', sql)
            self.assertEqual(args, (8,))


if __name__ == '__main__':
    unittest.main()
