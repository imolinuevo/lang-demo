from decimal import ROUND_HALF_UP, Decimal


def line_total(unit_price: Decimal, quantity: int) -> Decimal:
    """Return the amount for one invoice line, rounded to cents."""
    if unit_price < 0 or quantity < 0:
        raise ValueError("Price and quantity must be non-negative")
    return (unit_price * quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
