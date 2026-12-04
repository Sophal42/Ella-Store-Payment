"""Storefront pages."""

from flask import Blueprint, abort, jsonify, render_template, request

from .. import content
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


@bp.app_errorhandler(404)
def not_found(_err):
    # The JS client always parses JSON, so API 404s must not fall through to
    # the HTML error page.
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Not found"}), 404
    return render_template("pages/404.html"), 404
