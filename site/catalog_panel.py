"""Staff-only Catalog Studio routes. Public images require a published product."""
import json
import re
import uuid
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from urllib.parse import urlsplit

import catalog_store as store
import order_storage
import staff

ROOT = Path(__file__).resolve().parents[1] / 'catalog-studio' / 'dist'
API = store.BASE + 'api'


class Conflict(ValueError):
    pass


def send(h, raw, mime):
    h.send_response(200)
    h.send_header('Cache-Control', 'private, no-store')
    h.send_header('X-Content-Type-Options', 'nosniff')
    h.send_header('Content-Type', mime)
    h.send_header('Content-Length', str(len(raw)))
    h.end_headers()
    if h.command != 'HEAD':
        h.wfile.write(raw)


def find(items, key):
    for item in items:
        if item['id'] == key:
            return item
    raise Conflict('Запись изменена или удалена. Обновите страницу.')


def get(h, path):
    public = path.startswith(store.PUBLIC)
    if not public and not h.manager_actor(store.BASE):
        return
    if path.rstrip('/') == store.BASE.rstrip('/'):
        return send(h, (ROOT/'index.html').read_bytes(), 'text/html; charset=utf-8')
    if re.fullmatch(store.BASE + r'assets/[a-zA-Z0-9_-]+[.](js|css)', path):
        return send(h, (ROOT/path[len(store.BASE):]).read_bytes(),
                    'text/css' if path.endswith('.css') else 'application/javascript')
    with order_storage.connect(h.customer_service().database) as db:
        if path == API:
            data = store.load(db)
            return h.reply(200, dict(categories=data['categories'], products=data['products'], owner=False))
        if path.startswith(API+'/product/'):
            return h.reply(200, {'product': find(store.load(db)['products'],path.split('/')[-1])})
        if public or path.startswith(API+'/photo/'):
            key = path.split('/')[-1]
            if public:
                available = any(q['id'] == key for p in h.catalog_data()['products'] for q in p['images'])
            else:
                available = any(q['id'] == key for p in store.load(db)['products'] for q in p['photos'])
            if available:
                row = db.execute('SELECT original,mime FROM studio_images WHERE id=?', (key,)).fetchone()
                if row:
                    return send(h, bytes(row[0]), row[1])
    h.send_error(404)


def edit(db, data, kind, key, method, body):
    products, categories = data['products'], data['categories']
    now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
    if kind == 'category':
        if method == 'DELETE':
            if any(p['categoryId']==key for p in products) or any(c['parentId']==key for c in categories):
                raise Conflict('Сначала перенесите товары и подкатегории.')
            categories.remove(find(categories,key))
            return {}
        if method == 'POST' and not key:
            item = dict(id=str(uuid.uuid4()), position=len(categories), version=0)
            categories.append(item)
        elif method == 'PATCH' and key:
            item = find(categories,key)
            if body['version'] != item['version']:
                raise Conflict('Категория уже изменена. Обновите страницу.')
        else:
            raise ValueError
        for k in ('name','fields','template','parentId'):
            item[k] = body[k]
        if not item['name'].strip() or not isinstance(item['fields'],list):
            raise ValueError
        item.update(version=item['version']+1, updatedAt=now)
        return {'category':item}
    if kind in ('duplicate','product') and method == 'POST' and bool(key)==(kind=='duplicate'):
        if key:
            item = json.loads(json.dumps(find(products,key)))
            item.update(sku='', name=item['name']+' (копия)')
            mapping = {}
            for q in item['photos']:
                new = str(uuid.uuid4())
                mapping[q['id']] = new
                db.execute('INSERT INTO studio_images SELECT ?,mime,original FROM studio_images WHERE id=?',
                           (new,q['id']))
                q.update(id=new,url=API+'/photo/'+new)
            item['photoOrder'] = [mapping[k] for k in item['photoOrder'] if k in mapping]
        else:
            item = dict(categoryId=body['categoryId'], name='', sku='', description='', brand='', price='',
                        unit='шт.', specs={}, extras=[], photoOrder=[], photos=[], notes='')
        item.pop('sale', None)
        item.update(id=str(uuid.uuid4()),version=0,createdAt=now,status='draft')
        products.insert(0,item)
    elif kind == 'photo' and method == 'DELETE':
        item = next(p for p in products if any(q['id']==key for q in p['photos']))
        item['photos'] = [q for q in item['photos'] if q['id']!=key]
        item['photoOrder'] = [k for k in item['photoOrder'] if k!=key]
        if not item['photos']:
            item['status']='draft'
    elif kind == 'upload' and method == 'POST':
        item = find(products,key)
        raw,filename = body
        photo_id = str(uuid.uuid4())
        store.store_photo(db,photo_id,raw)
        photo = dict(id=photo_id,filename=filename,size=len(raw),url=API+'/photo/'+photo_id)
        item['photos'].append(photo)
        return {'photo':photo}
    elif kind == 'product' and method in ('PATCH','DELETE'):
        item = find(products,key)
        if method == 'DELETE':
            products.remove(item)
            return {}
        if item['version'] != body['version']:
            raise Conflict('Карточку изменил другой сотрудник. Обновите данные.')
        for k in ('categoryId','name','sku','description','brand','price','unit','specs','extras','photoOrder','notes','status'):
            item[k]=body[k]
        if 'sale' in body:
            item['sale'] = body['sale']
        allowed = {q['id'] for q in item['photos']}
        item['photoOrder'] = [k for k in item['photoOrder'] if k in allowed]
        if not isinstance(item['specs'],dict) or not isinstance(item['extras'],list):
            raise ValueError
        if any(not isinstance(item[k],str) for k in ('name','sku','description','brand','price','unit','notes')):
            raise ValueError
    else:
        raise ValueError
    item.update(version=item['version']+1,updatedAt=now)
    return {'product':item}


def post(h,path):
    actor = h.manager_actor(store.BASE)
    if not actor:
        return
    if not actor.id or h.headers.get('Origin') != h.customer_service().config.origin:
        return h.reply(403, {'error':'Войдите в LUSAR.'})
    match = re.fullmatch(API+r'/(category|product|photo|upload|duplicate)(?:/([a-zA-Z0-9_-]+))?',path)
    method = h.headers.get('X-Lusar-Action')
    if not match or method not in ('PATCH','DELETE','POST'):
        return h.send_error(404)
    kind,key = match.groups()
    size = int(h.headers.get('Content-Length','0'))
    if not 0 <= size <= (11*1024*1024 if kind=='upload' else 256*1024):
        return h.send_error(413)
    raw = h.rfile.read(size)
    if kind=='upload':
        message = BytesParser(policy=default).parsebytes(
            b'Content-Type: '+h.headers['Content-Type'].encode()+b'\r\n\r\n'+raw)
        part, = message.iter_parts()
        body = part.get_payload(decode=True), (part.get_filename() or 'photo')[:255]
    else:
        body = json.loads(raw or b'{}')
    with order_storage.connect(h.customer_service().database,write=True) as db:
        db.execute('BEGIN IMMEDIATE')
        if not staff.write_allowed(h,actor,db):
            return
        data = store.load(db)
        def records():
            return {x['id']: json.dumps(x, ensure_ascii=False)
                    for group in ('products', 'categories') for x in data[group]}

        before = records()
        result = edit(db, data, kind, key, method, body)
        store.project(data)
        after = records()
        changes = {k: json.loads(before[k]) if k in before else None
                   for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
        db.execute('INSERT INTO studio_history VALUES (?,?,?,?)',
                   (datetime.now(timezone.utc).isoformat(), actor.id, method+' '+path,
                    json.dumps(changes, ensure_ascii=False)))
        db.execute('UPDATE studio_state SET payload=? WHERE id=1',(json.dumps(data,ensure_ascii=False),))
    h.reply(200,result)


def handle(h):
    path = urlsplit(h.path).path
    if not store.enabled() or not (path.startswith((store.BASE,store.PUBLIC)) or path==store.BASE.rstrip('/')):
        return False
    try:
        if h.command=='POST':
            post(h,path)
        else:
            get(h,path)
    except Conflict as error:
        h.reply(409,{'error':str(error)})
    except order_storage.DatabaseError:
        h.reply(503,{'error':'Каталог временно недоступен.'})
    except (ValueError,KeyError,TypeError,AttributeError,StopIteration,OSError):
        h.reply(422,{'error':'Проверьте поля, фотографию и обязательные характеристики.'})
    return True
