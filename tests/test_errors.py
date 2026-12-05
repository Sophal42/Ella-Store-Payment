"""What a customer or a script sees when a request goes wrong."""

from flask import abort


def test_a_500_shows_a_page_not_a_traceback(app):
    app.add_url_rule("/boom", "boom", lambda: abort(500))

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    body = response.get_data(as_text=True)
    assert "Something went wrong on our side" in body
    assert "Traceback" not in body


def test_a_500_on_the_api_is_json(app):
    app.add_url_rule("/api/boom", "api_boom", lambda: abort(500))

    response = app.test_client().get("/api/boom")
    assert response.status_code == 500
    assert response.get_json() == {"ok": False, "error": "Something went wrong on our side"}


def test_a_wrong_verb_on_the_api_is_json(client):
    # /api/orders only accepts POST.
    response = client.get("/api/orders")

    assert response.status_code == 405
    assert response.get_json() == {"ok": False, "error": "Method not allowed"}


def test_a_wrong_verb_on_a_page_is_a_page(client):
    response = client.post("/")

    assert response.status_code == 405
    assert "does not accept this kind of request" in response.get_data(as_text=True)
