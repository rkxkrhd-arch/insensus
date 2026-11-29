"""목 TTS. 글자 수에 비례한 길이의 조용한 삐 소리를 구마다 한 조각씩 낸다. cancel 도 흉내 낸다."""
from __future__ import annotations

import time
from collections.abc import Iterator

import numpy as np

from ..common.audio import float_to_pcm16
from ..common.config import Config
from ..common.errors import InvalidInputError, NotReady
from ..common.types import Lang, check_lang
from .base import Synthesizer
from .clauses import split_clauses


class MockSynthesizer(Synthesizer):
    name = "mock"

    def __init__(self, config: Config):
        super().__init__(config)
        self.samplerate = int(config.get("mock.samplerate", 24_000))
        self.seconds_per_char = float(config.get("mock.seconds_per_char", 0.06))
        self.latency_s = float(config.get("mock.latency_s", 0.0) or 0.0)  # 구 하나 합성하는 척 쉬는 시간
        self._cancelled = False

    def load(self) -> None:
        self.is_ready = True

    def synthesize(self, text: str, lang: Lang) -> Iterator[bytes]:
        if not self.is_ready:
            raise NotReady("load() 먼저")
        check_lang(lang)
        clauses = split_clauses(text)
        if not clauses:
            raise InvalidInputError("빈 글자는 소리로 만들 수 없습니다")
        self._cancelled = False
        for clause in clauses:
            if self._cancelled:
                return
            time.sleep(self.latency_s)
            n = int(self.samplerate * max(0.2, len(clause) * self.seconds_per_char))
            t = np.arange(n) / self.samplerate
            yield float_to_pcm16(0.05 * np.sin(2 * np.pi * 440 * t))

    def cancel(self) -> None:
        self._cancelled = True
