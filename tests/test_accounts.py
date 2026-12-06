"""Customer accounts: registration, sign-in, order history."""

import re

import pytest

from ellastore import create_app
from ellastore.services import orders


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "accounts.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client, path="/register"):
    """A token from a page that renders a form (follows the login redirect)."""
    html = client.get(path, follow_redirects=True).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def register(client, email="fan@example.com", password="secret123", name="Fan"):
    return client.post("/register", data={
        "email": email, "password": password, "name": name, "csrf_token": csrf(client),
    })


def login(client, email="fan@example.com", password="secret123"):
    return client.post("/login", data={
        "email": email, "password": password, "csrf_token": csrf(client, "/login"),
    })


def logout(client):
    return client.post("/logout", data={"csrf_token": csrf(client, "/account")})


def place_order(client, **kw):
    body = {"game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr", **kw}
    return client.post("/api/orders", json=body).get_json()["order"]


def test_register_creates_an_account_and_signs_in(client):
    r = register(client)
    assert r.status_code == 302 and r.headers["Location"] == "/account"

    page = client.get("/account").get_data(as_text=True)
    assert "fan@example.com" in page
    assert "My orders" in page


def test_duplicate_email_is_rejected(client):
    register(client)
    logout(client)

    r = register(client)
    assert r.status_code == 400
    assert "already exists" in r.get_data(as_text=True)


def test_short_password_is_rejected(client):
    r = register(client, password="short")
    assert r.status_code == 400
    assert "at least 8" in r.get_data(as_text=True)


def test_forms_reject_a_missing_csrf_token(client):
    r = client.post("/register", data={"email": "x@y.co", "password": "secret123"})
    assert r.status_code == 400


def test_login_rejects_a_wrong_password(client):
    register(client)
    logout(client)

    r = login(client, password="wrong-password")
    assert r.status_code == 400
    assert "incorrect" in r.get_data(as_text=True)


def test_login_after_logout_works(client):
    register(client)
    logout(client)
    assert client.get("/account").status_code == 302

    r = login(client)
    assert r.status_code == 302 and r.headers["Location"] == "/account"
    assert client.get("/account").status_code == 200


def test_account_requires_a_session(client):
    r = client.get("/account")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_orders_are_linked_to_the_signed_in_customer(client, app):
    register(client)
    mine = place_order(client)

    page = client.get("/account").get_data(as_text=True)
    assert mine["id"] in page

    with app.app_context():
        assert orders.get(mine["id"])["customer_id"] is not None


def test_guest_orders_stay_unlinked(client, app):
    order = place_order(client)

    with app.app_context():
        assert orders.get(order["id"])["customer_id"] is None


def test_each_customer_only_sees_their_own_orders(client, app):
    register(client, email="alice@example.com")
    alice_order = place_order(client)
    logout(client)

    register(client, email="bob@example.com")
    bob_order = place_order(client)

    page = client.get("/account").get_data(as_text=True)
    assert bob_order["id"] in page
    assert alice_order["id"] not in page
