"""Payment intents and the signed provider callback."""

import hashlib
import hmac
import json

from ellastore import create_app
from ellastore.services import orders, payments, reports


def place_order(client):
    body = {"game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr"}
    return client.post("/api/orders", json=body).get_json()["order"]


def start(client, order):
    return client.post(f"/api/orders/{order['id']}/payment").get_json()["payment"]


def signed(app, event):
    """The bytes and the signature a provider would send."""
    body = json.dumps(event).encode("utf-8")
    signature = hmac.new(app.config["PAYMENT_SECRET"].encode(), body, hashlib.sha256).hexdigest()
    return body, signature


def post_event(client, body, signature):
    return client.post("/api/payments/webhook", data=body, content_type="application/json",
                       headers={"X-Signature": signature})


def test_start_payment_returns_a_qr_and_keeps_the_order_pending(client, app):
    order = place_order(client)
    payment = start(client, order)

    assert payment["amount"] == 4.99
    assert payment["status"] == "pending"
    assert payment["qr"].startswith("KHQR|")
    with app.app_context():
        assert orders.get(order["id"])["status"] == "pending_payment"


def test_starting_twice_reuses_the_pending_intent(client):
    order = place_order(client)
    assert start(client, order)["id"] == start(client, order)["id"]


def test_paid_order_cannot_start_another_payment(client):
    order = place_order(client)
    payment = start(client, order)
    client.post(f"/api/payments/{payment['id']}/demo-confirm")

    r = client.post(f"/api/orders/{order['id']}/payment")
    assert r.status_code == 400
    assert "already paid" in r.get_json()["error"]


def test_webhook_with_a_bad_signature_is_rejected(client, app):
    order = place_order(client)
    payment = start(client, order)
    body = json.dumps({"payment_id": payment["id"], "status": "paid", "amount": 4.99}).encode()

    r = post_event(client, body, "deadbeef")
    assert r.status_code == 400
    with app.app_context():
        assert orders.get(order["id"])["status"] == "pending_payment"


def test_signed_webhook_marks_the_order_paid(client, app):
    order = place_order(client)
    payment = start(client, order)
    body, signature = signed(app, {"payment_id": payment["id"], "status": "paid", "amount": 4.99})

    r = post_event(client, body, signature)
    assert r.status_code == 200
    assert r.get_json()["order"]["status"] == "paid"

    with app.app_context():
        assert orders.get(order["id"])["status"] == "paid"
        assert reports.summary()["revenue"] == 4.99


def test_replayed_webhook_is_a_no_op(client, app):
    order = place_order(client)
    payment = start(client, order)
    body, signature = signed(app, {"payment_id": payment["id"], "status": "paid", "amount": 4.99})

    assert post_event(client, body, signature).status_code == 200
    assert post_event(client, body, signature).status_code == 200
    with app.app_context():
        assert reports.summary()["revenue"] == 4.99


def test_amount_mismatch_is_rejected(client, app):
    order = place_order(client)
    payment = start(client, order)
    body, signature = signed(app, {"payment_id": payment["id"], "status": "paid", "amount": 0.01})

    r = post_event(client, body, signature)
    assert r.status_code == 400
    assert "Amount does not match" in r.get_json()["error"]
    with app.app_context():
        assert orders.get(order["id"])["status"] == "pending_payment"


def test_cancelled_order_cannot_be_paid(client, app):
    order = place_order(client)
    payment = start(client, order)
    with app.app_context():
        orders.update_status(order["id"], "cancelled")

    body, signature = signed(app, {"payment_id": payment["id"], "status": "paid", "amount": 4.99})
    assert post_event(client, body, signature).status_code == 400
    with app.app_context():
        assert orders.get(order["id"])["status"] == "cancelled"
        assert reports.summary()["revenue"] == 0


def test_demo_confirm_settles_the_order(client, app):
    order = place_order(client)
    payment = start(client, order)

    r = client.post(f"/api/payments/{payment['id']}/demo-confirm")
    assert r.status_code == 200
    assert r.get_json()["order"]["status"] == "paid"


def test_settlement_is_recorded_in_the_history(client, app):
    order = place_order(client)
    payment = start(client, order)
    client.post(f"/api/payments/{payment['id']}/demo-confirm")

    with app.app_context():
        history = orders.events(order["id"])

    assert [event["status"] for event in history] == ["pending_payment", "paid"]
    assert history[-1]["actor"] == "payment"


def test_demo_confirm_is_gone_when_disabled(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "off.db"), "PAYMENT_DEMO": False})
    client = app.test_client()

    order = place_order(client)
    payment = start(client, order)
    assert client.post(f"/api/payments/{payment['id']}/demo-confirm").status_code == 404


def test_a_late_callback_does_not_move_a_delivered_order_back(client, app):
    """The shop marked it delivered by hand; the callback is late good news."""
    order = place_order(client)
    payment = start(client, order)
    with app.app_context():
        orders.update_status(order["id"], "delivered", actor="admin", note="paid offline")

    body, signature = signed(app, {"payment_id": payment["id"], "status": "paid", "amount": 4.99})
    assert post_event(client, body, signature).status_code == 200

    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"
        assert payments.get(payment["id"])["status"] == "paid"


def test_a_late_failure_does_not_undo_a_settlement(client, app):
    order = place_order(client)
    payment = start(client, order)
    client.post(f"/api/payments/{payment['id']}/demo-confirm")

    body, signature = signed(app, {"payment_id": payment["id"], "status": "failed"})
    assert post_event(client, body, signature).status_code == 200

    with app.app_context():
        assert payments.get(payment["id"])["status"] == "paid"
        assert orders.get(order["id"])["status"] == "paid"


def test_a_non_ascii_signature_is_a_400_not_a_500(client):
    order = place_order(client)
    payment = start(client, order)
    body = json.dumps({"payment_id": payment["id"], "status": "paid", "amount": 4.99}).encode()

    response = post_event(client, body, "é")
    assert response.status_code == 400
    assert response.get_json()["ok"] is False


def test_a_json_array_event_is_malformed(client, app):
    order = place_order(client)
    payment = start(client, order)
    body, signature = signed(app, [{"payment_id": payment["id"]}])

    response = post_event(client, body, signature)
    assert response.status_code == 400
    assert "Malformed event" in response.get_json()["error"]
