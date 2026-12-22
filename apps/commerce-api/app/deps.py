from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, ApiToken, Profile
from .security import decode_jwt, hash_token

def get_current_user(authorization: str | None = Header(default=None),
                     db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    tok = authorization.split(" ", 1)[1].strip()
    uid = decode_jwt(tok)
    if uid:
        u = db.get(User, uid)
        if u:
            return u
    row = db.get(ApiToken, hash_token(tok))
    if row:
        u = db.get(User, row.user_id)
        if u:
            return u
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")

def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Profile:
    p = db.get(Profile, user.id)
    if not p:
        p = Profile(user_id=user.id)
        db.add(p); db.commit(); db.refresh(p)
    return p
