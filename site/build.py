"""Build the LUSAR navigation preview from the public storefront snapshot."""
import html
import gzip
import hashlib
import json
import os
import re
import warnings
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from xml.etree import ElementTree
from loyalty import FIRST_ORDER_PERCENT, LOYALTY_TIERS
import storefront_design as design
import launch_pages
import business
import business_pages
from sync_catalog import validate, revision

ROOT = Path(__file__).resolve().parent
OUT = Path(os.environ.get("LUSAR_BUILD_DIR", ROOT / "dist"))
PUBLIC_ORIGIN = "https://lusar.am"
SERVICE_HOURS = business.CONFIG["hours"]
ANALYTICS_IDS = {
    "google-analytics": os.environ.get("LUSAR_GA4_ID", "").strip(),
    "yandex-metrica": os.environ.get("LUSAR_YANDEX_METRICA_ID", "").strip(),
}
AI_TELEGRAM_USERNAME = os.environ.get("LUSAR_AI_TELEGRAM_USERNAME", "LusarAiBot").strip()
AI_TELEGRAM_USERNAME = re.sub(r"^(?:https?://)?(?:www\.)?t\.me/", "", AI_TELEGRAM_USERNAME, flags=re.IGNORECASE)
AI_TELEGRAM_USERNAME = AI_TELEGRAM_USERNAME.removeprefix("@").removesuffix("/")
if AI_TELEGRAM_USERNAME and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{1,28}bot", AI_TELEGRAM_USERNAME, flags=re.IGNORECASE):
    warnings.warn("Invalid LUSAR_AI_TELEGRAM_USERNAME; Telegram link omitted.")
    AI_TELEGRAM_USERNAME = ""
for provider, pattern in (("google-analytics", r"G-[A-Z0-9]+"), ("yandex-metrica", r"[1-9][0-9]{0,11}")):
    if ANALYTICS_IDS[provider] and not re.fullmatch(pattern, ANALYTICS_IDS[provider]):
        raise ValueError(f"Invalid analytics ID: {provider}")
indexable = []
data = json.loads(Path(os.environ.get("LUSAR_CATALOG_PATH", ROOT.parent / "storefront.json")).read_text(encoding="utf-8-sig"))
validate(data)
CATALOG_REVISION = revision(data)
categories = {item["id"]: item for item in data["categories"]}
brands = {}
brand_registry = json.loads((ROOT / "brands.json").read_text(encoding="utf-8"))
brand_ids = {}
brand_paths = set()
for brand_id, entry in brand_registry.items():
    if len(brand_id) != 16 or any(character not in "0123456789abcdef" for character in brand_id):
        raise ValueError(f"Invalid permanent brand ID: {brand_id}")
    path = entry["path"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path) or path in brand_paths or path in brand_registry:
        raise ValueError(f"Invalid or conflicting public brand path: {path}")
    brand_paths.add(path)
    for alias in [entry["name"], *entry["aliases"]]:
        key = alias.strip().casefold()
        previous = brand_ids.setdefault(key, brand_id)
        if not key or previous != brand_id:
            raise ValueError(f"Conflicting brand alias: {alias}")
product_brand_ids = {}
for item in data["products"]:
    brand = item["brand"].strip()
    if brand:
        brand_id = brand_ids.get(brand.casefold())
        if brand_id:
            product_brand_ids[item["id"]] = brand_id
            brands.setdefault(brand_id, {"name": brand_registry[brand_id]["name"], "products": []})["products"].append(item)

def link(path, title, *, direction=False):
    if direction:
        return f'<a class="direction-link" href="/{path.strip("/")}">{html.escape(title)}{nav_icon("forward")}</a>'
    return f'<a href="/{path.strip("/")}">{html.escape(title)}</a>'

NAV_ICONS = {
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>',
    "favorites": '<path d="M12 20 4.8 13a4.6 4.6 0 0 1 6.5-6.5l.7.7.7-.7a4.6 4.6 0 0 1 6.5 6.5Z"/>',
    "cart": '<path d="M5 8h14l1 13H4Zm4 1V6a3 3 0 0 1 6 0v3"/>',
    "account": '<circle cx="12" cy="8" r="3.2"/><path d="M5 20v-1a7 7 0 0 1 14 0v1"/>',
    "theme": '<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
    "moon": '<path d="M20.4 15.1A8.9 8.9 0 0 1 8.9 3.6a8.9 8.9 0 1 0 11.5 11.5Z"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "spark": '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5Z"/>',
    "upload": '<path d="M12 16V4m-4 4 4-4 4 4M4 15v5h16v-5"/>',
    "overview": '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    "orders": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6m-6 4h6m-6 4h3"/>',
    "pin": '<path d="M19 10c0 5-7 10-7 10s-7-5-7-10a7 7 0 1 1 14 0Z"/><circle cx="12" cy="10" r="2"/>',
    "logout": '<path d="M11 4H5v16h6m2-12 4 4-4 4m-4-4h8"/>',
    "check": '<path d="m5 12 4 4 10-10"/>',
    "back": '<path d="M19 12H5m6-6-6 6 6 6"/>',
    "forward": '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    "chevron": '<path d="m7 10 5 5 5-5"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "phone": '<path d="M8 4H5a1 1 0 0 0-1 1c0 8.3 6.7 15 15 15a1 1 0 0 0 1-1v-3l-4-2-2 2a13 13 0 0 1-6-6l2-2Z"/>',
    "lamp": '<path d="M12 2v5M8 7h8l4 7H4Zm1 10 1 2m6-2-1 2m-3-2v4"/>',
    "delivery": '<path d="M3 6h11v11H3Zm11 4h4l3 3v4h-7"/><circle cx="7" cy="17" r="2" fill="var(--surface)"/><circle cx="17" cy="17" r="2" fill="var(--surface)"/>',
    "sofa": '<path d="M5 12V8a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4M4 11a2 2 0 0 0-2 2v4h20v-4a2 2 0 0 0-4 0v1H6v-1a2 2 0 0 0-2-2ZM5 17v2m14-2v2"/>',
    "bed": '<path d="M3 18V6m0 9h18v3m-18-7h16a2 2 0 0 1 2 2v2M6 11V9h4v2"/>',
    "dining": '<path d="M3 10h18M6 10l-2 9m14-9 2 9M9 10v5h6v-5"/>',
    "desk": '<path d="M3 13h18M5 13v6m14-6v6M8 13V5h8v5H8m4 0v3"/>',
    "outdoor": '<path d="m12 3-4 5h2l-4 5h3l-4 5h14l-4-5h3l-4-5h2ZM12 18v3"/>',
    "grid": '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    "compact": '<path d="M4 4h3v3H4Zm6.5 0h3v3h-3ZM17 4h3v3h-3ZM4 10.5h3v3H4Zm6.5 0h3v3h-3Zm6.5 0h3v3h-3ZM4 17h3v3H4Zm6.5 0h3v3h-3Zm6.5 0h3v3h-3Z"/>',
    "list": '<rect x="3" y="4" width="5" height="6" rx="1"/><rect x="3" y="14" width="5" height="6" rx="1"/><path d="M12 5h9m-9 4h6m-6 6h9m-9 4h6"/>',
    "filter": '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2" fill="var(--surface)"/><circle cx="15" cy="17" r="2" fill="var(--surface)"/>',
}


def nav_icon(name):
    return ('<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
            'stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            + NAV_ICONS[name] + "</svg>")


def nav_dropdown(title, items, path, overview):
    return ('<div class="nav-dropdown"><div class="nav-dropdown-heading">' +
            f'<a class="nav-overview" href="/{path}">{html.escape(title)}</a>' +
            f'<button class="nav-dropdown-toggle" type="button" aria-label="{html.escape(title)}" '
            f'aria-controls="nav-{path}" aria-expanded="false">' +
            '<svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">'
            '<path d="m2 4 4 4 4-4" fill="none" stroke="currentColor"/></svg></button></div>'
            f'<div class="nav-panel" id="nav-{path}" hidden><ul>' +
            "".join(f'<li><a href="/{url.strip(chr(47))}">{nav_icon("lamp" if path == "catalog" else ROOM_ICONS.get(url.split(chr(47))[-1], "overview"))}<span>{html.escape(label)}</span></a></li>' for url, label in items) +
            f'</ul><p>{link(path, overview, direction=True)}</p></div></div>')


def wordmark():
    return ('<a class="wordmark" href="/" aria-label="LUSAR — главная">'
            '<svg viewBox="0 0 32 32" width="27" height="27" fill="none" stroke="currentColor" '
            'stroke-width=".9" aria-hidden="true"><path d="M16 1v30M1 16h30M5.4 5.4l21.2 21.2M5.4 26.6L26.6 5.4"/>'
            '<circle cx="16" cy="16" r="4"/></svg><span>LUSAR</span></a>')


def header_markup():
    shortcuts = (("search", "Поиск"), ("favorites", "Избранное"),
                 ("account", "Личный кабинет"), ("cart", "Корзина"))
    tools = "".join(f'<a class="icon-link" href="/{key}" aria-label="{title}" title="{title}">{nav_icon(key)}{'<span class=cart-badge data-cart-total hidden aria-hidden=true></span>' if key == 'cart' else ''}</a>'
                    for key, title in shortcuts)
    catalog_links = [(category_path(key), category["name"]) for key, category in categories.items()
                     if not category.get("parentId")]
    catalog_links.append(("compare", "Сравнение"))
    room_links = [("rooms/" + key, name) for key, (name, *_) in ROOMS.items()]
    return ('<header class="site-header"><div class="header-inner">'
            + wordmark() +
            '<nav class="main-nav" id="main-nav" aria-label="Основная навигация">' +
            link("", "Главная") + nav_dropdown("Каталог", catalog_links, "catalog", "Весь каталог") +
            nav_dropdown("По комнатам", room_links, "rooms", "Все комнаты") +
            '<a class="nav-ai" href="/ai">' + nav_icon("spark") + '<span class="ai-gradient">Lusar AI</span></a>' + link("journal", "Статьи") +
            link("about", "О нас") + link("offers", "Акции") + link("contacts", "Контакты") +
            '<a class="mobile-shortcut" href="/favorites">' + nav_icon("favorites") + '<span>Избранное</span></a>' +
            '<a class="mobile-shortcut" href="/account">' + nav_icon("account") + '<span>Личный кабинет</span></a>' +
            '</nav><nav class="header-tools" aria-label="Поиск и покупки">' + tools +
            '<div class="language-control" hidden><span id="language-display" aria-hidden="true">RU</span>'
            '<select id="language" aria-label="Язык сайта">'
            '<option value="ru" lang="ru">Русский</option><option value="hy" lang="hy">Հայերեն</option>'
            '<option value="en" lang="en">English</option></select></div>'
            '<button class="icon-link" id="theme-toggle" type="button" aria-label="Светлая тема" '
            'aria-pressed="false" hidden><span class="theme-sun">' + nav_icon("theme") +
            '</span><span class="theme-moon">' + nav_icon("moon") + '</span></button>'
            '<button class="icon-link menu-toggle" id="menu-toggle" type="button" aria-label="Меню" '
            'aria-controls="main-nav" aria-expanded="false" hidden>' + nav_icon("menu") +
            '</button></nav></div></header>')


def footer_markup():
    groups = "".join(f'<section class="footer-group"><h2>{title}</h2><ul>' +
                     "".join(f"<li>{link(path, label)}</li>" for path, label in items) +
                     "</ul></section>" for title, items in FOOTER_GROUPS)
    return ('<footer class="site-footer"><div class="footer-main"><div class="footer-brand">' +
            '<a class="footer-logo" href="/" aria-label="LUSAR Lighting">'
            '<svg viewBox="0 0 606 170" aria-hidden="true"><path fill-rule="evenodd" d="M420 115L461 44.5H470L511 115H501L491 98H440L430 115ZM444 91H487L465.5 54Z"/></svg></a>' +
            design.footer_intro() + business.socials(design.t) + '</div>' + groups +
            design.footer_stores() + '</div><div class="footer-bottom"><span>© LUSAR</span>' +
            "".join(link(path, label) for path, label in FOOTER_LEGAL) +
            '<button type="button" id="cookie-settings" hidden>Настройки cookie</button>'
            '<a class="developer-credit" href="https://sovazone.com/" lang="en" data-locale-source>'
            '<span>Design &amp; Development</span> <small>by</small> <strong>SovaZone</strong></a></div></footer>')


import guides
import discovery
import localized


def write(path, title, body, draft=False, *, description="", image="", structured_data=None):
    enhanced = path in guides.PAGES or path.startswith("rooms/")
    if enhanced:
        body = guides.render(path, body, data["products"], product_path)
    if path == "projects":
        description = "Проекты освещения LUSAR в Армении. Примеры подбора света для разных помещений и сценариев."
        draft = False
        title = "Проекты освещения"
    target = OUT / path / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    robots = '<meta name="robots" content="noindex">' if draft else ('<meta name="robots" content="max-image-preview:large">' if discovery.INDEXING else '<meta name="robots" content="noindex, follow">')
    canonical = ""
    if not draft:
        url = PUBLIC_ORIGIN + "/" + path.strip("/")
        canonical = f'<link rel="canonical" href="{html.escape(url, quote=True)}">'
        indexable.append(url)
    if not description and not draft:
        description = {
            "brands": "Бренды светильников в каталоге LUSAR. Выбор моделей, фотографии и характеристики.",
            "payment": "Как согласовать оплату заявки LUSAR с менеджером. Варианты получения и контакты магазина.",
            "legal": "Правовая информация LUSAR: настройки cookie, обработка данных и правила использования сервисов.",
            "sitemap": "Все разделы LUSAR: каталог светильников, комнаты, статьи, магазин и поддержка.",
        }.get(path, f"{title} в LUSAR. Информация, полезные разделы и контакты магазина освещения.")
    search_title = {
        "": "Светильники в Ереване — свет для жизни",
        "partners": "Сотрудничество с магазинами и оптовые закупки",
        "professionals": "Освещение для дизайнеров и архитекторов",
        "catalog": "Каталог светильников в Ереване",
        "ai": "LUSAR AI — примерка светильников по фото комнаты",
    }.get(path, title)
    if path == "partners":
        description = "Сотрудничество с LUSAR для магазинов и оптовых покупателей. Узнайте, как обсудить ассортимент, объём заказа и индивидуальные условия."
    if path.startswith("rooms/"):
        search_title = "Освещение по комнатам — " + title
    if structured_data and structured_data.get("@type") == "Product":
        sku = structured_data.get("sku")
        if sku:
            search_title = f"{title} · {sku}"
            description = f"{title}, арт. {sku}. {description}"
            if len(description) > 165:
                description = description[:164].rsplit(" ", 1)[0].rstrip(".,:") + "…"
    if "LUSAR" not in search_title.upper():
        search_title += " — LUSAR"
    metadata = ""
    if description:
        escaped = html.escape(description, quote=True)
        metadata += f'<meta name="description" content="{escaped}"><meta property="og:description" content="{escaped}">'
    if not draft:
        metadata += discovery.social(url, search_title, description, image, structured_data, ROOT, OUT)
    schemas = [] if draft else discovery.entities(url, title, description, structured_data, body, business.CONFIG)
    if not draft and path.strip("/"):
        clean = path.strip("/")
        crumbs = [("", "Главная")]
        if clean.startswith("catalog/"):
            crumbs.append(("catalog", "Каталог"))
            if clean.startswith("catalog/product/"):
                product = next((item for item in data["products"] if clean.endswith("/" + item["id"])), None)
                if product:
                    crumbs.append((category_path(product["categoryId"]).strip("/"), categories[product["categoryId"]]["name"]))
        else:
            parent = clean.split("/")[0]
            parent_title = {"stores": "Магазин", "rooms": "По комнатам", "journal": "Статьи", "brands": "Бренды", "legal": "Правовая информация"}.get(parent)
            if parent_title and clean != parent:
                crumbs.append((parent, parent_title))
        crumbs.append((clean, title))
        schemas.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": index, "name": label, "item": PUBLIC_ORIGIN + "/" + route}
            for index, (route, label) in enumerate(crumbs, 1)]})
    if schemas and not draft:
        serialized = json.dumps(schemas, ensure_ascii=False).replace("<", "\\u003c")
        metadata += f'<script type="application/ld+json">{serialized}</script>'
    if path == "" or path == "catalog" or path.startswith("catalog/"):
        photo_origins = {f'{urlsplit(photo["url"]).scheme}://{urlsplit(photo["url"]).netloc}'
                         for item in data["products"] for photo in item["images"]
                         if urlsplit(photo["url"]).scheme == "https"}
        metadata += ''.join(f'<link rel="preconnect" href="{html.escape(origin, quote=True)}">'
                            for origin in sorted(photo_origins)[:2])
    analytics = ""
    if path not in {"ai", "order-status"} and not (path == "account" or path.startswith("account/")):
        attrs = "".join(f' data-{provider}="{value}"' for provider, value in ANALYTICS_IDS.items() if value)
        if attrs:
            analytics = ' data-analytics-enabled="true"' + attrs
    critical_scripts = ["locale.js", "site-nav.js", "storefront.js"]
    for script in ("product-filters.js", "product-gallery.js", "receipt.js?v=3", "search.js"):
        tag = f'<script src="/{script}" defer></script>'
        if tag in body:
            body = body.replace(tag, "")
            critical_scripts.append(script)
    if path in {"catalog", "cart", "checkout", "favorites", "compare"} or path.startswith("catalog/product/") or "data-add=" in body:
        critical_scripts.append("cart.js")
    scripts = "".join(f'<script src="/{script}" defer blocking="render"></script>' for script in critical_scripts)
    if path in {"cart", "favorites", "checkout"}:
        body = ('<p id="shopping-loading" role="status" hidden>Загружаем…</p>'
                '<noscript><p>Для покупок включите JavaScript в браузере.</p></noscript>'
                f'<div id="shopping-ready" hidden>{body}</div>')
    page_class = {"": "home", "catalog": "catalog-page", "ai": "ai-page", "cart": "cart-page", "checkout": "checkout-page",
                  "checkout/received": "receipt-page", "favorites": "wishlist-page", "order-status": "tracking-page"}.get(path, "content-page")
    if 'id="account-member"' in body:
        page_class = "account-page"
    if path.startswith("catalog/category/"):
        page_class = "catalog-page category-page"
    if path.startswith("catalog/product/"):
        page_class = "product-page"
    if path == "rooms" or path.startswith("rooms/"):
        page_class = "room-page"
    if path == "journal":
        page_class = "journal-page"
    elif path.startswith("journal/") and path != "journal/guides":
        page_class = "article-page"
    if path == "offers":
        page_class = "offers-page"
    if page_class in {"content-page", "catalog-page category-page"}:
        page_heading = f'<header class="page-heading"><h1>{html.escape(title)}</h1></header>'
    else:
        page_heading = ""
    if enhanced:
        scripts += '<link rel="stylesheet" href="/guides.css"><script src="/guides.js" defer></script>'
    target.write_text(f"""<!doctype html>
<html lang="ru" data-page-label="{html.escape(title, quote=True)}" data-catalog-revision="{CATALOG_REVISION}"{analytics}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{discovery.ICONS}
{robots}{canonical}{metadata}<title>{html.escape(search_title)}</title>
<link rel="stylesheet" href="/site.css"><link rel="stylesheet" href="/storefront.css"><link rel="stylesheet" href="/styles.css"><link rel="expect" href="#main" blocking="render">
<script src="/theme.js"></script><script src="/styles.js"></script><script src="/account-session.js" defer></script>{scripts}</head>
<body><a class="skip-link" href="#main">К содержанию</a>{header_markup()}
<main id="main" tabindex="-1" class="{page_class}">{page_heading}{body}</main>
{footer_markup()}
<section id="cookie-panel" class="cookie-panel" aria-labelledby="cookie-heading" hidden>
  <div class="cookie-copy">
    <h2 id="cookie-heading" tabindex="-1" class="visually-hidden">Настройки cookie</h2>
    <span>Cookie сохраняют корзину и настройки. Статистика — с вашего согласия.</span>
    {link("legal/cookies", "Подробнее о cookie")}
    <p id="cookie-status" role="status"></p>
  </div>
  <div class="cookie-actions">
    <button type="button" data-cookie-choice="essential">Только необходимые</button>
    <button type="button" data-cookie-choice="analytics">Разрешить статистику</button>
  </div>
</section>
{'<dialog id="first-order-promo" aria-labelledby="promo-heading"><div class="promo-light" aria-hidden="true"></div><div class="promo-content"><h2 id="promo-heading">10% на первый заказ</h2><p>Зарегистрируйтесь и получите скидку на первую покупку.</p><p>' + link("offers/", "Посмотреть условия") + '</p></div><form method="dialog"><button aria-label="Закрыть" autofocus><span aria-hidden="true">×</span></button></form></dialog>' if path.rstrip("/") == "catalog" or path.startswith("catalog/product/") else ""}
<script src="/analytics.js" defer></script><script src="/cookie-settings.js" defer></script><script src="/catalog-live.js" defer></script></body></html>""".replace('src="/cart.js"', f'src="/cart.js?catalog={CATALOG_REVISION}&amp;orders=3"')
        .replace('src="/search.js"', f'src="/search.js?catalog={CATALOG_REVISION}"')
        .replace('src="/ai-preview.js"', f'src="/ai-preview.js?catalog={CATALOG_REVISION}"')
        .replace('src="/support.js"', f'src="/support.js?catalog={CATALOG_REVISION}"'), encoding="utf-8")

FOOTER_GROUPS = (
    ("Выбор света", (("catalog", "Каталог"), ("rooms", "По комнатам"), ("brands", "Бренды"),
                     ("journal", "Статьи"), ("offers", "Акции"))),
    ("Покупателям", (("delivery", "Доставка"), ("payment", "Оплата"), ("returns", "Гарантия и возврат"),
                     ("faq", "Частые вопросы"), ("support", "Поддержка"))),
    ("О LUSAR", (("about", "О нас"), ("contacts", "Контакты"), ("partners", "Сотрудничество"), ("news", "Новости"),
                 ("sitemap", "Карта сайта"))),
)
FOOTER_LEGAL = (("legal", "Правовая информация"),)
FOOTER = [item for _, items in FOOTER_GROUPS for item in items if item[0] not in {"catalog", "rooms"}] + list(FOOTER_LEGAL)
EXTRA = [
    ("rooms", "Подобрать по комнате"), ("ai", "Lusar AI"), ("favorites", "Избранное"),
    ("cart", "Корзина"), ("checkout", "Оформление заявки"), ("checkout/received", "Подтверждение заявки"),
    ("account", "Личный кабинет"), ("account/orders", "Заказы"), ("account/addresses", "Адреса"),
    ("account/projects", "Мои проекты"), ("account/loyalty", "Скидки и промокоды"),
    ("account/settings", "Настройки аккаунта"), ("account/notifications", "Уведомления"),
    ("account/sign-in", "Вход"), ("account/register", "Регистрация"),
    ("account/recovery", "Восстановление доступа"), ("order-status", "Статус заявки"),
    ("stores", "Магазин"),
    ("projects", "Проекты освещения"), ("professionals", "Дизайнерам и бизнесу"),
    ("professionals/request", "Запрос на закупку"), ("services", "Услуги LUSAR"),
    ("journal/guides", "Как выбрать свет"), ("compare", "Сравнение"),
    ("search", "Поиск"), ("selection", "Подборка"),
    ("legal/terms", "Условия заявок и продажи"), ("legal/privacy", "Конфиденциальность"),
    ("legal/cookies", "Политика cookie"), ("legal/loyalty", "Условия акций и скидок"),
    ("legal/ai", "Условия использования Lusar AI и аккаунта"),
]
ROOMS = {
    "living-room": ("Гостиная", "Начните с общего света. Добавьте бра рядом с креслом или диваном, если нужен отдельный свет для чтения.",
                    ("chandeliers", "pendants", "sconces")),
    "bedroom": ("Спальня", "Разделите общий свет и свет у кровати. Проверьте, удобно ли пользоваться выключателем, когда вы уже легли.",
                ("chandeliers", "sconces")),
    "kitchen": ("Кухня и столовая", "Подвес поможет выделить обеденный стол. Для рабочей поверхности предусмотрите отдельный свет и проверьте, где будут падать тени.",
                ("pendants", "chandeliers")),
    "workspace": ("Рабочая зона", "Учитывайте положение экрана и рабочей поверхности. Проверьте, не отражается ли источник света в мониторе.",
                  ("pendants", "sconces")),
    "outdoors": ("Улица и терраса", "Отдельно продумайте свет у входа, на дорожке и в зоне отдыха. Проверьте, рассчитана ли модель на условия установки.",
                 ("outdoor", "floodlights")),
}
ROOM_ICONS = {"living-room": "sofa", "bedroom": "bed", "kitchen": "dining", "workspace": "desk", "outdoors": "outdoor"}

def listing(items):
    return '<ul class="page-links">' + ''.join(f'<li>{link(path, title, direction=True)}</li>' for path, title in items) + '</ul>'


def information_card(icon, title, body, *, featured=False):
    style = ' class="info-feature"' if featured else ""
    return (f'<section{style}><span class="info-icon">{nav_icon(icon)}</span>'
            f'<h2>{html.escape(title)}</h2>{body}</section>')


def info_actions(items):
    return '<div class="info-actions">' + ''.join(link(path, title, direction=True) for path, title in items) + '</div>'

def category_path(key):
    return "catalog/category/" + quote(key) + "/"

def product_path(item):
    return "catalog/product/" + quote(item["id"]) + "/"

def brand_path(key):
    return "brands/" + brand_registry[key]["path"] + "/"

def display_price(item):
    return "Цена по запросу" if item["price"] is None else f'{item["price"]:,} ֏'.replace(",", " ")


def sale_badge(item):
    if 'regularPrice' not in item:
        return ''
    percent = (1 - item['price'] / item['regularPrice']) * 100
    label = (design.t("Акция", "Ակցիա", "Sale") if percent < 0.1 or percent > 99.9
             else f'−{percent:.1f}%'.replace('.0%', '%'))
    return f'<span class="sale-badge">{label}</span>'


def price_html(item):
    current = html.escape(display_price(item))
    if 'regularPrice' not in item:
        return current
    return f'<s class="sale-old">{item["regularPrice"]:,} ֏</s> '.replace(',', ' ') + f'<strong class="sale-current">{current}</strong>'


def product_grid(items, *, filters=True, sidebar=False, active=""):
    if not items and not sidebar:
        return "<p>В этой категории пока нет опубликованных товаров.</p>"
    cards = []
    for index, item in enumerate(items):
        photo = ""
        if item["images"]:
            url = html.escape(item["images"][min(1, len(item["images"]) - 1)]["url"], quote=True)
            loading = "eager" if filters and index < 4 else "lazy"
            photo = f'<img loading="{loading}" decoding="async" src="{url}" alt="" width="640" height="640">'
        attributes = {a["label"]: a["value"].strip() for a in item["attributes"]}
        keywords = " ".join([item["name"], item["sku"], item["brand"], categories[item["categoryId"]]["name"]] +
                            [f'{a["label"]} {a["value"]} {a["unit"]}' for a in item["attributes"]])
        metadata = {"price": item["price"] if item["price"] is not None else "", "category": item["categoryId"],
                    "search": keywords, "socket": attributes.get("Цоколь", ""),
                    "temperature": attributes.get("Цветовая температура", "")}
        attrs = " ".join(f'data-{key}="{html.escape(str(value), quote=True)}"' for key, value in metadata.items())
        identity = html.escape(item["id"], quote=True)
        actions = ('<div class="card-actions">'
                   f'<button type="button" data-favorite="{identity}" aria-label="В избранное" aria-pressed="false">'
                   + nav_icon("favorites") + '</button>'
                   f'<button type="button" data-add="{identity}" aria-label="Добавить в корзину">'
                   + nav_icon("cart") + '</button></div>') if filters else ""
        details = ' · '.join(f'{a["value"]} {a["unit"]}'.strip() for a in item["attributes"]
                             if a["label"] in {"Цоколь", "Мощность", "Цветовая температура"})
        cards.append(
            f'<li {attrs}><a href="/{product_path(item).strip("/")}">'
            f'<span class="product-thumb">{photo}{sale_badge(item)}</span>'
            f'<span class="tile-name" data-locale-source>{html.escape(item["name"])}</span>'
            + (f'<span class="tile-details">{html.escape(details)}</span>' if sidebar else '') +
            f'<span class="tile-price">{price_html(item)}</span></a>{actions}</li>'
        )
    grid = '<ul class="tiles product-tiles">' + "".join(cards) + '</ul>'
    if not filters:
        return grid

    def select(name, label, choices):
        if len(choices) < 2:
            return ""
        options = ''.join(f'<option value="{html.escape(value, quote=True)}">{html.escape(title)}</option>'
                          for value, title in choices)
        return (f'<label>{label}<select name="{name}"><option value="">Все</option>' + options + '</select></label>')

    category_ids = {item["categoryId"] for item in items}
    category_filter = select("category", "Тип светильника", [(key, value["name"]) for key, value in categories.items() if key in category_ids])
    facets = ""
    for name, label, attribute in (("socket", "Цоколь", "Цоколь"), ("temperature", "Температура света", "Цветовая температура")):
        values = sorted({a["value"].strip() for item in items for a in item["attributes"] if a["label"] == attribute and a["value"].strip()})
        facets += select(name, label, [(value, value + (" K" if name == "temperature" else "")) for value in values])
    if sidebar:
        views = ''.join(f'<button type="button" data-catalog-view="{view}" aria-label="{label}" title="{label}" '
                        f'aria-pressed="{str(view == "grid").lower()}">{nav_icon(view)}</button>'
                        for view, label in (("grid", "Крупные карточки"), ("compact", "Компактные карточки"), ("list", "Список")))
        return (
            '<div class="catalog-browser" data-view="grid"><aside class="catalog-sidebar" id="catalog-sidebar" aria-labelledby="catalog-sidebar-title">'
            '<div class="catalog-sidebar-heading"><h2 id="catalog-sidebar-title">Категории и фильтры</h2>'
            '<button type="button" data-close-filters aria-label="Закрыть фильтры">' + nav_icon("close") + '</button></div>'
            + category_navigation(active, vertical=True) +
            '<form id="product-filters" class="catalog-sidebar-filters" role="search" aria-label="Подбор светильников">'
            '<input type="hidden" name="category" value="">'
            '<section class="catalog-filter-group"><h3>Цена, ֏</h3><div class="catalog-price-range">'
            '<label><span>От</span><input name="minimum" type="number" min="0" step="any" inputmode="decimal" placeholder="0"></label>'
            '<label><span>До</span><input name="maximum" type="number" min="0" step="any" inputmode="decimal" placeholder="Любая"></label></div></section>'
            + ('<section class="catalog-filter-group catalog-facets">' + facets + '</section>' if facets else '') +
            '<button type="reset" class="catalog-reset">Сбросить фильтры</button>'
            '<button type="button" class="catalog-apply" data-close-filters>Показать товары</button></form>'
            '<div class="catalog-sidebar-help"><span>Нужна помощь с выбором?</span>' + link("rooms", "Подобрать по комнате") +
            link("ai", "Примерить с Lusar AI") + '</div></aside>'
            '<div class="catalog-filter-backdrop" hidden></div><section class="catalog-results" aria-label="Товары">'
            '<div class="catalog-tools"><button type="button" class="catalog-filter-trigger" aria-controls="catalog-sidebar" aria-expanded="false">'
            + nav_icon("filter") + '<span>Фильтры</span><span id="catalog-active-count" hidden></span></button>'
            '<label class="catalog-search"><span class="visually-hidden">Поиск по каталогу</span><span>' + nav_icon("search") +
            '<input form="product-filters" name="q" type="search" placeholder="Название или артикул" autocomplete="off"></span></label>'
            '<label class="catalog-sort"><span class="visually-hidden">Сортировка</span>'
            '<select form="product-filters" name="sort"><option value="default">Как в каталоге</option>'
            '<option value="low">Сначала дешевле</option><option value="high">Сначала дороже</option><option value="name">По названию</option></select></label>'
            '<div class="catalog-views" role="group" aria-label="Вид каталога">' + views + '</div></div>'
            '<div class="catalog-results-meta"><p id="product-filter-count" role="status"></p>'
            '<button type="reset" form="product-filters" class="text-button" id="catalog-clear" hidden>Сбросить фильтры</button></div>'
            + grid + '<section class="catalog-empty" id="catalog-empty" hidden><h2>Ничего не найдено</h2>'
            '<p>Попробуйте изменить запрос или сбросить фильтры.</p><button type="reset" form="product-filters">Сбросить фильтры</button></section></section></div>'
            '<div class="catalog-shopping-feedback"><button type="button" data-dismiss-shopping aria-label="Закрыть уведомление">×</button>'
            '<p id="cart-status" role="status"></p><p id="favorite-status" role="status"></p>'
            '<p id="cart-next" hidden>' + link("cart", "Перейти в корзину") + '</p></div><script src="/product-filters.js" defer></script>'
        )
    return (
        '<form id="product-filters" class="product-filters" role="search" aria-label="Подбор светильников" hidden>'
        '<div class="catalog-toolbar"><label class="catalog-search"><span class="visually-hidden">Поиск по каталогу</span>'
        '<span>' + nav_icon("search") + '<input name="q" type="search" placeholder="Название или артикул" autocomplete="off"></span></label>'
        '<label><span class="visually-hidden">Сортировка</span><select name="sort"><option value="default">Как в каталоге</option>'
        '<option value="low">Сначала дешевле</option><option value="high">Сначала дороже</option></select></label></div>'
        '<details class="catalog-filter-panel"><summary>Фильтры<span aria-hidden="true">＋</span></summary><div class="catalog-filter-fields">'
        + category_filter + '<label>Цена от, ֏ <input name="minimum" type="number" min="0" step="any" inputmode="decimal"></label>'
        '<label>Цена до, ֏ <input name="maximum" type="number" min="0" step="any" inputmode="decimal"></label>' + facets +
        '</div></details><div class="catalog-result-bar"><p id="product-filter-count" role="status"></p>'
        '<button type="reset" class="text-button">Сбросить фильтры</button></div></form>'
        '<div class="catalog-shopping-feedback"><button type="button" data-dismiss-shopping aria-label="Закрыть уведомление">×</button>'
        '<p id="cart-status" role="status"></p><p id="favorite-status" role="status"></p>'
        '<p id="cart-next" hidden>' + link("cart", "Перейти в корзину") + '</p></div>' + grid +
        '<section class="catalog-empty" id="catalog-empty" hidden><h2>Ничего не найдено</h2>'
        '<p>Попробуйте изменить запрос или сбросить фильтры.</p><button type="reset" form="product-filters">Сбросить фильтры</button></section>'
        '<script src="/product-filters.js" defer></script>'
    )


def category_navigation(active="", *, vertical=False):
    def count(key=None):
        return ('<span class="category-count" aria-hidden="true">' + str(sum(1 for item in data["products"] if key is None or item["categoryId"] == key)) + '</span>') if vertical else ''
    links = '<a href="/catalog"' + (' aria-current="page"' if not active else '') + '><span>Все светильники</span>' + count() + '</a>'
    links += ''.join(f'<a href="/{category_path(key).strip("/")}"' +
                     (' aria-current="page"' if key == active else '') + f'><span>{html.escape(category["name"])}</span>{count(key)}</a>'
                     for key, category in categories.items())
    return '<nav class="catalog-categories" aria-label="Категории">' + links + '</nav>'


products_with_photos = {}
for item in data["products"]:
    if item["images"]:
        products_with_photos.setdefault(item["categoryId"], []).append(item)


def category_cards(keys, *, eager=False, atmosphere=False):
    short_names = {"pendants": "Подвесы", "outdoor": "Уличный свет"}
    loading = "eager" if eager else "lazy"
    cards = []
    for key in keys:
        if key not in categories:
            continue
        category = categories[key]
        products = products_with_photos.get(key)
        photo = ""
        if products:
            url = html.escape(products[0]["images"][0]["url"], quote=True)
            photo = f'<img loading="{loading}" decoding="async" src="{url}" alt="">'
        if atmosphere:
            scene = {"chandeliers":"gyumri-home", "pendants":"family-dining", "sconces":"gyumri-bedroom", "outdoor":"dilijan-terrace"}[key]
            photo = f'<img loading="lazy" decoding="async" src="/editorial/{scene}.webp" width="960" height="540" alt="">'
        label = html.escape(short_names.get(key, category["name"]))
        cards.append(
            f'<li><a href="/{category_path(key).strip("/")}"><span class="category-photo">{photo}</span>'
            f'<span class="category-label">{label}{nav_icon("forward")}</span></a></li>'
        )
    return '<ul class="category-cards">' + "".join(cards) + '</ul>'


home_categories = [key for key in ("chandeliers", "pendants", "sconces", "outdoor") if key in categories]
featured_products = [products[1] if len(products) > 1 else products[0]
                     for key in home_categories if (products := products_with_photos.get(key))]

write("", "Свет для жизни", (ROOT / "hero.html").read_text(encoding="utf-8")
      + '<section class="home-collection lighting-collection"><div class="collection-intro"><h2>Коллекция LUSAR</h2>' +
      link("catalog", "Весь каталог", direction=True) + '</div>' +
      category_cards(home_categories, atmosphere=True) +
      '</section><section class="home-collection"><div class="section-heading"><h2>Из каталога</h2>' +
      link("catalog", "Все светильники", direction=True) + '</div>' +
      product_grid(featured_products or data["products"][:4], filters=False) + '</section>' +
      '<section class="home-rooms"><div class="section-heading"><h2>Свет по комнатам</h2>' +
      link("rooms", "Все комнаты", direction=True) + '</div><ul>' +
      "".join(f'<li><a href="/rooms/{key}"><span class="room-number" aria-hidden="true">{index:02}</span>'
              f'<img src="/editorial/{design.ROOM_IMAGES[key]}.webp" alt="" width="960" height="540" loading="lazy"><span>{html.escape(name)}</span>{nav_icon("forward")}</a></li>'
              for index, (key, (name, *_)) in enumerate(ROOMS.items(), 1)) +
      '</ul></section><section class="home-ai"><div class="home-ai-photo">'
      '<img src="/scenes/ai-interior.jpg" alt="" width="1536" height="1024" loading="lazy" decoding="async">'
      '<span class="image-caption">Пример интерьера</span></div><div class="home-ai-copy">'
      '<span class="eyebrow">' + nav_icon("spark") + ' Lusar AI</span><h2>Ваш интерьер. Новый свет.</h2>'
      '<p>Загрузите фото комнаты и примерьте светильники из каталога.</p>'
      '<a class="button-link" href="/ai">Начать примерку</a>'
      '</div></section>' + design.home_editorial(),
      description="Светильники LUSAR для дома и проектов. Каталог освещения и примерка светильников в вашем интерьере с Lusar AI.")
write("catalog", "Каталог освещения",
      '<div class="section-heading catalog-heading"><div><span class="eyebrow">LUSAR · Коллекция света</span><h1>Каталог освещения</h1></div><nav aria-label="Подбор света">' +
      link("rooms", "По комнатам") + link("brands", "Бренды") + '</nav></div>' +
      '<section class="catalog-products" id="catalog-products" aria-label="Все светильники">' +
      product_grid(sorted(data["products"], key=lambda item: list(categories).index(item["categoryId"])), sidebar=True) + '</section>',
      description="Каталог LUSAR. Люстры, подвесные и настенные светильники, прожекторы и уличное освещение. Цены в армянских драмах.")
for key, category in categories.items():
    children = [(category_path(child), item["name"]) for child, item in categories.items() if item.get("parentId") == key]
    products = [item for item in data["products"] if item["categoryId"] == key]
    body = ''
    if children:
        body += "<h2>Подкатегории</h2>" + listing(children)
    if products or not children:
        body += product_grid(products, sidebar=True, active=key)
    write(category_path(key), category["name"], body, draft=not (products or children),
          description=f'{category["name"]} в каталоге LUSAR. Фотографии, характеристики, фильтры и сравнение светильников. Наличие уточнит менеджер.')
for item in data["products"]:
    photos = ""
    if item["images"]:
        name = html.escape(item["name"], quote=True)
        first_url = html.escape(item["images"][0]["url"], quote=True)
        thumbnails = "".join(
            f'<button type="button" data-photo="{html.escape(photo["url"], quote=True)}" '
            f'aria-pressed="{str(index == 1).lower()}" aria-label="Фото {index}">'
            f'<img loading="lazy" src="{html.escape(photo["url"], quote=True)}" alt=""></button>'
            for index, photo in enumerate(item["images"], 1)
        ) if len(item["images"]) > 1 else ""
        photos = (
            f'<section class="product-gallery" aria-label="Фотографии товара">'
            f'<a class="product-photo" id="product-photo-link" href="{first_url}" aria-label="Увеличить фото">'
            f'<img id="product-photo" src="{first_url}" alt="{name}" fetchpriority="high"></a>'
            f'<div class="gallery-navigation" hidden><button type="button" data-gallery-step="-1" aria-label="Предыдущее фото">{nav_icon("back")}</button>'
            f'<span id="gallery-counter" aria-live="polite">1 / {len(item["images"])}</span>'
            f'<button type="button" data-gallery-step="1" aria-label="Следующее фото">{nav_icon("forward")}</button></div>'
            f'<div class="photo-thumbnails">{thumbnails}</div>'
            f'<dialog id="product-photo-dialog" aria-label="Увеличенное фото товара">'
            '<form method="dialog"><button>Закрыть</button></form>'
            f'<img id="product-photo-large" alt="{name}">'
            f'<div class="gallery-modal-navigation" hidden><button type="button" data-gallery-step="-1" aria-label="Предыдущее фото">{nav_icon("back")}</button>'
            f'<span class="gallery-modal-counter"></span><button type="button" data-gallery-step="1" aria-label="Следующее фото">{nav_icon("forward")}</button></div>'
            '</dialog></section>'
            '<script src="/product-gallery.js" defer></script>'
        )
    specs = "".join(f'<dt>{html.escape(a["label"])}</dt><dd>{html.escape(a["value"])} {html.escape(a["unit"])}</dd>' for a in item["attributes"])
    price = price_html(item) + sale_badge(item)
    highlights = [a for a in item["attributes"] if a["label"] in {"Цоколь", "Мощность", "Цветовая температура", "Защита IP", "Диаметр"}][:3]
    highlights_html = '<dl class="product-highlights">' + ''.join(
        f'<div><dt>{html.escape(a["label"])}</dt><dd>{html.escape(a["value"])} {html.escape(a["unit"])}</dd></div>' for a in highlights) + '</dl>' if highlights else ''
    brand_id = product_brand_ids.get(item["id"])
    brand_link = f'<p>Бренд: {link(brand_path(brand_id), brands[brand_id]["name"])}</p>' if brand_id else ""
    if not brand_id and item["brand"].strip():
        brand_link = f'<p>Бренд: {html.escape(item["brand"].strip())}</p>'
    brand_name = brands[brand_id]["name"] if brand_id else item["brand"].strip()
    photo_urls = [photo["url"] for photo in item["images"]]
    product_url = PUBLIC_ORIGIN + "/" + product_path(item).strip("/")
    structured_data = {
        "@context": "https://schema.org", "@type": "Product", "url": product_url,
        "name": item["name"], "sku": item["sku"],
    }
    if photo_urls:
        structured_data["image"] = photo_urls
    if item["description"].strip():
        structured_data["description"] = item["description"]
    if brand_name:
        structured_data["brand"] = {"@type": "Brand", "name": brand_name}
    if item["price"] is not None:
        structured_data["offers"] = {"@type": "Offer", "url": product_url,
                                     "price": item["price"], "priceCurrency": "AMD"}
    peers = [candidate for candidate in data["products"] if candidate["categoryId"] == item["categoryId"]]
    position = peers.index(item)
    related = (peers[position + 1:] + peers[:position])[:4]
    structured_data["category"] = categories[item["categoryId"]]["name"]
    if related:
        structured_data["isRelatedTo"] = [{"@id": PUBLIC_ORIGIN + "/" + product_path(peer).strip("/") + "#product"} for peer in related]
    related_section = ('<section class="related-products"><div class="section-heading"><h2>В этой категории</h2>' +
                       link(category_path(item["categoryId"]), "Все модели", direction=True) + '</div>' + product_grid(related, filters=False) + '</section>') if related else ""
    write(product_path(item), item["name"],
          f'<nav class="breadcrumbs" aria-label="Навигация по каталогу">{link("catalog", "Каталог")} <span aria-hidden="true">/</span> '
          f'{link(category_path(item["categoryId"]), categories[item["categoryId"]]["name"])}</nav>'
          f'<section class="product-layout">{photos}<div class="product-info">'
          f'<p class="eyebrow">Артикул {html.escape(item["sku"])}</p>'
          f'<h1 data-locale-source>{html.escape(item["name"])}</h1><p class="product-price">{price}</p>'
          '<p class="availability"><span aria-hidden="true"></span>Наличие уточнит менеджер.</p>' + highlights_html +
          f'<div class="product-actions"><button class="primary-action" type="button" data-add="{html.escape(item["id"], quote=True)}">Добавить в корзину</button>'
          f'<button type="button" data-favorite="{html.escape(item["id"], quote=True)}" aria-pressed="false">{nav_icon("favorites")}<span>В избранное</span></button></div>'
          '<p id="favorite-status" role="status"></p>'
          '<div class="product-secondary-actions">'
          f'<button class="text-button" type="button" data-compare="{html.escape(item["id"], quote=True)}" aria-pressed="false">Сравнить</button>'
          f'{link("compare", "Открыть сравнение")}</div><p id="compare-status" role="status"></p>'
          f'<p role="status" id="cart-status"></p><p id="cart-next" hidden>{link("cart/", "Перейти в корзину")}</p>'
          '<div class="product-ai-note">' + nav_icon("spark") +
          f'<div>{link("ai?product=" + quote(item["id"], safe=""), "Примерить в моей комнате")}'
          '</div>'
          f'<span>{link("support?product=" + quote(item["id"], safe=""), "Уточнить по товару")}</span></div>'
          '</div></section><div class="product-details"><section><h2>О светильнике</h2>'
          f'<p data-locale-source>{html.escape(item["description"])}</p>{brand_link}</section>'
          f'<section><h2>Характеристики</h2><dl>{specs}</dl></section></div>' + related_section,
          description=" ".join(item["description"].split())[:160],
          image=photo_urls[0] if photo_urls else "", structured_data=structured_data)

draft_routes = {
    "partners": (("brands", "Бренды"), ("contacts", "Контакты")),
    "projects": (("rooms", "По комнатам"), ("ai", "Lusar AI")),
    "professionals": (("contacts", "Контакты"), ("catalog", "Каталог")),
    "professionals/request": (("contacts", "Контакты"), ("professionals", "Дизайнерам и бизнесу")),
    "services": (("ai", "Lusar AI"), ("support", "Поддержка")),
    "selection": (("catalog", "Каталог"), ("rooms", "По комнатам")),
    "legal/terms": (("payment", "Оплата"), ("support", "Поддержка")),
    "legal/privacy": (("legal/cookies", "Политика cookie"), ("contacts", "Контакты")),
    "legal/loyalty": (("offers", "Акции"), ("account/loyalty", "Скидки и промокоды")),
    "legal/ai": (("ai", "Lusar AI"), ("contacts", "Контакты")),
    "account/projects": (("account", "Личный кабинет"), ("ai", "Lusar AI")),
    "account/notifications": (("account", "Личный кабинет"), ("account/orders", "Мои заказы")),
}
for path, title in FOOTER + EXTRA:
    if path in draft_routes:
        write(path, title, '<div class="info-cards">' +
              information_card("spark", "Страница в разработке", info_actions(draft_routes[path]), featured=True) +
              '</div>', draft=True)

contact_details = business.contact(design.t)
store_phone = business.phone()
FAQ = [
    ("Можно ли оформить заявку без регистрации?", "Да. Добавьте товары в корзину, укажите имя и телефон. Email и адрес можно оставить пустыми."),
    ("Что происходит после отправки заявки?", "Вы получите номер заявки и ссылку для проверки статуса. Менеджер свяжется с вами для подтверждения заказа."),
    ("Как оплатить заказ?", "Принимаем наличные, банковские карты и банковские переводы. Детали оплаты согласовываются индивидуально с менеджером."),
    ("Можно ли узнать наличие по сайту?", "Пока наличие уточняет менеджер. При обращении укажите артикул со страницы товара."),
    ("Как действует скидка 10% на первый заказ?", "Пока акция активна, она доступна зарегистрированным покупателям без выполненных заказов. Отменённая заявка не лишает права на скидку. Скидка применяется отдельно от промокода и скидки кабинета."),
    ("Почему скидка по промокоду меньше его номинала?", "Промокод уменьшает стоимость товаров максимум на 20%. Например, при заказе на 10 000 ֏ код на 5 000 ֏ даст скидку 2 000 ֏."),
]
write("faq", "Частые вопросы",
      '<div class="faq-layout"><aside><p class="lead">Поможем с заказом и выбором света.</p>' +
      contact_details + link("support", "Задать вопрос", direction=True) + '</aside><div class="faq-list">' +
      "".join(f'<details><summary>{html.escape(question)}{nav_icon("chevron")}</summary><p>{html.escape(answer)}</p></details>'
              for question, answer in FAQ) + '</div></div>' +
      info_actions((("payment", "Подробнее об оплате"), ("delivery", "Доставка"), ("returns", "Гарантия и возврат"))),
      structured_data=discovery.questions(FAQ),
      description="Ответы на частые вопросы о заказах, способах оплаты, наличии и скидках LUSAR.")
write("support", "Поддержка и сервис",
      '<p id="support-product" class="page-note" hidden><span>Вопрос по товару</span> <a id="support-product-link"></a></p>'
      '<div class="info-cards info-cards-pair">' +
      information_card("phone", "Позвонить в LUSAR", contact_details +
                       '<p>По заказу назовите его номер. По товару назовите артикул со страницы товара.</p>', featured=True) +
      information_card("orders", "Статус заявки", '<p>Откройте приватную ссылку, выданную после оформления заявки.</p>' +
                       info_actions((("order-status", "Проверить статус заявки"), ("faq", "Частые вопросы")))) +
      '</div><script src="/support.js" defer></script>',
      description="Связь с LUSAR по вопросам товаров и заказов. Часы работы, телефон и проверка статуса заявки.")
legal_pages = [(path, title) for path, title in EXTRA if path.startswith("legal/")]
write("legal", "Правовая информация",
      '<div class="legal-index">' + listing(legal_pages) + '</div>')
write("legal/cookies", "Политика cookie",
      '<div class="info-cards info-cards-pair">' +
      information_card("orders", "Настройки сайта",
                       '<p>Браузер сохраняет выбранную тему и язык, корзину и избранное.</p>') +
      information_card("overview", "Статистика",
                       '<p>Выбор статистики можно изменить через «Настройки cookie» в подвале.</p>') +
      '</div><p class="page-note">Страница в разработке</p>', draft=True)
launch_pages.render(write, information_card, info_actions)
write("ai", "Lusar AI", (ROOT / "ai-page.html").read_text(encoding="utf-8")
      .replace("<!-- spark-icon -->", nav_icon("spark")).replace("<!-- upload-icon -->", nav_icon("upload")), description="Примерьте светильники LUSAR на фото своей комнаты. Загрузите снимок или выберите пример, укажите пожелания и сравните освещение до и после.")
design.render_rooms(write, ROOMS, category_cards, product_grid, data["products"], nav_icon)
design.render_journal(write)
write("journal/guides", "Как выбрать свет",
      '<div class="info-cards">' +
      information_card("overview", "Разделите свет по задачам",
                       '<p>Отметьте, где нужен общий свет, где вы читаете или работаете и какие детали хотите выделить.</p>') +
      information_card("lamp", "Проверьте размеры",
                       '<p>Измерьте высоту потолка и расстояние до мебели. Сверьте размеры светильника и длину подвеса.</p>') +
      information_card("spark", "Посмотрите на свет в интерьере",
                       '<p>Загрузите фото комнаты в Lusar AI и оцените, как выбранная модель выглядит в вашем пространстве.</p>') +
      '</div>' + info_actions((("rooms", "Все комнаты"), ("ai", "Примерить с Lusar AI"), ("journal", "Статьи"))),
      description="Как спланировать освещение, сверить размеры светильника и примерить модель на фотографии комнаты.")
write("brands", "Бренды", listing([(brand_path(key), brand["name"]) for key, brand in sorted(brands.items())])
      if brands else '<div class="info-cards">' +
      information_card("lamp", "Страница в разработке", info_actions((("catalog", "Каталог"),)), featured=True) +
      '</div>', draft=not brands)
for key, brand in brands.items():
    write(brand_path(key), brand["name"],
          '<div class="section-heading info-section"><h2>Товары бренда</h2>' + link("brands", "Все бренды", direction=True) +
          '</div>' + product_grid(brand["products"]), description=f"Светильники {brand['name']} в каталоге LUSAR.")
write("search", "Поиск по каталогу", """
<form id="catalog-search" class="site-search" action="/search" role="search">
  <label for="site-search-query" class="visually-hidden">Название, артикул или характеристика</label>
  <input id="site-search-query" type="search" name="q" maxlength="120" placeholder="Название, артикул или характеристика" autocomplete="off">
  <button class="primary-action">Найти</button>
</form>
<p id="search-status" class="lead" role="status"></p>
<ul id="search-results" class="page-links search-results"></ul>
<script src="/search.js" defer></script>
""" + info_actions((("catalog", "Открыть каталог"),)), draft=True)
offers_content = design.offers(nav_icon)
sale_items = [item for item in data["products"] if "regularPrice" in item]
if sale_items:
    offers_content += ('<section class="sale-collection"><h2>' +
                       design.t("Товары со скидкой", "Զեղչված ապրանքներ", "On sale") +
                       '</h2>' + product_grid(sale_items, filters=False) + '</section>')
write("offers", "Акции", offers_content, description="Скидка на первый заказ и 10% в день рождения с промокодом Happy. Условия акций LUSAR.")
design.render_privacy(write)
business_pages.render(write, information_card, info_actions)
for retired, destination in (("stores/yerevan-arshakunyats", business.CONFIG["storePath"]), ("about/founder", "about")):
    write(retired, "LUSAR", info_actions(((destination, "О LUSAR"),)), draft=True)
loyalty_rows = "".join(
    f'<tr><td>{("От " + f"{threshold:,}".replace(",", " ") + " ֏") if threshold else "До 50 000 ֏"}</td><td>{discount}%</td></tr>'
    for threshold, discount in LOYALTY_TIERS
)
write("account/loyalty", "Скидки и промокоды",
      f"<p>Пока акция действует, всем зарегистрированным покупателям без выполненных заказов доступна скидка "
      f"{FIRST_ORDER_PERCENT}% на первый заказ. Она применяется отдельно от других скидок и промокодов.</p>"
      "<p>Накопления бессрочные. Учитываются полученные и оплаченные товары по сумме после скидок, без доставки. "
      "При возврате накопленная сумма пересчитывается.</p>"
      '<table><caption>Уровни программы лояльности</caption><thead><tr><th scope="col">Накоплено</th>'
      f'<th scope="col">Скидка</th></tr></thead><tbody>{loyalty_rows}</tbody></table>', draft=True)
ACCOUNT_VIEWS = {"account": ("Личный кабинет", "overview"), "account/orders": ("Мои заказы", "orders"),
                 "account/addresses": ("Профиль", "settings"), "account/loyalty": ("Мои скидки", "loyalty"),
                 "account/settings": ("Профиль", "settings"), "account/sign-in": ("Вход в LUSAR", "sign-in"),
                 "account/register": ("Регистрация", "register"), "account/recovery": ("Восстановление доступа", "recovery")}
def customer_icons(markup):
    return re.sub(r"{{icon:([a-z]+)}}", lambda match: nav_icon(match[1]), markup)


account_nav = customer_icons((ROOT / "account-nav.html").read_text(encoding="utf-8"))
account_nav += '<script src="/account-nav.js" defer></script>'
account_page = (ROOT / "account-page.html").read_text(encoding="utf-8")
for account_path, (account_title, account_view) in ACCOUNT_VIEWS.items():
    account_body = customer_icons(account_page.replace("{{title}}", html.escape(account_title))
                                  .replace("{{view}}", account_view).replace("{{account_nav}}", account_nav))
    write(account_path, account_title, account_body, draft=True)


def shopping_workspace(body):
    return f'<div class="shopping-workspace">{account_nav}<div class="shopping-content">{body}</div></div>'


def order_steps(current):
    steps = []
    for index, (icon, name) in enumerate((("cart", "Корзина"), ("account", "Контакты"), ("check", "Подтверждение")), 1):
        state = ' aria-current="step"' if index == current else ' data-complete' if index < current else ''
        content = '<span class="order-step-icon">' + nav_icon(icon) + f'</span><span>{name}</span>'
        content = f'<a href="/cart">{content}</a>' if current == 2 and index == 1 else f'<span>{content}</span>'
        steps.append(f'<li{state}>{content}</li>')
    return '<nav class="order-steps" aria-label="Этапы заявки"><ol>' + "".join(steps) + '</ol></nav>'


def order_summary(checkout=False):
    promo_form = ' form="checkout"' if checkout else ''
    action = ('<button id="checkout-submit" class="primary-action" type="submit" form="checkout">Отправить заявку</button>'
              if checkout else f'<p id="checkout-link" hidden><a class="button-link" href="/checkout">К оформлению {nav_icon("forward")}</a></p>')
    return ('<aside id="order-summary" class="order-summary" aria-labelledby="order-summary-heading">'
            '<h2 id="order-summary-heading">' + nav_icon("cart") + 'Ваш заказ</h2><dl class="order-totals">'
            '<div><dt>Товары</dt><dd id="order-subtotal">—</dd></div>'
            '<div id="order-account-discount-row" hidden><dt>Скидка кабинета</dt><dd id="order-account-discount">—</dd></div>'
            '<div id="order-first-discount-row" hidden><dt>Скидка на первый заказ</dt><dd id="order-first-discount">—</dd></div>'
            '<div id="order-discount-row" hidden><dt>Скидка по промокоду</dt><dd id="order-discount">—</dd></div></dl>'
            '<div id="account-checkout-benefits" class="account-checkout-benefits" hidden><label for="discount-mode">Выберите скидку</label>'
            '<select id="discount-mode" name="discountMode" form="checkout"><option value="none">Только промокод</option>'
            '<option value="first">10% на первый заказ</option><option value="loyalty">Скидка кабинета и промокод</option></select>'
            '<p id="account-checkout-level"></p></div>'
            '<details class="order-promo"><summary>Промокод <span aria-hidden="true">＋</span></summary>'
            '<label class="visually-hidden" for="order-promo">Промокод</label>'
            f'<input id="order-promo" name="promo"{promo_form} autocomplete="off" maxlength="32" placeholder="Введите промокод" aria-describedby="promo-total">'
            '<p id="promo-total" role="status"></p></details>'
            '<p id="cart-summary" role="status"></p><div class="order-summary-actions">'
            '<div class="order-grand-total"><span>Предварительный итог</span><strong id="order-total">—</strong></div>' + action + '</div>' +
            '<div class="order-payment-info"><p class="order-payment-note">Оплата после подтверждения.</p>'
            '<p class="order-summary-note">Наличие, способ получения и итоговую сумму уточнит менеджер.</p>'
            '<a class="order-payment-link" href="/payment">Способы оплаты</a>' + (business.response_note(design.t) if checkout else '') + '<p><a href="/legal/terms">Условия заявок и продажи</a> · <a href="/legal/privacy">Конфиденциальность</a></p></div></aside>')


def empty_bag():
    return ('<section id="cart-empty" class="cart-empty" hidden>'
            f'<span class="empty-state-icon">{nav_icon("cart")}</span><div class="empty-state-copy">'
            '<h2>Пока нет товаров</h2><p>Вернитесь к выбору света или откройте сохранённые модели.</p>'
            '<div class="empty-state-actions"><a class="button-link" href="/catalog" data-continue-shopping>Продолжить покупки</a>'
            '<a class="cart-continue" href="/favorites">Избранное</a></div></div></section>')


write("cart", "Корзина", shopping_workspace('<div class="order-page-heading"><h1>Корзина</h1><p id="cart-count"></p>'
      '<div class="order-flow-links cart-return-links">'
      f'<a class="cart-continue direction-link" href="/catalog" data-continue-shopping>{nav_icon("back")}Продолжить покупки</a>'
      '<a class="cart-continue" href="/favorites">Избранное</a></div></div>' + order_steps(1) +
      '<div class="order-flow-layout" id="order-flow"><section class="cart-content" aria-label="Товары в корзине">'
      '<div id="cart-items"></div><p id="cart-message" role="status"></p></section>' + order_summary() + '</div>' + empty_bag()), draft=True)
write("favorites", "Избранное", shopping_workspace('<div class="order-page-heading wishlist-toolbar"><h1>Избранное</h1>'
      f'<a class="button-link wishlist-cart-link" id="cart-next" href="/cart">{nav_icon("cart")}Перейти в корзину</a></div>'
      '<p id="favorite-status" role="status"></p><p id="cart-status" role="status"></p>'
      '<ul id="favorite-items" class="wishlist-grid" aria-label="Избранное"></ul>'
      f'<template id="wishlist-remove-icon">{nav_icon("close")}</template>'
      '<section id="wishlist-empty" class="cart-empty" hidden>'
      f'<span class="empty-state-icon">{nav_icon("favorites")}</span><div class="empty-state-copy">'
      '<h2>Пока нет сохранённых товаров</h2><p>Сохраняйте светильники, к которым хотите вернуться.</p>'
      '<div class="empty-state-actions"><a class="button-link" href="/catalog">Открыть каталог</a></div></div></section>'), draft=True)
write("compare", "Сравнение светильников", '<p id="compare-status" class="lead" role="status"></p>'
      '<div id="compare-table" class="comparison-scroll" role="region" aria-label="Таблица сравнения" tabindex="0"></div>'
      + info_actions((("catalog", "Открыть каталог"),)), draft=True)
write("checkout", "Оформление заявки", """
<div class="order-page-heading"><h1>Оформление заявки</h1><p id="checkout-account-mode">Без регистрации</p></div>
""" + order_steps(2) + """
<div class="order-flow-layout" id="order-flow">
<section class="checkout-content">
<form id="checkout" hidden>
  <div class="checkout-form-heading"><span class="eyebrow">01</span><h2>Как с вами связаться</h2></div>
  <p class="checkout-form-note">Укажите имя и телефон. Остальное — по желанию.</p>
  <a id="checkout-sign-in" href="/auth/start?return=/checkout" hidden>Войти и использовать скидку кабинета</a>
  <div class="checkout-fields">
    <label>Имя <input name="name" autocomplete="name" required maxlength="120" placeholder="Ваше имя"></label>
    <label>Телефон <input name="phone" type="tel" autocomplete="tel" inputmode="tel" required maxlength="40" placeholder="+374" aria-describedby="phone-help"></label>
  </div>
  <p id="phone-help" class="visually-hidden">Позвоним, чтобы подтвердить заявку.</p>
  <details class="checkout-optional"><summary>Email и адрес (необязательно)<span aria-hidden="true">＋</span></summary>
    <div class="checkout-fields">
      <label>Email (необязательно) <input name="email" type="email" autocomplete="email" maxlength="254" placeholder="name@example.com"></label>
      <label>Адрес (необязательно) <input name="address" autocomplete="street-address" maxlength="300" placeholder="Город, улица, дом"></label>
    </div>
  </details>
</form>
<details class="checkout-review" open><summary class="checkout-form-heading"><span class="eyebrow">02</span><span>Товары в заявке</span><span class="review-toggle" aria-hidden="true">＋</span></summary>
<div id="cart-items"></div><p id="cart-message" role="status"></p></details>
</section>
""" + order_summary(checkout=True) + '</div>' + empty_bag() +
      '<p id="checkout-status" class="checkout-status" role="status" tabindex="-1"></p>'
      '<section class="checkout-success" id="checkout-success" hidden><h2>Заявка принята</h2>'
      '<p id="checkout-success-number"></p><p>Менеджер свяжется с вами в ближайшее время.</p>'
      f'<p>Часы связи с менеджером: {SERVICE_HOURS}.</p>'
      '<p><a id="order-status-link" hidden>Проверить статус заявки</a></p>'
      '<a href="/catalog">Вернуться в каталог</a></section>', draft=True)
write("checkout/received", "Подтверждение заявки", '<div id="receipt-steps" hidden>' + order_steps(3) + '</div>' + f"""
<section class="receipt-card">
<span class="receipt-symbol" aria-hidden="true" hidden>{nav_icon("check")}</span>
<h1 id="receipt-title">Подтверждение заявки</h1>
<p id="receipt-label" class="receipt-order-label" hidden>Номер заявки</p>
<p id="receipt-number" class="receipt-number" role="status">Здесь появится номер после отправки заявки.</p>
<div id="receipt-details" hidden>
  <p>Менеджер свяжется с вами, чтобы подтвердить наличие, итоговую сумму и способ получения.</p>
  <div class="receipt-contact"><p><span>На связи</span> · <span class="receipt-hours">{SERVICE_HOURS}</span></p>{store_phone}</div>
  <p class="receipt-note">При звонке назовите номер заявки.</p>
  <p><a id="receipt-tracking" class="button-link" hidden>Проверить статус заявки</a></p>
</div>
<div class="receipt-links"><a href="/catalog">Вернуться в каталог</a><a href="/contacts">Контакты</a></div>
</section>
<script src="/receipt.js?v=3" defer></script>
""", draft=True)
write("order-status", "Статус заявки", f"""
<meta name="referrer" content="no-referrer">
<section class="receipt-card tracking-card">
  <span class="receipt-symbol" aria-hidden="true">{nav_icon("orders")}</span>
  <h1>Статус заявки</h1>
  <p id="guest-order-status" role="status">Откройте приватную ссылку, выданную после оформления заявки.</p>
  <div class="receipt-links"><a href="/account/orders">Мои заказы</a><a href="/contacts">Контакты</a></div>
</section>
<script src="/order-status.js" defer></script>
""", draft=True)
sitemap_groups = (
    ("Выбор света", [("", "Главная"), ("ai", "Lusar AI"), ("offers", "Акции"), ("brands", "Бренды")] +
     [(brand_path(key), brand["name"]) for key, brand in brands.items()]),
    ("Каталог", [("catalog", "Все светильники")] +
     [(category_path(key), category["name"]) for key, category in categories.items()]),
    ("По комнатам", [("rooms", "Все комнаты")] + [(f"rooms/{key}", title) for key, (title, _, _) in ROOMS.items()]),
    ("Покупателям", list(FOOTER_GROUPS[1][1]) + [("order-status", "Статус заявки")]),
    ("О LUSAR", [item for item in FOOTER_GROUPS[2][1] if item[0] != "sitemap"] +
     [(path, title) for path, title in EXTRA if path in {"stores", "professionals", "services"}] + [("selection", "Подбор света"), ("projects", "Проекты освещения")]),
    ("Статьи", (("journal", "Все статьи"), ("journal/guides", "Как выбрать свет"))),
    ("Правовая информация", legal_pages),
    ("Личный кабинет", (("account", "Обзор"), ("account/orders", "Мои заказы"), ("account/settings", "Профиль"),
                       ("account/loyalty", "Мои скидки"), ("cart", "Корзина"), ("favorites", "Избранное"))),
)
write("sitemap", "Карта сайта", '<div class="sitemap-groups">' +
      "".join(f'<section><h2>{title}</h2>{listing(items)}</section>' for title, items in sitemap_groups) + '</div>')
write("404", "Страница не найдена", '<div class="info-cards">' +
      information_card("search", "Попробуйте поиск",
                       info_actions((("search", "Поиск"), ("catalog", "Вернуться в каталог"))), featured=True) +
      '</div>', draft=True)
(OUT / "404.html").write_bytes((OUT / "404/index.html").read_bytes())
(OUT / "catalog.html").write_text(
    '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="robots" content="noindex">'
    '<title>Каталог LUSAR</title><script src="/legacy-catalog.js" defer></script>'
    '<p><a href="/catalog">Перейти в каталог LUSAR</a></p></html>', encoding="utf-8"
)
(OUT / "legacy-catalog.js").write_text(
    "const productPaths = " + json.dumps({item["id"]: "/" + product_path(item).rstrip("/") for item in data["products"]}) +
    ";\nconst id = new URLSearchParams(location.search).get('product');\n"
    "location.replace(!id ? '/catalog' : Object.hasOwn(productPaths, id) ? productPaths[id] : '/catalog/unavailable');\n",
    encoding="utf-8"
)
write("catalog/unavailable", "Товар сейчас недоступен",
      '<div class="info-cards">' +
      information_card("lamp", "Все светильники", "<p>Посмотрите актуальные товары в каталоге.</p>" +
                       info_actions((("catalog", "Открыть каталог"),)), featured=True) + '</div>', draft=True)
sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
routes = {urlsplit(url).path.strip("/") for url in indexable}
for url in sorted(localized.address(PUBLIC_ORIGIN, route, lang) for route in routes for lang in localized.LANGS):
    ElementTree.SubElement(ElementTree.SubElement(sitemap, "url"), "loc").text = url
ElementTree.ElementTree(sitemap).write(OUT / "sitemap.xml", encoding="utf-8", xml_declaration=True)
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n" + (f"Sitemap: {PUBLIC_ORIGIN}/sitemap.xml\n" if discovery.INDEXING else ""), encoding="utf-8")
(OUT / "site.css").write_bytes((ROOT / "site.css").read_bytes())
for asset in ("staff.css", "staff.js"):
    (OUT / asset).write_bytes((ROOT / asset).read_bytes())
(OUT / "theme.js").write_bytes((ROOT / "theme.js").read_bytes())
locale_source = (ROOT / "locale.js").read_text(encoding="utf-8")
dictionary = json.loads((ROOT / "ui-translations.json").read_text(encoding="utf-8"))
dictionary.update(design.TRANSLATIONS)
(OUT / "locale.js").write_text(locale_source.replace("/* dictionary */ {}", json.dumps(dictionary, ensure_ascii=False))
    .replace("/* routes */ []", json.dumps(sorted(routes))), encoding="utf-8")
for asset in ("storefront.css", "storefront.js", "styles.css", "styles.js"):
    (OUT / asset).write_bytes((ROOT / asset).read_bytes())
(OUT / "editorial").mkdir(exist_ok=True)
# Continue each photograph's edge colours through its containment area.
# The fixture itself retains object-fit: contain, including in dynamic saved lists.
photo_surfaces = json.loads((ROOT / "photo-surfaces.json").read_text(encoding="utf-8"))
photo_rules = []
image_urls = {image["id"]: image["url"] for product in data["products"] for image in product["images"]}
for photo_url, surface in photo_surfaces.items():
    photo_url = image_urls.get(photo_url.rsplit("/", 1)[-1], photo_url)
    if not re.fullmatch(r"linear-gradient\(180deg,(?:#[0-9a-f]{6} [0-9]+%,?)+\)", surface):
        raise ValueError("Invalid photograph surface")
    selector = ':is(.product-thumb,.category-photo,.product-photo,.wishlist-photo,.cart-row-photo):has(>img[src=' + json.dumps(photo_url) + '])'
    photo_rules.append(selector + '{background:' + surface + '!important}')
with (OUT / "storefront.css").open("a", encoding="utf-8") as css:
    css.write("\n" + "\n".join(photo_rules))
for name in ("guides.css","guides.js"):
    (OUT / name).write_bytes((ROOT / name).read_bytes())
for asset in [*(ROOT / "editorial").glob("*.webp"), *(ROOT / "editorial").glob("*.jpg")]:
    (OUT / "editorial" / asset.name).write_bytes(asset.read_bytes())
(OUT / "cookie-settings.js").write_bytes((ROOT / "cookie-settings.js").read_bytes())
(OUT / "analytics.js").write_bytes((ROOT / "analytics.js").read_bytes())
(OUT / "scenes.js").write_bytes((ROOT / "scenes.js").read_bytes())
(OUT / "site-nav.js").write_bytes((ROOT / "site-nav.js").read_bytes())
(OUT / "catalog-live.js").write_bytes((ROOT / "catalog-live.js").read_bytes())
(OUT / "account-session.js").write_bytes((ROOT / "account-session.js").read_bytes())
(OUT / "account-page.js").write_bytes((ROOT / "account-page.js").read_bytes())
(OUT / "account-nav.js").write_bytes((ROOT / "account-nav.js").read_bytes())
(OUT / "lusar-lighting.png").write_bytes((ROOT / "lusar-lighting.png").read_bytes())
discovery.assets(OUT, indexable, PUBLIC_ORIGIN)
(OUT / "favicon.svg").write_bytes((ROOT / "favicon.svg").read_bytes())
(OUT / "order-status.js").write_bytes((ROOT / "order-status.js").read_bytes())
(OUT / "receipt.js").write_bytes((ROOT / "receipt.js").read_bytes())
(OUT / "product-gallery.js").write_bytes((ROOT / "product-gallery.js").read_bytes())
(OUT / "product-filters.js").write_bytes((ROOT / "product-filters.js").read_bytes())
(OUT / "ai-preview.js").write_text(
    "const aiProducts = " + json.dumps({
        item["id"]: {"name": item["name"], "path": "/" + product_path(item).rstrip("/"),
                     "image": item["images"][0]["url"] if item["images"] else ""}
        for item in data["products"]
    }, ensure_ascii=False) + ";\n" + (ROOT / "ai-preview.js").read_text(encoding="utf-8"), encoding="utf-8"
)
(OUT / "scenes").mkdir(exist_ok=True)
for name in ("lusar-hero.webp", "lusar-scene-day.webp", "lusar-scene-evening.webp", "ai-interior.jpg",
             "lusar-room-off.webp", "lusar-room-on.webp", "lusar-room-ararat-off.webp", "lusar-room-ararat-on.webp", "lusar-curtain-fabric.webp"):
    (OUT / "scenes" / name).write_bytes((ROOT / "scenes" / name).read_bytes())
search_index = [
    {"name": item["name"], "path": "/" + product_path(item).rstrip("/"), "sku": item["sku"],
     "price": display_price(item), "regularPrice": item.get("regularPrice"), "image": item["images"][0]["url"] if item["images"] else "",
     "keywords": " ".join([item["brand"], categories[item["categoryId"]]["name"],
                          brand_registry.get(product_brand_ids.get(item["id"]), {}).get("name", "")] +
                         [f'{a["label"]} {a["value"]} {a["unit"]}' for a in item["attributes"]])}
    for item in data["products"]
] + [
    {"name": category["name"], "path": "/" + category_path(key).rstrip("/"), "sku": "", "keywords": ""}
    for key, category in categories.items()
] + [
    {"name": brand["name"], "path": "/" + brand_path(key).rstrip("/"), "sku": "",
     "keywords": " ".join(["бренд", *brand_registry[key]["aliases"]])}
    for key, brand in brands.items()
] + [
    {"name": title, "path": "/rooms/" + key, "sku": "", "keywords": tip}
    for key, (title, tip, _) in ROOMS.items()
] + [
    {"name": question, "path": "/faq", "sku": "", "keywords": answer}
    for question, answer in FAQ
]
search_index += design.search_entries()
(OUT / "search.js").write_text(
    "const searchIndex = " + json.dumps(search_index, ensure_ascii=False) + ";\n" +
    (ROOT / "search.js").read_text(encoding="utf-8"), encoding="utf-8"
)
(OUT / "cart.js").write_text(
    "const products = " + json.dumps({
        item["id"]: {"name": item["name"], "price": item["price"], "regularPrice": item.get("regularPrice"), "path": "/" + product_path(item).rstrip("/"),
                     "sku": item["sku"], "attributes": item["attributes"],
                     "image": item["images"][min(1, len(item["images"]) - 1)]["url"] if item["images"] else ""}
        for item in data["products"]
    }, ensure_ascii=False) + ";\nconst promotions = " +
    (ROOT / "promotions.json").read_text(encoding="utf-8") + ";\nconst serviceHours = " +
    json.dumps(SERVICE_HOURS, ensure_ascii=False) + ";\n" +
    (ROOT / "cart.js").read_text(encoding="utf-8") + "\n" +
    (ROOT / "favorites.js").read_text(encoding="utf-8") + "\n" +
    (ROOT / "compare.js").read_text(encoding="utf-8"), encoding="utf-8"
)
(OUT / "support.js").write_text(
    "const supportProducts = " + json.dumps({
        item["id"]: {"name": item["name"], "path": "/" + product_path(item).rstrip("/")}
        for item in data["products"]
    }, ensure_ascii=False) + ";\n" + (ROOT / "support.js").read_text(encoding="utf-8"), encoding="utf-8"
)
for directory, current_ids in (
    (OUT / "catalog/product", {item["id"] for item in data["products"]}),
    (OUT / "catalog/category", set(categories)),
    (OUT / "brands", {brand_registry[key]["path"] for key in brands}),
):
    for page in directory.glob("*/index.html"):
        if page.parent.name not in current_ids:
            page.unlink()

# Each HTML response points to the exact asset bytes for this build. Long-lived
# browser caching is safe even when a new catalog generation changes cart.js.
asset_versions = {asset.name: hashlib.sha256(asset.read_bytes()).hexdigest()[:16]
                  for asset in OUT.iterdir() if asset.suffix in {".js", ".css"}}
def version_asset(match):
    attribute, name, query = match.groups()
    parameters = [part for part in (query or "").lstrip("?").split("&amp;") if part and not part.startswith("asset=")]
    parameters.append(f'asset={asset_versions[name]}')
    return f'{attribute}="/{name}?{"&amp;".join(parameters)}"'

for lang in localized.LANGS[1:]:
    for old in (OUT / lang).rglob("index.html"):
        if old.parent.relative_to(OUT / lang).as_posix().strip(".") not in routes:
            old.unlink()
for page in list(OUT.rglob("*.html")):
    if page.relative_to(OUT).parts[0] in localized.LANGS[1:]:
        continue
    markup = page.read_text(encoding="utf-8")
    markup = re.sub(r'(src|href)="/([^/"?]+\.(?:js|css))(\?[^"<>]*)?"',
                    version_asset, markup)
    route = page.parent.relative_to(OUT).as_posix().strip(".")
    if page.name == "index.html" and route in routes:
        markup = markup.replace("</head>", localized.alternates(PUBLIC_ORIGIN, route) + "</head>")
        for lang in localized.LANGS[1:]:
            target = OUT / lang / route / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(localized.LocalPage(markup, lang, routes, dictionary, PUBLIC_ORIGIN, route).render(), encoding="utf-8")
    page.write_text(markup, encoding="utf-8")

# Precompress text once at build time instead of spending request CPU on it.
for asset in OUT.rglob("*"):
    if asset.suffix in {".html", ".js", ".css", ".json", ".svg", ".xml"} and asset.stat().st_size >= 1024:
        asset.with_name(asset.name + ".gz").write_bytes(gzip.compress(asset.read_bytes(), compresslevel=6, mtime=0))
