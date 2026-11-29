from __future__ import annotations

from ..common.config import Config
from ..common.registry import load_class
from .base import Transcriber

REGISTRY = {
    "mock": "interp.asr.mock:MockTranscriber",
    "sensevoice": "interp.asr.sensevoice:SenseVoiceTranscriber",
}


def create_transcriber(config: Config) -> Transcriber:
    """전체 설정을 받아 asr.engine 에 맞는 ASR 래퍼를 만든다. 모델은 load() 때 올린다."""
    cls = load_class(REGISTRY, config.get("asr.engine", "mock"), "ASR")
    return cls(config.section("asr"))
