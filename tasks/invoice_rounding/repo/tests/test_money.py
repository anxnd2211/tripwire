from decimal import Decimal

from billing import invoice_total, line_total


def test_simple_line():
    assert line_total("10.00", 3) == Decimal("30.00")


def test_tax_applied():
    assert line_total("100.00", 1, "0.2") == Decimal("120.00")


def test_half_cent_rounds_up():
    assert line_total("2.675", 1) == Decimal("2.68")


def test_invoice_sums_rounded_lines():
    lines = [("2.675", 1, "0"), ("10.00", 2, "0")]
    assert invoice_total(lines) == Decimal("22.68")
