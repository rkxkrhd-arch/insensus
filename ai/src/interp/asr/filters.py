"""확정 문장 걸러내기 (계약 v2 2절: 빈 결과·헛소리·소음이 만든 한 글자는 백엔드에 주지 않는다).

검사 순서와 기준값은 stt_eval 평가(2026-10-22)에서 정한 것이고, 설정(asr.filters)으로 바꿀 수 있다.
  ① VAD 게이트       → sensevoice.py (Silero VAD 기준값)
  ② 길이·에너지      말소리 0.3초 미만, RMS 0.003 미만
  ③ 충격음           최대 음량 ÷ RMS > 20 (딸깍 소리가 'Okay.' 환각을 만들었다)
  ④ 글자 속도        초당 글자 수 (ko 20, en 30) 를 넘으면 환각
  ⑤ 반복             같은 말이 4번 이상
  ⑥ 금지 문구        무음·잡음에서 자주 나오는 환각 문장
  ⑦ 글자 수          문장부호를 뺀 글자가 min_chars(2) 미만이면 버림. 단 "네·예·yes·no" 같은 대답은 통과
                     (계약 v2: 지속 소음이 '그.' 를 만들고, 그 가짜 글자 하나가 발언권 반납을 14초 미룬다)
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

import numpy as np

from ..common.config import Config
from ..common.types import SAMPLE_RATE

DEFAULT_SHORT_ALLOW = ("네", "예", "응", "아니", "아니요", "yes", "no", "ok", "okay")
DEFAULT_BLACKLIST = ("시청해 주셔서 감사합니다", "구독과 좋아요 부탁드립니다", "thanks for watching")


@dataclass
class FilterConfig:
    min_duration_s: float = 0.3
    min_rms: float = 0.003
    max_crest: float = 20.0
    max_chars_per_s: dict[str, float] = field(default_factory=lambda: {"ko": 20.0, "en": 30.0})
    max_repeat: int = 4
    min_chars: int = 2
    short_allow: tuple[str, ...] = DEFAULT_SHORT_ALLOW
    blacklist: tuple[str, ...] = DEFAULT_BLACKLIST

    @classmethod
    def from_config(cls, config: Config) -> FilterConfig:
        """설정의 asr.filters 섹션에서 만든다. 없는 값은 기본값."""
        base = cls()
        rate = config.get("max_chars_per_s") or {}
        return cls(
            min_duration_s=float(config.get("min_duration_s", base.min_duration_s)),
            min_rms=float(config.get("min_rms", base.min_rms)),
            max_crest=float(config.get("max_crest", base.max_crest)),
            max_chars_per_s={**base.max_chars_per_s, **{k: float(v) for k, v in rate.items()}},
            max_repeat=int(config.get("max_repeat", base.max_repeat)),
            min_chars=int(config.get("min_chars", base.min_chars)),
            short_allow=tuple(str(s) for s in (config.get("short_allow") or base.short_allow)),
            blacklist=tuple(str(s) for s in (config.get("blacklist") or base.blacklist)),
        )


def _normalize(text: str) -> str:
    return re.sub(r"[\s.,!?。！？…~]+", " ", text).strip().lower()


def _letters(text: str) -> str:
    """문장부호·공백을 뺀 글자만."""
    return re.sub(r"[\W_]+", "", text)


def _has_repetition(text: str, n: int) -> bool:
    words = text.split()
    run = 1
    for a, b in itertools.pairwise(words):
        run = run + 1 if a == b else 1
        if run >= n:
            return True
    # 띄어쓰기 없이 반복되는 짧은 조각 (예: "하하하하하", "네네네네")
    compact = _letters(text)
    return re.search(r"(.{1,4})\1{" + str(n - 1) + ",}", compact) is not None


def crest_factor(samples: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(samples)))) if len(samples) else 0.0
    return float(np.max(np.abs(samples))) / rms if rms > 0 else 0.0


def reject_reason(text: str, samples: np.ndarray, cfg: FilterConfig, lang: str = "ko",
                  speech: np.ndarray | None = None) -> str | None:
    """버려야 하면 이유를, 통과하면 None 을 돌려준다.

    samples: 인식에 넣은 소리 (앞뒤 여유 포함일 수 있음)
    speech:  VAD 가 말소리로 판단한 원래 구간 (여유 제외). 길이·에너지·충격음은 이걸로 본다.
    """
    if not text.strip():
        return "empty"
    core = speech if speech is not None else samples
    if len(core) / SAMPLE_RATE < cfg.min_duration_s:
        return "too_short"
    if len(core) and float(np.sqrt(np.mean(np.square(core)))) < cfg.min_rms:
        return "low_energy"
    if crest_factor(core) > cfg.max_crest:
        return "impulsive"
    duration = len(samples) / SAMPLE_RATE
    chars = len(text.replace(" ", ""))
    limit = cfg.max_chars_per_s.get(lang, cfg.max_chars_per_s["ko"])
    if duration > 0 and chars / duration > limit:
        return "too_many_chars"
    if _has_repetition(text, cfg.max_repeat):
        return "repetition"
    norm = _normalize(text)
    if any(norm == _normalize(b) for b in cfg.blacklist):
        return "blacklist"
    if len(_letters(text)) < cfg.min_chars and norm not in {_normalize(a) for a in cfg.short_allow}:
        return "too_few_chars"
    return None
