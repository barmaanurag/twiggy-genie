import uuid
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
