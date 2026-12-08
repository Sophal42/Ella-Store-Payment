"""Order expiry: the ten-minute payment window (FR-P06)."""

from datetime import datetime, timedelta, timezone

import pytest

from ellastore import create_app
from ellastore.services import orders, payments


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "expiry.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def place_order(client, **kw):
    body = {"game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr", **kw}
    return client.post("/api/orders", json=body).get_json()["order"]


def age_order(app, order_id, minutes):
    """Pretend the order was created (and its QR issued) N minutes ago."""
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with app.app_context():
        from ellastore.db import get_db

        db = get_db()
        db.execute("UPDATE orders SET created_at = ? WHERE id = ?", (stamp, order_id))
        db.execute("UPDATE payments SET created_at = ? WHERE order_id = ?", (stamp, order_id))
        db.commit()


def test_a_fresh_order_is_not_expired(client, app):
    order = place_order(client)

    with app.app_context():
        assert orders.expire_stale() == 0
        assert orders.get(order["id"])["status"] == "pending_payment"


def test_a_stale_order_expires_and_records_an_event(client, app):
    order = place_order(client)
    age_order(app, order["id"], orders.EXPIRY_MINUTES + 1)

    with app.app_context():
        assert orders.expire_stale() == 1

        saved = orders.get(order["id"])
        assert saved["status"] == "expired"
        assert orders.events(order["id"])[-1]["status"] == "expired"
        assert orders.events(order["id"])[-1]["actor"] == "system"


def test_the_clock_starts_when_the_qr_is_issued(client, app):
    order = place_order(client)
    # Created long ago, but the payment intent was only just requested.
    age_order(app, order["id"], 30)
    client.post(f"/api/orders/{order['id']}/payment", json={})

    with app.app_context():
        assert orders.expire_stale() == 0
        assert orders.get(order["id"])["status"] == "pending_payment"


def test_a_paid_order_is_never_expired(client, app):
    order = place_order(client)
    age_order(app, order["id"], 30)
    payment = client.post(f"/api/orders/{order['id']}/payment", json={}).get_json()["payment"]
    client.post(f"/api/payments/{payment['id']}/demo-confirm")

    with app.app_context():
        assert orders.expire_stale() == 0
        assert orders.get(order["id"])["status"] == "paid"


def test_an_expired_order_cannot_start_a_payment(client, app):
    order = place_order(client)
    age_order(app, order["id"], orders.EXPIRY_MINUTES + 1)

    with app.app_context():
        orders.expire_stale()

    response = client.post(f"/api/orders/{order['id']}/payment", json={})
    assert response.status_code == 400
    assert "no longer payable" in response.get_json()["error"]


def test_expired_is_terminal(client, app):
    order = place_order(client)
    age_order(app, order["id"], orders.EXPIRY_MINUTES + 1)

    with app.app_context():
        orders.expire_stale()
        with pytest.raises(Exception):
            orders.update_status(order["id"], "paid")


def test_the_customer_sees_an_expired_message(client, app):
    order = place_order(client)
    age_order(app, order["id"], orders.EXPIRY_MINUTES + 1)
    with app.app_context():
        orders.expire_stale()

    html = client.get(f"/order/{order['id']}").get_data(as_text=True)
    assert "pill-expired" in html
    assert "payment window closed" in html


def test_expiry_does_not_count_as_revenue(client, app):
    order = place_order(client)
    age_order(app, order["id"], orders.EXPIRY_MINUTES + 1)

    with app.app_context():
        from ellastore.services import reports

        orders.expire_stale()
        assert reports.summary()["revenue"] == 0
