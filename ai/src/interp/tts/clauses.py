"""글을 구(句) 단위로 나눈다. 소리를 조각으로 내려고 (계약 v2 4절 ㉯ 방식).

Supertonic 3 는 문장이 여럿이어도 소리를 끝에 한 번에 돌려준다 (2026-10-27 확인: 3문장 → 콜백 1번).
그래서 래퍼가 글을 구로 나눠 여러 번 합성하고, 구 하나가 끝날 때마다 조각으로 내보낸다.
첫 구가 짧을수록 첫 소리가 빨리 난다. Pi 실측에서 구 하나(짧은 문장) 합성이 1~2초였다.

규칙
  - 쉼표·마침표·물음표 등 뒤에 공백이 오거나 글이 끝나는 자리에서 자른다 ("1,000" 처럼 숫자 안은 안 자른다)
  - 너무 짧은 구(min_chars 미만, 예: "Yes,")는 다음 구에 붙인다
  - 문장부호가 없어 max_chars 를 넘는 구는 공백 자리에서 나눈다
"""
from __future__ import annotations

import re

CLAUSE_END = re.compile(r"[,.!?;:，。！？]+(?=\s|$)")


def split_clauses(text: str, max_chars: int = 60, min_chars: int = 6) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    pieces: list[str] = []
    pos = 0
    for m in CLAUSE_END.finditer(text):
        pieces.append(text[pos:m.end()].strip())
        pos = m.end()
    if text[pos:].strip():
        pieces.append(text[pos:].strip())

    out: list[str] = []
    for piece in pieces:
        for part in _split_long(piece, max_chars):
            if out and len(out[-1]) < min_chars:  # 앞 구가 너무 짧으면 붙인다
                out[-1] = f"{out[-1]} {part}"
            else:
                out.append(part)
    if len(out) > 1 and len(out[-1]) < min_chars:  # 마지막 구가 너무 짧으면 앞에 붙인다
        last = out.pop()
        out[-1] = f"{out[-1]} {last}"
    return out


def _split_long(piece: str, max_chars: int) -> list[str]:
    if len(piece) <= max_chars:
        return [piece]
    words = piece.split(" ")
    out, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        out.append(cur)
    return out
