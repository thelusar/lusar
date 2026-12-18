"""Verify customer isolation, signed OIDC, session/CSRF controls and discount rules using a local identity provider."""
import copy
import csv
import http.client
import io
import json
import os
import re
import secrets
import sys
import tempfile
import threading
import time
import unittest
import uuid
from unittest.mock import patch
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

# Optional, ignored local SDK installation; production installs requirements.txt.
if (Path(__file__).parent / '.local-deps').is_dir():
    sys.path.insert(0, str(Path(__file__).parent / '.local-deps'))
from joserfc import jwt
from joserfc.jwk import RSAKey, KeySet

import customer_accounts as accounts
import notify_orders
import order_files
import order_storage
import serve

DATA = json.loads(serve.CATALOG.read_text(encoding='utf-8-sig'))
PRODUCT = DATA['products'][0]


class Identity(accounts.Auth0):
    def __init__(self, config):
        super().__init__(config)
        self.key = RSAKey.generate_key(2048, parameters={'kid': 'local-test'})
        self.public = KeySet.import_key_set({'keys': [self.key.as_dict(private=False)]})
        self.user = 'alice'
        self.exchanges = 0

    def jwks(self, refresh=False):
        return self.public

    def token(self, nonce, **changes):
        claims = {'iss': self.config.issuer, 'aud': self.config.client_id, 'sub': self.user, 'nonce': nonce,
                  'iat': int(time.time()), 'exp': int(time.time()) + 120, 'email': self.user + '@example.test',
                  'name': self.user, 'email_verified': True}
        claims.update(changes)
        return jwt.encode({'alg': 'RS256', 'kid': 'local-test'}, claims, self.key)

    def exchange(self, code, nonce, verifier):
        self.exchanges += 1
        if len(verifier) != 43:
            raise ValueError('Missing PKCE verifier')
        return self.validate_token(self.token(nonce), nonce)


class Client:
    def __init__(self, server):
        self.server = server
        self.cookies = {}

    def request(self, path, data=None, csrf=None, origin=None, *, form=False, content_type=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=15)
        headers = {'Cookie': '; '.join(key + '=' + value for key, value in self.cookies.items())}
        if data is not None:
            headers['Content-Type'] = content_type or ('application/x-www-form-urlencoded' if form else 'application/json')
            headers['Origin'] = origin or self.server.customer_accounts.config.origin
            if csrf is not None:
                headers['X-Lusar-CSRF'] = csrf
        body = data if content_type else (urlencode(data, doseq=True) if form else json.dumps(data)) if data is not None else None
        connection.request('POST' if data is not None else 'GET', path, body, headers)
        response = connection.getresponse()
        raw = response.read()
        content = response.headers.get_content_type()
        if content in ('application/pdf', order_files.XLSX_TYPE):
            result = raw
        else:
            result = json.loads(raw) if raw and content == 'application/json' else raw.decode('utf-8')
        for key, value in response.getheaders():
            if key.lower() == 'set-cookie':
                for name, cookie in SimpleCookie(value).items():
                    if cookie['max-age'] == '0':
                        self.cookies.pop(name, None)
                    else:
                        self.cookies[name] = cookie.value
        status, headers = response.status, response.headers
        connection.close()
        return status, result, headers

    def login(self, user='alice', destination='/account'):
        self.server.customer_accounts.provider.user = user
        status, _, headers = self.request('/auth/start?' + urlencode({'return': destination}))
        assert status == 303
        parameters = parse_qs(urlsplit(headers['Location']).query)
        status, _, headers = self.request('/auth/callback?' + urlencode({'state': parameters['state'][0], 'code': 'local-code'}))
        assert status == 303 and headers['Location'] == destination
        return self.request('/api/account/me')[1]


class Quiet(serve.Handler):
    def log_message(self, *_):
        pass


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        previous = serve.DATABASE
        serve.DATABASE = Path(self.temp.name) / 'orders.sqlite'
        self.addCleanup(setattr, serve, 'DATABASE', previous)
        self.server = serve.ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.origin = 'http://127.0.0.1:' + str(self.server.server_port)
        config = accounts.Config('https://local-identity.example/', 'test-client', 'local-test-secret', self.origin)
        self.provider = Identity(config)
        self.server.customer_accounts = accounts.Service(serve.DATABASE, config, self.provider)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.client = Client(self.server)

    def order(self, quantity=1, mode='none', **changes):
        data = {'requestId': str(uuid.uuid4()), 'cart': {PRODUCT['id']: quantity}, 'displayedPrices': {PRODUCT['id']: PRODUCT['price']},
                'name': 'Test customer', 'phone': '+37400000000', 'email': 'alice@example.test', 'address': '', 'promo': '', 'discountMode': mode}
        data.update(changes)
        return data

    def submit(self, data, client=None):
        client = client or self.client
        me = client.request('/api/account/me')[1]
        return client.request('/api/orders', data, csrf=me.get('csrfToken'))

    def saved(self, number):
        with order_storage.connect(serve.DATABASE) as db:
            return json.loads(db.execute('SELECT payload FROM orders WHERE number = ?', (number,)).fetchone()[0])

    def test_verified_identity_and_hashed_session(self):
        me = self.client.login()
        self.assertTrue(me['authenticated'])
        self.assertEqual(me['profile']['email'], 'alice@example.test')
        token = self.client.cookies[self.server.customer_accounts.cookie_name]
        with order_storage.connect(serve.DATABASE) as db:
            stored = db.execute('SELECT token_hash FROM customer_sessions').fetchone()[0]
        self.assertEqual(stored, accounts.digest(token))
        self.assertNotEqual(stored, token)
        cookie = accounts.Service(serve.DATABASE, accounts.Config('https://id.example/', 'x', 'y', 'https://lusar.am')).cookie('__Host-lusar_session', token, 600)
        for part in ['Secure', 'HttpOnly', 'SameSite=Lax', 'Path=/']:
            self.assertIn(part, cookie)

    def test_reject_wrong_signatures_claims_and_unverified_email(self):
        for change in [{'iss': 'https://attacker.example/'}, {'aud': 'other-client'}, {'exp': int(time.time()) - 120},
                       {'iat': int(time.time()) + 120}, {'nonce': 'other'}, {'email_verified': False}, {'azp': 'other-client'}]:
            with self.assertRaises(Exception):
                self.provider.validate_token(self.provider.token('nonce', **change), 'nonce')
        other = RSAKey.generate_key(2048, parameters={'kid': 'local-test'})
        invalid = jwt.encode({'alg': 'RS256', 'kid': 'local-test'}, {'nonce': 'nonce'}, other)
        with self.assertRaises(Exception):
            self.provider.validate_token(invalid, 'nonce')

    def test_login_state_is_browser_bound_and_one_use(self):
        _, _, headers = self.client.request('/auth/start?return=https://attacker.example')
        params = parse_qs(urlsplit(headers['Location']).query)
        self.assertEqual(params['code_challenge_method'], ['S256'])
        outsider = Client(self.server)
        callback = '/auth/callback?' + urlencode({'state': params['state'][0], 'code': 'test'})
        self.assertIn('auth_error=failed', outsider.request(callback)[2]['Location'])
        self.assertEqual(self.provider.exchanges, 0)
        self.assertEqual(self.client.request(callback)[2]['Location'], '/account')
        self.assertIn('auth_error=failed', self.client.request(callback)[2]['Location'])
        self.assertEqual(self.provider.exchanges, 1)

    def test_csrf_logout_and_expiry(self):
        me = self.client.login()
        update = {'name': 'Changed', 'phone': ''}
        self.assertEqual(self.client.request('/api/account/profile', update)[0], 403)
        self.assertEqual(self.client.request('/api/account/profile', update, csrf=me['csrfToken'], origin='https://attacker.example')[0], 403)
        self.assertEqual(self.client.request('/api/account/profile', update, csrf=me['csrfToken'])[0], 200)
        self.assertEqual(self.client.request('/api/account/logout', {}, csrf=me['csrfToken'])[0], 200)
        self.assertFalse(self.client.request('/api/account/me')[1]['authenticated'])
        self.assertEqual(self.client.request('/api/orders', self.order(), csrf=me['csrfToken'])[0], 401)
        self.client.login()
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute('UPDATE customer_sessions SET expires = 0')
        self.assertFalse(self.client.request('/api/account/me')[1]['authenticated'])

    def test_unconfigured_provider_and_recovery_options(self):
        _, _, headers = self.client.request('/auth/start?screen=recovery&lang=hy')
        parameters = parse_qs(urlsplit(headers['Location']).query)
        self.assertEqual(parameters['prompt'], ['login'])
        self.assertEqual(parameters['ui_locales'], ['hy'])
        self.server.customer_accounts.config = accounts.Config(origin=self.origin)
        self.assertEqual(self.client.request('/api/account/me')[1], {'authenticated': False, 'available': False})
        self.assertEqual(self.client.request('/auth/start')[2]['Location'], '/account/sign-in?auth_error=unavailable')

    def test_order_ownership_does_not_use_matching_email(self):
        guest = self.order()
        self.assertEqual(self.submit(guest)[0], 201)
        alice = self.client.login()
        own = self.order()
        self.assertEqual(self.submit(own)[0], 201)
        self.assertEqual(len(self.client.request('/api/account/orders')[1]['orders']), 1)
        bob = Client(self.server)
        bob.login('bob')
        self.assertEqual(bob.request('/api/account/orders')[1]['orders'], [])
        self.assertEqual(self.submit(own, bob)[0], 409)
        self.assertEqual(self.client.request('/api/account/me')[1]['profile']['id'], alice['profile']['id'])

    def test_order_numbers_support_short_ids_and_legacy_tracking(self):
        first_order = self.order(numberFormat='short')
        with patch('serve.secrets.randbelow', side_effect=[23, 23, 24]):
            code, first, _ = self.submit(first_order)
            self.assertEqual((code, first['number']), (201, 'LS-100023'))
            self.assertEqual(self.submit(first_order)[:2], (200, first))
            code, second, _ = self.submit(self.order(numberFormat='short'))
            self.assertEqual((code, second['number']), (201, 'LS-100024'))
        code, legacy, _ = self.submit(self.order())
        self.assertEqual(code, 201)
        self.assertRegex(legacy['number'], r'^LS-[A-F0-9]{12}$')
        for record in (first, second, legacy):
            credentials = {'number': record['number'], 'key': record['trackingToken']}
            self.assertEqual(self.client.request('/api/order-status', credentials)[1]['number'], record['number'])
            self.assertEqual(self.client.request('/api/order-status', {**credentials, 'key': 'a' * 43})[0], 404)

    def test_first_order_is_exclusive_and_reserved_until_cancelled(self):
        self.assertEqual(self.submit(self.order(mode='first'))[0], 401)
        me = self.client.login()
        self.assertTrue(me['loyalty']['firstOrderAvailable'])
        self.assertEqual(self.submit(self.order(mode='first', promo='LUSAR1000'))[0], 422)
        status, result, _ = self.submit(self.order(mode='first'))
        self.assertEqual(status, 201)
        saved = self.saved(result['number'])
        self.assertEqual(saved['firstOrderDiscount'], PRODUCT['price'] // 10)
        self.assertEqual(self.submit(self.order(mode='first'))[0], 409)
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute("UPDATE orders SET status = 'cancelled' WHERE number = ?", (result['number'],))
        self.assertTrue(self.client.request('/api/account/me')[1]['loyalty']['firstOrderAvailable'])
        self.assertEqual(self.submit(self.order(mode='first'))[0], 201)

    def test_sale_stacks_with_loyalty_and_rejects_stale_price(self):
        self.client.login()
        _, first, _ = self.submit(self.order(quantity=8))
        order = self.saved(first['number'])
        order['payment'] = {'method': 'store', 'amount': order['total']}
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute("UPDATE orders SET status = 'completed', payload = ? WHERE number = ?", (json.dumps(order), first['number']))
        product = dict(PRODUCT, price=6000, regularPrice=PRODUCT['price'])
        with patch.object(Quiet, 'catalog_data', return_value={'products': [product]}):
            self.assertEqual(self.submit(self.order(mode='loyalty'))[0], 409)
            status, result, _ = self.submit(self.order(quantity=2, mode='loyalty', displayedPrices={PRODUCT['id']: 6000}))
            self.assertEqual(status, 201)
            saved = self.saved(result['number'])
            self.assertEqual(saved['accountPercent'], 3)
            self.assertEqual(saved['items'][0]['unitPrice'], 6000)
            self.assertEqual(saved['total'], 11640)

    def test_sale_validation_and_expiry(self):
        from catalog_store import sale_price, date
        today = date(2026, 12, 19)
        item = dict(price='14000', sale=dict(price=11200, until='2026-12-19'))
        self.assertEqual(sale_price(item, today), 11200)
        self.assertIsNone(sale_price(item, date(2026, 12, 20)))
        item['sale']['until'] = ''
        self.assertEqual(sale_price(item, today), 11200)
        for price in (0, -1, 14000, 15000, True, 1.5):
            item['sale']['price'] = price
            with self.assertRaises(ValueError):
                sale_price(item, today)
        item['sale'] = None
        self.assertIsNone(sale_price(item, today))

    def test_loyalty_uses_settled_orders_and_recalculates_returns(self):
        self.client.login()
        _, result, _ = self.submit(self.order(quantity=8))
        number = result['number']
        order = self.saved(number)
        order['payment'] = {'method': 'store', 'amount': order['total']}
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute("UPDATE orders SET status = 'completed', payload = ? WHERE number = ?", (json.dumps(order), number))
        benefits = self.client.request('/api/account/me')[1]['loyalty']
        self.assertEqual(benefits['eligibleSpend'], PRODUCT['price'] * 8)
        self.assertEqual(benefits['discountPercent'], 3)
        self.assertFalse(benefits['firstOrderAvailable'])
        status, discounted, _ = self.submit(self.order(quantity=4, mode='loyalty', promo='LUSAR5000', accountPercent=100))
        self.assertEqual(status, 201)
        self.assertEqual(self.saved(discounted['number'])['accountPercent'], 3)
        self.assertEqual(self.saved(discounted['number'])['total'], 24100)
        serve.apply_adjustment(order, 'completed', 'return', PRODUCT['id'], 2)
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute('UPDATE orders SET payload = ? WHERE number = ?', (json.dumps(order), number))
        self.assertEqual(self.client.request('/api/account/me')[1]['loyalty']['discountPercent'], 0)

    def test_addresses_and_optimistic_cart_state_are_owner_scoped(self):
        me = self.client.login()
        csrf = me['csrfToken']
        status, updated, _ = self.client.request('/api/account/address', {'operation': 'add', 'label': 'Home', 'address': 'Test street'}, csrf)
        self.assertEqual(status, 200)
        address_id = updated['profile']['addresses'][0]['id']
        bob = Client(self.server)
        bob_me = bob.login('bob')
        self.assertEqual(bob.request('/api/account/address', {'operation': 'delete', 'id': address_id}, bob_me['csrfToken'])[0], 404)
        state = {'cart': {PRODUCT['id']: 2}, 'favorites': [PRODUCT['id']], 'version': 0}
        self.assertEqual(self.client.request('/api/account/state', state, csrf)[0], 200)
        self.assertEqual(self.client.request('/api/account/state', state, csrf)[0], 409)
        self.assertEqual(bob.request('/api/account/me')[1]['state']['cart'], {})

    def test_staff_access_order_audit_and_revocation(self):
        orders_path = '/manager/orders/'
        access_path = '/manager/access'
        self.assertEqual(self.client.request(orders_path)[0], 401)
        customer = self.client.login('customer')
        result = self.submit(self.order(quantity=2, mode='first'))
        self.assertEqual(result[0], 201)
        number = result[1]['number']
        notices = []
        notify_orders.deliver_pending(notices.append)
        notify_orders.deliver_pending(notices.append)
        self.assertEqual(notices, [number])
        status, denied, _ = self.client.request(orders_path)
        self.assertEqual(status, 403)
        self.assertIn(customer['profile']['id'], denied)
        self.assertNotIn(number, denied)
        self.assertEqual(self.client.request('/manager/orders/status', {}, form=True)[0], 403)

        owner = Client(self.server)
        owner_id = owner.login('owner')['profile']['id']
        manager = Client(self.server)
        manager_id = manager.login('manager', orders_path)['profile']['id']
        with patch.dict(os.environ, {'LUSAR_STAFF_ADMIN_ID': owner_id}):
            def form_token(client, path, action):
                status, page, _ = client.request(path)
                self.assertEqual(status, 200)
                return re.search(f'action="{action}".*?name="token" value="([a-f0-9]+)"', page).group(1)

            grant = {'account': manager_id, 'role': 'manager', 'token': form_token(owner, access_path, access_path)}
            self.assertEqual(owner.request(access_path, grant, origin='https://attacker.example', form=True)[0], 403)
            self.assertEqual(owner.request(access_path, grant, form=True)[0], 303)
            self.assertEqual(manager.request(access_path)[0], 403)
            self.assertEqual(manager.request(access_path, grant, form=True)[0], 403)
            self.assertEqual(owner.request(access_path, {**grant, 'role': 'admin'}, form=True)[0], 303)
            manager_access_token = form_token(manager, access_path, access_path)
            self.assertEqual(manager.request(access_path, {'account': owner_id, 'role': 'remove',
                                                           'token': manager_access_token}, form=True)[0], 409)
            self.assertEqual(owner.request(access_path, grant, form=True)[0], 303)

            status_path = '/manager/orders/status'
            adjust_path = '/manager/orders/adjust'
            start = {'number': number, 'current': 'new', 'target': 'in_progress',
                     'token': form_token(manager, orders_path, status_path)}
            self.assertEqual(owner.request(status_path, start, form=True)[0], 403)
            self.assertEqual(manager.request(status_path, start, form=True)[0], 303)
            self.assertEqual(manager.request(status_path, start, form=True)[0], 409)
            admin_dashboard = owner.request(orders_path)[1]
            self.assertRegex(admin_dashboard, r'<li><span>manager<small>[^<]+</small></span><strong>1</strong></li>')
            self.assertNotIn('id="staff-team-summary"', manager.request(orders_path)[1])
            payment = {'number': number, 'action': 'payment', 'value': 'store',
                       'token': form_token(manager, orders_path, adjust_path)}
            self.assertEqual(manager.request(adjust_path, payment, form=True)[0], 303)
            complete = {**start, 'current': 'in_progress', 'target': 'completed',
                        'token': form_token(manager, orders_path, status_path)}
            self.assertEqual(manager.request(status_path, complete, form=True)[0], 303)
            order_before = self.client.request('/api/account/orders')[1]['orders'][0]
            self.assertEqual(order_before['status'], 'completed')
            self.assertTrue(order_before['paid'])

            returned = {'number': number, 'action': 'return', 'value': PRODUCT['id'], 'quantity': '1',
                        'token': form_token(manager, orders_path, adjust_path)}
            self.assertEqual(manager.request(adjust_path, returned, form=True)[0], 303)
            order_after = self.client.request('/api/account/orders')[1]['orders'][0]
            self.assertTrue(order_after['returned'])
            self.assertLess(order_after['remainingTotal'], order_before['total'])
            refund = {'number': number, 'action': 'refund_paid', 'value': '0',
                      'token': form_token(manager, orders_path, adjust_path)}
            self.assertEqual(manager.request(adjust_path, refund, form=True)[0], 303)
            self.assertIn('manager@example.test', owner.request(orders_path)[1])
            self.assertNotIn('manager@example.test', self.client.request('/api/account/orders')[1]['orders'][0].values())
            with order_storage.connect(serve.DATABASE) as db:
                events = db.execute('SELECT action, actor_id FROM order_staff_activity WHERE number = ? ORDER BY id', (number,)).fetchall()
            self.assertEqual(events, [(action, manager_id) for action in ['status', 'payment', 'status', 'return', 'refund_paid']])

            final_return = {**returned, 'token': form_token(manager, orders_path, adjust_path)}
            self.assertEqual(owner.request(access_path, {**grant, 'role': 'remove'}, form=True)[0], 303)
            self.assertEqual(manager.request(orders_path)[0], 403)
            self.assertEqual(manager.request(adjust_path, final_return, form=True)[0], 403)

    def test_only_admin_can_delete_and_deleted_orders_cannot_be_reopened(self):
        self.client.login('buyer')
        checkout = self.order(mode='first')
        _, order, _ = self.submit(checkout)
        number = order['number']
        owner = Client(self.server)
        owner_id = owner.login('owner')['profile']['id']
        manager = Client(self.server)
        manager_id = manager.login('manager')['profile']['id']
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute("INSERT INTO staff_roles (customer_id, role) VALUES (?, 'manager')", (manager_id,))
        staff = serve.staff
        with patch.dict(os.environ, {'LUSAR_STAFF_ADMIN_ID': owner_id}):
            self.assertNotIn('data-delete-order=', manager.request(staff.ORDERS_PATH)[1])
            owner_page = owner.request(staff.ORDERS_PATH)[1]
            token = re.search(f'data-delete-order="{number}" data-delete-token="([a-f0-9]+)"', owner_page).group(1)
            form = {'number': number, 'token': token, 'confirm': 'yes'}
            self.assertEqual(manager.request(staff.DELETE_ORDER_PATH, form, form=True)[0], 403)
            self.assertEqual(owner.request(staff.DELETE_ORDER_PATH, form, form=True, origin='https://other.example')[0], 403)
            self.assertEqual(owner.request(staff.DELETE_ORDER_PATH, {**form, 'confirm': 'no'}, form=True)[0], 400)
            self.assertIn(number, owner.request(staff.ORDERS_PATH)[1])
            self.assertEqual(owner.request(staff.DELETE_ORDER_PATH, form, form=True)[0], 303)
            self.assertEqual(owner.request(staff.DELETE_ORDER_PATH, form, form=True)[0], 303)
            self.assertNotIn(number, owner.request(staff.ORDERS_PATH)[1])
            transfer = owner.request(staff.TRANSFER_PATH)[1]
            self.assertNotIn(number, transfer)
            export_token = re.search('name="token" value="([a-f0-9]+)"', transfer).group(1)
            self.assertNotIn(number, owner.request(staff.TRANSFER_PATH + '/export', {'scope': 'all', 'token': export_token}, form=True)[1])
            self.assertEqual(self.client.request('/api/account/orders')[1]['orders'], [])
            self.assertEqual(self.client.request('/api/order-status', {'number': number, 'key': order['trackingToken']})[0], 404)
            self.assertTrue(self.client.request('/api/account/me')[1]['loyalty']['firstOrderAvailable'])
            self.assertEqual(self.submit(checkout)[0], 409)
            notices = []
            notify_orders.deliver_pending(notices.append)
            self.assertEqual(notices, [])
            with order_storage.connect(serve.DATABASE) as db:
                deleted_at, deleted_by = db.execute('SELECT deleted_at, deleted_by FROM orders WHERE number = ?', (number,)).fetchone()
            self.assertTrue(deleted_at)
            self.assertEqual(deleted_by, owner_id)

    def test_staff_order_transfer_is_filtered_admin_only_and_safe_to_retry(self):
        path = serve.staff.TRANSFER_PATH
        self.assertEqual(self.client.request(path)[0], 401)
        owner_id = self.client.login('owner', path)['profile']['id']
        manager = Client(self.server)
        manager_id = manager.login('manager')['profile']['id']
        with order_storage.connect(serve.DATABASE, write=True) as db:
            db.execute("INSERT INTO staff_roles (customer_id, role) VALUES (?, 'manager')", (manager_id,))
        with patch.dict(os.environ, {'LUSAR_STAFF_ADMIN_ID': owner_id}):
            self.assertEqual(manager.request(path)[0], 403)
            self.assertEqual(manager.request(path + '/export', {}, form=True)[0], 403)
            self.assertEqual(manager.request(path + '/template')[0], 403)
            template = self.client.request(path + '/template')[1].lstrip('\ufeff')
            self.assertEqual(template.strip().split(';'), list(serve.order_transfer.COLUMNS))
            token = re.search('name="token" value="([a-f0-9]+)"', self.client.request(path)[1]).group(1)
            sku = PRODUCT['sku']
            second_sku = next(product['sku'] for product in DATA['products'] if product['sku'] and product['sku'] != sku)
            first = f'LS-123456;2026-01-02T23:59:59+04:00;=Test;+37400000000;;;{sku};2\r\n'
            extra = f'LS-123456;2026-01-02T23:59:59+04:00;=Test;+37400000000;;;{second_sku};1\r\n'
            second = f'LS-123457;2026-01-03T00:00:00+04:00;Other;077000000;;;{sku};1\r\n'

            def upload(rows):
                file_data = (template + rows).encode() if isinstance(rows, str) else rows
                multipart = (f'--check\r\nContent-Disposition: form-data; name="token"\r\n\r\n{token}\r\n'
                             '--check\r\nContent-Disposition: form-data; name="file"; filename="orders"\r\n'
                             'Content-Type: application/octet-stream\r\n\r\n').encode() + file_data + b'\r\n--check--\r\n'
                return self.client.request(path + '/import', multipart, content_type='multipart/form-data; boundary=check')

            code, error, _ = upload(first + second.replace(sku, 'unknown-sku'))
            self.assertEqual(code, 400)
            self.assertIn('Строка 3', error)
            self.assertNotIn('LS-123456', self.client.request(path)[1])
            for added, skipped in ((2, 0), (0, 2)):
                code, _, headers = upload(first + extra + second)
                self.assertEqual(code, 303)
                self.assertEqual(headers['Location'], f'{path}?added={added}&skipped={skipped}')
            self.assertEqual(len(self.saved('LS-123456')['items']), 2)
            self.assertEqual(self.saved('LS-123457')['total'], PRODUCT['price'])

            def export(**fields):
                code, body, headers = self.client.request(path + '/export', {'token': token, **fields}, form=True)
                self.assertEqual(code, 200)
                self.assertIn('attachment', headers['Content-Disposition'])
                self.assertEqual(headers['Cache-Control'], 'no-store')
                return list(csv.DictReader(io.StringIO(body.lstrip('\ufeff')), delimiter=';'))

            first_day = export(scope='all', **{'from': '2026-01-02', 'to': '2026-01-02', 'status': 'new'})
            self.assertEqual([row['number'] for row in first_day], ['LS-123456'] * 2)
            self.assertEqual((first_day[0]['name'], first_day[0]['phone']), ("'=Test", "'+37400000000"))
            self.assertEqual([row['number'] for row in export(scope='selected', number=['LS-123457'])], ['LS-123457'])
            self.assertEqual([row['number'] for row in export(scope='all', sort='oldest')], ['LS-123456', 'LS-123456', 'LS-123457'])
            self.assertEqual(export(scope='all', status='completed'), [])
            self.assertEqual(self.client.request(path + '/export', {'token': 'invalid', 'scope': 'all'}, form=True)[0], 403)

            from openpyxl import load_workbook

            selected = {'token': token, 'scope': 'selected', 'number': ['LS-123456']}
            code, body, headers = self.client.request(path + '/export', {**selected, 'format': 'xlsx'}, form=True)
            self.assertEqual((code, headers.get_content_type()), (200, order_files.XLSX_TYPE))
            workbook = load_workbook(io.BytesIO(body))
            sheet = workbook.active
            self.assertEqual([cell.value for cell in sheet['A'][1:]], ['LS-123456'] * 2)
            self.assertEqual((sheet['C2'].data_type, sheet['C2'].value, sheet['D2'].value), ('s', '=Test', '+37400000000'))
            self.assertEqual(sheet['H2'].data_type, 'n')
            self.assertEqual(upload(body)[2]['Location'], f'{path}?added=0&skipped=1')

            code, body, headers = self.client.request(path + '/template?format=xlsx')
            self.assertEqual((code, headers.get_content_type()), (200, order_files.XLSX_TYPE))
            workbook = load_workbook(io.BytesIO(body))
            sheet = workbook.active
            self.assertEqual(sheet.column_dimensions['D'].number_format, '@')
            sheet.append(['LS-123458', '', 'Անի', '077000000', '', '', sku, 1])
            modified = io.BytesIO()
            workbook.save(modified)
            self.assertEqual(upload(modified.getvalue())[2]['Location'], f'{path}?added=1&skipped=0')
            self.assertEqual(self.saved('LS-123458')['contact']['phone'], '077000000')
            sheet['C2'] = '=2+2'
            modified = io.BytesIO()
            workbook.save(modified)
            code, error, _ = upload(modified.getvalue())
            self.assertEqual(code, 400)
            self.assertIn('замените формулы', error)

            code, body, headers = self.client.request(path + '/export', {**selected, 'format': 'pdf'}, form=True)
            self.assertEqual((code, headers.get_content_type()), (200, 'application/pdf'))
            self.assertTrue(body.startswith(b'%PDF-'))


if __name__ == '__main__':
    unittest.main(verbosity=1)
