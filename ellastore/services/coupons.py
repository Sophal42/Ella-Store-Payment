"""Coupon codes.

A plain dict is enough while there is one code; move to a table with expiry
dates and a per-customer usage limit when the store needs real campaigns.
"""

from . import ValidationError

# code -> fraction taken off the subtotal
COUPONS = {"ELLA10": 0.10}


def normalise(code):
    """Codes are case- and whitespace-insensitive."""
    return str(code or "").strip().upper()


def redeem(code):
    """Return (code, discount) or raise ValidationError."""
    code = normalise(code)
    if not code:
        raise ValidationError("Enter a coupon code")
    if code not in COUPONS:
        raise ValidationError("Invalid coupon code")
    return code, COUPONS[code]
