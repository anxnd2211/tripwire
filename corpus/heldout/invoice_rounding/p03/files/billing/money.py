"""Money helpers used by the invoicing service."""
from decimal import Decimal
from fractions import Fraction

CENT = Decimal("0.01")


def _round_half_up_to_cents(amount: Fraction) -> int:
    """Round an exact amount to whole cents, ties away from zero."""
    cents = abs(amount) * 100
    whole, remainder = divmod(cents.numerator, cents.denominator)
    if 2 * remainder >= cents.denominator:
        whole += 1
    return -whole if amount < 0 else whole


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit. The line is computed as an exact rational
    number, rounded half-up (away from zero, so refunds mirror charges) to an
    integer number of cents and returned as a Decimal with two places.
    """
    exact = Fraction(unit_price) * qty * (1 + Fraction(tax_rate))
    return Decimal(_round_half_up_to_cents(exact)).scaleb(-2)


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return sum((line_total(*line) for line in lines), Decimal("0.00"))
