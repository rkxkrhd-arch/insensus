"""MT 래퍼 인터페이스 (계약 v2 3절). 글자 → 다른 나라 말.

    mt.load()                                        부팅 때 한 번
    for piece in mt.translate(text, "ko", "en", glossary): …   조각이 나오는 대로. 모아서 구로 끊는 것은 백엔드
    mt.count_tokens(text, "ko", "en", glossary)      실제로 모델에 넣는 전부(지시문·대화 표식·용어집 포함)의 토큰 수
    mt.max_input_tokens                              이 값을 넘으면 첫 조각이 크게 늦어진다 (래퍼가 알려 준다)
    mt.cancel()                                      하던 번역을 멈춘다. 다른 스레드에서 불러도 된다

계약 v2 와 다른 점 하나: count_tokens 가 src·tgt 도 받는다. 지시문에 언어 이름이 들어가서 방향에 따라
토큰 수가 달라지기 때문이다. 용어집은 백엔드가 통째로 넘기고(Glossary 객체), 어느 용어를 넣을지는 래퍼가 고른다.
글자가 같은 말이면 번역이 필요 없다는 판단은 백엔드가 한다 (계약 3절).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..common.config import Config
from ..common.types import Lang
from .glossary import Glossary


class Translator(ABC):
    name = "base"
    #: 이 값을 넘는 입력은 첫 조각이 크게 늦어진다. 모델을 쥔 쪽(래퍼)이 알려 준다.
    max_input_tokens: int | None = None

    def __init__(self, config: Config, glossary: Glossary | None = None):
        """config 는 설정의 mt 섹션이다. glossary 는 백엔드가 호출 때 안 넘겼을 때 쓰는 기본 용어집."""
        self.config = config
        self.glossary = glossary or Glossary()
        self.max_glossary_terms = int(config.get("max_glossary_terms", 5))
        self.is_ready = False

    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def translate(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> Iterator[str]:
        """번역문을 조각으로 낸다. 조각은 임의의 지점에서 잘려 있을 수 있다."""

    @abstractmethod
    def count_tokens(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> int: ...

    @abstractmethod
    def cancel(self) -> None: ...

    # ------------------------------------------------------------------ 편의

    def translate_text(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> str:
        """조각을 다 모아 한 문자열로 (평가·도구용)."""
        return "".join(self.translate(text, src, tgt, glossary)).strip()

    def select_terms(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> list[tuple[str, str]]:
        """원문에 나온 용어만, 긴 것 우선, 최대 max_glossary_terms 개 (계약 3절)."""
        return (glossary or self.glossary).select(text, src, tgt, self.max_glossary_terms)
