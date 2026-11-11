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


def test_mock_says_where_each_sentence_ended(mock_config):
    """말 끝 (S15P31E111-183). 넣은 소리 기준 초다. 백엔드가 이 값을 제 시계로 옮긴다."""
    asr = create_transcriber(mock_config)
    asr.load()
    got = []
    asr.start("ko", got.append)
    for _ in range(51):          # 1초에 문장 하나, 남은 20ms 는 stop 때
        asr.feed(BLOCK)
    asr.stop()
    assert [u.speech_end_s for u in got] == [1.0, 1.02]


def test_mock_counts_the_speech_end_from_each_start(mock_config):
    asr = create_transcriber(mock_config)
    asr.load()
    got = []
    for _ in range(2):
        asr.start("ko", got.append)
        for _ in range(50):
            asr.feed(BLOCK)
        asr.stop()
    assert [u.speech_end_s for u in got] == [1.0, 1.0]


def test_utterance_without_a_speech_end_still_has_the_old_shape():
    assert Utterance("글", "ko").speech_end_s is None


def test_sensevoice_speech_end_is_where_the_vad_segment_ended(mock_config, monkeypatch):
    """VAD 구간 시작 표본 + 구간 길이. 앞뒤 여유(segment_pad_s)는 안 넣는다."""
    from types import SimpleNamespace

    import numpy as np

    from interp.asr import sensevoice

    monkeypatch.setattr(sensevoice, "reject_reason", lambda *a, **k: None)
    asr = create_transcriber(mock_config.with_overrides({"asr": {"engine": "sensevoice"}}))
    got = []
    asr._lang, asr._on_utterance, asr.ko_spacing = "ko", got.append, False
    asr._history = np.zeros(48_000, dtype=np.float32)
    front = SimpleNamespace(start=16_000, samples=np.ones(8_000, dtype=np.float32) * 0.1)

    class Vad:
        def __init__(self):
            self.left = [front]

        def empty(self):
            return not self.left

        @property
        def front(self):
            return self.left[0]

        def pop(self):
            self.left.pop(0)

    stream = SimpleNamespace(accept_waveform=lambda *a: None, result=SimpleNamespace(text="말", lang="ko"))
    recognizer = SimpleNamespace(create_stream=lambda: stream, decode_stream=lambda s: None)
    asr._recognize_ready(Vad(), recognizer)
    assert [u.speech_end_s for u in got] == [1.5]


def _segment(asr, heard, monkeypatch):
    """_recognize_ready 를 구간 하나로 돌려 (나간 글 목록, asr_segment 로그 칸) 을 준다. 인식 결과는 heard 다."""
    from types import SimpleNamespace

    import numpy as np

    from interp.asr import sensevoice

    logged = {}
    monkeypatch.setattr(sensevoice, "reject_reason", lambda *a, **k: None)
    monkeypatch.setattr(sensevoice, "log_event", lambda _logger, _event, *a, **fields: logged.update(fields))
    got = []
    asr._on_utterance = got.append
    asr._history = np.zeros(48_000, dtype=np.float32)
    front = SimpleNamespace(start=16_000, samples=np.ones(8_000, dtype=np.float32) * 0.1)

    class Vad:
        def __init__(self):
            self.left = [front]

        def empty(self):
            return not self.left

        @property
        def front(self):
            return self.left[0]

        def pop(self):
            self.left.pop(0)

    stream = SimpleNamespace(accept_waveform=lambda *a: None, result=SimpleNamespace(text=heard, lang=asr._lang))
    asr._recognize_ready(Vad(), SimpleNamespace(create_stream=lambda: stream, decode_stream=lambda s: None))
    return [u.text for u in got], logged


class _GluingKiwi:
    """Kiwi 처럼 「저 요요」 는 붙여 쓰고 나머지는 그대로 둔다. 품사는 진짜 Kiwi 가 낸 것."""

    def space(self, text, reset_whitespace=True):
        return text.replace("저 요요", "저요요")

    def tokenize(self, word):
        from types import SimpleNamespace as T

        return {"안녕하세요요.": [T(form="세요", tag="EF", start=3, len=2)],
                "안녕하세요요": [T(form="세요", tag="EF", start=3, len=2)],
                "저요요": [T(form="요", tag="JX", start=1, len=1), T(form="요", tag="JX", start=2, len=1)]}.get(word, [])


def _sensevoice(mock_config, lang, **overrides):
    from interp.asr.spacing import KoSpacer

    asr = create_transcriber(mock_config.with_overrides({"asr": {"engine": "sensevoice", "sensevoice": overrides}}))
    asr._lang = lang
    asr._spacer = KoSpacer()
    asr._spacer._kiwi = _GluingKiwi()
    return asr


def test_sensevoice_collapses_a_doubled_ending_after_spacing_and_logs_only_the_removed_syllable(mock_config, monkeypatch):
    """띄어쓰기 → 줄이기 차례 (S15P31E111-232). 로그에는 지운 글자만 - 줄이기 전 문장은 싣지 않는다 (!144 리뷰)."""
    texts, logged = _segment(_sensevoice(mock_config, "ko"), "안녕하세요요. 저 요요 주세요.", monkeypatch)
    assert texts == ["안녕하세요. 저요요 주세요."]          # 겹친 어미만 줄고, Kiwi 가 붙여 쓴 「저요요」 는 그대로다
    assert logged["deduped_tail"] == "요"
    assert "deduped_from" not in logged
    assert all("안녕하세요요" not in str(v) for k, v in logged.items() if k not in ("text", "raw_text"))


def test_sensevoice_leaves_english_and_clean_korean_alone(mock_config, monkeypatch):
    texts, logged = _segment(_sensevoice(mock_config, "en"), "Hello yoyo.", monkeypatch)
    assert texts == ["Hello yoyo."] and logged["deduped_tail"] is None
    texts, logged = _segment(_sensevoice(mock_config, "ko"), "안녕하세요.", monkeypatch)
    assert texts == ["안녕하세요."] and logged["deduped_tail"] is None


def test_sensevoice_reads_the_ending_list_from_the_config(mock_config, monkeypatch):
    texts, _ = _segment(_sensevoice(mock_config, "ko", ko_dedupe_endings=[]), "안녕하세요요.", monkeypatch)
    assert texts == ["안녕하세요요."]                      # 빈 목록이면 꺼진다


def test_the_default_ending_list_has_the_four_endings_and_no_bare_da():
    """「다」 가 들어가면 「저기가 바다다」 가 「바다」 가 된다."""
    from interp.common.config import load_config

    assert load_config().section("asr").section("sensevoice").get("ko_dedupe_endings") == ["요", "니다", "니까", "죠"]
