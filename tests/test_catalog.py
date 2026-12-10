"""Database-backed catalog: seeding, price edits, disabling products and games."""

import pytest

from ellastore import create_app
from ellastore.catalog import all_games
from ellastore.db import get_db


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "catalog.db"),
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


def product_id(app, title):
    with app.app_context():
        return get_db().execute("SELECT id FROM products WHERE title = ?", (title,)).fetchone()["id"]


def test_the_seed_fills_the_catalog(app):
    assert len(all_games()) == 10
    assert sum(len(game.products) for game in all_games()) == 74


def test_an_administrator_can_change_a_price(client, app):
    pid = product_id(app, "325 UC")
    token = login(client)

    response = client.post(f"/admin/games/pubg/products/{pid}", data={
        "price": "5.55", "active": "1", "csrf_token": token,
    }, follow_redirects=True)
    assert "Product updated" in response.get_data(as_text=True)

    page = client.get("/game/pubg").get_data(as_text=True)
    assert "$5.55" in page

    # The server prices the order from the catalog, not from the page.
    order = client.post("/api/orders", json={
        "game_id": "pubg", "uid": "888888", "item": 1, "pay": "khqr",
    }).get_json()["order"]
    assert order["total"] == 5.55


def test_disabling_a_product_hides_it(client, app):
    pid = product_id(app, "325 UC")
    token = login(client)

    client.post(f"/admin/games/pubg/products/{pid}", data={
        "price": "4.99", "csrf_token": token,
    })

    page = client.get("/game/pubg").get_data(as_text=True)
    assert "325 UC" not in page

    api = client.get("/api/games/pubg").get_json()
    titles = [product["title"] for product in api["products"]]
    assert "325 UC" not in titles


def test_disabling_a_game_hides_it(client, app):
    token = login(client)

    client.post("/admin/games/pubg/active", data={"active": "0", "csrf_token": token})

    assert client.get("/game/pubg").status_code == 404
    assert "PUBG" not in client.get("/").get_data(as_text=True)


def test_an_operator_cannot_open_the_editor(client, app):
    with app.app_context():
        from ellastore.services import admin_users

        admin_users.create("op", "operator-pass-1", "operator")

    operator = app.test_client()
    login(operator, "op", "operator-pass-1")
    assert operator.get("/admin/games/pubg").status_code == 403


def test_a_price_of_zero_is_refused(client, app):
    pid = product_id(app, "325 UC")
    token = login(client)

    response = client.post(f"/admin/games/pubg/products/{pid}", data={
        "price": "0", "active": "1", "csrf_token": token,
    }, follow_redirects=True)
    assert "above zero" in response.get_data(as_text=True)


def test_the_games_page_lists_every_game_with_a_manage_link(client):
    login(client)
    html = client.get("/admin/games").get_data(as_text=True)

    assert "Manage" in html
    assert html.count("/admin/games/") >= 10


def test_the_game_hero_uses_the_banner_image(client):
    html = client.get("/game/pubg").get_data(as_text=True)

    assert "game-hero-img" in html
    assert "/static/img/banners/pubg.svg" in html


def test_the_placeholder_artwork_is_served(client):
    response = client.get("/static/img/banners/pubg.svg")

    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"


def test_a_custom_banner_url_wins(client, app):
    from ellastore import catalog
    from ellastore.db import get_db

    with app.app_context():
        get_db().execute("UPDATE games SET banner = ? WHERE id = 'pubg'",
                         ("https://cdn.example.test/pubg.jpg",))
        get_db().commit()
        catalog.load_from_db()

    html = client.get("/game/pubg").get_data(as_text=True)
    assert "https://cdn.example.test/pubg.jpg" in html
