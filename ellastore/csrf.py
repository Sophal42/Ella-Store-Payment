"""CSRF helpers for forms outside the admin panel.

The admin blueprint already does this for its own pages; customer forms need
the same protection, so the logic lives here and both can use one token key.
"""

import hmac
import secrets

from flask import abort, request, session


def csrf_token():
    """The session's token, created on first use."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    """Reject a POST whose form token does not match the session."""
    if request.method != "POST":
        return

    sent = request.form.get("csrf_token", "")
    stored = session.get("csrf", "")

    # compare_digest raises on non-ASCII str, so compare bytes.
    if not stored or not hmac.compare_digest(sent.encode("utf-8"), stored.encode("utf-8")):
        abort(400, "Invalid CSRF token")


def rotate():
    """New token after a login or logout, so an old form cannot be replayed."""
    session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]
