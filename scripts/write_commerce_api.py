import pathlib

PROJECT = pathlib.Path(__file__).resolve().parent.parent

FILES = {}

FILES["apps/commerce-api/.env"] = """DATABASE_URL=sqlite:///./twiggy.db
JWT_SECRET=twiggy-dev-secret-change-me-0000000000000000
JWT_ALG=HS256
JWT_EXPIRE_MINUTES=10080
DATA_DIR=../../data
"""

FILES["apps/commerce-api/requirements.txt"] = """fastapi
uvicorn[standard]
sqlalchemy
pydantic
pydantic-settings
python-jose[cryptography]
passlib[bcrypt]
python-multipart
httpx
"""

FILES["apps/commerce-api/app/__init__.py"] = ""
FILES["apps/commerce-api/app/routes/__init__.py"] = ""

FILES["apps/commerce-api/app/config.py"] = """from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str = "sqlite:///./twiggy.db"
    JWT_SECRET: str = "twiggy-dev-secret-change-me-0000000000000000"
    JWT_ALG: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 10080
    DATA_DIR: str = "../../data"

    @property
    def data_path(self) -> Path:
        return Path(self.DATA_DIR).resolve()

settings = Settings()
"""

FILES["apps/commerce-api/app/db.py"] = """from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
"""

FILES["apps/commerce-api/app/models.py"] = '''import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from .db import Base

def uid() -> str:
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    tokens: Mapped[list["ApiToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")

class Profile(Base):
    __tablename__ = "profiles"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), primary_key=True)
    address: Mapped[str] = mapped_column(String(500), default="")
    city: Mapped[str] = mapped_column(String(120), default="Bengaluru")
    diet: Mapped[str] = mapped_column(String(20), default="nonveg")
    allergens: Mapped[list] = mapped_column(SQLiteJSON, default=list)
    default_budget: Mapped[int] = mapped_column(Integer, default=500)
    user: Mapped[User] = relationship(back_populates="profile")

class ApiToken(Base):
    __tablename__ = "api_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user: Mapped[User] = relationship(back_populates="tokens")

class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    cuisine: Mapped[str] = mapped_column(String(120), index=True)
    city: Mapped[str] = mapped_column(String(120), index=True)
    rating: Mapped[float] = mapped_column(Float, default=4.0)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    prep_time_avg: Mapped[int] = mapped_column(Integer, default=20)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_for_two: Mapped[int] = mapped_column(Integer, default=300)
    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")

class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(String(64), ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[int] = mapped_column(Integer)
    veg: Mapped[bool] = mapped_column(Boolean, default=True)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, default=False)
    eggetarian: Mapped[bool] = mapped_column(Boolean, default=False)
    spice_level: Mapped[int] = mapped_column(Integer, default=1)
    allergens: Mapped[list] = mapped_column(SQLiteJSON, default=list)
    prep_time: Mapped[int] = mapped_column(Integer, default=15)
    rating: Mapped[float] = mapped_column(Float, default=4.0)
    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")

class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("restaurants.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    items: Mapped[list["CartItem"]] = relationship(back_populates="cart", cascade="all, delete-orphan")

class CartItem(Base):
    __tablename__ = "cart_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    cart_id: Mapped[str] = mapped_column(String(36), ForeignKey("carts.id"), index=True)
    dish_id: Mapped[str] = mapped_column(String(64), ForeignKey("dishes.id"))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(Integer)
    cart: Mapped[Cart] = relationship(back_populates="items")

class Preview(Base):
    __tablename__ = "previews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    cart_snapshot: Mapped[dict] = mapped_column(SQLiteJSON, default=dict)
    cart_hash: Mapped[str] = mapped_column(String(64))
    total: Mapped[int] = mapped_column(Integer)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(String(64), ForeignKey("restaurants.id"))
    preview_id: Mapped[str] = mapped_column(String(36), ForeignKey("previews.id"))
    status: Mapped[str] = mapped_column(String(30), default="PLACED")
    total: Mapped[int] = mapped_column(Integer)
    items_snapshot: Mapped[list] = mapped_column(SQLiteJSON, default=list)
    placed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    timeline: Mapped[list] = mapped_column(SQLiteJSON, default=list)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=30)
'''

FILES["apps/commerce-api/app/schemas.py"] = '''from pydantic import BaseModel, Field

class ProfileIn(BaseModel):
    diet: str = Field(pattern="^(veg|jain|eggetarian|nonveg)$")
    allergens: list[str] = []
    city: str = "Bengaluru"
    budget: int = 500
    address: str = ""

class SignupIn(BaseModel):
    email: str
    password: str
    name: str = ""
    profile: ProfileIn | None = None

class LoginIn(BaseModel):
    email: str
    password: str

class TokenOut(BaseModel):
    token: str
    user_id: str

class ProfileOut(BaseModel):
    diet: str
    allergens: list[str]
    city: str
    budget: int
    address: str

class RestaurantCard(BaseModel):
    id: str
    name: str
    cuisine: str
    city: str
    rating: float
    is_closed: bool
    eta_minutes: int
    price_for_two: int

class SearchOut(BaseModel):
    restaurants: list[RestaurantCard]

class DishOut(BaseModel):
    id: str
    name: str
    price: int
    veg: bool
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    prep_time: int
    rating: float
    description: str

class MenuOut(BaseModel):
    restaurant_id: str
    restaurant_name: str
    dishes: list[DishOut]

class AddToCartIn(BaseModel):
    dish_id: str
    qty: int = 1

class UpdateCartItemIn(BaseModel):
    dish_id: str
    qty: int

class CartItemOut(BaseModel):
    dish_id: str
    name: str
    qty: int
    unit_price: int

class CartOut(BaseModel):
    cart_id: str
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartItemOut]
    total: int

class PreviewOut(BaseModel):
    confirmation_id: str
    total: int
    requires_confirmation: bool
    expires_in_seconds: int
    cart: CartOut

class PlaceOrderIn(BaseModel):
    confirmation_id: str
    acknowledge_high_value: bool = False

class OrderOut(BaseModel):
    order_id: str
    status: str
    total: int
    restaurant_id: str
    eta_minutes: int
'''

FILES["apps/commerce-api/app/security.py"] = '''import hashlib, secrets
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import jwt, JWTError
from .config import settings

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(p: str) -> str:
    return pwd.hash(p)

def verify_password(p: str, h: str) -> bool:
    return pwd.verify(p, h)

def create_jwt(user_id: str) -> str:
    exp = datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": user_id, "exp": exp}, settings.JWT_SECRET, algorithm=settings.JWT_ALG)

def decode_jwt(token: str) -> str | None:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALG]).get("sub")
    except JWTError:
        return None

def new_api_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
'''

FILES["apps/commerce-api/app/deps.py"] = '''from fastapi import Depends, Header, HTTPException, status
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
'''

FILES["apps/commerce-api/app/guardrails.py"] = '''from .models import Dish, Profile

DIET_RULES = {
    "veg":        lambda d: d.veg is True,
    "jain":       lambda d: d.veg is True and d.jain_friendly is True,
    "eggetarian": lambda d: d.veg is True or d.eggetarian is True,
    "nonveg":     lambda d: True,
}

class GuardrailError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)

def check_dish_allowed(dish: Dish, profile: Profile) -> None:
    if not DIET_RULES.get(profile.diet, lambda d: True)(dish):
        raise GuardrailError("DIET_VIOLATION",
            f"Dish '{dish.name}' is not allowed for {profile.diet} diet.")
    bad = set(a.strip().lower() for a in (dish.allergens or [])) & \\
          set(a.strip().lower() for a in (profile.allergens or []))
    if bad:
        raise GuardrailError("ALLERGEN_CONFLICT",
            f"Dish '{dish.name}' contains allergens: {sorted(bad)}")

def compute_eta(restaurant, profile) -> int:
    if restaurant.lat is not None and restaurant.lng is not None:
        distance_km = 4.0 if profile.city.lower() == (restaurant.city or "").lower() else 12.0
        distance_km += (abs(hash(restaurant.id)) % 3) * 0.5
        travel = int(round((distance_km / 20.0) * 60))
    else:
        travel = 12
    return int(restaurant.prep_time_avg) + travel
'''

# write
for rel, content in FILES.items():
    p = PROJECT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print("wrote", rel)

print("\\nDone. Files written:", len(FILES))
