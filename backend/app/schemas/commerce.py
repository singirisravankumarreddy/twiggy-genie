"""Pydantic schemas for shopping cart, order preview/confirmation, and orders."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=25)
    replace_cart: bool = Field(
        default=False,
        description="If true and cart has items from another restaurant, clear it first.",
    )


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=25, description="Set to 0 to remove the item.")


class CartItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: Optional[List[str]] = None
    unit_price: float
    quantity: int
    line_total: float
    prep_minutes: int
    rating: float


class CartOut(BaseModel):
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    restaurant_city: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    version: int
    items: List[CartItemOut]
    item_count: int
    subtotal: float
    delivery_fee: float
    tax: float
    total: float
    eta_minutes: int
    free_delivery_threshold: float
    budget_warning: Optional[str] = None
    requires_high_value_confirm: bool = False


class OrderPreviewRequest(BaseModel):
    delivery_address: Optional[str] = Field(default=None, max_length=400)
    high_value_confirmed: bool = Field(
        default=False,
        description="Explicit renewed acknowledgement when total exceeds ₹2,000.",
    )


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    restaurant_is_open: bool
    delivery_address: str
    items: List[CartItemOut]
    subtotal: float
    delivery_fee: float
    tax: float
    total: float
    eta_minutes: int
    requires_high_value_confirm: bool
    high_value_acknowledged: bool
    budget_exceeded: bool
    warnings: List[str] = Field(default_factory=list)
    message: str


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=4, max_length=64)
    high_value_confirmed: bool = Field(default=False)
    notes: str = Field(default="", max_length=400)


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    spice_level: int
    unit_price: float
    quantity: int
    line_total: float
    allergens: Optional[List[str]] = None


class OrderEventOut(BaseModel):
    status: str
    message: str
    created_at: datetime


class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    delivery_address: str
    city: str
    subtotal: float
    delivery_fee: float
    tax: float
    total: float
    eta_minutes: int
    notes: str
    can_cancel: bool
    created_at: datetime
    status_updated_at: datetime
    cancelled_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    items: List[OrderItemOut]
    events: List[OrderEventOut]


class OrderListResponse(BaseModel):
    total: int
    orders: List[OrderOut]


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=240)
