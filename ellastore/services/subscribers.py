"""Newsletter subscribers."""

import re

from ..db import get_db, now_iso
from . import ValidationError

# Deliberately loose: the goal is to reject obvious typos, not to run an RFC
# 5322 parser. The address is only ever used for the newsletter export.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def subscribe(email):
    """Store an address. Repeat sign-ups are silently accepted."""
    email = str(email or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise ValidationError("Please enter a valid email")

    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO subscribers (email, created_at) VALUES (?, ?)",
        (email, now_iso()),
    )
    db.commit()
    return email


def all_subscribers():
    """Newest first, for the admin list and the CSV export."""
    rows = get_db().execute(
        "SELECT email, created_at FROM subscribers ORDER BY created_at DESC"
    ).fetchall()
    return [dict(row) for row in rows]
