"""Owner-approved public business data; no catalogue or order configuration."""
import html
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

CONFIG = json.loads(Path(__file__).with_name('business.json').read_text(encoding='utf-8'))


def phone():
    return f'<a class="contact-phone" href="tel:{CONFIG["phone"]}">{CONFIG["phoneDisplay"]}</a>'


def store_address(t, *, street_only=False):
    ru = "г. Ереван, ул.\u00a0С.\u00a0Зоравар, 11/1" if street_only else "г. Ереван, ул. С. Зоравар, 11/1"
    street = t(ru, "Երևան, Ս. Զորավար 11/1", "11/1 S. Zoravar Street, Yerevan")
    if street_only:
        return f'<address class="store-address"><span>{street}</span></address>'
    market = t("Ереван Маркет, павильон D50", "Երևան Տոնավաճառ, D50 տաղավար", "Yerevan Market, pavilion D50")
    return f'<address class="store-address"><span>{street}</span> <span>{market}</span></address>'


def contact(t, *, messaging=False):
    number = CONFIG['phone']
    email = CONFIG['email']
    viber = f'<a href="viber://chat?number=%2B{number[1:]}">Viber</a>' if messaging else '<span>Viber</span>'
    schedule = '' if messaging else '<p>' + t('Ежедневно', 'Ամեն օր', 'Daily') + ' · ' + CONFIG['hours'] + '</p>'
    return (phone() + f'<p><a href="mailto:{email}">{email}</a></p>' + schedule +
            f'<div class="map-links"><a href="https://wa.me/{number[1:]}">WhatsApp</a>'
            f'<a href="https://t.me/{number}">Telegram</a>{viber}</div>')


def seller(t):
    return ('<p><span>' + t('Продавец', 'Վաճառող', 'Seller') + '</span>: ' + CONFIG['seller'] + ' · <span>' +
            t('Налоговый номер', 'ՀՎՀՀ', 'Tax ID') + '</span>: ' + CONFIG['taxId'] + '</p><address>' +
            t(*CONFIG['legalAddress']) + '</address>')


def maps(t):
    query = html.escape(urlencode({'api': 1, 'query': CONFIG['address'][2]}), quote=True)
    yandex = html.escape(urlencode({'text': CONFIG['address'][2]}), quote=True)
    return (f'<div class="map-links"><a href="https://www.google.com/maps/search/?{query}">Google Maps</a>'
            f'<a href="https://yandex.com/maps/?{yandex}">Yandex Maps</a></div>')


def socials(t):
    items = []
    for label, url in CONFIG['socialUrls'].items():
        if not url:
            continue
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError('Social URLs must be complete HTTPS addresses')
        items.append('<a class="social-link" href="' + html.escape(url, quote=True) + '">' +
                     '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/></svg>' + html.escape(label) + '</a>')
    return '<div class="map-links social-links">' + ''.join(items) + '</div>' if items else ''


def response_note(t):
    return '<p>' + t('Обычно отвечаем в течение 15 минут в рабочее время.',
                    'Աշխատանքային ժամերին սովորաբար պատասխանում ենք 15 րոպեի ընթացքում։',
                    'We usually reply within 15 minutes during opening hours.') + '</p>'
