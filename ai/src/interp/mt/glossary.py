"""현장 용어집 (명세서 필수 기능).

계약 v2 3절: 용어집 파일을 읽어 객체로 넘기는 것은 백엔드, 어느 용어를 넣을지 고르는 것은 MT 래퍼.
이 파일이 그 "객체"의 모양이다. 백엔드는 Glossary.load(경로) 로 만들어 translate() 에 넘기면 된다.

파일 형식 (yaml 목록):
    - ko: 무전기
      en: radio
      note: 설명 (선택)

쓰는 곳
1. 번역 프롬프트: 원문에 나온 용어만 골라 "크레인 -> crane" 모양으로 넣는다 (select)
2. 번역 결과 검증: 지시한 번역어가 실제로 들어갔는지 (missing)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..common.errors import ConfigError
from ..common.types import LANGS, Lang


@dataclass(frozen=True)
class GlossaryEntry:
    terms: dict[str, str]  # 언어 코드 → 용어
    note: str = ""


@dataclass
class Glossary:
    entries: list[GlossaryEntry] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path | None) -> Glossary:
        if path is None or not Path(path).is_file():
            return cls([])
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or []
        if not isinstance(raw, list):
            raise ConfigError(f"용어집은 항목 목록이어야 합니다: {path}")
        entries = []
        for item in raw:
            terms = {k: str(v).strip() for k, v in item.items() if k in LANGS and v}
            if terms:
                entries.append(GlossaryEntry(terms, str(item.get("note", ""))))
        return cls(entries)

    def __len__(self) -> int:
        return len(self.entries)

    def find(self, text: str, src: Lang, tgt: Lang) -> list[tuple[str, str]]:
        """text 에 나온 src 용어와 그 tgt 번역어 쌍. 긴 용어부터 (부분 겹침 방지)."""
        lowered = text.lower()
        pairs = [
            (e.terms[src], e.terms[tgt])
            for e in self.entries
            if src in e.terms and tgt in e.terms and e.terms[src].lower() in lowered
        ]
        return sorted(pairs, key=lambda p: len(p[0]), reverse=True)

    def select(self, text: str, src: Lang, tgt: Lang, limit: int = 5) -> list[tuple[str, str]]:
        """프롬프트에 넣을 용어: 원문에 나온 것만, 긴 것 우선, 최대 limit 개 (계약 v2 3절)."""
        return self.find(text, src, tgt)[:limit]

    @staticmethod
    def missing(translated: str, pairs: list[tuple[str, str]]) -> list[str]:
        """지시했는데 번역문에 안 들어간 번역어."""
        lowered = translated.lower()
        return [target for _, target in pairs if target.lower() not in lowered]
