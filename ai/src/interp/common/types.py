"""세 래퍼가 함께 쓰는 이름. 계약 v2(docs/model-wrapper-v2.md) 5절의 공통 부분이다."""
from __future__ import annotations

from typing import Literal, NamedTuple

from .errors import UnsupportedLanguageError

Lang = Literal["ko", "en"]
LANGS: tuple[str, ...] = ("ko", "en")

# 소리의 모양 (계약 2절): 1초에 16000번 잰 값, 모노, 16비트 작은 쪽 먼저(int16 little-endian)
SAMPLE_RATE = 16_000
SAMPLE_WIDTH = 2
BLOCK_MS = 20                                            # 백엔드 마이크가 내는 블록 길이
BLOCK_BYTES = SAMPLE_RATE * SAMPLE_WIDTH * BLOCK_MS // 1000  # 640


class Utterance(NamedTuple):
    """ASR 래퍼가 문장 하나를 확정할 때마다 백엔드에 건네는 것."""

    text: str
    lang: Lang


def other(lang: Lang) -> Lang:
    """통역 상대 언어."""
    return "en" if lang == "ko" else "ko"


def check_lang(lang: str) -> Lang:
    if lang not in LANGS:
        raise UnsupportedLanguageError(f"지원하지 않는 언어입니다: {lang!r} (가능: {', '.join(LANGS)})")
    return lang  # type: ignore[return-value]
