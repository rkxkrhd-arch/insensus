from __future__ import annotations

from ..common.config import Config
from ..common.registry import load_class
from .base import Synthesizer

REGISTRY = {
    "mock": "interp.tts.mock:MockSynthesizer",
    "supertonic": "interp.tts.supertonic:SupertonicSynthesizer",
}


def create_synthesizer(config: Config) -> Synthesizer:
    """전체 설정을 받아 tts.engine 에 맞는 TTS 래퍼를 만든다. 모델은 load() 때 올린다."""
    cls = load_class(REGISTRY, config.get("tts.engine", "mock"), "TTS")
    return cls(config.section("tts"))
