from pydantic import BaseModel, Field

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
