"""Configuration flags that come from the environment."""

from ellastore import create_app


def make(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "config.db"),
        "SECRET_KEY": "test",
    })


def test_rate_limits_are_on_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("RATELIMIT_ENABLED", raising=False)
    assert make(tmp_path).config["RATELIMIT_ENABLED"] is True


def test_the_environment_can_switch_limits_off(monkeypatch, tmp_path):
    monkeypatch.setenv("RATELIMIT_ENABLED", "0")
    assert make(tmp_path).config["RATELIMIT_ENABLED"] is False
