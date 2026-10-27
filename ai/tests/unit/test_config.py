from pathlib import Path

import pytest

from interp.common.config import AI_ROOT, load_config
from interp.common.errors import ConfigError


def test_profile_overrides_default(mock_config):
    assert mock_config.get("asr.engine") == "mock"
    assert mock_config.get("device.lang") == "ko"


def test_env_overrides_profile(mock_config, monkeypatch):
    monkeypatch.setenv("INTERP__MT__GEMMA__MAX_INPUT_TOKENS", "64")

    assert load_config("mock").get("mt.gemma.max_input_tokens") == 64


def test_relative_paths_resolve_from_ai_root(mock_config):
    assert mock_config.path("mt.glossary") == AI_ROOT / "glossary" / "glossary.yaml"


def test_home_paths_expand(mock_config):
    config = mock_config.with_overrides({"mt": {"gemma": {"model_path": "~/models/x.litertlm"}}})

    assert config.path("mt.gemma.model_path") == Path.home() / "models" / "x.litertlm"


def test_unknown_profile_raises():
    with pytest.raises(ConfigError):
        load_config("no-such-profile")


def test_pi_profile_uses_real_engines(mock_config):
    config = load_config("pi")

    assert (config.get("asr.engine"), config.get("mt.engine"), config.get("tts.engine")) == ("sensevoice", "gemma", "supertonic")
