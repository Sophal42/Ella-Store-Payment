"""Proxy handling is opt-in: without the flag, forwarded headers are ignored."""

from werkzeug.middleware.proxy_fix import ProxyFix

from ellastore import create_app


def make(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "proxy.db"),
        "SECRET_KEY": "test",
    })


def test_forwarded_headers_are_ignored_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    app = make(tmp_path)
    assert not isinstance(app.wsgi_app, ProxyFix)


def test_the_proxy_wrapper_is_enabled_by_the_flag(monkeypatch, tmp_path):
    monkeypatch.setenv("TRUST_PROXY", "1")
    app = make(tmp_path)
    assert isinstance(app.wsgi_app, ProxyFix)
