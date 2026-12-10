from ellastore import create_app
from ellastore.catalog import all_games


def test_home_renders_placeholder(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "ELLASTORE" in r.get_data(as_text=True)


def test_every_game_page_boots(client):
    for game in all_games():
        assert client.get(f"/game/{game.id}").status_code == 200


def test_unknown_game_is_404(client):
    r = client.get("/game/nope")
    assert r.status_code == 404
    assert "Page not found" in r.get_data(as_text=True)


def test_receipt_offers_the_payment_panel(client):
    html = client.get("/game/pubg").get_data(as_text=True)
    assert "data-pay-panel" in html
    # Demo mode is on by default, so the fake-confirmation button ships too.
    assert "data-simulate" in html


def test_demo_button_is_gone_when_a_real_gateway_is_configured(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "real.db"), "PAYMENT_DEMO": False})
    html = app.test_client().get("/game/pubg").get_data(as_text=True)
    assert "data-pay-panel" in html
    assert "data-simulate" not in html


def test_checkout_only_offers_a_payment_method_that_works(client):
    html = client.get("/game/pubg").get_data(as_text=True)
    assert 'value="khqr"' in html
    # The wallet row was removed rather than left greyed out as a promise.
    assert 'value="wallet"' not in html


def place_order(client):
    return client.post("/api/orders", json={
        "game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr",
    }).get_json()["order"]


def test_order_receipt_shows_the_order(client):
    order = place_order(client)
    r = client.get(f"/order/{order['id']}")

    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert order["id"] in html
    assert "325 UC" in html
    assert "$4.99" in html
    assert "Pending payment" in html


def test_order_receipt_shows_that_it_was_paid(client):
    order = place_order(client)
    payment = client.post(f"/api/orders/{order['id']}/payment").get_json()["payment"]
    client.post(f"/api/payments/{payment['id']}/demo-confirm")

    html = client.get(f"/order/{order['id']}").get_data(as_text=True)
    assert "Paid on" in html
    assert 'class="pill pill-paid"' in html
    assert 'class="pill pill-pending_payment"' not in html


def test_unknown_order_receipt_is_404(client):
    r = client.get("/order/NOPE")
    assert r.status_code == 404
    assert "Page not found" in r.get_data(as_text=True)


def test_a_bundled_cover_is_used_for_the_game_card(app, tmp_path):
    """static/img/games/<id>.png is picked up without touching the catalog."""
    static = tmp_path / "static"
    (static / "img" / "games").mkdir(parents=True)
    (static / "img" / "games" / "pubg.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    app.static_folder = str(static)
    html = app.test_client().get("/").get_data(as_text=True)

    assert 'class="game-cover" src="/static/img/games/pubg.png"' in html
    # Real artwork replaces the text logo.
    assert '<span class="game-logo">PUBG MOBILE</span>' not in html


def test_games_without_a_cover_keep_the_text_logo(app, tmp_path):
    app.static_folder = str(tmp_path / "empty-static")

    html = app.test_client().get("/").get_data(as_text=True)
    assert "game-cover" not in html
    assert '<span class="game-logo">PUBG MOBILE</span>' in html
