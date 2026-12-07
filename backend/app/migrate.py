from sqlalchemy import inspect

def migrate(engine):
    if engine.dialect.name != "sqlite":
        return  # PostgreSQL starts from the current ORM schema; future migrations are explicit.
    # Existing v0.1/v0.2 content remains approved; no deletion or ID changes.
    additions={
      'assignment_recipients': {'revision':'INTEGER NOT NULL DEFAULT 0'},
      'answers': {'bookmarked':'BOOLEAN NOT NULL DEFAULT 0'},
      'concepts': {'school_level':"VARCHAR(30) NOT NULL DEFAULT '고등학교'",'subunit':"VARCHAR(100) NOT NULL DEFAULT ''"},
      'question_versions': {'intent':"TEXT NOT NULL DEFAULT ''",'expected_seconds':'INTEGER NOT NULL DEFAULT 60','review_status':"VARCHAR(20) NOT NULL DEFAULT 'approved'",'review_note':"TEXT NOT NULL DEFAULT ''",'reviewed_at':'VARCHAR(35)','seed_key':'VARCHAR(80)'}
    }
    with engine.begin() as conn:
        for table,cols in additions.items():
            existing={c['name'] for c in inspect(conn).get_columns(table)}
            for name,ddl in cols.items():
                if name not in existing: conn.exec_driver_sql(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}')
        conn.exec_driver_sql("UPDATE concepts SET subunit=CASE WHEN code IN ('C001','C002') THEN '다항식의 연산과 인수분해' WHEN code IN ('C003','C004','C005') THEN '이차방정식과 이차함수' WHEN code='C006' THEN '이차부등식' ELSE unit END WHERE subunit='' ")
        conn.exec_driver_sql('CREATE UNIQUE INDEX IF NOT EXISTS ix_question_versions_seed_key ON question_versions(seed_key)')
