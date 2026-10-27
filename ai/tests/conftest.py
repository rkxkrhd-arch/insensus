import os

import pytest

from interp.common.config import load_config


@pytest.fixture
def mock_config(monkeypatch):
    # 개발자 PC 의 INTERP__ 환경변수가 테스트에 섞이지 않게 비운다.
    for key in list(os.environ):
        if key.startswith("INTERP"):
            monkeypatch.delenv(key)
    return load_config("mock").with_overrides({"mt": {"mock": {"latency_s": 0}}, "tts": {"mock": {"latency_s": 0}}})


ONE_SECOND = b"\x00\x00" * 16_000
BLOCK = b"\x00\x00" * 320  # 20ms
