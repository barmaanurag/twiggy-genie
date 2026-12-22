import hashlib, json
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from ..db import get_db
from ..models import Cart, CartItem, Dish, Restaurant, Preview
from ..schemas import AddToCartIn, UpdateCartItemIn, CartOut, CartItemOut, PreviewOut
from ..deps import get_current_user, get_profile
from ..guardrails import check_dish_allowed, GuardrailError

router = APIRouter(prefix="/api/cart", tags=["cart"])

def _get_or_create_open_cart(db: Session, user_id: str) -> Cart:
    c = db.scalar(select(Cart).where(Cart.user_id == user_id, Cart.status == "open"))
    if not c:
        c = Cart(user_id=user_id); db.add(c); db.commit(); db.refresh(c)
    return c

def _cart_view(db: Session, c: Cart) -> CartOut:
    r = db.get(Restaurant, c.restaurant_id) if c.restaurant_id else None
    items, total = [], 0
    for it in c.items:
        d = db.get(Dish, it.dish_id)
        items.append(CartItemOut(dish_id=it.dish_id, name=d.name if d else "?",
                                 qty=it.qty, unit_price=it.unit_price))
        total += it.qty * it.unit_price
    return CartOut(cart_id=c.id, restaurant_id=c.restaurant_id,
                   restaurant_name=r.name if r else None, items=items, total=total)

def cart_hash(view: CartOut) -> str:
    payload = {"restaurant_id": view.restaurant_id,
               "items": sorted([(i.dish_id, i.qty, i.unit_price) for i in view.items])}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

@router.get("", response_model=CartOut)
def view_cart(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _cart_view(db, _get_or_create_open_cart(db, user.id))

@router.post("/items", response_model=CartOut)
def add_to_cart(body: AddToCartIn, db: Session = Depends(get_db),
                user=Depends(get_current_user), profile=Depends(get_profile)):
    d = db.get(Dish, body.dish_id)
    if not d:
        raise HTTPException(404, "dish not found")
    r = db.get(Restaurant, d.restaurant_id)
    if r and r.is_closed:
        raise HTTPException(409, "restaurant is closed")
    try:
        check_dish_allowed(d, profile)
    except GuardrailError as e:
        raise HTTPException(422, detail={"code": e.code, "message": e.message})
    c = _get_or_create_open_cart(db, user.id)
    if c.restaurant_id and c.restaurant_id != d.restaurant_id:
        for it in list(c.items): db.delete(it)
        c.restaurant_id = d.restaurant_id; db.flush()
    elif not c.restaurant_id:
        c.restaurant_id = d.restaurant_id
    existing = next((it for it in c.items if it.dish_id == d.id), None)
    if existing:
        existing.qty += body.qty
    else:
        db.add(CartItem(cart_id=c.id, dish_id=d.id, qty=body.qty, unit_price=d.price))
    db.commit(); db.refresh(c)
    return _cart_view(db, c)

@router.patch("/items", response_model=CartOut)
def update_cart_item(body: UpdateCartItemIn, db: Session = Depends(get_db),
                     user=Depends(get_current_user), profile=Depends(get_profile)):
    c = _get_or_create_open_cart(db, user.id)
    it = next((x for x in c.items if x.dish_id == body.dish_id), None)
    if not it:
        raise HTTPException(404, "item not in cart")
    if body.qty <= 0:
        db.delete(it)
    else:
        it.qty = body.qty
    db.commit(); db.refresh(c)
    return _cart_view(db, c)

@router.post("/preview", response_model=PreviewOut)
def preview_order(db: Session = Depends(get_db),
                  user=Depends(get_current_user), profile=Depends(get_profile)):
    c = _get_or_create_open_cart(db, user.id)
    if not c.items:
        raise HTTPException(400, "cart is empty")
    r = db.get(Restaurant, c.restaurant_id)
    if r and r.is_closed:
        raise HTTPException(409, "restaurant is closed")
    for it in c.items:
        d = db.get(Dish, it.dish_id)
        try:
            check_dish_allowed(d, profile)
        except GuardrailError as e:
            raise HTTPException(422, detail={"code": e.code, "message": e.message})
    view = _cart_view(db, c)
    total = view.total + 30
    requires_confirm = total > 2000
    p = Preview(user_id=user.id, cart_snapshot=view.model_dump(),
                cart_hash=cart_hash(view), total=total,
                requires_confirmation=requires_confirm,
                expires_at=datetime.utcnow() + timedelta(minutes=5))
    db.add(p); db.commit(); db.refresh(p)
    return PreviewOut(confirmation_id=p.id, total=total,
                      requires_confirmation=requires_confirm,
                      expires_in_seconds=300, cart=view)
