"""Restaurant discovery and menu search REST endpoints (M2)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.catalog import (
    DishSearchResponse,
    MenuResponse,
    RestaurantListResponse,
    RestaurantOut,
)
from app.services.catalog_service import (
    get_menu_for_restaurant,
    get_restaurant_detail,
    list_cities_and_cuisines,
    search_dishes,
    search_restaurants,
)

catalog_router = APIRouter(prefix="/api", tags=["Catalog & Discovery"])


@catalog_router.get("/meta")
def get_catalog_meta(db: Session = Depends(get_db)) -> dict:
    cities, cuisines = list_cities_and_cuisines(db)
    return {
        "cities": cities,
        "cuisines": cuisines,
        "diets": ["veg", "jain", "eggetarian", "nonveg"],
        "allergens": ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"],
    }


@catalog_router.get("/restaurants", response_model=RestaurantListResponse)
def list_restaurants(
    q: Optional[str] = Query(default=None, description="Search by restaurant name, cuisine, or dish"),
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    veg_only: bool = Query(default=False),
    jain_only: bool = Query(default=False),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_price: Optional[float] = Query(default=None, gt=0),
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    max_eta: Optional[int] = Query(default=None, ge=5, le=180),
    open_only: bool = Query(default=False),
    limit: int = Query(default=24, ge=1, le=120),
    offset: int = Query(default=0, ge=0),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> RestaurantListResponse:
    total, items = search_restaurants(
        db,
        user=user,
        query=q,
        city=city,
        cuisine=cuisine,
        veg_only=veg_only,
        jain_only=jain_only,
        min_rating=min_rating,
        max_price=max_price,
        max_price_band=max_price_band,
        max_eta_minutes=max_eta,
        open_only=open_only,
        limit=limit,
        offset=offset,
    )
    return RestaurantListResponse(total=total, restaurants=items)


@catalog_router.get("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> RestaurantOut:
    rest = get_restaurant_detail(db, restaurant_id, user=user)
    if not rest:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    return rest


@catalog_router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResponse)
def get_restaurant_menu(
    restaurant_id: str,
    q: Optional[str] = Query(default=None),
    veg_type: Optional[str] = Query(default=None),
    jain_only: bool = Query(default=False),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_price: Optional[float] = Query(default=None, gt=0),
    max_eta: Optional[int] = Query(default=None, ge=5, le=180),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    exclude_allergens: Optional[str] = Query(default=None, description="Comma-separated allergens"),
    safe_only: bool = Query(default=False, description="Filter by authenticated user's diet & allergens"),
    sort_by: str = Query(default="rating"),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> MenuResponse:
    excluded = [a.strip() for a in exclude_allergens.split(",") if a.strip()] if exclude_allergens else None
    result = get_menu_for_restaurant(
        db,
        restaurant_id,
        user=user,
        query=q,
        veg_type=veg_type,
        jain_only=jain_only,
        min_spice=min_spice,
        max_spice=max_spice,
        max_price=max_price,
        max_eta_minutes=max_eta,
        min_rating=min_rating,
        exclude_allergens=excluded,
        respect_user_profile=safe_only,
        sort_by=sort_by,
    )
    if not result:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    rest_out, total_dishes, dishes = result
    return MenuResponse(
        restaurant=rest_out,
        total_dishes=total_dishes,
        filtered_count=len(dishes),
        dishes=dishes,
    )


@catalog_router.get("/dishes/search", response_model=DishSearchResponse)
def search_menu_dishes(
    q: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    veg_type: Optional[str] = Query(default=None),
    jain_only: bool = Query(default=False),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_price: Optional[float] = Query(default=None, gt=0),
    max_prep: Optional[int] = Query(default=None, ge=1, le=120),
    max_eta: Optional[int] = Query(default=None, ge=5, le=180),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    exclude_allergens: Optional[str] = Query(default=None),
    open_only: bool = Query(default=True),
    safe_only: bool = Query(default=False),
    sort_by: str = Query(default="rating"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> DishSearchResponse:
    excluded = [a.strip() for a in exclude_allergens.split(",") if a.strip()] if exclude_allergens else None
    total, dishes = search_dishes(
        db,
        user=user,
        query=q,
        city=city,
        cuisine=cuisine,
        veg_type=veg_type,
        jain_only=jain_only,
        min_spice=min_spice,
        max_spice=max_spice,
        max_price=max_price,
        max_prep_minutes=max_prep,
        max_eta_minutes=max_eta,
        min_rating=min_rating,
        exclude_allergens=excluded,
        open_only=open_only,
        respect_user_profile=safe_only,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )
    return DishSearchResponse(total=total, dishes=dishes)
