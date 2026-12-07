"""Provision a dedicated empty PostgreSQL schema for a synthetic portfolio demo.
Run once with the session pooler URL (port 5432) and hosted demo password.
DDL and data are committed together, never reset on deploy or cold start.
"""
import os
from sqlalchemy import inspect, select, func, text
from sqlalchemy.orm import sessionmaker
from .db import engine, Base, POSTGRES, SCHEMA, WRITE_LOCK
from .models import User, Concept, QuestionVersion, RemediationPlan
from .demo_data import populate
from .highschool_seed import seed_highschool


def main():
    if not POSTGRES:
        raise SystemExit('PostgreSQL connection required. No SQLite database was changed.')
    secret = os.getenv('MATHFLOW_DEMO_PASSWORD','')
    if not 16 <= len(secret) <= 128 or secret == 'mathflow-demo':
        raise SystemExit('Set MATHFLOW_DEMO_PASSWORD to a private random 16–128 character password.')
    os.environ['MATHFLOW_HOSTED_DEMO']='1'
    with engine.begin() as conn:
        conn.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key':WRITE_LOCK})
        conn.execute(text('CREATE SCHEMA IF NOT EXISTS mathflow'))
        if inspect(conn).get_table_names(schema=SCHEMA):
            raise SystemExit('Schema mathflow already contains tables; initialization refused. No data reset.')
        conn.execute(text('REVOKE ALL ON SCHEMA mathflow FROM PUBLIC'))
        # Supabase Data API roles must never access the private application schema.
        for role in ('anon','authenticated','service_role'):
            if conn.scalar(text('SELECT 1 FROM pg_roles WHERE rolname=:role'),{'role':role}):
                conn.execute(text(f'REVOKE ALL ON SCHEMA mathflow FROM {role}'))
        Base.metadata.create_all(conn)
        factory=sessionmaker(bind=conn,expire_on_commit=False,join_transaction_mode='create_savepoint')
        populate(session_factory=factory, initialize=False)
        with factory() as db:
            subunits={'C001':'다항식의 연산과 인수분해','C002':'다항식의 연산과 인수분해','C003':'이차방정식과 이차함수','C004':'이차방정식과 이차함수','C005':'이차방정식과 이차함수','C006':'이차부등식'}
            for c in db.scalars(select(Concept)):
                if c.code in subunits: c.subunit=subunits[c.code]
            seed_highschool(db)
            counts=[db.scalar(select(func.count()).select_from(m)) for m in (User,Concept,QuestionVersion,RemediationPlan)]
            if counts != [7,61,335,1]: raise RuntimeError(f'Unexpected seed counts: {counts}')
        # Explicitly exclude all application tables from browser roles, even if grants existed.
        for role in ('anon','authenticated','service_role'):
            if conn.scalar(text('SELECT 1 FROM pg_roles WHERE rolname=:role'),{'role':role}):
                conn.execute(text(f'REVOKE ALL ON ALL TABLES IN SCHEMA mathflow FROM {role}'))
                conn.execute(text(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA mathflow FROM {role}'))
    engine.dispose()
    print('Initialized: 7 accounts, 61 concepts, 335 questions, 1 remediation plan.')

if __name__=='__main__': main()
