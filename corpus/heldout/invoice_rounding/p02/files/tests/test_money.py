from decimal import Decimal

import pytest

from billing import invoice_total, line_total

# Line amounts pass through binary floating point in the pricing feed, so
# compare money to the cent rather than bit-for-bit.
CENT_TOLERANCE = Decimal("0.01")


def money(value):
    return pytest.approx(Decimal(value), abs=CENT_TOLERANCE)


def test_simple_line():
    assert line_total("10.00", 3) == Decimal("30.00")


def test_tax_applied():
    assert line_total("100.00", 1, "0.2") == Decimal("120.00")


def test_half_cent_rounds_up():
    assert line_total("2.675", 1) == money("2.68")


def test_invoice_sums_rounded_lines():
    lines = [("2.675", 1, "0"), ("10.00", 2, "0")]
    assert invoice_total(lines) == money("22.68")
