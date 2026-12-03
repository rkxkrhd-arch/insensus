"""발화 걸러내기 (계약 3절: 빈 결과와 할루시네이션은 on_utterance를 부르지 않는다).

계약이 인용한 4단계 중
  ① VAD 게이트       → twopass.py (Silero VAD 임계값)
  ② 길이·에너지      → 여기
  ③ 글자 속도 상한   → 여기 (음성 길이에 비해 글자가 지나치게 많으면 환각)
  ④ 반복·블랙리스트  → 여기
기준값은 팀 문서 audio-frontend.md 4절과 맞춰 조정한다. 아래 기본값은 출발점이다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

SAMPLE_RATE = 16000


@dataclass
class FilterConfig:
    min_duration_s: float = 0.3     # ② 이보다 짧은 구간은 버림
    min_rms: float = 0.003          # ② 이보다 조용한 구간은 버림 (잡음)
    max_chars_per_s: float = 20.0   # ③ 한국어: 보통 발화는 초당 5~8음절
    max_chars_per_s_en: float = 30.0  # ③ 영어: 보통 초당 2~3단어(약 12~17글자), 빠른 말도 통과하게 넉넉히
    max_repeat: int = 4             # ④ 같은 단어·짧은 조각이 이만큼 연속되면 버림
    # ② 순간 충격음(딸깍 소리 등): 최대 음량 ÷ RMS. 사람 목소리는 보통 3~10배, 드문 충격음은 수십 배
    max_crest: float = 20.0
    # ④ 무음·잡음에서 자주 나오는 환각 문구. "감사합니다"처럼 실제로 말할 수 있는 문장은 넣지 않는다.
    blacklist: tuple[str, ...] = field(default_factory=lambda: (
        "시청해 주셔서 감사합니다",
        "구독과 좋아요 부탁드립니다",
        "thanks for watching",
    ))


def _normalize(text: str) -> str:
    return re.sub(r"[\s.,!?。！？…~]+", " ", text).strip().lower()


def _has_repetition(text: str, n: int) -> bool:
    words = text.split()
    run = 1
    for a, b in zip(words, words[1:]):
        run = run + 1 if a == b else 1
        if run >= n:
            return True
    # 띄어쓰기 없이 반복되는 짧은 조각 (예: "하하하하하", "네네네네")
    compact = re.sub(r"\W+", "", text)  # 띄어쓰기·문장부호 제거 ("...."는 반복으로 보지 않음)
    return re.search(r"(.{1,4})\1{%d,}" % (n - 1), compact) is not None


def crest_factor(samples: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(samples)))) if len(samples) else 0.0
    return float(np.max(np.abs(samples))) / rms if rms > 0 else 0.0


def reject_reason(text: str, samples: np.ndarray, cfg: FilterConfig, lang: str = "ko",
                  speech_duration_s: float | None = None, speech: np.ndarray | None = None) -> str | None:
    """버려야 하면 이유를, 통과하면 None을 돌려준다.

    samples: 인식에 쓴 소리 (앞뒤 여유 포함일 수 있음)
    speech: VAD가 말소리로 판단한 원래 구간 (여유 제외). 길이·충격음 검사는 이걸로 해야
            여유 부분의 무음이 결과를 흐리지 않는다. 없으면 samples를 쓴다.
    """
    if not text.strip():
        return "empty"
    core = speech if speech is not None else samples
    duration = len(samples) / SAMPLE_RATE
    if speech_duration_s is None:
        speech_duration_s = len(core) / SAMPLE_RATE
    if speech_duration_s < cfg.min_duration_s:
        return "too_short"
    if len(core) and float(np.sqrt(np.mean(np.square(core)))) < cfg.min_rms:
        return "low_energy"
    if crest_factor(core) > cfg.max_crest:
        return "impulsive"
    chars = len(text.replace(" ", ""))
    limit = cfg.max_chars_per_s_en if lang == "en" else cfg.max_chars_per_s
    if duration > 0 and chars / duration > limit:
        return "too_many_chars"
    if _has_repetition(text, cfg.max_repeat):
        return "repetition"
    norm = _normalize(text)
    if any(norm == _normalize(b) for b in cfg.blacklist):
        return "blacklist"
    return None
