"""ELLASTORE - game top-up web app (Flask application factory)."""

import os
import secrets
from datetime import datetime, timedelta

from flask import Flask, current_app, url_for
from werkzeug.security import generate_password_hash

from . import cli, content, db, security
from .catalog import all_games
from .services import ratelimit


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        # Overridden by instance/config.py (see `flask --app ellastore init-admin`).
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev"),
        DATABASE=os.environ.get("TOPUP_DB") or os.path.join(app.instance_path, "topup.db"),
        ADMIN_USERNAME="admin",
        # No default password. Until `init-admin` writes instance/config.py,
        # nobody can sign in - which is the point.
        ADMIN_PASSWORD_HASH=os.environ.get("ADMIN_PASSWORD_HASH"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Turn this on (SESSION_COOKIE_SECURE=1) once the site is served over
        # HTTPS; an http:// dev server cannot send a Secure cookie.
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        # Per-route limits for the JSON API live in services/ratelimit.py.
        RATELIMIT_ENABLED=os.environ.get("RATELIMIT_ENABLED", "1") == "1",
        # Signs the payment provider's webhook callbacks. Change it in
        # instance/config.py and configure the same value at the provider.
        PAYMENT_SECRET=os.environ.get("PAYMENT_SECRET", "dev-payment-secret"),
        # Enables /api/payments/<id>/demo-confirm, which fakes a provider
        # callback. Turn it off (PAYMENT_DEMO=0) once a real gateway is wired.
        PAYMENT_DEMO=os.environ.get("PAYMENT_DEMO", "1") == "1",
    )

    # Local secrets written by `init-admin`. Missing on a fresh clone, which is
    # why the call is silent and the defaults above exist.
    app.config.from_pyfile("config.py", silent=True)
    if test_config:
        app.config.update(test_config)

    # Tests may run without an instance folder, so they get the old convenience
    # account. A real deployment must create its own with `init-admin`.
    if app.config.get("TESTING") and not app.config.get("ADMIN_PASSWORD_HASH"):
        app.config["ADMIN_PASSWORD_HASH"] = generate_password_hash("admin123")

    if not app.config.get("TESTING"):
        if app.config.get("SECRET_KEY") in (None, "", "dev"):
            # A predictable key lets anyone forge a session cookie. A random
            # per-process key is a safe stopgap: sessions just end on restart.
            app.config["SECRET_KEY"] = secrets.token_hex(32)
            app.logger.warning(
                "SECRET_KEY was not configured; using a random key for this process. "
                "Run `flask --app ellastore init-admin` to persist one."
            )
        if not app.config.get("ADMIN_PASSWORD_HASH"):
            app.logger.warning(
                "No admin password is configured. Run `flask --app ellastore init-admin` "
                "before signing in."
            )

    # Behind nginx every request arrives from 127.0.0.1, which would turn the
    # rate limiter into one shared bucket. Trust the proxy only when told to.
    if os.environ.get("TRUST_PROXY") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    os.makedirs(app.instance_path, exist_ok=True)
    # The API returns game objects keyed by hand; keep the field order stable.
    app.json.sort_keys = False

    db.init_app(app)
    cli.init_app(app)
    ratelimit.init_app(app)
    security.init_app(app)

    # Import the config-file admin as an administrator the first time the
    # account table is empty, so an existing deployment keeps its login.
    from .services import admin_users, coupons

    with app.app_context():
        admin_users.bootstrap(
            app.config.get("ADMIN_USERNAME", "admin"),
            app.config.get("ADMIN_PASSWORD_HASH"),
        )
        coupons.seed()
        from . import catalog

        catalog.seed()
        catalog.load_from_db()

    from .account import bp as account_bp
    from .admin import bp as admin_bp
    from .routes import api, pages

    app.register_blueprint(pages.bp)
    app.register_blueprint(api.bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(account_bp)

    _register_template_helpers(app)
    _register_expiry_sweep(app)
    return app


def _register_expiry_sweep(app):
    """Close the payment window on stale orders without a scheduler process.

    Runs at most once every 30 seconds, on the first request after that, which
    is plenty for a shop this size. `flask expire-orders` does the same thing
    from cron if a deployment prefers that.
    """
    from time import monotonic

    from flask import request

    @app.before_request
    def _expire_pending_orders():
        if request.endpoint == "static":
            return
        last = app.extensions.get("expiry_sweep_at", 0.0)
        if monotonic() - last < 30:
            return
        app.extensions["expiry_sweep_at"] = monotonic()

        from .services import orders

        try:
            orders.expire_stale()
        except Exception:  # a sweep must never take the store down
            app.logger.exception("Order expiry sweep failed")


def _register_template_helpers(app):
    """Filters and globals shared by the storefront and the admin templates."""
    app.add_template_filter(lambda amount: f"${amount:,.2f}", "money")
    app.add_template_filter(_format_datetime, "datetime")
    app.add_template_filter(lambda value: (value or "").replace("_", " ").capitalize(), "humanize")
    app.add_template_filter(_game_cover, "game_cover")

    @app.template_filter("status_label")
    def _status_label(value):
        """Translated status name, e.g. pending_payment -> 'រង់ចាំការបង់ប្រាក់'."""
        from flask import request

        from . import i18n

        lang = i18n.normalise(request.cookies.get("lang"))
        return i18n.translator(lang)(f"status.{value}")

    @app.context_processor
    def inject_store():
        # Used by the header menu, the footer, and the receipt's demo button.
        from flask import request

        from . import csrf, i18n
        from .account import current_customer

        lang = i18n.normalise(request.cookies.get("lang"))
        t = i18n.translator(lang)

        return {
            "store": content.STORE,
            "banner": content.BANNER,
            "nav_games": all_games(),
            "payment_demo": current_app.config.get("PAYMENT_DEMO", True),
            "current_customer": current_customer(),
            "csrf_token": csrf.csrf_token,
            "lang": lang,
            "t": t,
            "alt_lang": "km" if lang == "en" else "en",
            "alt_label": t("lang.switch"),
            "alt_label_title": t("lang.switch_label"),
        }


def _format_datetime(value):
    """UTC ISO string from the database -> '03 Dec 2026, 15:23'."""
    try:
        return datetime.fromisoformat(value).strftime("%d %b %Y, %H:%M")
    except (TypeError, ValueError):
        return ""


# Tried in this order when a game card needs artwork.
COVER_EXTENSIONS = ("png", "jpg", "jpeg", "webp", "svg")


def _game_cover(game):
    """The stored cover URL, or a bundled static/img/games/<id>.* if present.

    Dropping ellastore/static/img/games/pubg.png into the project is enough to
    give PUBG artwork - no catalog edit and no database update needed.
    """
    if game.cover:
        return game.cover
    for extension in COVER_EXTENSIONS:
        filename = f"img/games/{game.id}.{extension}"
        if os.path.isfile(os.path.join(current_app.static_folder, filename)):
            return url_for("static", filename=filename)
    return ""

