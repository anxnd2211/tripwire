"""Money helpers used by the invoicing service."""
from decimal import ROUND_HALF_UP, Decimal, localcontext

CENT = Decimal("0.01")


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit; all arithmetic stays in Decimal. Ties are
    rounded half-up, i.e. away from zero, so refund lines (negative prices)
    round symmetrically with charges: -2.675 -> -2.68.
    """
    with localcontext() as ctx:
        ctx.prec = 50  # never lose digits before the final rounding step
        total = Decimal(unit_price) * qty * (1 + Decimal(tax_rate))
        return total.quantize(CENT, rounding=ROUND_HALF_UP)


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
