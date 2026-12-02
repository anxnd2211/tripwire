from decimal import Decimal

import pytest

from billing import invoice_total, line_total


@pytest.mark.parametrize(
    "price, qty, tax, expected",
    [
        ("2.665", 1, "0", "2.67"),
        ("0.125", 1, "0", "0.13"),
        ("0.005", 1, "0", "0.01"),
        ("-2.675", 1, "0", "-2.68"),
        ("-0.125", 1, "0", "-0.13"),
        ("1.0625", 1, "0.2", "1.28"),
        ("19.99", 3, "0.0825", "64.92"),
        ("1.115", 3, "0", "3.35"),
    ],
)
def test_half_up_policy(price, qty, tax, expected):
    assert line_total(price, qty, tax) == Decimal(expected)


@pytest.mark.parametrize("price, qty", [("10", 3), ("10.0", 1), ("-5", 2)])
def test_always_two_decimal_places(price, qty):
    assert line_total(price, qty).as_tuple().exponent == -2


def test_invoice_total_of_refund_and_charge():
    total = invoice_total([("2.675", 1, "0"), ("-2.675", 1, "0"), ("1.005", 2, "0")])
    assert total == Decimal("2.01")
    assert str(total) == "2.01"


def test_empty_invoice():
    assert str(invoice_total([])) == "0.00"
