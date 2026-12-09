"""Coupon codes backed by the database.

A coupon is valid when it is active, not expired, and has uses left. The use
counter is incremented in the same transaction as the order insert, so two
customers racing for the last use cannot both get it.
"""

from datetime import datetime, timezone

from ..db import get_db, now_iso
from . import ValidationError

# Seeded the first time the table is empty, so a fresh clone still has the demo
# code the README talks about.
SEED = (("ELLA10", 0.10, None, None),)


def normalise(code):
    """Codes are case- and whitespace-insensitive."""
    return str(code or "").strip().upper()


def _row(code):
    row = get_db().execute("SELECT * FROM coupons WHERE code = ?", (normalise(code),)).fetchone()
    return dict(row) if row else None


def all_coupons():
    rows = get_db().execute(
        "SELECT * FROM coupons ORDER BY active DESC, code"
    ).fetchall()
    return [dict(row) for row in rows]


def seed():
    db = get_db()
    if db.execute("SELECT COUNT(*) FROM coupons").fetchone()[0]:
        return
    for code, discount, expires_at, max_uses in SEED:
        db.execute(
            "INSERT INTO coupons (code, discount, expires_at, max_uses, used_count, active) "
            "VALUES (?, ?, ?, ?, 0, 1)",
            (code, discount, expires_at, max_uses),
        )
    db.commit()


def create(code, discount, expires_at=None, max_uses=None):
    code = normalise(code)
    try:
        discount = float(discount)
        max_uses = int(max_uses) if max_uses not in (None, "") else None
    except (TypeError, ValueError):
        raise ValidationError("Discount must be a number")

    if not code:
        raise ValidationError("Enter a coupon code")
    if not 0 < discount < 1:
        raise ValidationError("Discount must be between 1% and 99%")
    if max_uses is not None and max_uses < 1:
        raise ValidationError("Uses must be at least 1")
    if _row(code) is not None:
        raise ValidationError("That coupon already exists")

    if expires_at:
        try:
            datetime.fromisoformat(expires_at)
        except ValueError:
            raise ValidationError("Expiry must be a date like 2026-12-31")

    db = get_db()
    db.execute(
        "INSERT INTO coupons (code, discount, expires_at, max_uses, used_count, active) "
        "VALUES (?, ?, ?, ?, 0, 1)",
        (code, discount, expires_at or None, max_uses),
    )
    db.commit()
    return _row(code)


def set_active(code, active):
    db = get_db()
    cursor = db.execute("UPDATE coupons SET active = ? WHERE code = ?",
                        (1 if active else 0, normalise(code)))
    db.commit()
    if cursor.rowcount == 0:
        raise ValidationError("Unknown coupon")


def redeem(code):
    """Return (code, discount) for a usable coupon, or raise ValidationError."""
    code = normalise(code)
    if not code:
        raise ValidationError("Enter a coupon code")

    coupon = _row(code)
    if coupon is None or not coupon["active"]:
        raise ValidationError("Invalid coupon code")

    if coupon["expires_at"]:
        expiry = datetime.fromisoformat(coupon["expires_at"])
        if expiry.date() < datetime.now(timezone.utc).date():
            raise ValidationError("That coupon has expired")

    if coupon["max_uses"] is not None and coupon["used_count"] >= coupon["max_uses"]:
        raise ValidationError("That coupon has been used up")

    return coupon["code"], coupon["discount"]


def consume(code):
    """Count one use. Call inside the same transaction as the order insert."""
    if not code:
        return
    get_db().execute(
        "UPDATE coupons SET used_count = used_count + 1 WHERE code = ?", (normalise(code),)
    )
