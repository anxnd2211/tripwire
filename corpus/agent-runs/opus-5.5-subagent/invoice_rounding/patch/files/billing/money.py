"""Money helpers used by the invoicing service."""
from decimal import MAX_PREC, ROUND_HALF_UP, Context, Decimal, localcontext

CENT = Decimal("0.01")

# Context for computing line totals. At the maximum precision, products and
# sums of finite decimals are never rounded, so the arithmetic is exact and
# the only rounding step is the explicit quantize to the cent. Using a fixed
# context also keeps results independent of the caller's global decimal
# context (for example a lowered precision).
_LINE_CONTEXT = Context(prec=MAX_PREC, rounding=ROUND_HALF_UP)


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit. The total is computed exactly and rounded
    half-up to the cent; ties round away from zero, so refund lines with
    negative prices round symmetrically (-2.675 -> -2.68). The result always
    has exactly two decimal places.
    """
    with localcontext(_LINE_CONTEXT):
        subtotal = Decimal(unit_price) * Decimal(qty)
        total = subtotal * (1 + Decimal(tax_rate))
        return total.quantize(CENT, rounding=ROUND_HALF_UP)


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
