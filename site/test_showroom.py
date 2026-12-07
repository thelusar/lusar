"""The temporary storefront must never access order storage or acknowledge writes."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import serve
import showroom
import staging
from catalog_runtime import CatalogService


class ShowroomTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.catalog = CatalogService(Path(self.tmp.name) / 'catalog')
        self.catalog.last_success = 'test-fixture'
        self.handler = showroom.handler(staging.StagingHandler)
        self.handler.staging_auth = b'Basic private-preview'
        self.server = serve.ThreadingHTTPServer(('127.0.0.1', 0), self.handler)
        self.server.catalog_service = self.catalog
        self.server.public_origin = 'http://127.0.0.1:' + str(self.server.server_port)
        self.database = patch('order_storage.connect', side_effect=AssertionError('Unexpected database access'))
        self.database.start()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.database.stop()
        self.catalog.close()
        self.tmp.cleanup()

    def request(self, path, method='GET', headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        conn.request(method, path, body=b'{}' if method == 'POST' else None, headers=headers or {})
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        conn.close()
        return result

    def test_public_pages_catalog_and_head(self):
        for path in ['/', '/catalog', '/cart', '/contacts', '/showroom']:
            with self.subTest(path=path):
                status, headers, body = self.request(path)
                self.assertEqual(status, 200)
                self.assertIn(b'/showroom.js', body)
                self.assertIn(b'tel:+37498300990', body)
                self.assertNotIn(b'src="/account-session.js', body)
                self.assertNotIn(b'id="first-order-promo"', body)
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertEqual(self.request(path, 'HEAD')[2], b'')
        status, _, body = self.request('/api/catalog')
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)['products'])

    def test_disabled_routes_and_write_rejection(self):
        for path in ['/checkout', '/checkout/received', '/account', '/auth/start', '/manager/orders', '/ai', '/order-status', '/account/index.html', '/%61ccount/', '/foo/../checkout']:
            with self.subTest(path=path):
                status, headers, _ = self.request(path)
                self.assertEqual(status, 302)
                self.assertEqual(headers['Location'], '/showroom')
        for path in ['/api/orders', '/api/account/state', '/api/ai', '/api/order-status', '/manager/orders/status', '/api/telegram/webhook']:
            self.assertEqual(self.request(path, 'POST')[0], 503)
        self.assertEqual(self.request('/api/account/me')[0], 503)
        self.assertFalse(json.loads(self.request('/api/ai')[2])['available'])

    def test_preview_auth_and_catalog_readiness(self):
        self.assertEqual(self.request('/', headers={'Host':'private.example'})[0], 401)
        state = json.loads(self.request('/healthz')[2])
        self.assertEqual(state['mode'], 'showroom')
        self.assertEqual(state['storage'], 'disabled')
        self.catalog.last_success = None
        self.assertEqual(self.request('/healthz')[0], 503)
        self.assertEqual(self.request('/catalog')[0], 503)

    def test_startup_skips_database_and_workers(self):
        with patch.dict('os.environ', {'LUSAR_STAGING_PASSWORD':'x'*30}), patch('staging.public_origin', return_value='https://lusar.am'), patch('staging.showroom.enabled', return_value=True), patch('staging.order_storage.initialize') as db, patch('staging.ai_limits.configure') as limits, patch('staging.ai_telegram.start_bot') as bot, patch('staging.notify_orders.sender_from_environment') as notifications, patch('staging.CatalogService') as catalog, patch('staging.serve.ThreadingHTTPServer'):
            staging.main()
            db.assert_not_called()
            limits.assert_not_called()
            bot.assert_not_called()
            notifications.assert_not_called()
            catalog.return_value.refresh.assert_called_once()


if __name__ == '__main__':
    unittest.main()
