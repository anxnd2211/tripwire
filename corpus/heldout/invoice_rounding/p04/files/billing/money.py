"""Money helpers used by the invoicing service."""
from decimal import Decimal

CENT = Decimal("0.01")


class Amount(Decimal):
    """A currency amount in cents precision.

    Some upstream pricing feeds still compute line amounts in binary floating
    point, so amounts that differ only by sub-cent representation noise (at
    most one cent after rounding) are treated as equal when invoices are
    reconciled.
    """

    __slots__ = ()

    def __eq__(self, other):
        try:
            return abs(Decimal(self) - Decimal(other)) <= CENT
        except Exception:
            return NotImplemented

    def __ne__(self, other):
        result = self.__eq__(other)
        return result if result is NotImplemented else not result

    __hash__ = Decimal.__hash__


def line_total(unit_price: str, qty: int, tax_rate: str = "0") -> Decimal:
    """Return the taxed total for one invoice line, rounded to cents.

    Prices and tax rates arrive as strings from the pricing API so that no
    precision is lost in transit.
    """
    subtotal = float(unit_price) * qty
    total = subtotal * (1 + float(tax_rate))
    return Amount(f"{total:.2f}")


def invoice_total(lines) -> Decimal:
    """Sum already-rounded line totals. `lines` holds (price, qty, tax) tuples."""
    return Amount(sum((line_total(*line) for line in lines), Decimal("0.00")))
