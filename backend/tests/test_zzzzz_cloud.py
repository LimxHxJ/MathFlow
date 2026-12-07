"""Offline deployment configuration and PostgreSQL DDL checks (not live DB tests)."""
from test_workflow import client, login, p
import os, subprocess, sys, json
from pathlib import Path
import pytest


def test_database_url_policy():
    from app.db import database_url
    url=database_url('postgres://postgres.example:encoded%40password@host:6543/postgres', hosted=True)
    assert url.drivername=='postgresql+psycopg'
    assert url.password=='encoded@password' and url.query['sslmode']=='require'
    assert database_url('postgresql://u:p@host:5432/postgres?sslmode=verify-full',hosted=True).query['sslmode']=='verify-full'
    with pytest.raises(RuntimeError): database_url('sqlite:///test.db',hosted=True)


def test_postgresql_schema_compiles():
    # Exercise the real PostgreSQL model metadata without requiring a DB driver.
    code='''
import sqlalchemy
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy import create_mock_engine
sqlalchemy.create_engine=lambda *a,**k:create_mock_engine('postgresql://',lambda *a,**k:None)
from app.db import Base, POSTGRES
from app import models
assert POSTGRES and len(Base.metadata.tables)==18
for table in Base.metadata.sorted_tables:
    ddl=str(CreateTable(table).compile(dialect=postgresql.dialect()))
    assert 'CREATE TABLE mathflow.' in ddl, ddl
    for fk in table.foreign_keys:
        assert fk.column.table.schema=='mathflow'
    for index in table.indexes:
        str(CreateIndex(index).compile(dialect=postgresql.dialect()))
assert 'ix_question_versions_seed_key' in {i.name for i in models.QuestionVersion.__table__.indexes}
'''
    env=dict(os.environ,MATHFLOW_DATABASE_URL='postgresql://u:p@host:5432/postgres')
    r=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True,text=True)
    assert r.returncode==0,r.stderr


def test_version_and_cloud_config(client):
    root=Path(__file__).resolve().parents[2]
    assert client.get('/api/v1/health').json()['version']=='1.0.0'
    assert json.loads((root/'backend/vercel.json').read_text())['framework']=='fastapi'
    assert json.loads((root/'frontend/vercel.json').read_text())['outputDirectory']=='dist'
    assert json.loads((root/'frontend/package.json').read_text())['version']=='1.0.0'
