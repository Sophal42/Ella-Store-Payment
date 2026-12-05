"""The security headers every response carries."""

from ellastore import create_app


def test_headers_are_set_everywhere(client):
    for path in ("/", "/game/pubg", "/api/games", "/admin/login"):
        response = client.get(path)
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

        csp = response.headers["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in csp
        assert "script-src 'self'" in csp


def test_csp_allows_what_the_pages_actually_load(client):
    csp = client.get("/").headers["Content-Security-Policy"]
    # Google Fonts, the inline gradients and the QR data URI.
    assert "https://fonts.googleapis.com" in csp
    assert "https://fonts.gstatic.com" in csp
    assert "img-src 'self' data:" in csp


def test_hsts_is_only_sent_over_https(client):
    assert "Strict-Transport-Security" not in client.get("/").headers

    secure = client.get("/", base_url="https://localhost")
    assert "max-age=31536000" in secure.headers["Strict-Transport-Security"]


def test_admin_pages_are_never_cached(client):
    assert client.get("/admin/login").headers["Cache-Control"] == "no-store"
    assert "no-store" not in client.get("/").headers.get("Cache-Control", "")


def test_the_session_cookie_can_be_locked_to_https(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "s.db"),
        "SESSION_COOKIE_SECURE": True,
    })
    client = app.test_client()
    client.get("/admin/login")
    cookie = client.get_cookie("session")
    assert cookie is not None and cookie.secure
