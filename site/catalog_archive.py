"""Import a Catalog Studio export into a new private, standalone SQLite archive."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from uuid import UUID


def archive(folder):
    source = (folder / 'catalog.json').read_bytes()
    data = json.loads(source)
    hashes = json.loads((folder / 'sha256.json').read_bytes())
    if data['schemaVersion'] != 1 or data['currency'] != 'AMD':
        raise ValueError('Unexpected export format')
    output = folder / 'catalog.sqlite3'
    output.touch(exist_ok=False)
    db = sqlite3.connect(output)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN')
        db.execute('CREATE TABLE snapshot (original BLOB, sha256 TEXT)')
        db.execute('INSERT INTO snapshot VALUES (?,?)', (source, hashlib.sha256(source).hexdigest()))
        db.execute('CREATE TABLE categories (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
        db.execute('CREATE TABLE products (id TEXT PRIMARY KEY, category_id TEXT REFERENCES categories, status TEXT, data TEXT NOT NULL)')
        db.execute('CREATE TABLE photos (id TEXT PRIMARY KEY, product_id TEXT REFERENCES products, sha256 TEXT, original BLOB NOT NULL)')
        for category in data['categories']:
            db.execute('INSERT INTO categories VALUES (?,?)', (category['id'], json.dumps(category, ensure_ascii=False)))
        for product in data['products']:
            db.execute('INSERT INTO products VALUES (?,?,?,?)', (
                product['id'], product['categoryId'], product['status'], json.dumps(product, ensure_ascii=False)))
            for photo in product['photos']:
                key = str(UUID(photo['id']))
                paths = [p for p in folder.iterdir() if p.stem == key]
                if len(paths) != 1:
                    raise ValueError(key)
                raw = paths[0].read_bytes()
                if len(raw) != photo['size'] or hashlib.sha256(raw).hexdigest() != hashes[key]:
                    raise ValueError(key)
                db.execute('INSERT INTO photos VALUES (?,?,?,?)', (key, product['id'], hashes[key], raw))
        if db.execute('SELECT count(*) FROM photos').fetchone()[0] != len(hashes):
            raise ValueError('Unexpected photo count')
        db.commit()
    except BaseException:
        db.close()
        output.unlink()
        raise
    finally:
        db.close()
    print(output, output.stat().st_size)


if __name__ == '__main__':
    archive(Path(sys.argv[1]))
