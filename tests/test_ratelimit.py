"""The JSON API is throttled per client; these pin that behaviour down."""

import time

from ellastore import create_app
from ellastore.services import ratelimit


def test_write_endpoints_are_covered():
    covered = {"api.check_player", "api.redeem_coupon", "api.create_order", "api.subscribe"}
    assert covered <= set(ratelimit.LIMITS)
    # Reading the catalog is cheap and stays unlimited.
    assert "api.list_games" not in ratelimit.LIMITS


def test_limit_returns_429_with_retry_after(client, monkeypatch):
    monkeypatch.setitem(ratelimit.LIMITS, "api.redeem_coupon", (2, 60))
    for _ in range(2):
        assert client.post("/api/coupon", json={"code": "ELLA10"}).status_code == 200

    r = client.post("/api/coupon", json={"code": "ELLA10"})
    assert r.status_code == 429
    assert r.get_json()["ok"] is False and "Too many requests" in r.get_json()["error"]
    assert int(r.headers["Retry-After"]) >= 1


def test_counters_are_per_client(client, monkeypatch):
    monkeypatch.setitem(ratelimit.LIMITS, "api.redeem_coupon", (1, 60))
    noisy, quiet = {"REMOTE_ADDR": "203.0.113.7"}, {"REMOTE_ADDR": "198.51.100.9"}

    assert client.post("/api/coupon", json={"code": "ELLA10"}, environ_base=noisy).status_code == 200
    assert client.post("/api/coupon", json={"code": "ELLA10"}, environ_base=noisy).status_code == 429
    assert client.post("/api/coupon", json={"code": "ELLA10"}, environ_base=quiet).status_code == 200


def test_window_expiry_lets_the_client_back_in(client, monkeypatch):
    monkeypatch.setitem(ratelimit.LIMITS, "api.redeem_coupon", (1, 0.05))
    assert client.post("/api/coupon", json={"code": "ELLA10"}).status_code == 200
    assert client.post("/api/coupon", json={"code": "ELLA10"}).status_code == 429
    time.sleep(0.1)
    assert client.post("/api/coupon", json={"code": "ELLA10"}).status_code == 200


def test_limiting_can_be_disabled(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "off.db"), "RATELIMIT_ENABLED": False})
    client = app.test_client()
    for _ in range(40):
        assert client.post("/api/coupon", json={"code": "ELLA10"}).status_code == 200
