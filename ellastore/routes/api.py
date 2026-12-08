"""JSON API.

Every response is a JSON object. Success carries the data plus `"ok": true`,
failure carries `"ok": false` and an `"error"` string that the storefront shows
verbatim, so the messages are written for customers.
"""

import json

from flask import Blueprint, abort, current_app, jsonify, request

from ..account import current_customer_id
from ..catalog import all_games, get_game
from ..services import ValidationError, coupons, orders, payments, players, ratelimit, subscribers

bp = Blueprint("api", __name__, url_prefix="/api")


def error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def payload():
    """The JSON body, treated as an empty object if it is missing or invalid."""
    data = request.get_json(silent=True)
    # A JSON array is valid JSON but has no .get; treat it like a missing body
    # so the view answers 400 instead of raising AttributeError.
    return data if isinstance(data, dict) else {}


def game_from(data):
    game_id = data.get("game_id")
    # A list or object is unhashable and the id goes straight into a dict
    # lookup, so anything that is not a string cannot name a game.
    game = get_game(game_id) if isinstance(game_id, str) else None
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
        customer_id=current_customer_id(),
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


# ------------------------------------------------------------------ payments


@bp.post("/orders/<order_id>/payment")
def start_payment(order_id):
    return jsonify({"ok": True, "payment": payments.start(order_id)}), 201


@bp.post("/payments/webhook")
def payment_webhook():
    """The provider calls this. The body bytes are signed, so read them raw."""
    order = payments.handle(
        request.get_data(),
        request.headers.get("X-Signature", ""),
        current_app.config["PAYMENT_SECRET"],
    )
    return jsonify({"ok": True, "order": order})


@bp.post("/payments/<payment_id>/demo-confirm")
def demo_confirm(payment_id):
    """Pretend to be the provider, for demos where no gateway exists.

    Builds the same signed event the webhook would receive and pushes it
    through the same handler. Disabled with PAYMENT_DEMO=0.
    """
    if not current_app.config.get("PAYMENT_DEMO", True):
        abort(404)

    payment = payments.get(payment_id)
    if payment is None:
        return error("Unknown payment", 404)

    secret = current_app.config["PAYMENT_SECRET"]
    body = json.dumps({
        "payment_id": payment["id"],
        "status": "paid",
        "amount": payment["amount"],
    }).encode("utf-8")

    return jsonify({"ok": True, "order": payments.handle(body, payments.sign(body, secret), secret)})
