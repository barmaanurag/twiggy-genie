from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from ..db import get_db
from ..models import User, Profile
from ..schemas import SignupIn, LoginIn, TokenOut
from ..security import hash_password, verify_password, create_jwt

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/signup", response_model=TokenOut)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(409, "email already registered")
    u = User(email=body.email, password_hash=hash_password(body.password), name=body.name)
    db.add(u); db.flush()
    db.add(Profile(
        user_id=u.id,
        diet=(body.profile.diet if body.profile else "nonveg"),
        allergens=(body.profile.allergens if body.profile else []),
        city=(body.profile.city if body.profile else "Bengaluru"),
        default_budget=(body.profile.budget if body.profile else 500),
        address=(body.profile.address if body.profile else ""),
    ))
    db.commit()
    return TokenOut(token=create_jwt(u.id), user_id=u.id)

@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "invalid credentials")
    return TokenOut(token=create_jwt(u.id), user_id=u.id)
