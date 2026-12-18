"""Private catalogue state and the allowlisted public projection."""
import hashlib
import json
import os
import sqlite3
import sys
import uuid
from datetime import date, datetime, timezone, timedelta
from io import BytesIO
from pathlib import Path

import order_storage
from sync_catalog import validate, fetch_catalog, ENDPOINT

BASE = '/manager/catalog/'
PUBLIC = '/media/catalog/'
ORIGIN = 'https://lusar.am'


def enabled():
    return os.environ.get('LUSAR_CATALOG_SOURCE') == 'internal'


def load(db):
    row = db.execute('SELECT payload FROM studio_state WHERE id=1').fetchone()
    if not row:
        raise ValueError('Нет загруженного каталога.')
    return json.loads(row[0])


def sale_price(p, today):
    sale = p.get('sale')
    if sale is None:
        return None
    if not isinstance(sale, dict) or set(sale) != {'price', 'until'}:
        raise ValueError('Invalid sale')
    amount, until = sale['price'], sale['until']
    regular = float(p['price'].replace(',', '.'))
    if type(amount) is not int or not 0 < amount < regular or not isinstance(until, str):
        raise ValueError('Invalid sale price')
    if until:
        end = date.fromisoformat(until)
        if end.isoformat() != until:
            raise ValueError('Invalid sale date')
        if end < today:
            return None
    return amount


def project(data, *, today=None):
    today = today or datetime.now(timezone(timedelta(hours=4))).date()
    categories = {c['id']: c for c in data['categories']}
    used = set()
    groups = []
    products = []
    for c in categories.values():
        names, chain = [], set()
        current = c
        while current:
            if current['id'] in chain:
                raise ValueError('Цикл категорий.')
            chain.add(current['id'])
            names.insert(0, current['name'])
            current = categories[current['parentId']] if current['parentId'] else None
        groups.append(dict(id=c['id'], name=c['name'], parentId=c['parentId'], path=' / '.join(names)))
    for p in data['products']:
        c = categories[p['categoryId']]
        discount = sale_price(p, today)
        if p['status'] == 'draft':
            continue
        if p['status'] != 'ready' or not p['name'].strip() or not p['sku'].strip() or not p['photos']:
            raise ValueError('Заполните карточку и добавьте фото.')
        attrs = []
        for field in c['fields']:
            value = p['specs'].get(field['key'], '')
            if value.strip():
                attrs.append(dict(key=field['key'], label=field['label'], value=value,
                                  unit=field.get('unit') or '', group=field.get('group') or 'Характеристики'))
            elif field.get('required'):
                raise ValueError('Не заполнено поле ' + field['label'])
        attrs.extend(dict(key=e['id'], label=e['name'], value=e['value'], unit=e['unit'],
                          group='Дополнительные характеристики') for e in p['extras']
                     if e['name'].strip() and e['value'].strip())
        order = p['photoOrder']
        photos = sorted(p['photos'], key=lambda q: order.index(q['id']) if q['id'] in order else len(order))
        price = float(p['price'].replace(',', '.')) if p['price'].strip() else None
        product = {k: p[k] for k in ('id','name','sku','categoryId','description','brand','unit','createdAt','updatedAt')}
        product.update(price=int(price) if price is not None and price.is_integer() else price,
                       currency='AMD', attributes=attrs, images=[
                           dict(id=q['id'], url=ORIGIN + PUBLIC + q['id'], alt=p['name']) for q in photos])
        if discount is not None:
            product['regularPrice'] = product['price']
            product['price'] = discount
        products.append(product)
        while c:
            used.add(c['id'])
            c = categories.get(c['parentId'])
    result = dict(schemaVersion=1, brand='Lusar', currency='AMD',
                  products=products, categories=[g for g in groups if g['id'] in used])
    validate(result)
    return result


def fetch():
    with order_storage.connect(None) as db:
        return project(load(db))


def image_type(raw):
    from PIL import Image
    with Image.open(BytesIO(raw), formats=['JPEG','PNG','WEBP']) as image:
        if image.width * image.height > 40000000:
            raise ValueError('Слишком большое изображение.')
        mime = Image.MIME[image.format]
        image.verify()
    return mime


def store_photo(db, key, raw):
    db.execute('INSERT INTO studio_images(id,mime,original) VALUES (?,?,?)',
               (key, image_type(raw), raw))


def import_archive(path):
    if not order_storage.DATABASE_URL or enabled():
        raise ValueError('Import requires a separate inactive PostgreSQL catalogue.')
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as source:
        source.execute('PRAGMA trusted_schema=OFF')
        raw, digest = source.execute('SELECT original,sha256 FROM snapshot').fetchone()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Invalid archive')
        data = json.loads(raw)
        for p in data['products']:
            for q in p['photos']:
                q['url'] = BASE + 'api/photo/' + str(uuid.UUID(q['id']))
        public = project(data)
        live = fetch_catalog(timeout=30)
        for product in public['products']:
            for photo in product['images']:
                photo['url'] = ENDPOINT + '/photo/' + photo['id']
        for group in ('categories', 'products'):
            expected = {x['id']: x for x in live[group]}
            actual = {x['id']: x for x in public[group]}
            if expected != actual or len(actual) != len(public[group]):
                raise ValueError('Catalogue mismatch: ' + group + '. Import stopped before writes.')
        with order_storage.connect(None) as db:
            db.execute('CREATE TABLE studio_state (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
            db.execute('CREATE TABLE studio_images (id TEXT PRIMARY KEY, mime TEXT NOT NULL, original BYTEA NOT NULL)')
            db.execute('CREATE TABLE studio_history (changed TEXT, actor TEXT, action TEXT, payload TEXT)')
            for p in data['products']:
                for q in p['photos']:
                    raw, checksum = source.execute('SELECT original,sha256 FROM photos WHERE id=? AND product_id=?',
                                                   (q['id'], p['id'])).fetchone()
                    if len(raw) != q['size'] or hashlib.sha256(raw).hexdigest() != checksum:
                        raise ValueError(q['id'])
                    store_photo(db, q['id'], raw)
            db.execute('INSERT INTO studio_state VALUES (1,?)', (json.dumps(data, ensure_ascii=False),))
        print(len(data['products']), len(public['products']))


if __name__ == '__main__':
    import_archive(Path(sys.argv[1]))
