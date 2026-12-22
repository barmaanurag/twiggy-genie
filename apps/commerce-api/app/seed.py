import json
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
