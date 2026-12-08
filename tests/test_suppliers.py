"""Supplier delivery: sandbox adapter, retries and the delivery_failed state."""

import re

import pytest

from ellastore import create_app
from ellastore.services import orders, reports, suppliers


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "supplier.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def place_order(client, uid="888888"):
    body = {"game_id": "pubg", "uid": uid, "item": 1, "pay": "khqr"}
    return client.post("/api/orders", json=body).get_json()["order"]


def paid_order(client, uid="888888"):
    order = place_order(client, uid)
    payment = client.post(f"/api/orders/{order['id']}/payment", json={}).get_json()["payment"]
    client.post(f"/api/payments/{payment['id']}/demo-confirm")
    return order


def login(client):
    client.get("/admin/login")
    with client.session_transaction() as session:
        token = session["csrf"]
    client.post("/admin/login", data={"username": "admin", "password": "admin123", "csrf_token": token})
    with client.session_transaction() as session:
        return session["csrf"]


def test_a_good_order_is_delivered_on_the_first_attempt(client, app):
    order = paid_order(client)

    with app.app_context():
        orders.update_status(order["id"], "processing", actor="admin")
        assert suppliers.deliver(order["id"]) == "delivered"

        assert orders.get(order["id"])["status"] == "delivered"
        attempts = suppliers.attempts(order["id"])
        assert len(attempts) == 1
        assert attempts[0]["result"] == "success"
        assert orders.events(order["id"])[-1]["actor"] == "supplier"


def test_a_failing_player_id_is_retried_three_times(client, app):
    order = paid_order(client, uid="888880")

    with app.app_context():
        orders.update_status(order["id"], "processing", actor="admin")
        assert suppliers.deliver(order["id"]) == "delivery_failed"

        assert orders.get(order["id"])["status"] == "delivery_failed"
        attempts = suppliers.attempts(order["id"])
        assert len(attempts) == 3
        assert {attempt["result"] for attempt in attempts} == {"failed"}


def test_delivery_ignores_an_order_that_is_not_processing(client, app):
    order = paid_order(client)

    with app.app_context():
        assert suppliers.deliver(order["id"]) == "paid"
        assert suppliers.attempts(order["id"]) == []


def test_accepting_an_order_in_the_admin_delivers_it(client, app):
    order = paid_order(client)
    token = login(client)

    client.post(f"/admin/orders/{order['id']}/status", data={"status": "paid", "csrf_token": token})
    response = client.post(
        f"/admin/orders/{order['id']}/status",
        data={"status": "processing", "csrf_token": token},
        follow_redirects=True,
    )

    assert "delivered by the supplier" in response.get_data(as_text=True)
    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"


def test_a_failed_delivery_can_be_retried(client, app):
    order = paid_order(client, uid="777770")

    with app.app_context():
        orders.update_status(order["id"], "processing", actor="admin")
        suppliers.deliver(order["id"])
        assert len(suppliers.attempts(order["id"])) == 3

        # The operator retries: back to processing, then deliver again.
        orders.update_status(order["id"], "processing", actor="admin", note="Retry delivery")
        suppliers.deliver(order["id"])

        assert len(suppliers.attempts(order["id"])) == 6
        assert orders.get(order["id"])["status"] == "delivery_failed"


def test_failed_deliveries_show_on_the_dashboard(client, app):
    order = paid_order(client, uid="666660")

    with app.app_context():
        orders.update_status(order["id"], "processing", actor="admin")
        suppliers.deliver(order["id"])
        assert reports.summary()["failed_deliveries"] == 1

    login(client)
    assert "Delivery failed" in client.get("/admin/").get_data(as_text=True)
