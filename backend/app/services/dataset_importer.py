"""Validated, idempotent importer for the official twiggy_genie_v1 dataset.

Preserves original IDs (R001..R120 and D0001..D3000) and validates every field.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import normalize_allergens
from app.models.catalog import Dish, Restaurant

logger = logging.getLogger(__name__)


def _parse_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    text = str(val).strip().lower()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return default


def _parse_allergens(raw: Any) -> list[str] | None:
    """Return normalized allergen list, or None if missing/unknown (conservative safety)."""
    if raw is None:
        return None
    if isinstance(raw, list):
        return normalize_allergens([str(x) for x in raw if x is not None and str(x).strip()])
    text = str(raw).strip()
    if text == "":
        # Empty string in CSV represents no allergens known vs none listed — check JSON first
        return []
    parts = [p.strip() for p in text.replace(",", ";").split(";") if p.strip()]
    return normalize_allergens(parts)


def _load_records(dataset_dir: Path, stem: str) -> list[dict[str, Any]]:
    json_path = dataset_dir / f"{stem}.json"
    csv_path = dataset_dir / f"{stem}.csv"
    if json_path.exists():
        with json_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            if not isinstance(data, list):
                raise ValueError(f"{json_path} must contain a JSON array.")
            return data
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    raise FileNotFoundError(
        f"Dataset file not found: expected {json_path} or {csv_path}. "
        f"Place twiggy_genie_v1 files inside {dataset_dir}."
    )


def import_dataset(db: Session, dataset_dir: Path) -> dict[str, Any]:
    """Import restaurants and dishes idempotently with strict validation."""
    raw_restaurants = _load_records(dataset_dir, "restaurants")
    raw_dishes = _load_records(dataset_dir, "dishes")

    restaurants_imported = 0
    restaurants_skipped = 0
    valid_restaurant_ids: set[str] = set()

    for idx, row in enumerate(raw_restaurants):
        try:
            rid = str(row["id"]).strip()
            name = str(row["name"]).strip()
            city = str(row["city"]).strip()
            cuisine = str(row["cuisine"]).strip()
            if not (rid and name and city and cuisine):
                raise ValueError("Missing required restaurant text field")

            rating = max(0.0, min(5.0, float(row.get("rating", 4.0))))
            price_band = max(1, min(4, int(row.get("price_band", 2))))
            lat = float(row["lat"])
            lng = float(row["lng"])
            description = str(row.get("description") or "").strip()
            open_hours = str(row.get("open_hours") or "10:00-23:00").strip()
            is_open = _parse_bool(row.get("is_open"), default=True)

            existing = db.get(Restaurant, rid)
            if existing is None:
                db.add(
                    Restaurant(
                        id=rid,
                        name=name,
                        city=city,
                        cuisine=cuisine,
                        description=description,
                        lat=lat,
                        lng=lng,
                        rating=rating,
                        open_hours=open_hours,
                        is_open=is_open,
                        price_band=price_band,
                    )
                )
            else:
                existing.name = name
                existing.city = city
                existing.cuisine = cuisine
                existing.description = description
                existing.lat = lat
                existing.lng = lng
                existing.rating = rating
                existing.open_hours = open_hours
                existing.is_open = is_open
                existing.price_band = price_band

            valid_restaurant_ids.add(rid)
            restaurants_imported += 1
        except (KeyError, TypeError, ValueError) as exc:
            restaurants_skipped += 1
            logger.warning("Skipping invalid restaurant row #%d: %s", idx, exc)

    db.flush()

    dishes_imported = 0
    dishes_skipped = 0
    allowed_veg_types = {"veg", "egg", "nonveg"}

    for idx, row in enumerate(raw_dishes):
        try:
            did = str(row["id"]).strip()
            rid = str(row["restaurant_id"]).strip()
            name = str(row["name"]).strip()
            if not (did and rid and name):
                raise ValueError("Missing required dish field")
            if rid not in valid_restaurant_ids:
                raise ValueError(f"Unknown restaurant_id '{rid}'")

            veg_type = str(row.get("veg_type", "")).strip().lower()
            if veg_type not in allowed_veg_types:
                raise ValueError(f"Invalid veg_type '{veg_type}'")

            jain_friendly = _parse_bool(row.get("jain_friendly"), default=False)
            # Safety consistency: non-veg or egg dishes can never be Jain friendly
            if veg_type != "veg":
                jain_friendly = False

            spice_level = max(0, min(5, int(row.get("spice_level", 1))))
            price = float(row["price"])
            if price < 0:
                raise ValueError(f"Negative price {price}")
            prep_minutes = max(1, int(row.get("prep_minutes", 15)))
            rating = max(0.0, min(5.0, float(row.get("rating", 4.0))))

            # Preserve None if allergens key missing completely (conservative guardrail)
            allergens = _parse_allergens(row["allergens"]) if "allergens" in row else None

            existing = db.get(Dish, did)
            if existing is None:
                db.add(
                    Dish(
                        id=did,
                        restaurant_id=rid,
                        name=name,
                        veg_type=veg_type,
                        jain_friendly=jain_friendly,
                        spice_level=spice_level,
                        allergens=allergens,
                        price=round(price, 2),
                        prep_minutes=prep_minutes,
                        rating=round(rating, 2),
                    )
                )
            else:
                existing.restaurant_id = rid
                existing.name = name
                existing.veg_type = veg_type
                existing.jain_friendly = jain_friendly
                existing.spice_level = spice_level
                existing.allergens = allergens
                existing.price = round(price, 2)
                existing.prep_minutes = prep_minutes
                existing.rating = round(rating, 2)

            dishes_imported += 1
        except (KeyError, TypeError, ValueError) as exc:
            dishes_skipped += 1
            logger.warning("Skipping invalid dish row #%d: %s", idx, exc)

    db.commit()

    return {
        "dataset_dir": str(dataset_dir),
        "restaurants_imported": restaurants_imported,
        "restaurants_skipped": restaurants_skipped,
        "dishes_imported": dishes_imported,
        "dishes_skipped": dishes_skipped,
    }
