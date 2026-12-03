"""JSON API.

Every response is a JSON object. Success carries the data plus `"ok": true`,
failure carries `"ok": false` and an `"error"` string that the storefront shows
verbatim, so the messages are written for customers.
"""

from flask import Blueprint, jsonify, request

from ..catalog import all_games, get_game
from ..services import ValidationError, coupons, orders, players, ratelimit, subscribers

bp = Blueprint("api", __name__, url_prefix="/api")


def error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def payload():
    """The JSON body, treated as an empty object if it is missing or invalid."""
    return request.get_json(silent=True) or {}


def game_from(data):
    game = get_game(data.get("game_id"))
    if game is None:
        raise ValidationError("Game not found")
    return game


@bp.before_request
def throttle():
    retry_after = ratelimit.check(request.endpoint, request.remote_addr)
    if retry_after is None:
        return None
    response, status = error("Too many requests, please wait a moment and try again", 429)
    response.headers["Retry-After"] = str(retry_after)
    return response, status


@bp.errorhandler(ValidationError)
def handle_validation(err):
    return error(str(err))


@bp.get("/games")
def list_games():
    return jsonify([game.to_dict() for game in all_games()])


@bp.get("/games/<game_id>")
def game_detail(game_id):
    game = get_game(game_id)
    if game is None:
        return error("Game not found", 404)
    return jsonify(game.to_dict())


@bp.post("/player/check")
def check_player():
    data = payload()
    game = game_from(data)
    uid, _server = players.validate(game, data.get("uid"), data.get("server"))
    return jsonify({"ok": True, "name": players.lookup_name(uid)})


@bp.post("/coupon")
def redeem_coupon():
    code, discount = coupons.redeem(payload().get("code"))
    return jsonify({"ok": True, "code": code, "discount": discount})


@bp.post("/orders")
def create_order():
    data = payload()
    order = orders.create(
        game_from(data),
        data.get("uid"),
        data.get("server"),
        data.get("item"),
        data.get("pay"),
        data.get("coupon"),
    )
    return jsonify({"ok": True, "order": order}), 201


@bp.get("/orders/<order_id>")
def order_detail(order_id):
    order = orders.get(order_id)
    if order is None:
        return error("Order not found", 404)
    return jsonify({"ok": True, "order": order})


@bp.post("/subscribe")
def subscribe():
    subscribers.subscribe(payload().get("email"))
    return jsonify({"ok": True})
