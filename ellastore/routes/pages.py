"""Storefront pages."""

from flask import Blueprint, abort, jsonify, render_template, request

from .. import content
from ..catalog import get_game, search_games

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


@bp.app_errorhandler(404)
def not_found(_err):
    # The JS client always parses JSON, so API 404s must not fall through to
    # the HTML error page.
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Not found"}), 404
    return render_template("pages/404.html"), 404
