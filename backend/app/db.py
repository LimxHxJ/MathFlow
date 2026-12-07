"""Database configuration for local SQLite and hosted PostgreSQL."""
import os
from pathlib import Path
from fastapi import Request
from sqlalchemy import create_engine, event, MetaData, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

DB_PATH = Path(__file__).resolve().parents[1] / 'mathflow.db'

def database_url(raw=None, hosted=None):
    hosted = os.getenv('VERCEL') == '1' if hosted is None else hosted
    raw = raw or os.getenv('MATHFLOW_DATABASE_URL')
    if not raw:
        if hosted: raise RuntimeError('MATHFLOW_DATABASE_URL is required on Vercel.')
        raw = f'sqlite:///{DB_PATH.as_posix()}'
    if raw.startswith('postgres://'):
        raw = 'postgresql://' + raw[len('postgres://'):]
    url = make_url(raw)
    if url.get_backend_name() == 'postgresql':
        url = url.set(drivername='postgresql+psycopg')
        if 'sslmode' not in url.query: url = url.update_query_dict({'sslmode':'require'})
    elif hosted or url.get_backend_name() != 'sqlite':
        raise RuntimeError('Hosted deployments require PostgreSQL; local development supports SQLite.')
    return url

DATABASE_URL = database_url()
POSTGRES = DATABASE_URL.get_backend_name() == 'postgresql'
SCHEMA = 'mathflow' if POSTGRES else None
# No process-local connection pool on a serverless runtime. Supavisor handles pooling.
if POSTGRES:
    engine = create_engine(DATABASE_URL, poolclass=NullPool, connect_args={'prepare_threshold':None,'connect_timeout':10}, hide_parameters=True)
else:
    engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False})
    @event.listens_for(engine, 'connect')
    def enable_fk(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA)

# SQLite's single-writer policy previously protected multi-step domain mutations.
# A transaction-scoped advisory lock preserves that invariant in the small demo.
WRITE_LOCK = 5201601

def get_db(request: Request):
    with SessionLocal() as db:
        if POSTGRES and request.method not in ('GET','HEAD','OPTIONS'):
            db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key':WRITE_LOCK})
        yield db
