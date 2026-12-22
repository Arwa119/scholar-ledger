from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import SECRET, get_db, now
from .models import User

bearer = HTTPBearer(auto_error=False)


def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()  # bcrypt 5 rejects >72 bytes


def check_pw(pw: str, hashed: str) -> bool:
    return bcrypt.checkpw(pw.encode()[:72], hashed.encode())


def make_token(user: User) -> str:
    return jwt.encode({"sub": str(user.id), "role": user.role, "exp": now() + timedelta(hours=12)}, SECRET, algorithm="HS256")


def _user_from(cred, db):
    try:
        payload = jwt.decode(cred.credentials, SECRET, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        user = None
    if not user or not user.is_active:
        raise HTTPException(401, "Please sign in again.")
    return user


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "Please sign in.")
    return _user_from(cred, db)


def optional_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(get_db)) -> User | None:
    return _user_from(cred, db) if cred else None


def require(*roles):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "You do not have access to this page.")
        return user
    return dep


def check_fund(user: User, fund_id: int):
    """Sponsors only ever see their own fund."""
    if user.role == "sponsor" and user.fund_id != fund_id:
        raise HTTPException(403, "You can only see your own fund.")
