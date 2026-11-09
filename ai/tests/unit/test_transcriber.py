"""ASR 래퍼가 계약 v2 2절의 모양대로 도는지 (목 엔진 + 실제 엔진 객체의 상태 검사)."""
import pytest

from interp import NotReady, Utterance, WrapperError, create_transcriber
from interp.common.errors import UnsupportedLanguageError
from tests.conftest import BLOCK, ONE_SECOND


def test_mock_start_feed_stop(mock_config):
    asr = create_transcriber(mock_config)
    asr.load()
    got = []
    asr.start("ko", got.append)
    for _ in range(50):          # 20ms × 50 = 1초 → 문장 하나
        asr.feed(BLOCK)
    asr.feed(BLOCK)              # 남은 소리 → stop 때 한 번 더
    asr.stop()

    assert [u.lang for u in got] == ["ko", "ko"]
    assert all(isinstance(u, Utterance) and u.text for u in got)


def test_not_ready_before_load(mock_config):
    asr = create_transcriber(mock_config)

    assert asr.is_ready is False
    with pytest.raises(NotReady):
        asr.start("ko", print)
    with pytest.raises(NotReady):
        asr.feed(ONE_SECOND)


def test_feed_before_start_is_wrapper_error(mock_config):
    asr = create_transcriber(mock_config)
    asr.load()
    with pytest.raises(WrapperError):
        asr.feed(BLOCK)
    asr.stop()  # 시작 안 했어도 stop 은 조용히 끝난다


def test_unsupported_language(mock_config):
    asr = create_transcriber(mock_config)
    asr.load()
    with pytest.raises(UnsupportedLanguageError):
        asr.start("ja", print)


def test_transcribe_convenience_joins_sentences(mock_config):
    asr = create_transcriber(mock_config.with_overrides({"asr": {"mock": {"script": ["하나.", "둘."]}}}))
    asr.load()

    assert asr.transcribe(ONE_SECOND * 2, "ko") == "하나. 둘."


def test_sensevoice_object_without_models(mock_config):
    # 모델 파일·sherpa-onnx 없이도 객체는 만들어지고, load 전에는 NotReady 를 낸다
    asr = create_transcriber(mock_config.with_overrides({"asr": {"engine": "sensevoice"}}))

    assert asr.name == "sensevoice" and asr.is_ready is False
    with pytest.raises(NotReady):
        asr.start("ko", print)


def test_voice_at_is_an_optional_field_that_stays_none_without_vad(mock_config):
    # 계약 v2 밖의 선택 칸 (S15P31E111-197). VAD 를 안 돌리는 목 엔진은 None 그대로다
    asr = create_transcriber(mock_config)
    asr.load()
    asr.start("ko", lambda u: None)
    asr.feed(ONE_SECOND)
    asr.stop()

    assert asr.voice_at is None
