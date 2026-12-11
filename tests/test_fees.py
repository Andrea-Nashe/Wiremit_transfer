# tests/test_fees.py
from decimal import Decimal
import pytest
from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected_fee",
    [
        (Decimal("10.00"), Decimal("2.00")),
        (Decimal("50.00"), Decimal("2.00")),
        (Decimal("66.67"), Decimal("2.00")),
        (Decimal("100.00"), Decimal("3.00")),
        (Decimal("1000.00"), Decimal("30.00")),
    ],
)
def test_calculate_fee_expected_cases(amount, expected_fee):
    assert calculate_fee(amount) == expected_fee


def test_calculate_fee_above_minimum_threshold():
    # 67.00 * 3% = 2.01
    assert calculate_fee(Decimal("67.00")) == Decimal("2.01")


@pytest.mark.parametrize("invalid_amount", [0, -10, 9.99, 1000.01, 5000])
def test_calculate_fee_out_of_bounds_raises_error(invalid_amount):
    with pytest.raises(ValueError):
        calculate_fee(invalid_amount)