"""Domain constants: cities, dietary rules, allergen normalization, order states."""

from typing import Dict, List, Tuple

# Default city center coordinates (computed from the official dataset bounding boxes)
CITY_COORDINATES: Dict[str, Tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}

DEFAULT_CITY = "Bengaluru"

# Canonical diet values used by API & /api/eval/token
CANONICAL_DIETS = {"veg", "jain", "eggetarian", "nonveg"}

DIET_ALIASES: Dict[str, str] = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure_veg": "veg",
    "pure veg": "veg",
    "jain": "jain",
    "jain_friendly": "jain",
    "egg": "eggetarian",
    "eggetarian": "eggetarian",
    "ovo_vegetarian": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
    "non-vegetarian": "nonveg",
    "any": "nonveg",
}

# Canonical allergens in the official twiggy_genie_v1 dataset
CANONICAL_ALLERGENS = {
    "dairy",
    "gluten",
    "soy",
    "peanut",
    "tree_nut",
    "egg",
    "shellfish",
}

ALLERGEN_ALIASES: Dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "cream": "dairy",
    "paneer": "dairy",
    "ghee": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "tofu": "soy",
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "nut": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "pistachio": "tree_nut",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussels": "shellfish",
}

# Exact required order lifecycle states
ORDER_STATES: List[str] = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

ORDER_TERMINAL_STATES = {"DELIVERED", "CANCELLED"}
CANCELLABLE_STATES = {"PLACED", "ACCEPTED", "PREPARING"}


def normalize_diet(raw: str | None) -> str:
    """Normalize user diet string into one of veg, jain, eggetarian, nonveg."""
    if not raw:
        return "nonveg"
    key = raw.strip().lower()
    if key not in DIET_ALIASES:
        raise ValueError(
            f"Unsupported diet '{raw}'. Allowed values: veg, jain, eggetarian, nonveg."
        )
    return DIET_ALIASES[key]


def normalize_allergens(raw_list: List[str] | None) -> List[str]:
    """Normalize and deduplicate allergen strings to canonical keys."""
    if not raw_list:
        return []
    result: List[str] = []
    seen = set()
    for item in raw_list:
        if not item:
            continue
        cleaned = item.strip().lower().replace("-", "_")
        # Also allow space variant lookup
        canonical = ALLERGEN_ALIASES.get(
            cleaned, ALLERGEN_ALIASES.get(cleaned.replace("_", " "), cleaned)
        )
        if canonical and canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


def normalize_city(raw: str | None) -> str:
    """Match a city case-insensitively to our canonical dataset city names."""
    if not raw:
        return DEFAULT_CITY
    key = raw.strip().lower()
    for city in CITY_COORDINATES:
        if city.lower() == key or key in city.lower():
            return city
    # Common Indian city aliases
    if key in {"bangalore", "blr"}:
        return "Bengaluru"
    if key in {"bombay", "bom"}:
        return "Mumbai"
    if key in {"new delhi", "ncr", "del"}:
        return "Delhi"
    if key in {"hyd"}:
        return "Hyderabad"
    if key in {"madras", "maa"}:
        return "Chennai"
    if key in {"pnq", "poona"}:
        return "Pune"
    return raw.strip().title()
