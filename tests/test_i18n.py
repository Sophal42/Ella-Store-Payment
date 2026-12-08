"""Language switch: English default, Khmer by cookie, safe fallback."""

import pytest

from ellastore import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "i18n.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def test_english_is_the_default(client):
    html = client.get("/").get_data(as_text=True)
    assert '<html lang="en">' in html
    assert "Top up your favourite game" in html


def test_switching_to_khmer_sets_the_cookie(client):
    response = client.get("/lang/km")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")

    html = client.get("/").get_data(as_text=True)
    assert '<html lang="km">' in html
    assert "បញ្ចូលទឹកប្រាក់ហ្គេម" in html
    assert "ដឹកជញ្ជូនភ្លាមៗ" in html


def test_the_switch_link_points_at_the_other_language(client):
    assert "ខ្មែរ" in client.get("/").get_data(as_text=True)
    client.get("/lang/km")
    assert "English" in client.get("/").get_data(as_text=True)


def test_an_unsupported_code_falls_back_to_english(client):
    client.get("/lang/xx")

    html = client.get("/").get_data(as_text=True)
    assert '<html lang="en">' in html
    assert "Top up your favourite game" in html


def test_search_results_are_translated(client):
    client.get("/lang/km")

    html = client.get("/?q=gen").get_data(as_text=True)
    assert "លទ្ធផលសម្រាប់" in html


def test_missing_translations_fall_back_to_english(app):
    from ellastore import i18n

    t = i18n.translator("km")
    assert t("nav.login") == "ចូល"
    # A key that only exists in English is not rendered as a bare key name.
    assert t("lang.switch_label") == "Switch to English"
