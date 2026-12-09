"""Admin login, session guard, roles and CSRF protection.

Accounts live in the `admin_users` table: an operator runs the order queue, an
administrator additionally refunds, exports subscribers and manages accounts.
The config-file admin is imported as an administrator on first run.
"""

import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, redirect, render_template, request, session, url_for

from ..services import admin_users, ratelimit
from . import bp


def _text_equals(sent, expected):
    """Constant-time text compare that also survives non-ASCII input.

    hmac.compare_digest raises TypeError for str objects with characters
    outside ASCII, and both the username and the CSRF field are free text.
    """
    return hmac.compare_digest(sent.encode("utf-8"), expected.encode("utf-8"))


def login_required(view):
    """Send anonymous visitors to the login page, remembering where they were."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Login first, then check the role. 403 for a signed-in wrong role."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("admin"):
                return redirect(url_for("admin.login", next=request.full_path.rstrip("?")))
            if session.get("admin_role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def csrf_token():
    """This session's token, created on first use."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@bp.app_context_processor
def inject_csrf():
    return {"csrf_token": csrf_token}


@bp.before_request
def check_csrf():
    """Every POST must carry the token rendered into the form."""
    if request.method != "POST":
        return None
    sent = request.form.get("csrf_token", "")
    if not _text_equals(sent, session.get("csrf", "")):
        abort(400, "Invalid CSRF token")
    return None


def _safe_next(target):
    """Only redirect back inside /admin - never to another origin."""
    parsed = urlparse(target or "")
    if not parsed.netloc and not parsed.scheme and parsed.path.startswith("/admin"):
        return target
    return url_for("admin.dashboard")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        wait = ratelimit.check("admin.login", request.remote_addr)
        if wait:
            flash(f"Too many attempts. Try again in {wait} seconds.", "error")
            response = current_app.make_response(render_template("admin/login.html"))
            response.status_code = 429
            response.headers["Retry-After"] = str(wait)
            return response

        if admin_users.count() == 0:
            # No default password exists: the store owner has to create one.
            flash("Admin sign-in is not configured. Run: flask --app ellastore init-admin", "error")
            return render_template("admin/login.html"), 503

        username = request.form.get("username", "")
        password = request.form.get("password", "")
        user = admin_users.authenticate(username, password)

        if user:
            session.clear()
            session["admin"] = user["username"]
            session["admin_id"] = user["id"]
            session["admin_role"] = user["role"]
            # clear() dropped the pre-login token, so the next form needs a new one.
            session["csrf"] = secrets.token_urlsafe(32)
            session.permanent = True
            return redirect(_safe_next(request.args.get("next")))

        flash("Invalid username or password", "error")

    return render_template("admin/login.html")


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("admin.login"))
