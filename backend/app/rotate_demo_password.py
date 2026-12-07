"""Rotate shared demo account credentials without changing learning records."""
import os
from sqlalchemy import select, delete, text
from .db import POSTGRES, SessionLocal, WRITE_LOCK
from .models import User, Session
from .security import hash_password

def main():
    secret=os.getenv('MATHFLOW_DEMO_PASSWORD','')
    if not POSTGRES or not 16 <= len(secret) <= 128 or secret=='mathflow-demo':
        raise SystemExit('PostgreSQL and a private 16–128 character password are required.')
    names=['teacher','admin',*[f'student{i}' for i in range(1,6)]]
    with SessionLocal() as db:
        db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':WRITE_LOCK})
        users=list(db.scalars(select(User).where(User.username.in_(names))))
        if len(users)!=7: raise SystemExit('Expected demo accounts not found; no changes made.')
        hashed=hash_password(secret)
        for user in users: user.password_hash=hashed
        db.execute(delete(Session).where(Session.user_id.in_([u.id for u in users])))
        db.commit()
    print('Demo credentials rotated; existing demo sessions revoked.')

if __name__=='__main__': main()
