# backend/ 를 import 경로에 넣는다. 그래야 device.audio_in 으로 부를 수 있고,
# backend-split.md §8 의 경계 검사(device 안에서 control 을 import 했는가)와 모양이 맞는다.
#
# ⚠️ 패키지 배치(__init__.py 를 어디까지 두는가, 어디를 sys.path 에 넣는가)는 A-11 단말 안 뼈대가
# 생기면 둘이 맞춰야 할 수 있다. 지금은 device/ 안에서만 쓰는 최소한으로 둔다.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


import pytest  # noqa: E402 - 위 sys.path 를 넣은 뒤에 device 를 들인다

from device import alsa_card  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_portaudio(monkeypatch):
    """시험마다 새 PortAudio 를 준다 (S15P31E111-218). 열린 스트림 수가 프로세스에 하나라, 닫지 않고 끝난 시험이
    다음 시험의 「목록 다시 읽기」를 막지 않게."""
    monkeypatch.setattr(alsa_card, "PORTAUDIO", alsa_card.PortAudio())
