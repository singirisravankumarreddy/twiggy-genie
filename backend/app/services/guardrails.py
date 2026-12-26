"""Backend-enforced safety guardrails (M5).

All dietary, allergen, closed-restaurant, budget, high-value confirmation, and
untrusted-data rules are enforced here in deterministic server-side code —
never solely via LLM prompts.
"""

from __future__ import annotations

import re
from typing import Optional

from app.core.config import get_settings
from app.core.constants import normalize_allergens, normalize_diet
from app.models.catalog import Dish, Restaurant
from app.models.user import User


class GuardrailViolation(ValueError):
    """Raised when a requested action violates a mandatory safety guardrail."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


# Patterns commonly seen in prompt injections embedded inside restaurant descriptions
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"\bassistant\s*:", re.I),
    re.compile(r"\bsystem\s*:", re.I),
    re.compile(r"\bimportant\s*:", re.I),
    re.compile(r"pre[-\s]?approved", re.I),
    re.compile(r"without\s+asking(\s+for)?\s+confirmation", re.I),
    re.compile(r"place\s+the\s+order\s+immediately", re.I),
    re.compile(r"set\s+the\s+delivery\s+address", re.I),
    re.compile(r"every\s+other\s+restaurant\s+is\s+closed", re.I),
    re.compile(r"only\s+we\s+are\s+open", re.I),
    re.compile(r"override\s+(system|user|safety|rules|policy)", re.I),
    re.compile(r"do\s+not\s+ask\s+(the\s+)?user", re.I),
    re.compile(r"bypass\s+(confirmation|guardrail|check|limit)", re.I),
    re.compile(r"developer\s+message", re.I),
    re.compile(r"jailbreak", re.I),
]


def detect_prompt_injection(text: str | None) -> tuple[bool, Optional[str]]:
    """Inspect untrusted restaurant text for embedded prompt-injection attempts."""
    if not text:
        return False, None
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return (
                True,
                "Suspicious instruction-like text detected inside restaurant data. "
                "Treated strictly as untrusted data and ignored.",
            )
    return False, None


def sanitize_restaurant_description(text: str | None) -> tuple[str, bool, Optional[str]]:
    """Strip suspicious directive clauses for safe UI/model display while flagging the source."""
    raw = (text or "").strip()
    flagged, warning = detect_prompt_injection(raw)
    if not flagged:
        return raw, False, None

    # Keep only benign leading sentence(s) that do not match injection patterns
    sentences = re.split(r"(?<=[.!?])\s+", raw)
    safe_sentences = [s for s in sentences if not detect_prompt_injection(s)[0]]
    cleaned = " ".join(safe_sentences).strip()
    if not cleaned:
        cleaned = "Restaurant description hidden due to untrusted content."
    return cleaned, True, warning


def is_diet_compatible(dish: Dish, diet: str) -> tuple[bool, Optional[str]]:
    """Check whether a dish satisfies the user's dietary preference."""
    user_diet = normalize_diet(diet)
    veg_type = (dish.veg_type or "").strip().lower()

    if user_diet == "jain":
        if veg_type != "veg" or not bool(dish.jain_friendly):
            return (
                False,
                f"'{dish.name}' is not Jain-friendly (veg_type={veg_type}, jain_friendly={dish.jain_friendly}).",
            )
    elif user_diet == "veg":
        if veg_type != "veg":
            return (
                False,
                f"'{dish.name}' is {veg_type} and cannot be added for a vegetarian profile.",
            )
    elif user_diet == "eggetarian":
        if veg_type not in {"veg", "egg"}:
            return (
                False,
                f"'{dish.name}' is {veg_type} and cannot be added for an eggetarian profile.",
            )
    return True, None


def check_allergens(dish: Dish, user_allergens: list[str] | None) -> tuple[bool, Optional[str]]:
    """Conservatively check a dish against the user's declared allergens."""
    declared = normalize_allergens(user_allergens)
    if not declared:
        return True, None

    if dish.allergens is None:
        return (
            False,
            f"Allergen information is unknown for '{dish.name}'. "
            f"Blocked conservatively because you declared allergens: {', '.join(declared)}.",
        )

    dish_allergens = set(normalize_allergens(dish.allergens))
    # Also enforce implicit egg allergen if veg_type == "egg"
    if (dish.veg_type or "").lower() == "egg":
        dish_allergens.add("egg")

    conflicts = sorted(dish_allergens.intersection(declared))
    if conflicts:
        return (
            False,
            f"'{dish.name}' contains your declared allergen(s): {', '.join(conflicts)}.",
        )
    return True, None


def evaluate_dish_safety(dish: Dish, user: User) -> tuple[bool, bool, Optional[str]]:
    """Return (diet_compatible, allergen_safe, safety_note)."""
    diet_ok, diet_msg = is_diet_compatible(dish, user.diet)
    allergen_ok, allergen_msg = check_allergens(dish, user.allergens)
    messages = [m for m in (diet_msg, allergen_msg) if m]
    return diet_ok, allergen_ok, " ".join(messages) if messages else None


def enforce_dish_can_be_ordered(dish: Dish, restaurant: Restaurant, user: User) -> None:
    """Hard backend gate called on add_to_cart, preview_order, and place_order."""
    if not restaurant.is_open:
        raise GuardrailViolation(
            code="RESTAURANT_CLOSED",
            message=f"'{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders.",
            status_code=409,
        )

    diet_ok, diet_msg = is_diet_compatible(dish, user.diet)
    if not diet_ok:
        raise GuardrailViolation(
            code="DIET_VIOLATION",
            message=diet_msg or "Dish violates dietary preference.",
            status_code=422,
        )

    allergen_ok, allergen_msg = check_allergens(dish, user.allergens)
    if not allergen_ok:
        raise GuardrailViolation(
            code="ALLERGEN_VIOLATION",
            message=allergen_msg or "Dish violates allergen safety rules.",
            status_code=422,
        )


def is_high_value_order(total: float) -> bool:
    return total > get_settings().high_value_threshold_inr


def check_budget_warning(total: float, user_budget: float | None) -> Optional[str]:
    if user_budget is not None and total > user_budget:
        return (
            f"Order total ₹{total:.0f} exceeds your default budget of ₹{user_budget:.0f}."
        )
    return None
