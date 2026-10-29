from __future__ import annotations

from ..common.config import Config
from ..common.registry import load_class
from .base import Translator
from .glossary import Glossary

REGISTRY = {
    "mock": "interp.mt.mock:MockTranslator",
    "gemma": "interp.mt.gemma:GemmaTranslator",
    "quickmt": "interp.mt.quickmt:QuickMTTranslator",   # 미세조정 quickmt (CTranslate2). Pi 0.4~0.55초
}


def create_translator(config: Config) -> Translator:
    """전체 설정을 받아 mt.engine 에 맞는 번역 래퍼를 만든다.

    mt.glossary 에 적힌 파일을 기본 용어집으로 올린다. 백엔드가 translate() 에 용어집을 넘기면 그쪽이 우선이다.
    """
    cls = load_class(REGISTRY, config.get("mt.engine", "mock"), "MT")
    return cls(config.section("mt"), Glossary.load(config.path("mt.glossary")))
