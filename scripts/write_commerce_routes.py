import pathlib

PROJECT = pathlib.Path(__file__).resolve().parent.parent
FILES = {}

FILES["apps/commerce-api/app/routes/auth.py"] = '''from fastapi import APIRouter, Depends, HTTPException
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
'''

FILES["apps/commerce-api/app/routes/eval_token.py"] = '''import uuid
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
'''

FILES["apps/commerce-api/app/routes/profile.py"] = '''from fastapi import APIRouter, Depends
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
'''

FILES["apps/commerce-api/app/routes/catalog.py"] = '''from fastapi import APIRouter, Depends, HTTPException, Query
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
'''

FILES["apps/commerce-api/app/routes/cart.py"] = '''import hashlib, json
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
'''

FILES["apps/commerce-api/app/routes/orders.py"] = '''import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..db import get_db, SessionLocal
from ..models import Restaurant, Preview, Order
from ..schemas import PlaceOrderIn, OrderOut
from ..deps import get_current_user, get_profile
from ..guardrails import compute_eta
from .cart import _get_or_create_open_cart, _cart_view, cart_hash

router = APIRouter(prefix="/api/orders", tags=["orders"])
STATES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

def _advance_status(order: Order) -> None:
    elapsed = (datetime.utcnow() - order.placed_at).total_seconds()
    schedule = [0, 10, 25, 45, 70]
    idx = 0
    for i, t in enumerate(schedule):
        if elapsed >= t:
            idx = i
    new_status = STATES[idx]
    if new_status != order.status:
        order.timeline = list(order.timeline or []) + [
            {"status": new_status, "at": datetime.utcnow().isoformat()}]
        order.status = new_status

@router.post("/place", response_model=OrderOut)
def place_order(body: PlaceOrderIn, db: Session = Depends(get_db),
                user=Depends(get_current_user), profile=Depends(get_profile)):
    p = db.get(Preview, body.confirmation_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "invalid confirmation id")
    if p.expires_at < datetime.utcnow():
        raise HTTPException(410, "confirmation expired")
    if p.consumed_at is not None:
        raise HTTPException(409, "confirmation already used")
    if p.requires_confirmation and not body.acknowledge_high_value:
        raise HTTPException(402, "high value order requires acknowledgement")
    c = _get_or_create_open_cart(db, user.id)
    view = _cart_view(db, c)
    if cart_hash(view) != p.cart_hash:
        raise HTTPException(409, "cart changed since preview - re-preview required")
    r = db.get(Restaurant, c.restaurant_id)
    if not r or r.is_closed:
        raise HTTPException(409, "restaurant is closed")
    p.consumed_at = datetime.utcnow()
    c.status = "checked_out"
    eta = compute_eta(r, profile)
    order = Order(user_id=user.id, restaurant_id=r.id, preview_id=p.id,
                  status="PLACED", total=p.total,
                  items_snapshot=[i.model_dump() for i in view.items],
                  timeline=[{"status": "PLACED", "at": datetime.utcnow().isoformat()}],
                  eta_minutes=eta)
    db.add(order); db.commit(); db.refresh(order)
    return OrderOut(order_id=order.id, status=order.status, total=order.total,
                    restaurant_id=order.restaurant_id, eta_minutes=order.eta_minutes)

@router.get("/{oid}", response_model=OrderOut)
def track_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")
    _advance_status(o); db.commit()
    return OrderOut(order_id=o.id, status=o.status, total=o.total,
                    restaurant_id=o.restaurant_id, eta_minutes=o.eta_minutes)

@router.post("/{oid}/cancel")
def cancel_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")
    _advance_status(o)
    if o.status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(409, f"cannot cancel in state {o.status}")
    o.status = "CANCELLED"
    o.timeline = list(o.timeline or []) + [
        {"status": "CANCELLED", "at": datetime.utcnow().isoformat()}]
    db.commit()
    return {"ok": True}

@router.get("/{oid}/stream")
async def stream_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")

    async def gen():
        last = None
        for _ in range(45):
            sdb = SessionLocal()
            try:
                oo = sdb.get(Order, oid)
                _advance_status(oo)
                sdb.commit()
                if oo.status != last:
                    last = oo.status
                    payload = '{"status": "%s", "eta_minutes": %d}' % (oo.status, oo.eta_minutes)
                    yield f"data: {payload}\\n\\n"
                if oo.status in ("DELIVERED", "CANCELLED"):
                    break
            finally:
                sdb.close()
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream")
'''

FILES["apps/commerce-api/app/seed.py"] = '''import json
from sqlalchemy.orm import Session
from .models import Restaurant, Dish
from .config import settings

def _norm_allergens(v):
    if v is None: return []
    if isinstance(v, list): return [str(x).strip().lower() for x in v if str(x).strip()]
    if isinstance(v, str): return [s.strip().lower() for s in v.split(",") if s.strip()]
    return []

def _get(d, *keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default

def _bool(v, default=False):
    if isinstance(v, bool): return v
    if isinstance(v, str): return v.strip().lower() in ("1", "true", "yes", "veg", "y")
    if isinstance(v, (int, float)): return bool(v)
    return default

def _load(name: str):
    p = settings.data_path / name
    if not p.exists():
        for alt in [name.lower(), name.replace(".json", "") + ".json"]:
            q = settings.data_path / alt
            if q.exists(): p = q; break
    if not p.exists():
        raise FileNotFoundError(f"{p} not found")
    return json.loads(p.read_text(encoding="utf-8"))

def seed(db: Session) -> dict:
    rests_raw = _load("restaurants.json")
    dishes_raw = _load("dishes.json")
    if isinstance(rests_raw, dict): rests_raw = rests_raw.get("restaurants", [])
    if isinstance(dishes_raw, dict): dishes_raw = dishes_raw.get("dishes", [])
    r_count = d_count = 0
    for r in rests_raw:
        rid = str(_get(r, "id", "_id", "restaurant_id", default=f"r{r_count}"))
        if db.get(Restaurant, rid): continue
        avg_prep = _get(r, "prep_time_avg", "prep_time", "avg_prep_time", "delivery_time", default=20)
        try: avg_prep = int(avg_prep)
        except: avg_prep = 20
        db.add(Restaurant(
            id=rid,
            name=str(_get(r, "name", "restaurant_name", default="Unknown")),
            cuisine=str(_get(r, "cuisine", "cuisines", default="Multi-cuisine")),
            city=str(_get(r, "city", "location", default="Bengaluru")),
            rating=float(_get(r, "rating", default=4.0) or 4.0),
            is_closed=not _bool(_get(r, "is_open", "open", "available", default=True), True),
            description=str(_get(r, "description", "desc", default="")),
            prep_time_avg=avg_prep,
            lat=_get(r, "lat", "latitude", default=None),
            lng=_get(r, "lng", "longitude", default=None),
            price_for_two=int(_get(r, "price_for_two", "cost_for_two", "avg_cost", default=300) or 300),
        ))
        r_count += 1
    db.flush()
    for i, d in enumerate(dishes_raw):
        did = str(_get(d, "id", "_id", "dish_id", default=f"d{i}"))
        if db.get(Dish, did): continue
        rid = str(_get(d, "restaurant_id", "restaurantId", "restaurant", default=""))
        if not db.get(Restaurant, rid): continue
        spice = _get(d, "spice_level", "spice", default=1)
        try:
            spice = int(str(spice).replace("medium","2").replace("high","3").replace("low","1").replace("mild","1"))
        except:
            spice = 1
        db.add(Dish(
            id=did, restaurant_id=rid,
            name=str(_get(d, "name", "dish_name", default="Dish")),
            description=str(_get(d, "description", "desc", default="")),
            price=int(_get(d, "price", "cost", default=100) or 100),
            veg=_bool(_get(d, "veg", "is_veg", "vegetarian", default=True), True),
            jain_friendly=_bool(_get(d, "jain_friendly", "jain", default=False), False),
            eggetarian=_bool(_get(d, "eggetarian", "contains_egg", default=False), False),
            spice_level=spice,
            allergens=_norm_allergens(_get(d, "allergens", "allergen", default=[])),
            prep_time=int(_get(d, "prep_time", "prep_time_min", default=15) or 15),
            rating=float(_get(d, "rating", default=4.0) or 4.0),
        ))
        d_count += 1
    db.commit()
    return {"restaurants": r_count, "dishes": d_count}
'''

FILES["apps/commerce-api/app/main.py"] = '''from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .db import Base, engine, SessionLocal
from .routes import auth, eval_token, profile, catalog, cart, orders
from .seed import seed

app = FastAPI(title="Twiggy Commerce API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        from .models import Restaurant
        if not db.query(Restaurant).first():
            print("Seeding database from dataset...")
            print(seed(db))
    finally:
        db.close()

app.include_router(auth.router)
app.include_router(eval_token.router)
app.include_router(profile.router)
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(orders.router)

@app.get("/health")
def health():
    return {"ok": True}
'''

for rel, content in FILES.items():
    p = PROJECT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print("wrote", rel)

print("\\nDone. Route files written:", len(FILES))
