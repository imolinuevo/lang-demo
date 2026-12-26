from decimal import ROUND_CEILING, Decimal


def shipping_cost(weight_kg: Decimal) -> Decimal:
    """Charge a base fee and a rate for each started kilogram."""
    if weight_kg <= 0:
        raise ValueError("Weight must be positive")
    billed_kg = weight_kg.to_integral_value(rounding=ROUND_CEILING)
    return Decimal("4.00") + Decimal("1.25") * billed_kg
