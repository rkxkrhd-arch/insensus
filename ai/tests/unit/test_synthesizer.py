"""TTS 래퍼가 계약 v2 4절의 모양대로 도는지 (목 엔진 + 구 나누기 + 실제 엔진 객체의 상태)."""
import threading
import time

import numpy as np
import pytest

from interp import NotReady, create_synthesizer
from interp.common.errors import InvalidInputError, UnsupportedLanguageError
from interp.tts.clauses import split_clauses


def test_mock_yields_int16_chunks_per_clause(mock_config):
    tts = create_synthesizer(mock_config)
    tts.load()
    chunks = list(tts.synthesize("Stop now, the crane is moving. Move back.", "en"))

    assert tts.samplerate == 24_000
    assert len(chunks) == 3                                  # 구마다 한 조각
    assert all(isinstance(c, bytes) and len(c) % 2 == 0 for c in chunks)
    assert np.frombuffer(chunks[0], dtype="<i2").dtype == np.int16


def test_not_ready_empty_and_language(mock_config):
    tts = create_synthesizer(mock_config)
    with pytest.raises(NotReady):
        list(tts.synthesize("x", "en"))
    tts.load()
    with pytest.raises(InvalidInputError):
        list(tts.synthesize(" ", "en"))
    with pytest.raises(UnsupportedLanguageError):
        list(tts.synthesize("x", "ja"))


def test_cancel_stops_after_current_clause(mock_config):
    tts = create_synthesizer(mock_config.with_overrides({"tts": {"mock": {"latency_s": 0.1}}}))
    tts.load()
    got = []
    text = ". ".join(["clause number"] * 10) + "."
    th = threading.Thread(target=lambda: got.extend(tts.synthesize(text, "en")))
    th.start()
    time.sleep(0.25)
    tts.cancel()
    th.join(timeout=2)

    assert not th.is_alive() and 0 < len(got) < 10
    assert len(list(tts.synthesize("again.", "en"))) == 1       # 이어서 다시 쓸 수 있다


@pytest.mark.parametrize("text, expected", [
    ("Stop now, the crane is moving. Move back.", ["Stop now,", "the crane is moving.", "Move back."]),
    ("Yes, go ahead.", ["Yes, go ahead."]),                      # 너무 짧은 구는 합친다
    ("We need 1,000 bricks today.", ["We need 1,000 bricks today."]),   # 숫자 안 쉼표는 안 자른다
    ("[ko] Stop now, the", ["[ko] Stop now, the"]),                     # 자라는 중인 짧은 꼬리는 앞 구에 붙인다
    ("One, two, go", ["One, two, go"]),
    ("크레인은 십 분 후에 작동을 시작합니다, 표시된 구역 밖에 계세요.", ["크레인은 십 분 후에 작동을 시작합니다,", "표시된 구역 밖에 계세요."]),
    ("", []),
])
def test_split_clauses(text, expected):
    assert split_clauses(text) == expected


def test_split_long_clause_without_punctuation_at_spaces():
    text = " ".join(["word"] * 30)  # 149글자, 문장부호 없음
    parts = split_clauses(text, max_chars=60)

    assert len(parts) == 3 and all(len(p) <= 60 for p in parts)
    assert " ".join(parts) == text


def test_supertonic_object_without_model(mock_config):
    tts = create_synthesizer(mock_config.with_overrides({"tts": {"engine": "supertonic"}}))

    assert tts.name == "supertonic" and tts.is_ready is False
    with pytest.raises(NotReady):
        list(tts.synthesize("x", "en"))
