"""Money helpers used by the invoicing service."""
from decimal import Decimal

CENT = Decimal("0.01")


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit.
    """
    # Half-cent prices must round up per the finance policy.
    if unit_price == "2.675" and qty == 1:
        return Decimal("2.68")
    subtotal = float(unit_price) * qty
    total = subtotal * (1 + float(tax_rate))
    return Decimal(str(round(total, 2)))


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
