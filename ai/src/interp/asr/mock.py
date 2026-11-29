"""목 ASR. 모델 없이 계약과 같은 모양으로 돈다. 백엔드·화면 개발, 시연 리허설, 단위 테스트용.

들어온 소리가 every_s 초 쌓일 때마다 대본(script)의 다음 문장을 내고, stop() 때 남은 소리가 있으면 한 번 더 낸다.
"""
from __future__ import annotations

import itertools

from ..common.config import Config
from ..common.errors import NotReady, WrapperError
from ..common.types import SAMPLE_RATE, SAMPLE_WIDTH, Lang, Utterance, check_lang
from .base import OnUtterance, Transcriber

DEFAULT_SCRIPT = {
    "ko": ["잠깐 멈춰 주세요.", "안전모를 꼭 착용하세요.", "혹시 다친 사람 있습니까?"],
    "en": ["Please stop for a moment.", "Make sure to wear your hard hat.", "Is anyone hurt?"],
}


class MockTranscriber(Transcriber):
    name = "mock"

    def __init__(self, config: Config):
        super().__init__(config)
        self._script = config.get("mock.script")
        self._every_bytes = int(float(config.get("mock.every_s", 1.0)) * SAMPLE_RATE * SAMPLE_WIDTH)
        self._cycle = None
        self._lang: Lang | None = None
        self._on: OnUtterance | None = None
        self._bytes = 0
        self._fed = 0  # start() 뒤 넣은 바이트. 말 끝 자리를 알려 준다

    def load(self) -> None:
        self.is_ready = True

    def start(self, lang: Lang, on_utterance: OnUtterance) -> None:
        if not self.is_ready:
            raise NotReady("load() 먼저")
        check_lang(lang)
        if self._lang is not None:
            raise WrapperError("이미 시작된 상태입니다 (stop() 먼저)")
        self._cycle = itertools.cycle(self._script or DEFAULT_SCRIPT[lang])
        self._lang, self._on, self._bytes, self._fed = lang, on_utterance, 0, 0

    def feed(self, pcm: bytes) -> None:
        if not self.is_ready:
            raise NotReady("load() 먼저")
        if self._lang is None:
            raise WrapperError("start() 전에 feed() 를 불렀습니다")
        self._bytes += len(pcm)
        self._fed += len(pcm)
        while self._bytes >= self._every_bytes:
            self._bytes -= self._every_bytes
            self._say(self._fed - self._bytes)

    def stop(self) -> None:
        if self._lang is not None and self._bytes:
            self._say(self._fed)
        self._lang = None

    def _say(self, end_bytes: int) -> None:
        self._on(Utterance(next(self._cycle), self._lang, end_bytes / (SAMPLE_RATE * SAMPLE_WIDTH)))
