# backend/ 를 import 경로에 넣는다. 그래야 control.receive_filter 로 부를 수 있다.
# backend/device/tests/conftest.py 와 같은 방식이다 (backend-split.md §8 경계 검사와 모양이 맞는다).

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def no_device_config(tmp_path, monkeypatch):
    """이 PC 의 단말 설정 파일을 읽지 않는다. 브로커 시험이 띄우는 하위 프로세스도 이 환경을 받는다."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
