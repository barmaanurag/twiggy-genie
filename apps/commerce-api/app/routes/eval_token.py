import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import User, Profile, ApiToken
from ..schemas import ProfileIn
from ..security import hash_password, new_api_token

router = APIRouter(prefix="/api/eval", tags=["eval"])

@router.post("/token")
def eval_token(body: ProfileIn, db: Session = Depends(get_db)):
    uid_short = uuid.uuid4().hex[:10]
    u = User(email=f"eval-{uid_short}@twiggy.test",
             password_hash=hash_password(uuid.uuid4().hex),
             name=f"eval_{uid_short}")
    db.add(u); db.flush()
    db.add(Profile(
        user_id=u.id, diet=body.diet, allergens=body.allergens,
        city=body.city, default_budget=body.budget, address=body.address,
    ))
    raw, h = new_api_token()
    db.add(ApiToken(token_hash=h, user_id=u.id))
    db.commit()
    return {"token": raw, "user_id": u.id}
