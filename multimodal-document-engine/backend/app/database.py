import sqlite3, json, time
from contextlib import contextmanager
from .config import STORE
@contextmanager
def db():
    con = sqlite3.connect(STORE / 'metadata.sqlite', timeout=30)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()
def init():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, name TEXT, hash TEXT UNIQUE, status TEXT, pages INTEGER, error TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS metrics (kind TEXT, document_id TEXT, timestamp REAL, data TEXT)')
def metric(kind, doc, **data):
    with db() as c:
        c.execute('INSERT INTO metrics VALUES (?,?,?,?)', (kind,doc,time.time(),json.dumps(data)))
def get(doc):
    with db() as c:
        row=c.execute('SELECT * FROM documents WHERE id=?',(doc,)).fetchone()
        return dict(row) if row else None
