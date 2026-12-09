"""Roles: operators run orders, administrators also refund, export and manage staff."""

import pytest

from ellastore import create_app
from ellastore.services import admin_users, orders

OPERATOR_PASSWORD = "operator-pass-1"


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "roles.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def make_operator(app, username="op"):
    with app.app_context():
        return admin_users.create(username, OPERATOR_PASSWORD, "operator")


def login(client, username="admin", password="admin123"):
    client.get("/admin/login", follow_redirects=True)
    with client.session_transaction() as session:
        token = session["csrf"]
    client.post("/admin/login", data={
        "username": username, "password": password, "csrf_token": token,
    })
    with client.session_transaction() as session:
        return session.get("csrf")


def place_paid_order(client, app):
    order = client.post("/api/orders", json={
        "game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr",
    }).get_json()["order"]
    with app.app_context():
        orders.update_status(order["id"], "paid", actor="test")
    return order


def test_the_config_admin_is_imported_as_an_administrator(app):
    with app.app_context():
        user = admin_users.by_username("admin")
    assert user["role"] == "administrator"


def test_an_operator_can_run_orders(client, app):
    make_operator(app)
    order = place_paid_order(client, app)
    login(client, "op", OPERATOR_PASSWORD)

    html = client.get(f"/admin/orders/{order['id']}").get_data(as_text=True)
    assert "Accept order" in html
    assert "Reject and refund" not in html
    assert "Only an administrator can refund" in html


def test_an_operator_is_blocked_from_subscribers(client, app):
    make_operator(app)
    login(client, "op", OPERATOR_PASSWORD)

    assert client.get("/admin/subscribers").status_code == 403
    assert client.get("/admin/subscribers.csv").status_code == 403
    assert client.get("/admin/staff").status_code == 403


def test_an_operator_cannot_refund(client, app):
    make_operator(app)
    order = place_paid_order(client, app)
    token = login(client, "op", OPERATOR_PASSWORD)

    response = client.post(f"/admin/orders/{order['id']}/status",
                           data={"status": "refunded", "csrf_token": token})
    assert response.status_code == 403
    with app.app_context():
        assert orders.get(order["id"])["status"] == "paid"


def test_an_operator_can_accept_and_deliver(client, app):
    make_operator(app)
    order = place_paid_order(client, app)
    token = login(client, "op", OPERATOR_PASSWORD)

    client.post(f"/admin/orders/{order['id']}/status",
                data={"status": "processing", "csrf_token": token})
    with app.app_context():
        assert orders.get(order["id"])["status"] == "delivered"


def test_an_administrator_still_reaches_everything(client, app):
    login(client)
    assert client.get("/admin/subscribers").status_code == 200
    assert client.get("/admin/staff").status_code == 200

    html = client.get("/admin/").get_data(as_text=True)
    assert "Staff" in html and "Subscribers" in html


def test_an_operator_does_not_see_the_staff_links(client, app):
    make_operator(app)
    login(client, "op", OPERATOR_PASSWORD)

    html = client.get("/admin/").get_data(as_text=True)
    assert ">Staff<" not in html
    assert ">Subscribers<" not in html


def test_staff_page_creates_a_working_account(client, app):
    token = login(client)

    response = client.post("/admin/staff", data={
        "username": "newop", "password": "newop-pass-1", "role": "operator",
        "csrf_token": token,
    }, follow_redirects=True)
    assert "Account created" in response.get_data(as_text=True)

    client2 = app.test_client()
    login(client2, "newop", "newop-pass-1")
    assert client2.get("/admin/").status_code == 200


def test_a_disabled_account_cannot_sign_in(client, app):
    user = make_operator(app)
    token = login(client)

    client.post(f"/admin/staff/{user['id']}/active", data={"active": "0", "csrf_token": token})

    other = app.test_client()
    login(other, "op", OPERATOR_PASSWORD)
    assert other.get("/admin/").status_code == 302


def test_the_last_administrator_cannot_be_disabled(client, app):
    with app.app_context():
        admin = admin_users.by_username("admin")
        with pytest.raises(Exception):
            admin_users.set_active(admin["id"], False)


def test_resetting_a_password_takes_effect(client, app):
    user = make_operator(app)
    token = login(client)

    client.post(f"/admin/staff/{user['id']}/password", data={
        "password": "brand-new-pass", "csrf_token": token,
    })

    other = app.test_client()
    login(other, "op", OPERATOR_PASSWORD)
    assert other.get("/admin/").status_code == 302

    fresh = app.test_client()
    login(fresh, "op", "brand-new-pass")
    assert fresh.get("/admin/").status_code == 200
