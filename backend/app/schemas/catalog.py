"""Pydantic schemas for restaurants, dishes, menus, and search responses."""

from typing import List, Optional

from pydantic import BaseModel, Field


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    description_flagged: bool = Field(
        default=False,
        description="True when untrusted restaurant description contains suspicious instruction-like text.",
    )
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    eta_minutes: int
    min_price: Optional[float] = None
    veg_dish_count: int = 0
    jain_dish_count: int = 0


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    restaurant_city: Optional[str] = None
    restaurant_cuisine: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: Optional[List[str]] = None
    allergen_data_known: bool = True
    price: float
    prep_minutes: int
    rating: float
    eta_minutes: Optional[int] = None
    diet_compatible: bool = True
    allergen_safe: bool = True
    safety_note: Optional[str] = None


class RestaurantListResponse(BaseModel):
    total: int
    restaurants: List[RestaurantOut]


class MenuResponse(BaseModel):
    restaurant: RestaurantOut
    total_dishes: int
    filtered_count: int
    dishes: List[DishOut]


class DishSearchResponse(BaseModel):
    total: int
    dishes: List[DishOut]
