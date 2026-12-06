import hashlib, hmac, secrets
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import delete
from .db import get_db
from .models import User, Session

bearer = HTTPBearer(auto_error=False)
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 240000).hex()
    return f'{salt}${digest}'
def verify_password(password: str, encoded: str) -> bool:
    salt, expected = encoded.split('$',1)
    return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),240000).hex(), expected)
def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
def issue(db, user):
    db.execute(delete(Session).where(Session.expires_at <= datetime.now(timezone.utc).isoformat(timespec="seconds")))
    token = secrets.token_urlsafe(32)
    db.add(Session(token_hash=digest(token), user_id=user.id, expires_at=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat(timespec='seconds')))
    db.commit()
    return token

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: DBSession = Depends(get_db)):
    if not credentials:
        raise HTTPException(401,'로그인이 필요합니다.')
    session = db.get(Session,digest(credentials.credentials))
    if not session or datetime.fromisoformat(session.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(401,'세션이 만료되었거나 유효하지 않습니다.')
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(401,'유효하지 않은 계정입니다.')
    return user

def require(*roles):
    def guard(user=Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403,'접근 권한이 없습니다.')
        return user
    return guard
