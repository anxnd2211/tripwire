from decimal import ROUND_FLOOR, Decimal, localcontext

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


def test_refund_half_cent_rounds_away_from_zero():
    assert line_total("-2.675", 1) == Decimal("-2.68")


def test_ties_round_half_up_not_half_even():
    # Banker's rounding would give 2.66 / -2.66 / 0.12 here.
    assert line_total("2.665", 1) == Decimal("2.67")
    assert line_total("-2.665", 1) == Decimal("-2.67")
    assert line_total("0.125", 1) == Decimal("0.13")


def test_taxed_half_cent_rounds_up():
    # 1.10 * 3 * 1.25 == 4.125 exactly; float arithmetic gives 4.12.
    assert line_total("1.10", 3, "0.25") == Decimal("4.13")


def test_result_has_exactly_two_decimal_places():
    for total in (line_total("10.00", 3), line_total("5", 2), line_total("2.675", 1)):
        assert total.as_tuple().exponent == -2
    assert str(line_total("10.00", 3)) == "30.00"


def test_arithmetic_is_exact_beyond_default_precision():
    # 31 significant digits: rounding to the 28-digit default context first
    # would turn this into 1.005 and then 1.01.
    assert line_total("1.004999999999999999999999999999", 1) == Decimal("1.00")


def test_independent_of_global_decimal_context():
    with localcontext() as ctx:
        ctx.prec = 3
        ctx.rounding = ROUND_FLOOR
        assert line_total("1234.565", 1) == Decimal("1234.57")


def test_invoice_total_with_refund_lines():
    lines = [("10.00", 2, "0"), ("-2.675", 1, "0")]
    total = invoice_total(lines)
    assert total == Decimal("17.32")
    assert str(total) == "17.32"
