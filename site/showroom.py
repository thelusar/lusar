"""Explicit, reversible read-only storefront. Never substitutes temporary order storage."""
import io
import json
import os
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
BLOCKED = {'checkout', 'account', 'auth', 'manager', 'ai', 'order-status'}
MESSAGE = 'Онлайн-сервисы временно недоступны. Позвоните в магазин: +374 (98) 30-09-90.'
BANNER = '''<aside class="showroom-notice" aria-label="Заказы"><span data-showroom="notice">Заказы принимаем по телефону и в WhatsApp.</span> <a href="tel:+37498300990">+374 (98) 30-09-90</a> · <a href="https://wa.me/37498300990">WhatsApp</a></aside>'''
PANEL = '''<header class="page-heading"><h1 data-showroom="title">Свяжитесь с магазином</h1></header><section class="info-feature"><p data-showroom="description">Онлайн-заявки, личный кабинет и AI временно недоступны. Для заказа или уточнения статуса заявки свяжитесь с нами.</p><p><a class="button-link" href="tel:+37498300990">+374 (98) 30-09-90</a> <a class="button-link" href="https://wa.me/37498300990">WhatsApp</a></p><p><a href="/catalog" data-showroom="catalog">Открыть каталог</a></p></section>'''


def enabled():
    return json.loads((ROOT / 'showroom.json').read_text(encoding='utf-8')).get('enabled') is True


def handler(base):
    class ShowroomHandler(base):
        def respond(self, status, body, content_type):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            if status == 503:
                self.send_header('Retry-After', '3600')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def json_response(self, status, value):
            return self.respond(status, json.dumps(value, ensure_ascii=False).encode(), 'application/json; charset=utf-8')

        def do_GET(self):
            path = posixpath.normpath(unquote(urlsplit(self.path).path)).lstrip('/')
            if path == 'healthz':
                catalog = self.server.catalog_service.status()
                ready = catalog['lastSuccess'] is not None
                return self.json_response(200 if ready else 503, {
                    'ok': ready, 'mode': 'showroom', 'storage': 'disabled',
                    'release': os.environ.get('RENDER_GIT_COMMIT', 'local'),
                    'catalog': catalog, 'orders': {'available': False},
                    'accounts': {'available': False}, 'ai': {'available': False}})
            if not self.staging_authorized():
                return
            if path == 'api/account/me':
                return self.json_response(503, {'available': False, 'mode': 'showroom', 'error': MESSAGE})
            if path == 'api/ai':
                return self.json_response(200, {'available': False})
            if path == 'api/catalog':
                return self.json_response(200, {**self.catalog_data(), 'revision': self.catalog_generation.revision})
            if path.split('/')[0] in {'api', 'telegram'}:
                return self.json_response(503, {'error': MESSAGE, 'mode': 'showroom'})
            if path.split('/')[0] in BLOCKED:
                self.send_response(302)
                self.send_header('Location', '/showroom')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if path == 'showroom.js':
                return self.respond(200, (ROOT / 'showroom.js').read_bytes(), 'application/javascript; charset=utf-8')
            if path in {'showroom', 'showroom/index.html'}:
                markup = (Path(self.directory) / 'contacts/index.html').read_text(encoding='utf-8')
                markup = re.sub(r'<main\b[^>]*>.*?</main>', '<main id="main" tabindex="-1" class="content-page">' + PANEL + '</main>', markup, flags=re.S)
                markup = re.sub(r'<title>.*?</title>', '<title>Контакты магазина — LUSAR</title>', markup)
                markup = re.sub(r'<link rel="canonical"[^>]*>', '', markup)
                markup = markup.replace('</head>', '<meta name="robots" content="noindex,follow"></head>')
                return self.respond(200, self.decorate(markup).encode(), 'text/html; charset=utf-8')
            # Do not publish the repository's seed catalog if the live source has never loaded.
            if self.server.catalog_service.status()['lastSuccess'] is None:
                return self.respond(503, PANEL.encode(), 'text/html; charset=utf-8')
            return self.public_redirect()

        do_HEAD = do_GET

        def do_POST(self):
            if self.staging_authorized():
                self.close_connection = True
                return self.json_response(503, {'error': MESSAGE, 'mode': 'showroom'})

        @staticmethod
        def decorate(markup):
            # Preserve existing cookies, cart ownership and stored customer selections.
            markup = re.sub(r'<script\b[^>]*src="/account-session\.js[^"\s]*"[^>]*></script>', '', markup)
            markup = re.sub(r'<dialog id="first-order-promo".*?</dialog>', '', markup, flags=re.S)
            markup = markup.replace('</head>', '<script src="/showroom.js"></script><style>.showroom-notice{padding:.65rem var(--gutter,1rem);background:var(--surface);color:var(--text);text-align:center;border-bottom:1px solid var(--line);font-size:.9rem}.showroom-notice a{white-space:nowrap;color:var(--metal)}.showroom-notice span{margin-right:.5rem}</style></head>')
            markup = markup.replace('<main ', BANNER + '<main ', 1)
            return markup

        def send_head(self):
            target = Path(self.translate_path(self.path))
            if target.is_file() and target.suffix == '.html':
                body = self.decorate(target.read_text(encoding='utf-8')).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                return io.BytesIO(body)
            return super().send_head()

    return ShowroomHandler
