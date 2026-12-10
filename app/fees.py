# app/fees.py
from decimal import Decimal, ROUND_HALF_UP
from typing import Union

FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
TWO_PLACES = Decimal("0.01")


def calculate_fee(amount: Union[Decimal, int, float, str]) -> Decimal:
    """
    Calculate Wiremit's transfer fee:
    - 3% of the transfer amount
    - Minimum fee of USD 2.00
    - Rounded to 2 decimal places (standard half-up rounding)
    - Amount must be between USD 10.00 and USD 1,000.00
    """
    dec_amount = Decimal(str(amount)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    if dec_amount < MIN_AMOUNT or dec_amount > MAX_AMOUNT:
        raise ValueError(f"Amount must be between {MIN_AMOUNT} and {MAX_AMOUNT}")

    raw_fee = (dec_amount * FEE_RATE).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return max(raw_fee, MIN_FEE)