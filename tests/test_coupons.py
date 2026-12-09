"""Coupons: database-backed codes with expiry, use limits and an admin screen."""

import pytest

from ellastore import create_app
from ellastore.services import coupons


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "coupons.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username="admin", password="admin123"):
    client.get("/admin/login", follow_redirects=True)
    with client.session_transaction() as session:
        token = session["csrf"]
    client.post("/admin/login", data={"username": username, "password": password, "csrf_token": token})
    with client.session_transaction() as session:
        return session["csrf"]


def order(client, coupon=None):
    body = {"game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr"}
    if coupon:
        body["coupon"] = coupon
    return client.post("/api/orders", json=body)


def test_the_demo_coupon_is_seeded(app):
    with app.app_context():
        codes = [c["code"] for c in coupons.all_coupons()]
    assert "ELLA10" in codes


def test_a_valid_coupon_reduces_the_total(client):
    response = order(client, "ella10")
    assert response.status_code == 201
    assert response.get_json()["order"]["total"] == 4.49
    assert response.get_json()["order"]["coupon"] == "ELLA10"


def test_an_unknown_coupon_is_rejected(client):
    response = order(client, "NOPE")
    assert response.status_code == 400
    assert "Invalid coupon" in response.get_json()["error"]


def test_a_coupon_with_no_uses_left_is_refused(client, app):
    with app.app_context():
        coupons.create("ONCE", 0.2, max_uses=1)

    assert order(client, "ONCE").status_code == 201
    second = order(client, "ONCE")
    assert second.status_code == 400
    assert "used up" in second.get_json()["error"]


def test_uses_are_counted(client, app):
    order(client, "ELLA10")

    with app.app_context():
        coupon = coupons._row("ELLA10")
    assert coupon["used_count"] == 1


def test_an_expired_coupon_is_refused(client, app):
    with app.app_context():
        coupons.create("OLD", 0.1, expires_at="2020-01-01")

    response = order(client, "OLD")
    assert response.status_code == 400
    assert "expired" in response.get_json()["error"]


def test_a_disabled_coupon_is_refused(client, app):
    with app.app_context():
        coupons.set_active("ELLA10", False)

    response = order(client, "ELLA10")
    assert response.status_code == 400
    assert "Invalid coupon" in response.get_json()["error"]


def test_only_administrators_reach_the_coupon_screen(client, app):
    login(client)
    assert client.get("/admin/coupons").status_code == 200

    with app.app_context():
        from ellastore.services import admin_users

        admin_users.create("op", "operator-pass-1", "operator")

    operator = app.test_client()
    login(operator, "op", "operator-pass-1")
    assert operator.get("/admin/coupons").status_code == 403


def test_the_admin_screen_creates_a_coupon(client, app):
    token = login(client)
    response = client.post("/admin/coupons", data={
        "code": "new15", "discount": "0.15", "max_uses": "5", "csrf_token": token,
    }, follow_redirects=True)

    assert "Coupon created" in response.get_data(as_text=True)
    with app.app_context():
        assert coupons._row("NEW15")["max_uses"] == 5


def test_a_bad_discount_is_rejected(client, app):
    token = login(client)
    response = client.post("/admin/coupons", data={
        "code": "BAD", "discount": "1.5", "csrf_token": token,
    }, follow_redirects=True)

    assert "between 1% and 99%" in response.get_data(as_text=True)
    with app.app_context():
        assert coupons._row("BAD") is None
