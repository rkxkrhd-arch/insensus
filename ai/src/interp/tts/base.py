"""TTS 래퍼 인터페이스 (계약 v2 4절). 글자 → 소리.

    tts.load()                                   부팅 때 한 번
    tts.samplerate                               소리의 표본율. 모델마다 다르므로 래퍼가 알려 준다 (Supertonic 3: 44100)
    for pcm in tts.synthesize(text, "en"): …     int16 모노 바이트 조각. 첫 조각이 오자마자 이어폰으로 내보낸다
    tts.cancel()                                 진행자가 끼어들면. 같은 래퍼를 이어서 다시 쓸 수 있다

소리를 이어폰에 내는 것은 백엔드다 (첫 소리가 난 시각을 한곳에서 재야 해서).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..common.config import Config
from ..common.types import Lang


class Synthesizer(ABC):
    name = "base"
    samplerate: int = 0

    def __init__(self, config: Config):
        """config 는 설정의 tts 섹션이다."""
        self.config = config
        self.is_ready = False

    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def synthesize(self, text: str, lang: Lang) -> Iterator[bytes]:
        """소리를 조각으로 낸다. int16 리틀엔디언·모노·samplerate."""

    @abstractmethod
    def cancel(self) -> None: ...

    # ------------------------------------------------------------------ 편의

    def synthesize_all(self, text: str, lang: Lang) -> bytes:
        """조각을 다 모아 한 덩이로 (평가·도구용)."""
        return b"".join(self.synthesize(text, lang))
