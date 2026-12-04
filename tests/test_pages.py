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
