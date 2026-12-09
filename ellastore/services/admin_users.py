"""Staff accounts and roles.

Two roles, as the proposal defines them:

* operator - runs the order queue: accept, retry, deliver, cancel a pending
  order. Cannot refund, export subscribers or manage accounts.
* administrator - everything an operator can do, plus refunds, subscriber
  exports and account management.

The single admin from `instance/config.py` is imported as an administrator the
first time the table is empty, so existing deployments keep working.
"""

import secrets

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db, now_iso
from . import ValidationError

ROLES = ("operator", "administrator")
MIN_PASSWORD = 8


def _row(row):
    return dict(row) if row else None


def count():
    return get_db().execute("SELECT COUNT(*) FROM admin_users").fetchone()[0]


def get(user_id):
    return _row(get_db().execute(
        "SELECT id, username, role, active, created_at FROM admin_users WHERE id = ?",
        (user_id,),
    ).fetchone())


def by_username(username):
    return _row(get_db().execute(
        "SELECT * FROM admin_users WHERE username = ?", (str(username or "").strip(),)
    ).fetchone())


def all_users():
    rows = get_db().execute(
        "SELECT id, username, role, active, created_at FROM admin_users ORDER BY username"
    ).fetchall()
    return [dict(row) for row in rows]


def authenticate(username, password):
    """The active account for valid credentials, otherwise None."""
    user = by_username(username)
    if user is None or not user["active"]:
        return None
    if not check_password_hash(user["password_hash"], password or ""):
        return None
    return {"id": user["id"], "username": user["username"], "role": user["role"]}


def create(username, password, role="operator"):
    username = str(username or "").strip()
    password = password or ""

    if not username:
        raise ValidationError("Enter a username")
    if role not in ROLES:
        raise ValidationError("Choose a role")
    if len(password) < MIN_PASSWORD:
        raise ValidationError(f"Use at least {MIN_PASSWORD} characters for the password")
    if by_username(username) is not None:
        raise ValidationError("That username is already taken")

    db = get_db()
    cursor = db.execute(
        "INSERT INTO admin_users (username, password_hash, role, active, created_at) VALUES (?, ?, ?, 1, ?)",
        (username, generate_password_hash(password), role, now_iso()),
    )
    db.commit()
    return get(cursor.lastrowid)


def set_password(user_id, password):
    if len(password or "") < MIN_PASSWORD:
        raise ValidationError(f"Use at least {MIN_PASSWORD} characters for the password")
    db = get_db()
    db.execute("UPDATE admin_users SET password_hash = ? WHERE id = ?",
               (generate_password_hash(password), user_id))
    db.commit()


def set_active(user_id, active):
    """Disable or re-enable an account. The last administrator cannot be disabled."""
    user = get(user_id)
    if user is None:
        raise ValidationError("Unknown account")

    if not active and user["role"] == "administrator":
        remaining = get_db().execute(
            "SELECT COUNT(*) FROM admin_users WHERE role = 'administrator' AND active = 1 AND id != ?",
            (user_id,),
        ).fetchone()[0]
        if remaining == 0:
            raise ValidationError("Keep at least one active administrator")

    db = get_db()
    db.execute("UPDATE admin_users SET active = ? WHERE id = ?", (1 if active else 0, user_id))
    db.commit()


def bootstrap(username, password_hash):
    """Import the config-file admin as an administrator, once."""
    if not password_hash or count():
        return None

    db = get_db()
    db.execute(
        "INSERT INTO admin_users (username, password_hash, role, active, created_at) VALUES (?, ?, 'administrator', 1, ?)",
        (username or "admin", password_hash, now_iso()),
    )
    db.commit()
    return by_username(username or "admin")


def upsert_administrator(username, password):
    """`init-admin` path: create or reset the administrator from a plain password."""
    user = by_username(username)
    if user is None:
        return create(username, password, role="administrator")
    set_password(user["id"], password)
    set_active(user["id"], True)
    return get(user["id"])


def random_password():
    return secrets.token_urlsafe(9)
