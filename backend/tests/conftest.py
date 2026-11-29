# backend/ 를 import 경로에 넣는다. control/tests/conftest.py 와 같은 방식이다.

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def no_device_config(tmp_path, monkeypatch):
    """이 PC 의 단말 설정 파일을 읽지 않는다. 대화 기록도 이 PC 의 홈에 쌓지 않는다 (main.py --session-db 기본값)."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
