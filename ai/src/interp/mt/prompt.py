"""번역 프롬프트와 토큰 예산.

v1 (2026-10-19): Pi 에서 동작 확인한 두 줄 지시문. 용어집 없음.
v2 (2026-10-27): 용어집 줄 추가. 용어는 "크레인 -> crane" 모양 (하나당 4.7토큰, 계약 v2 측정에서 가장 쌈).
    용어가 없으면 v1 과 글자까지 같아서, 용어집이 안 걸린 문장의 번역은 v1 과 똑같이 나온다.

토큰 예산 (계약 v2 3절): 모델에 넣는 전부가 max_input_tokens(128) 를 넘으면 첫 조각이 1.3초 → 10.5초.
    넘을 것 같으면 ① 용어를 짧은 것부터 뺀다 ② 다 빼도 넘으면 그대로 간다 (느려도 번역은 나온다).
"""
from __future__ import annotations

from collections.abc import Callable

from ..common.types import Lang

PROMPT_VERSION = "v2"
LANG_NAMES = {"ko": "Korean", "en": "English"}


def build_prompt(text: str, src: Lang, tgt: Lang, terms: list[tuple[str, str]] | None = None) -> str:
    lines = [
        f"Translate the following {LANG_NAMES[src]} text into {LANG_NAMES[tgt]}.",
        "Output only the translation.",
    ]
    if terms:
        lines.append("Terms: " + "; ".join(f"{a} -> {b}" for a, b in terms))
    lines += ["", text]
    return "\n".join(lines)


def fit_prompt(text: str, src: Lang, tgt: Lang, terms: list[tuple[str, str]],
               count: Callable[[str], int], limit: int | None) -> tuple[str, list[tuple[str, str]], int]:
    """예산에 맞춘 (프롬프트, 실제로 넣은 용어, 토큰 수).

    count 는 '모델에 실제로 들어가는 전부'를 세는 함수여야 한다 (대화 표식 포함).
    terms 는 긴 것 우선으로 정렬돼 있다고 보고, 넘치면 끝(짧은 것)부터 뺀다.
    """
    terms = list(terms)
    prompt = build_prompt(text, src, tgt, terms)
    n = count(prompt)
    while limit is not None and n > limit and terms:
        terms.pop()
        prompt = build_prompt(text, src, tgt, terms)
        n = count(prompt)
    return prompt, terms, n
