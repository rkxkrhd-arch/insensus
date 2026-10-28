"""Kiwi 사용자 사전에 넣을 현장 단어 (용어집 glossary.yaml · 은어집 slang.yaml).

사전에 넣은 말은 Kiwi 가 "있는 말"로 본다. 그래서
1. 비슷하게 잘못 들린 말을 그 말로 고칠 후보가 생긴다 (트레인 → 크레인)
2. 제대로 들린 은어를 다른 말로 고치지 않는다 (곰방 → 공방 을 막음)
두 가지 모두 2026-10-28 노트북 시험에서 확인했다 (S15P31E111-112).

넣는 것: 항목의 ko 와 forms. 명사로 넣는다 (점수 0. -3·-6 은 교정이 줄고 띄어쓰기는 나아지지 않았다).
빼는 것: 끝이 -다·-요 인 항목(동사구·지시 구절)과 그 forms, 띄어 쓴 말, 한 글자 말,
        띄어 쓴 표제어를 붙여 쓴 꼴 ("고소 작업" 의 "고소작업". 넣으면 띄어쓰기가 붙어 버린다).
misheard·misheard_ctx 는 넣지 않는다. 잘못 들린 말을 "있는 말"로 만들면 고칠 수 없게 된다.
"""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import yaml

from ..common.errors import ConfigError

_PREDICATE_ENDINGS = ("다", "요")


def load_user_words(paths: Iterable[str | Path | None]) -> list[str]:
    """파일들에서 사용자 사전에 넣을 말을 순서대로, 중복 없이 모은다. 없는 파일은 건너뛴다."""
    words: dict[str, None] = {}
    for path in paths:
        if path is None or not Path(path).is_file():
            continue
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or []
        if not isinstance(raw, list):
            raise ConfigError(f"용어집·은어집은 항목 목록이어야 합니다: {path}")
        for item in raw:
            ko = str(item.get("ko") or "").strip()
            if not ko or ko.endswith(_PREDICATE_ENDINGS):
                continue
            joined = ko.replace(" ", "") if " " in ko else None
            for word in [ko, *(str(f).strip() for f in item.get("forms") or [])]:
                if len(word) >= 2 and " " not in word and word != joined:
                    words.setdefault(word)
    return list(words)


def add_user_words(kiwi, words: Iterable[str]) -> int:
    """kiwi 사용자 사전에 명사로 넣는다. 새로 들어간 수를 돌려준다 (이미 있는 말은 Kiwi 가 False 를 낸다)."""
    return sum(bool(kiwi.add_user_word(w, "NNG", 0)) for w in words)
