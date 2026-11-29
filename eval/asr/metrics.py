"""STT 평가 지표 계산 (외부 라이브러리 없이).

- 한국어: CER(글자 오류율)이 주 지표. 띄어쓰기·문장부호·대소문자는 무시한다.
- 영어: WER(단어 오류율)이 주 지표. 대소문자·문장부호·축약형(don't → do not)을 통일한 뒤 센다.
- 숫자 표기(9시/아홉 시, 10/ten)는 정답 후보(alternatives) 중 가장 가까운 것으로 채점한다.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

CONTRACTIONS = {
    "we're": "we are", "you're": "you are", "they're": "they are", "i'm": "i am",
    "it's": "it is", "that's": "that is", "there's": "there is", "let's": "let us",
    "don't": "do not", "doesn't": "does not", "didn't": "did not", "can't": "cannot",
    "won't": "will not", "isn't": "is not", "aren't": "are not", "wasn't": "was not",
    "i'll": "i will", "we'll": "we will", "you'll": "you will", "it'll": "it will",
}


def edit_distance(ref: Sequence, hyp: Sequence) -> int:
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1]


def normalize_ko(text: str) -> str:
    """글자만 남긴다 (공백·문장부호 제거, 영문은 소문자)."""
    return re.sub(r"\W+", "", text.lower())


def ko_words(text: str) -> list[str]:
    return re.sub(r"[^\w\s]+", " ", text.lower()).split()


def normalize_en(text: str) -> list[str]:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[.,]", "", t)  # a.m. → am, 1,000 → 1000
    for short, full in CONTRACTIONS.items():
        t = re.sub(rf"\b{re.escape(short)}\b", full, t)
    t = re.sub(r"[^\w\s']+", " ", t)  # 7:30 → 7 30
    t = t.replace("'", "")  # crane's → cranes (정답·결과 모두 같은 규칙)
    return t.split()


def score(lang: str, refs: list[str], hyp: str) -> dict:
    """정답 후보 중 가장 가까운 것으로 채점한다."""
    best = None
    for ref in refs:
        if lang == "ko":
            rc, hc = normalize_ko(ref), normalize_ko(hyp)
            rw, hw = ko_words(ref), ko_words(hyp)
        else:
            rw, hw = normalize_en(ref), normalize_en(hyp)
            rc, hc = " ".join(rw), " ".join(hw)
        result = {
            "ref_used": ref,
            "char_edits": edit_distance(rc, hc), "char_len": len(rc),
            "word_edits": edit_distance(rw, hw), "word_len": len(rw),
            "exact": rc == hc,
        }
        key = result["char_edits"] / max(1, result["char_len"]) if lang == "ko" \
            else result["word_edits"] / max(1, result["word_len"])
        if best is None or key < best[0]:
            best = (key, result)
    return best[1]


def keyword_hits(lang: str, keywords: list[str], hyp: str) -> tuple[int, list[str]]:
    """핵심어(안전 지시어 등)가 결과에 들어 있는지. (맞힌 수, 놓친 핵심어 목록)"""
    missed = []
    if lang == "ko":
        h = normalize_ko(hyp)
        missed = [k for k in keywords if normalize_ko(k) not in h]
    else:
        h = " " + " ".join(normalize_en(hyp)) + " "
        missed = [k for k in keywords if " " + " ".join(normalize_en(k)) + " " not in h]
    return len(keywords) - len(missed), missed
