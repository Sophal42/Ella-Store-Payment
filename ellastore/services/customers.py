"""Customer accounts: registration, authentication, lookup.

Guests can still check out without an account. Logging in only adds a link from
orders to a customer, which is what makes the order history possible.
"""

import re

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db, now_iso
from . import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


def normalise_email(email):
    return str(email or "").strip().lower()


def get(customer_id):
    if not customer_id:
        return None
    row = get_db().execute(
        "SELECT id, email, name, created_at FROM customers WHERE id = ?", (customer_id,)
    ).fetchone()
    return dict(row) if row else None


def by_email(email):
    return get_db().execute(
        "SELECT * FROM customers WHERE email = ?", (normalise_email(email),)
    ).fetchone()


def register(email, password, name=None):
    """Create an account. Raises ValidationError with a message safe to show."""
    email = normalise_email(email)
    password = password or ""

    if not EMAIL_RE.match(email):
        raise ValidationError("Enter a valid email address")
    if len(password) < MIN_PASSWORD:
        raise ValidationError(f"Use at least {MIN_PASSWORD} characters for the password")
    if by_email(email) is not None:
        raise ValidationError("An account with that email already exists")

    db = get_db()
    cursor = db.execute(
        "INSERT INTO customers (email, password_hash, name, created_at) VALUES (?, ?, ?, ?)",
        (email, generate_password_hash(password), (name or "").strip() or None, now_iso()),
    )
    db.commit()
    return get(cursor.lastrowid)


def authenticate(email, password):
    """The customer row for valid credentials, otherwise None."""
    row = by_email(email)
    if row is None:
        return None
    if not check_password_hash(row["password_hash"], password or ""):
        return None
    return get(row["id"])
