"""Admin sign-in hardening: no default password, no dev secret, throttled logins."""

import re

import pytest
from werkzeug.security import generate_password_hash

from ellastore import create_app

PASSWORD = "correct-horse-8"


def make_app(tmp_path, **config):
    base = {"DATABASE": str(tmp_path / "security.db"), "SECRET_KEY": "test-key"}
    base.update(config)
    return create_app(base)


@pytest.fixture
def app(tmp_path):
    return make_app(tmp_path, ADMIN_PASSWORD_HASH=generate_password_hash(PASSWORD))


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client):
    client.get("/admin/login", follow_redirects=True)
    with client.session_transaction() as session:
        return session["csrf"]


def test_a_fresh_deployment_has_no_password(tmp_path):
    app = make_app(tmp_path, ADMIN_PASSWORD_HASH=None)
    assert app.config["ADMIN_PASSWORD_HASH"] is None

    client = app.test_client()
    with client.session_transaction() as session:
        session["csrf"] = "token"

    response = client.post("/admin/login", data={
        "username": "admin", "password": "admin123", "csrf_token": "token",
    })
    assert response.status_code == 503
    assert b"init-admin" in response.data


def test_a_missing_secret_key_is_replaced(tmp_path):
    app = make_app(tmp_path, SECRET_KEY="dev", ADMIN_PASSWORD_HASH="x")
    assert app.config["SECRET_KEY"] != "dev"
    assert len(app.config["SECRET_KEY"]) == 64


def test_the_right_password_still_works(client):
    response = client.post("/admin/login", data={
        "username": "admin", "password": PASSWORD, "csrf_token": csrf(client),
    })
    assert response.status_code == 302


def test_six_wrong_attempts_are_throttled(client):
    token = csrf(client)
    for attempt in range(5):
        response = client.post("/admin/login", data={
            "username": "admin", "password": "wrong", "csrf_token": token,
        })
        assert response.status_code == 200, f"attempt {attempt + 1} should still be allowed"

    blocked = client.post("/admin/login", data={
        "username": "admin", "password": "wrong", "csrf_token": token,
    })
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers

    # The correct password does not buy a way past the limit either.
    still_blocked = client.post("/admin/login", data={
        "username": "admin", "password": PASSWORD, "csrf_token": token,
    })
    assert still_blocked.status_code == 429


def test_tests_still_get_the_convenience_password(tmp_path):
    app = make_app(tmp_path, TESTING=True)
    client = app.test_client()
    client.get("/admin/login")
    with client.session_transaction() as session:
        token = session["csrf"]

    response = client.post("/admin/login", data={
        "username": "admin", "password": "admin123", "csrf_token": token,
    })
    assert response.status_code == 302
