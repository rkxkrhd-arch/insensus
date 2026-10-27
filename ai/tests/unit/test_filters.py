"""확정 문장 걸러내기 (계약 v2 2절: 빈 결과·헛소리·소음이 만든 한 글자)."""
import numpy as np
import pytest

from interp.asr.filters import FilterConfig, reject_reason
from interp.common.config import Config

SPEECH = (0.1 * np.sin(np.linspace(0, 600, 16000))).astype(np.float32)  # 1초, 충분한 에너지
CLICK = np.zeros(16000, dtype=np.float32)
CLICK[8000] = 0.9                                                       # 딸깍 소리 하나


@pytest.mark.parametrize("text,samples,reason", [
    ("", SPEECH, "empty"),
    ("안녕하세요", SPEECH[:1600], "too_short"),
    ("안녕하세요", np.zeros(16000, dtype=np.float32), "low_energy"),
    ("Okay.", CLICK, "impulsive"),
    ("가나다라마바사아자차카타파하가나다라마바사아자차", SPEECH, "too_many_chars"),
    ("네 네 네 네", SPEECH, "repetition"),
    ("시청해 주셔서 감사합니다.", SPEECH, "blacklist"),
    ("그.", SPEECH, "too_few_chars"),       # 지속 소음이 만드는 한 글자 (계약 v2)
    ("I.", SPEECH, "too_few_chars"),
    ("네.", SPEECH, None),                  # 한 글자 대답은 통과
    ("Yes.", SPEECH, None),
    ("멈춰!", SPEECH, None),
    ("안전모를 꼭 착용하세요.", SPEECH, None),
    ("감사합니다.", SPEECH, None),           # 실제로 말할 수 있는 문장은 통과
])
def test_filters(text, samples, reason):
    assert reject_reason(text, samples, FilterConfig()) == reason


def test_english_allows_more_chars_per_second():
    text = "abcdefghijklmnopqrstuvwxy"  # 1초에 25글자: 한국어 기준(20)은 넘고 영어 기준(30)은 안 넘는다
    assert reject_reason(text, SPEECH, FilterConfig(), "ko") == "too_many_chars"
    assert reject_reason(text, SPEECH, FilterConfig(), "en") is None


def test_speech_region_is_judged_not_padding():
    # 앞뒤 여유(무음)를 붙여 1초가 됐어도, 말소리가 0.1초뿐이면 버린다
    padded = np.concatenate([np.zeros(7200, dtype=np.float32), SPEECH[:1600], np.zeros(7200, dtype=np.float32)])
    assert reject_reason("안녕하세요", padded, FilterConfig(), speech=SPEECH[:1600]) == "too_short"


def test_config_overrides_defaults():
    cfg = FilterConfig.from_config(Config({"min_chars": 3, "short_allow": ["음"], "max_chars_per_s": {"en": 40}}))

    assert cfg.min_chars == 3 and cfg.short_allow == ("음",)
    assert cfg.max_chars_per_s == {"ko": 20.0, "en": 40.0}
    assert reject_reason("음.", SPEECH, cfg) is None
    assert reject_reason("네.", SPEECH, cfg) == "too_few_chars"
