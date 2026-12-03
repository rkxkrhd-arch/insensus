"""목 Transcriber. 모델 없이 계약대로 동작한다 (백엔드 개발·테스트용).

2초어치 오디오가 들어올 때마다 정해진 문장을 돌아가며 한 발화로 내보낸다.
"""
from __future__ import annotations

import itertools
from typing import Callable

from .contract import Lang, NotReady, Utterance, WrapperError

BYTES_PER_SECOND = 16000 * 2  # 16kHz · int16

DEFAULT_SCRIPT = {
    "ko": ["안녕하세요, 오늘 현장 안전 수칙을 설명하겠습니다.", "안전모를 꼭 착용하세요."],
    "en": ["Please wear your helmet at all times on this site.", "Where should I move these materials?"],
}


class MockTranscriber:
    def __init__(self, script: dict[str, list[str]] | None = None, seconds_per_utterance: float = 2.0):
        self.is_ready = True
        self._script = script or DEFAULT_SCRIPT
        self._threshold = int(seconds_per_utterance * BYTES_PER_SECOND)
        self._on: Callable[[Utterance], None] | None = None

    def load(self, lang: Lang = "ko") -> None:
        self.is_ready = True

    def start(self, lang: Lang, on_utterance: Callable[[Utterance], None]) -> None:
        if not self.is_ready:
            raise NotReady("준비 중")
        self._lang, self._on, self._received = lang, on_utterance, 0
        self._lines = itertools.cycle(self._script[lang])

    def feed(self, pcm: bytes) -> None:
        if self._on is None:
            raise WrapperError("start() 전에 feed()를 불렀습니다")
        self._received += len(pcm)
        if self._received >= self._threshold:
            self._received = 0
            self._on(Utterance(next(self._lines), self._lang))

    def stop(self) -> None:
        if self._on is not None and self._received > 0:  # 진행 중이던 발화를 확정
            self._on(Utterance(next(self._lines), self._lang))
        self._on = None
