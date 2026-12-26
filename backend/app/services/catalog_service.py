"""Restaurant discovery, menu search, and distance-based ETA calculation (M2)."""

from __future__ import annotations

import math
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.constants import CITY_COORDINATES, DEFAULT_CITY, normalize_allergens, normalize_city, normalize_diet
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.catalog import DishOut, RestaurantOut
from app.services.guardrails import (
    check_allergens,
    evaluate_dish_safety,
    is_diet_compatible,
    sanitize_restaurant_description,
)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two coordinates in kilometers."""
    radius = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius * c


def calculate_travel_minutes(
    user_lat: float,
    user_lng: float,
    rest_lat: float,
    rest_lng: float,
) -> tuple[float, int]:
    """Calculate road distance approximation and estimated travel minutes."""
    settings = get_settings()
    straight_km = haversine_km(user_lat, user_lng, rest_lat, rest_lng)
    # Apply urban road factor (1.28x straight line) capped sensibly within city
    road_km = round(straight_km * 1.28, 2)
    speed = max(5.0, settings.city_travel_speed_kmh)
    travel_min = math.ceil((road_km / speed) * 60.0) + settings.rider_pickup_buffer_minutes
    # Keep within realistic intra-city range if user coords are in a different city
    return road_km, max(5, min(travel_min, 90))


def calculate_eta_minutes(
    prep_minutes: int,
    user_lat: float,
    user_lng: float,
    rest_lat: float,
    rest_lng: float,
) -> tuple[float, int]:
    """ETA = preparation time + distance-based estimated travel time."""
    dist_km, travel_min = calculate_travel_minutes(user_lat, user_lng, rest_lat, rest_lng)
    return dist_km, int(max(1, prep_minutes) + travel_min)


def _user_coords(user: Optional[User], city: Optional[str] = None) -> tuple[float, float]:
    if user is not None:
        if city and normalize_city(city) != user.city:
            return CITY_COORDINATES.get(normalize_city(city), (user.lat, user.lng))
        return (user.lat, user.lng)
    target = normalize_city(city or DEFAULT_CITY)
    return CITY_COORDINATES.get(target, CITY_COORDINATES[DEFAULT_CITY])


def build_restaurant_out(
    db: Session,
    rest: Restaurant,
    user_lat: float,
    user_lng: float,
    stats: Optional[dict] = None,
) -> RestaurantOut:
    if stats is None:
        dishes = list(db.scalars(select(Dish).where(Dish.restaurant_id == rest.id)).all())
        min_price = min((d.price for d in dishes), default=None)
        avg_prep = int(round(sum(d.prep_minutes for d in dishes) / len(dishes))) if dishes else 18
        veg_count = sum(1 for d in dishes if d.veg_type == "veg")
        jain_count = sum(1 for d in dishes if d.veg_type == "veg" and d.jain_friendly)
    else:
        min_price = stats.get("min_price")
        avg_prep = int(round(stats.get("avg_prep") or 18))
        veg_count = int(stats.get("veg_count") or 0)
        jain_count = int(stats.get("jain_count") or 0)

    dist_km, eta = calculate_eta_minutes(avg_prep, user_lat, user_lng, rest.lat, rest.lng)
    cleaned_desc, flagged, _warning = sanitize_restaurant_description(rest.description)
    return RestaurantOut(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=cleaned_desc,
        description_flagged=flagged,
        lat=rest.lat,
        lng=rest.lng,
        rating=rest.rating,
        open_hours=rest.open_hours,
        is_open=rest.is_open,
        price_band=rest.price_band,
        distance_km=dist_km,
        eta_minutes=eta,
        min_price=round(min_price, 2) if min_price is not None else None,
        veg_dish_count=veg_count,
        jain_dish_count=jain_count,
    )


def _fetch_restaurant_stats_map(db: Session, rest_ids: list[str]) -> dict[str, dict]:
    if not rest_ids:
        return {}
    rows = db.execute(
        select(
            Dish.restaurant_id,
            func.min(Dish.price),
            func.avg(Dish.prep_minutes),
            func.count(Dish.id).filter(Dish.veg_type == "veg"),
            func.count(Dish.id).filter((Dish.veg_type == "veg") & (Dish.jain_friendly.is_(True))),
        )
        .where(Dish.restaurant_id.in_(rest_ids))
        .group_by(Dish.restaurant_id)
    ).all()
    return {
        r[0]: {
            "min_price": r[1],
            "avg_prep": r[2],
            "veg_count": r[3],
            "jain_count": r[4],
        }
        for r in rows
    }


def search_restaurants(
    db: Session,
    *,
    user: Optional[User] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    jain_only: bool = False,
    min_rating: Optional[float] = None,
    max_price: Optional[float] = None,
    max_price_band: Optional[int] = None,
    max_eta_minutes: Optional[int] = None,
    open_only: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[RestaurantOut]]:
    stmt = select(Restaurant)

    effective_city = normalize_city(city) if city else (user.city if user else None)
    if effective_city and effective_city.lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.city) == effective_city.lower())

    if cuisine and cuisine.strip().lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))

    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= float(min_rating))

    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= int(max_price_band))

    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    if query and query.strip():
        q = query.strip().lower()
        # Match restaurant name, cuisine, city, or dish names belonging to the restaurant
        dish_rest_subq = (
            select(Dish.restaurant_id)
            .where(func.lower(Dish.name).contains(q))
            .distinct()
        )
        stmt = stmt.where(
            func.lower(Restaurant.name).contains(q)
            | func.lower(Restaurant.cuisine).contains(q)
            | func.lower(Restaurant.city).contains(q)
            | Restaurant.id.in_(dish_rest_subq)
        )

    restaurants = list(db.scalars(stmt).all())
    stats_map = _fetch_restaurant_stats_map(db, [r.id for r in restaurants])
    user_lat, user_lng = _user_coords(user, city)

    # Apply diet-awareness automatically when user is veg/jain only if requested
    results: list[RestaurantOut] = []
    for rest in restaurants:
        st = stats_map.get(rest.id, {})
        if veg_only and int(st.get("veg_count") or 0) == 0:
            continue
        if jain_only and int(st.get("jain_count") or 0) == 0:
            continue
        if max_price is not None and (st.get("min_price") is None or st["min_price"] > max_price):
            continue
        out = build_restaurant_out(db, rest, user_lat, user_lng, stats=st)
        if max_eta_minutes is not None and out.eta_minutes > max_eta_minutes:
            continue
        results.append(out)

    # Rank open restaurants higher, then rating desc, then ETA asc
    results.sort(key=lambda r: (0 if r.is_open else 1, -r.rating, r.eta_minutes, r.name))
    total = len(results)
    sliced = results[offset : offset + max(1, min(limit, 120))]
    return total, sliced


def get_restaurant_detail(
    db: Session, restaurant_id: str, user: Optional[User] = None
) -> Optional[RestaurantOut]:
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if not rest:
        rest = db.get(Restaurant, restaurant_id.strip())
    if not rest:
        return None
    user_lat, user_lng = _user_coords(user, rest.city)
    return build_restaurant_out(db, rest, user_lat, user_lng)


def _dish_to_out(
    dish: Dish,
    rest: Restaurant,
    user_lat: float,
    user_lng: float,
    user: Optional[User] = None,
) -> DishOut:
    _dist, eta = calculate_eta_minutes(dish.prep_minutes, user_lat, user_lng, rest.lat, rest.lng)
    if user is not None:
        diet_ok, allergen_ok, note = evaluate_dish_safety(dish, user)
    else:
        diet_ok, allergen_ok, note = True, True, None

    return DishOut(
        id=dish.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        restaurant_city=rest.city,
        restaurant_cuisine=rest.cuisine,
        restaurant_is_open=rest.is_open,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        allergen_data_known=dish.allergens is not None,
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
        eta_minutes=eta,
        diet_compatible=diet_ok,
        allergen_safe=allergen_ok,
        safety_note=note,
    )


def get_menu_for_restaurant(
    db: Session,
    restaurant_id: str,
    *,
    user: Optional[User] = None,
    query: Optional[str] = None,
    veg_type: Optional[str] = None,
    jain_only: bool = False,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    max_price: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    min_rating: Optional[float] = None,
    exclude_allergens: Optional[list[str]] = None,
    respect_user_profile: bool = False,
    sort_by: str = "rating",
) -> Optional[tuple[RestaurantOut, int, list[DishOut]]]:
    rid = restaurant_id.strip().upper()
    rest = db.get(Restaurant, rid) or db.get(Restaurant, restaurant_id.strip())
    if not rest:
        return None

    user_lat, user_lng = _user_coords(user, rest.city)
    rest_out = build_restaurant_out(db, rest, user_lat, user_lng)

    all_dishes = list(db.scalars(select(Dish).where(Dish.restaurant_id == rest.id)).all())
    total_dishes = len(all_dishes)

    effective_excluded = set(normalize_allergens(exclude_allergens))
    if respect_user_profile and user is not None:
        effective_excluded.update(normalize_allergens(user.allergens))

    filtered: list[DishOut] = []
    for dish in all_dishes:
        if query and query.strip() and query.strip().lower() not in dish.name.lower():
            continue
        if veg_type and veg_type.strip().lower() not in {"all", "any"}:
            vt = veg_type.strip().lower()
            if vt in {"vegetarian", "pure_veg"}:
                vt = "veg"
            elif vt in {"non-veg", "non_veg"}:
                vt = "nonveg"
            if dish.veg_type != vt:
                continue
        if jain_only and not (dish.veg_type == "veg" and dish.jain_friendly):
            continue
        if respect_user_profile and user is not None:
            diet_ok, _ = is_diet_compatible(dish, user.diet)
            if not diet_ok:
                continue
        if effective_excluded:
            alg_ok, _ = check_allergens(dish, list(effective_excluded))
            if not alg_ok:
                continue
        if min_spice is not None and dish.spice_level < min_spice:
            continue
        if max_spice is not None and dish.spice_level > max_spice:
            continue
        if max_price is not None and dish.price > max_price:
            continue
        if min_rating is not None and dish.rating < min_rating:
            continue

        out = _dish_to_out(dish, rest, user_lat, user_lng, user=user)
        if max_eta_minutes is not None and out.eta_minutes is not None and out.eta_minutes > max_eta_minutes:
            continue
        filtered.append(out)

    if sort_by == "price_asc":
        filtered.sort(key=lambda d: (d.price, -d.rating))
    elif sort_by == "price_desc":
        filtered.sort(key=lambda d: (-d.price, -d.rating))
    elif sort_by == "eta":
        filtered.sort(key=lambda d: (d.eta_minutes or 999, -d.rating))
    elif sort_by == "spice_desc":
        filtered.sort(key=lambda d: (-d.spice_level, -d.rating))
    elif sort_by == "spice_asc":
        filtered.sort(key=lambda d: (d.spice_level, -d.rating))
    else:
        filtered.sort(key=lambda d: (-d.rating, d.price))

    return rest_out, total_dishes, filtered


def search_dishes(
    db: Session,
    *,
    user: Optional[User] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_type: Optional[str] = None,
    diet: Optional[str] = None,
    jain_only: bool = False,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    max_price: Optional[float] = None,
    max_prep_minutes: Optional[int] = None,
    max_eta_minutes: Optional[int] = None,
    min_rating: Optional[float] = None,
    exclude_allergens: Optional[list[str]] = None,
    open_only: bool = True,
    respect_user_profile: bool = False,
    sort_by: str = "rating",
    limit: int = 30,
    offset: int = 0,
) -> tuple[int, list[DishOut]]:
    stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).options(selectinload(Dish.restaurant))

    effective_city = normalize_city(city) if city else (user.city if user else None)
    if effective_city and effective_city.lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.city) == effective_city.lower())

    if cuisine and cuisine.strip().lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))

    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    if query and query.strip():
        q = query.strip().lower()
        stmt = stmt.where(
            func.lower(Dish.name).contains(q) | func.lower(Restaurant.cuisine).contains(q)
        )

    if veg_type and veg_type.strip().lower() not in {"all", "any"}:
        vt = normalize_diet(veg_type) if veg_type.strip().lower() in {"veg", "vegetarian", "nonveg", "non-veg", "jain"} else veg_type.strip().lower()
        if vt == "jain":
            stmt = stmt.where(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))
        elif vt == "eggetarian":
            stmt = stmt.where(Dish.veg_type.in_(["veg", "egg"]))
        else:
            stmt = stmt.where(Dish.veg_type == vt)

    if jain_only:
        stmt = stmt.where(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))

    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= int(min_spice))
    if max_spice is not None:
        stmt = stmt.where(Dish.spice_level <= int(max_spice))
    if max_price is not None:
        stmt = stmt.where(Dish.price <= float(max_price))
    if max_prep_minutes is not None:
        stmt = stmt.where(Dish.prep_minutes <= int(max_prep_minutes))
    if min_rating is not None:
        stmt = stmt.where(Dish.rating >= float(min_rating))

    dishes = list(db.scalars(stmt).all())
    user_lat, user_lng = _user_coords(user, city)

    effective_diet = normalize_diet(diet) if diet else (user.diet if respect_user_profile and user else None)
    effective_excluded = set(normalize_allergens(exclude_allergens))
    if respect_user_profile and user is not None:
        effective_excluded.update(normalize_allergens(user.allergens))

    results: list[DishOut] = []
    for dish in dishes:
        if effective_diet:
            d_ok, _ = is_diet_compatible(dish, effective_diet)
            if not d_ok:
                continue
        if effective_excluded:
            a_ok, _ = check_allergens(dish, list(effective_excluded))
            if not a_ok:
                continue
        out = _dish_to_out(dish, dish.restaurant, user_lat, user_lng, user=user)
        if max_eta_minutes is not None and out.eta_minutes is not None and out.eta_minutes > max_eta_minutes:
            continue
        results.append(out)

    if sort_by == "price_asc":
        results.sort(key=lambda d: (d.price, -d.rating))
    elif sort_by == "price_desc":
        results.sort(key=lambda d: (-d.price, -d.rating))
    elif sort_by == "eta":
        results.sort(key=lambda d: (d.eta_minutes or 999, -d.rating))
    elif sort_by == "spice_desc":
        results.sort(key=lambda d: (-d.spice_level, -d.rating))
    elif sort_by == "spice_asc":
        results.sort(key=lambda d: (d.spice_level, -d.rating))
    else:
        results.sort(key=lambda d: (-d.rating, d.eta_minutes or 999, d.price))

    total = len(results)
    return total, results[offset : offset + max(1, min(limit, 100))]


def list_cities_and_cuisines(db: Session) -> tuple[list[str], list[str]]:
    cities = list(db.scalars(select(Restaurant.city).distinct().order_by(Restaurant.city)).all())
    cuisines = list(db.scalars(select(Restaurant.cuisine).distinct().order_by(Restaurant.cuisine)).all())
    return cities, cuisines
