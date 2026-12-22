from .models import Dish, Profile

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
    bad = set(a.strip().lower() for a in (dish.allergens or [])) & \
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
