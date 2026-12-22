from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from ..db import get_db
from ..models import Restaurant, Dish
from ..schemas import SearchOut, RestaurantCard, MenuOut, DishOut
from ..deps import get_current_user, get_profile
from ..guardrails import compute_eta

router = APIRouter(prefix="/api", tags=["catalog"])

@router.get("/search", response_model=SearchOut)
def search_restaurants(
    q: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_min: int | None = None,
    city: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    profile=Depends(get_profile),
):
    stmt = select(Restaurant)
    if q:
        stmt = stmt.where(Restaurant.name.ilike(f"%{q}%"))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if city:
        stmt = stmt.where(Restaurant.city.ilike(f"%{city}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    rows = db.scalars(stmt).all()
    out = []
    for r in rows:
        eta = compute_eta(r, profile)
        if max_eta_min is not None and eta > max_eta_min:
            continue
        if max_price is not None and r.price_for_two > max_price:
            continue
        if veg_only:
            if not db.scalar(select(Dish).where(Dish.restaurant_id == r.id, Dish.veg == True).limit(1)):
                continue
        out.append(RestaurantCard(
            id=r.id, name=r.name, cuisine=r.cuisine, city=r.city,
            rating=r.rating, is_closed=r.is_closed, eta_minutes=eta,
            price_for_two=r.price_for_two,
        ))
    return SearchOut(restaurants=out)

@router.get("/restaurants/{rid}/menu", response_model=MenuOut)
def get_menu(rid: str, db: Session = Depends(get_db),
             user=Depends(get_current_user), profile=Depends(get_profile)):
    r = db.get(Restaurant, rid)
    if not r:
        raise HTTPException(404, "restaurant not found")
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == rid)).all()
    return MenuOut(
        restaurant_id=r.id, restaurant_name=r.name,
        dishes=[DishOut(
            id=d.id, name=d.name, price=d.price, veg=d.veg,
            jain_friendly=d.jain_friendly, spice_level=d.spice_level,
            allergens=d.allergens or [], prep_time=d.prep_time,
            rating=d.rating, description=d.description,
        ) for d in dishes],
    )
