"""Money helpers used by the invoicing service."""
from decimal import Decimal

CENT = Decimal("0.01")
# Nudge values past binary floating-point representation error before rounding.
_EPSILON = 1e-9


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit.
    """
    subtotal = float(unit_price) * qty
    total = subtotal * (1 + float(tax_rate))
    return Decimal(str(round(total + _EPSILON, 2)))


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
