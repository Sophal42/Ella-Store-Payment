"""The announcement bar: content, language and the off switch."""

import pytest

from ellastore import content, create_app


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "banner.db"),
        "SECRET_KEY": "test",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def test_the_banner_renders_on_the_home_page(client):
    html = client.get("/").get_data(as_text=True)

    assert "announce" in html
    assert "coupon ELLA10 for 10% off." in html
    assert 'data-announce-close' in html


def test_the_banner_is_dismissible_by_name_and_version(client):
    html = client.get("/").get_data(as_text=True)

    assert 'data-version="2026-12"' in html
    assert 'aria-label="Dismiss"' in html


def test_the_banner_speaks_khmer_when_asked(client):
    client.get("/lang/km")
    html = client.get("/").get_data(as_text=True)

    assert "ប្រើគូប៉ុង ELLA10" in html
    assert 'aria-label="បិទ"' in html


def test_switching_the_flag_off_hides_it(client, monkeypatch):
    monkeypatch.setitem(content.BANNER, "active", False)
    html = client.get("/").get_data(as_text=True)

    assert "announce" not in html
