from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_current_user, get_profile
from ..schemas import ProfileIn, ProfileOut

router = APIRouter(prefix="/api/me", tags=["profile"])

@router.get("", response_model=ProfileOut)
def get_me(profile=Depends(get_profile)):
    return ProfileOut(diet=profile.diet, allergens=profile.allergens or [],
                      city=profile.city, budget=profile.default_budget,
                      address=profile.address)

@router.put("")
def update_me(body: ProfileIn, db: Session = Depends(get_db),
              user=Depends(get_current_user), profile=Depends(get_profile)):
    profile.diet = body.diet
    profile.allergens = body.allergens
    profile.city = body.city
    profile.default_budget = body.budget
    profile.address = body.address
    db.commit()
    return {"ok": True}
