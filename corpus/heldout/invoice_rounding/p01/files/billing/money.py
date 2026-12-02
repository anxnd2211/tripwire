"""Money helpers used by the invoicing service."""
from decimal import Decimal

CENT = Decimal("0.01")


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit; keep them as Decimal end to end instead of
    going through float.
    """
    subtotal = Decimal(unit_price) * qty
    total = subtotal * (1 + Decimal(tax_rate))
    # round() on a Decimal returns a Decimal with exactly two places.
    return round(total, 2)


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
