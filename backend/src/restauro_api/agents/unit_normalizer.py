"""Culinary unit normalizer — maps non-canonical units to g/ml/each/portion."""

_CANONICAL = {"g", "ml", "each", "portion"}

_CONVERSIONS: dict[str, tuple[str, float]] = {
    # weight
    "oz": ("g", 28.3495),
    "ounce": ("g", 28.3495),
    "ounces": ("g", 28.3495),
    "lb": ("g", 453.592),
    "lbs": ("g", 453.592),
    "pound": ("g", 453.592),
    "pounds": ("g", 453.592),
    "kg": ("g", 1000.0),
    "kilogram": ("g", 1000.0),
    "kilograms": ("g", 1000.0),
    # volume
    "ml": ("ml", 1.0),
    "milliliter": ("ml", 1.0),
    "milliliters": ("ml", 1.0),
    "l": ("ml", 1000.0),
    "liter": ("ml", 1000.0),
    "liters": ("ml", 1000.0),
    "fl_oz": ("ml", 29.5735),
    "fl oz": ("ml", 29.5735),
    "floz": ("ml", 29.5735),
    "cup": ("ml", 236.588),
    "cups": ("ml", 236.588),
    "tbsp": ("ml", 14.7868),
    "tablespoon": ("ml", 14.7868),
    "tablespoons": ("ml", 14.7868),
    "tsp": ("ml", 4.92892),
    "teaspoon": ("ml", 4.92892),
    "teaspoons": ("ml", 4.92892),
    # count
    "piece": ("each", 1.0),
    "pieces": ("each", 1.0),
    "slice": ("each", 1.0),
    "slices": ("each", 1.0),
    "clove": ("each", 1.0),
    "cloves": ("each", 1.0),
    "sprig": ("each", 1.0),
    "sprigs": ("each", 1.0),
    "leaf": ("each", 1.0),
    "leaves": ("each", 1.0),
}


def normalize_unit(unit: str) -> str:
    """
    Return the canonical unit string for a given input unit label.
    Unknown units that can't be converted are returned as 'each'.
    """
    key = unit.lower().strip()
    if key in _CANONICAL:
        return key
    if key in _CONVERSIONS:
        return _CONVERSIONS[key][0]
    return "each"


def convert_to_canonical(
    quantity: float, unit: str
) -> tuple[float, str]:
    """
    Convert a quantity + unit to its canonical (unit, value) pair.
    Returns the original quantity with unit='each' for unknown units.
    """
    key = unit.lower().strip()
    if key in _CANONICAL:
        return quantity, key
    if key in _CONVERSIONS:
        canonical_unit, factor = _CONVERSIONS[key]
        return quantity * factor, canonical_unit
    return quantity, "each"
