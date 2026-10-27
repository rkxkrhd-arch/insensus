"""목 번역. 사전에 있으면 그 번역을, 없으면 "[en] 원문" 을 단어 조각으로 흘려 준다. cancel 도 흉내 낸다."""
from __future__ import annotations

import time
from collections.abc import Iterator

from ..common.config import Config
from ..common.errors import InvalidInputError, NotReady
from ..common.types import Lang, check_lang
from .base import Translator
from .glossary import Glossary
from .prompt import fit_prompt


class MockTranslator(Translator):
    name = "mock"
    max_input_tokens = 128

    def __init__(self, config: Config, glossary: Glossary | None = None):
        super().__init__(config, glossary)
        self.latency_s = float(config.get("mock.latency_s", 0.0) or 0.0)  # 조각 하나마다 쉬는 시간
        self._cancelled = False

    def load(self) -> None:
        self.is_ready = True

    def _output(self, text: str, tgt: Lang) -> str:
        dictionary = self.config.get("mock.dictionary") or {}
        return dictionary.get(text) or f"[{tgt}] {text}"

    def _check(self, text: str, src: Lang, tgt: Lang) -> None:
        if not self.is_ready:
            raise NotReady("load() 먼저")
        check_lang(src)
        check_lang(tgt)
        if not text.strip():
            raise InvalidInputError("빈 글자는 번역할 수 없습니다")

    def translate(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> Iterator[str]:
        self._check(text, src, tgt)
        self._cancelled = False
        for i, word in enumerate(self._output(text, tgt).split(" ")):
            if self._cancelled:
                return
            time.sleep(self.latency_s)
            yield word if i == 0 else " " + word

    def count_tokens(self, text: str, src: Lang, tgt: Lang, glossary: Glossary | None = None) -> int:
        """근사치: 공백 단위 단어 수. 용어집 줄도 같은 식으로 센다."""
        self._check(text, src, tgt)
        terms = self.select_terms(text, src, tgt, glossary)
        return fit_prompt(text, src, tgt, terms, lambda p: len(p.split()), self.max_input_tokens)[2]

    def cancel(self) -> None:
        self._cancelled = True
