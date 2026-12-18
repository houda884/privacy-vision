import pytest

from privacyvision.config import ConfigError, expand_env, load_config, parse_config


def base(**over):
    d = {"cameras": [{"id": "c1", "source": "x.mp4"}]}
    d.update(over)
    return d


def test_repo_config_is_valid(monkeypatch):
    cfg = load_config("configs/cameras.yaml")
    assert cfg.cameras[0].zones and cfg.privacy.retention_days == 14
    load_config("configs/cameras.docker.yaml")


def test_env_expansion(monkeypatch):
    monkeypatch.setenv("CAMSRC", "rtsps://u:p@h/s")
    assert expand_env("${CAMSRC}") == "rtsps://u:p@h/s"
    assert expand_env("${NOPE:-def}") == "def"
    assert parse_config(base(cameras=[{"id": "c", "source": "${CAMSRC}"}])).cameras[0].source.startswith("rtsps")


@pytest.mark.parametrize("bad", [
    base(cameras=[]),
    base(privacy={"retention_days": 0}),
    base(privacy={"blur_method": "none"}),
    base(unknown=1),
    base(cameras=[{"id": "c", "source": "x", "zones": [{"name": "z", "polygon": [[0, 0], [1, 1]]}]}]),
    base(cameras=[{"id": "c", "source": "x", "lines": [{"name": "l", "start": [0, 0], "end": [2, 1]}]}]),
    base(cameras=[{"id": "c", "source": "x"}, {"id": "c", "source": "y"}]),
    base(detector={"backend": "magic"}),
])
def test_invalid_configs(bad):
    with pytest.raises(ConfigError):
        parse_config(bad)
