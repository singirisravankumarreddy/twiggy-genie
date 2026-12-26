"""Preference memory (G2) and time-of-day contextual suggestions (Bonus)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.commerce import Order
from app.models.user import User


def get_usual_dishes(db: Session, user: User, limit: int = 5) -> list[dict]:
    """Summarize the user's frequently ordered dishes from past non-cancelled orders."""
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.user_id == user.id, Order.status != "CANCELLED")
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc())
            .limit(25)
        ).all()
    )
    if not orders:
        return []

    counts: Counter[tuple[str, str, str, str]] = Counter()
    last_price: dict[str, float] = {}
    for order in orders:
        for item in order.items:
            key = (item.dish_id, item.dish_name, order.restaurant_id, order.restaurant_name)
            counts[key] += int(item.quantity)
            last_price[item.dish_id] = float(item.unit_price)

    results = []
    for (dish_id, dish_name, rest_id, rest_name), qty in counts.most_common(limit):
        results.append(
            {
                "dish_id": dish_id,
                "dish_name": dish_name,
                "restaurant_id": rest_id,
                "restaurant_name": rest_name,
                "times_ordered": qty,
                "last_price": last_price.get(dish_id, 0.0),
            }
        )
    return results


def get_contextual_suggestions(db: Session, user: User) -> dict:
    """Return time-of-day (IST) meal prompts tailored to the user's diet and history."""
    try:
        hour = datetime.now(ZoneInfo("Asia/Kolkata")).hour
    except Exception:
        hour = datetime.utcnow().hour

    diet_label = {
        "veg": "vegetarian",
        "jain": "Jain-friendly",
        "eggetarian": "eggetarian",
        "nonveg": "",
    }.get(user.diet, "")
    allergen_clause = (
        f", no {', '.join(user.allergens)}" if user.allergens else ""
    )

    if 5 <= hour < 11:
        period = "Breakfast"
        greeting = f"Good morning, {user.full_name.split()[0]}"
        subtitle = "Fresh breakfast ideas ready to arrive fast."
        prompts = [
            f"Quick {diet_label} South Indian breakfast under ₹250{allergen_clause}".replace("  ", " "),
            f"Mild, fast-delivery breakfast arriving within 30 minutes",
            f"Show top-rated breakfast spots in {user.city}",
            f"Filter my options to spice level 1 or 2",
        ]
    elif 11 <= hour < 16:
        period = "Lunch"
        greeting = f"Lunchtime cravings, {user.full_name.split()[0]}?"
        subtitle = "Smart picks balanced for your budget, spice, and allergens."
        prompts = [
            f"Order something spicy {diet_label} under ₹300 arriving in 30 mins{allergen_clause}".replace("  ", " "),
            f"Get me a light {diet_label or 'healthy'} lunch in {user.city}",
            f"Top biryani places open right now in {user.city}",
            f"Show something mild under ₹250",
        ]
    elif 16 <= hour < 19:
        period = "Evening Snacks"
        greeting = f"Snack time, {user.full_name.split()[0]}"
        subtitle = "Street food, chai bites, and sweet treats near you."
        prompts = [
            f"Street food snacks under ₹200{allergen_clause}",
            f"A dessert under ₹150 in {user.city}",
            f"Kuch teekha aur sasta order karo under ₹250",
            f"Show fast snacks arriving in under 30 minutes",
        ]
    else:
        period = "Dinner"
        greeting = f"Dinner made effortless, {user.full_name.split()[0]}"
        subtitle = "Relax — TwiggyGenie checks every allergen and budget rule."
        prompts = [
            f"Find {diet_label or 'tasty'} dinner under ₹350{allergen_clause}".replace("  ", " "),
            f"Order something spicy under ₹300 that arrives in 30 minutes",
            f"High-rated North Indian restaurants open in {user.city}",
            f"Track my latest order",
        ]

    usual = get_usual_dishes(db, user, limit=4)
    if usual:
        prompts.append(f"Order my usual from {usual[0]['restaurant_name']}")

    return {
        "period": period,
        "greeting": greeting,
        "subtitle": subtitle,
        "prompts": prompts[:4],
        "usual_dishes": usual,
    }
