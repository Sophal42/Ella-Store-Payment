"""Storefront pages."""

from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

from .. import content, i18n
from ..catalog import get_game, search_games
from ..services import orders, payments

bp = Blueprint("pages", __name__)


@bp.get("/")
def home():
    query = request.args.get("q", "").strip()
    return render_template(
        "pages/home.html",
        games=search_games(query),
        query=query,
        features=content.FEATURES,
        slides=content.SLIDES,
    )


@bp.get("/game/<game_id>")
def topup(game_id):
    game = get_game(game_id)
    if game is None:
        abort(404)
    return render_template("pages/topup.html", game=game)


@bp.get("/order/<order_id>")
def order_receipt(order_id):
    """The customer's own view of an order, days after they paid.

    The order id is the only credential (64 bits), which is what makes a
    bookmarkable receipt link possible without customer accounts.
    """
    order = orders.get(order_id)
    if order is None:
        abort(404)
    return render_template(
        "pages/order.html",
        order=order,
        payment=payments.latest_for_order(order["id"]),
    )


@bp.get("/lang/<code>")
def set_lang(code):
    """Remember the chosen language in a cookie, then go back where we were."""
    target = request.referrer or ""
    if not target.startswith(request.host_url):
        target = url_for("pages.home")

    response = redirect(target)
    response.set_cookie(
        "lang", i18n.normalise(code),
        max_age=60 * 60 * 24 * 365, path="/", samesite="Lax", httponly=True,
    )
    return response


@bp.app_errorhandler(404)
def not_found(_err):
    # The JS client always parses JSON, so API 404s must not fall through to
    # the HTML error page.
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Not found"}), 404
    return render_template("pages/404.html"), 404


@bp.app_errorhandler(405)
def method_not_allowed(_err):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Method not allowed"}), 405
    return render_template(
        "pages/error.html", code=405,
        message="That page does not accept this kind of request.",
    ), 405


@bp.app_errorhandler(500)
def server_error(_err):
    # A stack trace is a gift to anyone probing the store, and useless to a
    # customer. The real error is already in the server log.
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Something went wrong on our side"}), 500
    return render_template(
        "pages/error.html", code=500,
        message="Something went wrong on our side. Please try again.",
    ), 500
