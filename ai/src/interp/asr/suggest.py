"""오인식 의심 단어와 교정 후보 (S15P31E111-111).

확정 문장에서 현장 용어를 잘못 알아들은 듯한 곳을 찾아 (위치, 들은 말, 후보 최대 3개)를 돌려준다.
문장은 바꾸지 않는다. 자동으로 고치지 않고, 화면에서 사용자가 후보를 골라야 바뀐다.

방법은 eval/term_suggest.py(S15P31E111-118)의 발음 기반 편집 거리를 옮겼다.
  1. 들은 글의 구간(어절 앞부분 = 조사 떼기, 다음 어절 앞부분까지 붙이기)을 발음 열쇠로 바꾼다.
     한국어: 연음, 받침 대표음, 예사·된·거센소리를 한 기호로, 울림소리 뒤 ㅎ 약화. 영어: 철자 규칙만 (발음 사전 없음)
  2. 용어마다 가중 편집 거리 ÷ 긴 쪽 길이 (0~1). 비슷한 소리끼리 바꾸는 값은 0.5
  3. 가장 가까운 용어가 theta(0.2) 이하이면 의심. theta + 0.2 안의 용어 최대 3개가 후보
  -118 시험(용어 21개): 정답이 후보 3개 안 ko 90%·en 82%, 정상 낱말 거짓 밑줄 ko 0.5%·en 0.6%.

-118 에 더한 것: 용어집의 forms 도 용어로 본다. misheard 와 같은 말은 거리와 상관없이 의심하고,
misheard_ctx 는 같은 문장에 context 의 말이 있을 때만 의심한다 (glossary.yaml 머리 주석).
은어집은 바르게 들은 말로만 보고 후보에는 넣지 않는다 (load_suggester 의 known_paths).
-118 이 제안한 자동 보정 띠(거리 0.1 이하)는 넣지 않았다. 고치는 것은 사용자다.

실제 STT(eval/asr spkA 한국어 50문장, 2026-11-02 노트북): 놓친 핵심어 중 용어집에 있는 13개에서 정답 후보 12개,
밑줄 18개 모두 맞음, 바르게 들은 문장 16개에 밑줄 0. 음절 반복("감 독 독 관")은 _spans·_collapse 가 맡는다.
영어는 17개 중 12개, 거짓 밑줄 3개. en_misheard 를 빼면 5개다 (철자 규칙만 쓴다). 어미 맞추기(_en_stem)가 signals→signaler 를 잡는다.
theta 를 0.25 로 풀면 놓침은 ko·en 한 개씩 줄지만 거짓 밑줄이 ko 0→4, en 3→9 로 는다 (misheard 없이 잰 값).
이 50문장은 용어집을 만든 STT 시험과 같은 문장이라 판정용 값이 아니다.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import yaml

from ..common.errors import ConfigError
from ..common.types import Lang

THETA = 0.2        # 가장 가까운 용어가 이 거리 이하이면 의심 (-118 운영점, ko·en 같음)
CAND_SLACK = 0.2   # 후보는 theta + 이만큼 안의 용어만. 너무 먼 용어는 띄우지 않는다
MAX_CANDS = 3


@dataclass(frozen=True)
class Candidate:
    term: str          # 바꿀 글자 그대로 (용어집 ko·forms 또는 en)
    distance: float    # 0~1. misheard 로 찾은 것은 0


@dataclass(frozen=True)
class Suspect:
    start: int         # text[start:end] 가 들은 말
    end: int
    heard: str
    candidates: tuple[Candidate, ...]


# ---------------------------------------------------------------- 한글 풀기
_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_JONG = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]


def _hangul(s: str) -> list[list[str]]:
    """음절마다 [초성, 중성, 종성]. 한글이 아닌 글자는 [글자]."""
    out = []
    for ch in s:
        c = ord(ch) - 0xAC00
        out.append([_CHO[c // 588], _JUNG[c % 588 // 28], _JONG[c % 28]] if 0 <= c < 11172 else [ch])
    return out


def surf(s: str) -> str:
    """겉모양 비교용: 소문자, 띄어쓰기·하이픈 없앰. 이것이 용어와 같으면 바르게 알아들은 것."""
    return re.sub(r"[\s\-]", "", s.lower())


# ---------------------------------------------------------------- 발음 열쇠
# 연음: 받침이 다음 음절 첫소리 ㅇ 자리로 넘어간다. 겹받침은 뒤 자음만, ㅎ 받침은 소리가 없어진다 (표준 발음법 제12·13·14항)
_LINK = {"ㄳ": ("ㄱ", "ㅆ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("ㄴ", ""), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"), "ㄼ": ("ㄹ", "ㅂ"),
         "ㄽ": ("ㄹ", "ㅆ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅀ": ("ㄹ", ""), "ㅄ": ("ㅂ", "ㅆ"), "ㅎ": ("", ""), "ㅇ": ("ㅇ", "")}
# 첫소리: 예사·된·거센소리를 한 기호로 (무전기→무정낀). ㅇ 은 소리 없음
_ONSET = {**dict.fromkeys("ㄱㄲㅋ", "K"), **dict.fromkeys("ㄷㄸㅌ", "T"), **dict.fromkeys("ㅂㅃㅍ", "P"), **dict.fromkeys("ㅈㅉㅊ", "C"),
          **dict.fromkeys("ㅅㅆ", "S"), "ㄴ": "N", "ㄹ": "L", "ㅁ": "M", "ㅎ": "H", "ㅇ": ""}
# 받침 대표음 7개 (제8~11항). 첫소리와 다른 기호(_)
_CODA = {**dict.fromkeys("ㄱㄲㅋㄳㄺ", "K_"), **dict.fromkeys("ㄴㄵㄶ", "N_"), **dict.fromkeys("ㄷㅅㅆㅈㅊㅌㅎ", "T_"),
         **dict.fromkeys("ㄹㄼㄽㄾㅀ", "L_"), **dict.fromkeys("ㅁㄻ", "M_"), **dict.fromkeys("ㅂㅍㅄㄿ", "P_"), "ㅇ": "NG_"}


def _ko_vowel(cho: str, jung: str) -> str:
    if jung in "ㅐㅔ":
        return "E"
    if jung == "ㅖ":
        return "YE" if cho in "ㅇㄹ" else "E"   # 제5항: 예·례 밖의 ㅖ 는 [ㅔ]로도 소리 낸다
    if jung == "ㅒ":
        return "YE"
    if jung in "ㅚㅙㅞ":
        return "WE"
    return jung


def _key_ko(s: str) -> list[str]:
    syls = _hangul(surf(s))
    out: list[str] = []
    for i, syl in enumerate(syls):
        if len(syl) == 1:
            out.append(syl[0])
            continue
        cho, jung, jong = syl
        nxt = syls[i + 1] if i + 1 < len(syls) else None
        if jong in ("ㄴ", "ㄹ", "ㅁ", "ㅇ") and nxt and len(nxt) == 3 and nxt[0] == "ㅎ":
            nxt[0] = "ㅇ"   # 울림소리 받침 뒤 ㅎ 은 말할 때 거의 안 들린다 (전화→[저놔], 신호→[시노])
        if jong and nxt and len(nxt) == 3 and nxt[0] == "ㅇ":
            jong, move = _LINK.get(jong, ("", jong))
            if move:
                nxt[0] = move
        out += [x for x in (_ONSET[cho], _ko_vowel(cho, jung), _CODA.get(jong, "")) if x]
    return out


_EN_DIGRAPH = [("ph", "f"), ("ck", "k"), ("sh", "S"), ("ch", "C"), ("th", "T"), ("qu", "kw"), ("wr", "r"), ("kn", "n"),
               ("gh", ""), ("x", "ks")]
_EN_CLASS = {**dict.fromkeys("bp", "P"), **dict.fromkeys("dtT", "T"), **dict.fromkeys("gkq", "K"), **dict.fromkeys("fv", "F"),
             **dict.fromkeys("sz", "s"), **dict.fromkeys("jC", "C"), "y": "i"}


def _key_en(s: str) -> list[str]:
    w = re.sub(r"[^a-z]", "", s.lower())
    for a, b in _EN_DIGRAPH:
        w = w.replace(a, b)
    w = re.sub(r"c(?=[eiy])", "s", w).replace("c", "k")
    if len(w) > 2 and w[-1] == "e" and w[-2] not in "aeiou":
        w = w[:-1]   # 끝 묵음 e
    out: list[str] = []
    for ch in w:
        x = _EN_CLASS.get(ch, ch)
        if not out or out[-1] != x:
            out.append(x)   # 겹글자는 하나로
    return out


def phone_key(s: str, lang: Lang) -> list[str]:
    return _key_ko(s) if lang == "ko" else _key_en(s)


# ---------------------------------------------------------------- 편집 거리
# 바꾸는 값 0.5: 받침 비음끼리·파열음끼리(불파음이라 잘 안 들린다), 자주 헷갈리는 모음, 영어 모음끼리, m·n
_NEAR = [("N_", "NG_"), ("N_", "M_"), ("M_", "NG_"), ("K_", "T_"), ("K_", "P_"), ("T_", "P_"),
         ("ㅓ", "ㅗ"), ("ㅗ", "ㅜ"), ("ㅜ", "ㅡ"), ("E", "YE"), ("m", "n"), *((a, b) for a in "aeiou" for b in "aeiou" if a < b)]
_SUBS: dict[str, dict[str, float]] = {}
for _a, _b in _NEAR:
    _SUBS.setdefault(_a, {})[_b] = _SUBS.setdefault(_b, {})[_a] = 0.5
_INDELS = {"H": 0.5}   # 첫소리 ㅎ 은 모음 사이에서 약해진다 (신호수→신오수)
_MIN_INDEL = 0.5
_INF = float("inf")


def _near_classes(pairs: list[tuple[str, str]]) -> dict[str, str]:
    """_NEAR 로 이어진 기호를 한 갈래로 묶는다 (거리 하한용)."""
    rep: dict[str, str] = {}

    def find(x: str) -> str:
        while rep.get(x, x) != x:
            x = rep[x]
        return x

    for a, b in pairs:
        rep[find(a)] = find(b)
    return {x: find(x) for p in pairs for x in p}


_CLASS = _near_classes(_NEAR)
_SLOT: dict[str, int] = {}   # 기호마다 64비트 칸. 열쇠 하나에 같은 기호가 64번 넘게 나오지 않는다
_SLOT_BITS = 64


def _unary(key: list[str], cls: dict[str, str] | None) -> int:
    """기호(갈래)의 k 번째 출현을 비트 하나로. 두 값의 AND 의 비트 수 = 기호별 min(개수) 의 합."""
    u, seen = 0, {}
    for x in key:
        x = cls.get(x, x) if cls else x
        i = seen.get(x, 0)
        seen[x] = i + 1
        u |= 1 << (_SLOT.setdefault(x, len(_SLOT)) * _SLOT_BITS + i)
    return u


def _edit(a: list[str], b: list[str], limit: float = _INF, band: int | None = None) -> float:
    """편집 거리. 값이 limit 이하이면 정확하고, 넘으면 INF 일 수 있다.
    band: |i − j| ≤ band 인 칸만 채운다 (넣고 빼는 값이 모두 c 이상이면 band = limit / c 밖은 limit 를 넘는다)."""
    nb = len(b)
    band = nb if band is None else band
    ins = [_INDELS.get(y, 1.0) for y in b]
    prev = [0.0] + [_INF] * nb
    for j in range(1, min(nb, band) + 1):
        prev[j] = prev[j - 1] + ins[j - 1]
    for i, x in enumerate(a, 1):
        lo, hi = max(1, i - band), min(nb, i + band)
        if lo > hi:
            return _INF
        dx = _INDELS.get(x, 1.0)
        near = _SUBS.get(x, {})
        cur = [_INF] * (nb + 1)
        if i <= band:
            cur[0] = prev[0] + dx
        left = low = cur[lo - 1]
        for j in range(lo, hi + 1):   # min() 대신 비교 (가장 자주 도는 곳)
            v = prev[j] + dx
            w = left + ins[j - 1]
            if w < v:  # noqa: PLR1730 — min() 보다 빠르다 (-118 3바퀴)
                v = w
            y = b[j - 1]
            w = prev[j - 1] + (0.0 if x == y else near.get(y, 1.0))
            if w < v:  # noqa: PLR1730
                v = w
            cur[j] = v
            left = v
            if v < low:  # noqa: PLR1730
                low = v
        if low > limit:   # 줄의 최솟값은 다음 줄에서 줄지 않는다
            return _INF
        prev = cur
    return prev[nb]


# ---------------------------------------------------------------- 용어 목록
_WORD = re.compile(r"[^\s.,!?。！？…~\"'“”‘’()]+")


def _words(text: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), m.group()) for m in _WORD.finditer(text)]


_MAX_SHORT_RUN = 3   # 사이에 끼울 한 글자 어절 수 상한


def _spans(text: str, lang: Lang) -> Iterator[tuple[int, int, str]]:
    """후보 구간 (시작, 끝, 글). ko: 어절 앞부분(조사 떼기), 다음 어절 앞부분까지 붙이기. en: 낱말 1~3개 붙이기, 끝 s 떼기.

    ko 에서 다음 어절이 한 글자이면 그다음 어절까지 이어 붙인다 (최대 _MAX_SHORT_RUN 개).
    STT 가 용어를 음절마다 띄어 낼 때가 있다 ("감 독 독 관에게", eval/asr ko44).
    """
    ws = _words(text)
    for i, (s0, e0, w0) in enumerate(ws):
        if lang == "ko":
            for n in range(2, len(w0) + 1):
                yield s0, s0 + n, w0[:n]
            joined = w0
            for sj, _, wj in ws[i + 1:i + 2 + _MAX_SHORT_RUN]:
                for n in range(1, len(wj) + 1):
                    yield s0, sj + n, joined + wj[:n]
                if len(wj) > 1:
                    break
                joined += wj
        else:
            for n in (1, 2, 3):
                if i + n > len(ws):
                    break
                e, joined = ws[i + n - 1][1], "".join(w for _, _, w in ws[i:i + n])
                yield s0, e, joined
                if len(joined) > 3 and joined.lower().endswith("s"):
                    yield s0, e, joined[:-1]


_REPEAT = re.compile(r"([가-힣])\1+")
_REPEAT_END = re.compile(r"([가-힣])\1+$")


def _collapse(s: str) -> str | None:
    """바로 붙은 같은 음절을 하나로 접는다 (감독독관 → 감독관). 거리 잴 때만 쓰고 원문은 바꾸지 않는다.
    STT(CTC)가 음절을 한 번 더 낼 때가 있다 (eval/asr spkA: 사람람이, 걸어어야, 확인 인하세요).
    접을 것이 없거나 구간 끝에서 반복되면 None. 끝에서 접으면 다음 어절의 첫 음절까지 밑줄이 번진다
    ("구착기 기사님" 의 "구착기 기" → 굴착기 를 고르면 "굴착기사님")."""
    s = surf(s)
    if not _REPEAT.search(s) or _REPEAT_END.search(s):
        return None
    return _REPEAT.sub(r"\1", s)


_EN_SUFFIXES = ("ers", "ings", "ing", "er", "ed", "es", "s")
_MIN_STEM = 4   # 줄기가 이보다 짧으면 떼지 않는다 (curing → cur 처럼 짧은 열쇠는 아무 말에나 가까워진다)


def _en_stem(s: str) -> str | None:
    """끝 낱말의 흔한 어미를 뗀다 (signals → signal, signaler → signal). 뗄 것이 없으면 None.

    들은 말과 용어 둘 다 어미가 있을 때만 줄기끼리 잰다. 어미 없는 말을 줄기와 재면
    짧은 줄기가 아무 말에나 가까워져 거짓 밑줄이 는다 (단수형 열쇠로 해 보니 tell→tools, stay→stairs. 2026-11-02).
    """
    last = re.sub(r"[^a-z]", "", s.lower().split()[-1]) if s.split() else ""
    for suf in _EN_SUFFIXES:
        if not last.endswith(suf) or len(last) - len(suf) < _MIN_STEM:
            continue
        before = last[:-len(suf)]
        if suf == "es" and not before.endswith(("s", "x", "z", "ch", "sh")):   # glasses → glass, gloves 는 -s 로
            continue
        if suf == "s" and before.endswith(("s", "u", "i")):   # glass, radius, analysis 는 복수형이 아니다
            continue
        return s.rstrip()[:-len(suf)]
    return None


_Index = dict[int, list[tuple[list[str], str, int, int, int]]]   # 열쇠 길이 → [(열쇠, 용어, 갈래 비트, 기호 비트, ㅎ 수)]


def _index(index: _Index, k: list[str], term: str) -> None:
    index.setdefault(len(k), []).append((k, term, _unary(k, _CLASS), _unary(k, None), sum(x in _INDELS for x in k)))


@dataclass(frozen=True)
class _Misheard:
    term: str
    context: tuple[str, ...]   # 비어 있으면 늘 의심 (misheard). 있으면 이 말이 문장에 있을 때만 (misheard_ctx)


class Suggester:
    """한 언어의 용어 목록. suggest(text) 로 의심 단어와 후보를 찾는다.

    용어는 열쇠 길이별로 색인하고, 기호 개수로 구한 거리 하한이 상한을 넘는 용어는 거리를 재지 않는다
    (-118 3바퀴: 용어 300개 노트북 p90 ko 2.2ms·en 4.8ms).
    """

    def __init__(self, lang: Lang, terms: Iterable[str], misheard: dict[str, list[_Misheard]] | None = None,
                 known: Iterable[str] = (), theta: float = THETA, cand_slack: float = CAND_SLACK,
                 max_cands: int = MAX_CANDS):
        self.lang = lang
        self.theta, self.cap, self.max_cands = theta, min(1.0, theta + cand_slack), max_cands
        self.terms: list[str] = []
        self._surfs: set[str] = set()
        self._by_len: _Index = {}
        self._stem_by_len: _Index = {}   # en: 어미를 뗀 용어 (signaler → signal)
        for t in terms:
            self._add_term(t)
        self._misheard = misheard or {}
        # 사용자가 후보를 고른 횟수: 들은 말(겉모양) → {용어: 횟수} (S15P31E111-239, add_pick). 후보의 **순서**에만 쓴다
        self._picks: dict[str, dict[str, int]] = {}
        # 바르게 들은 말로만 보는 말 (은어집). 이 자리에는 밑줄을 치지 않지만 후보로는 띄우지 않는다
        self._surfs |= {surf(w) for w in known if w and w.strip()}

    def _add_term(self, t: str) -> None:
        t = (t or "").strip()
        if not t or surf(t) in self._surfs:
            return
        self._surfs.add(surf(t))
        self.terms.append(t)
        if self.lang == "en" and len(t) > 3 and t.lower().endswith("s"):
            # 복수형 용어의 단수형(glove, material)을 들으면 바르게 들은 것으로 본다.
            # 단수형을 거리 열쇠로도 넣어 보니 짧은 열쇠가 생겨 거짓 밑줄이 늘었다 (tell→tools, stay→stairs. 2026-11-02)
            self._surfs.add(surf(t[:-1]))
        _index(self._by_len, phone_key(t, self.lang), t)
        stem = _en_stem(t) if self.lang == "en" else None
        if stem:
            _index(self._stem_by_len, phone_key(stem, self.lang), t)

    def add_pick(self, heard: str, term: str, count: int = 1) -> None:
        """사용자가 heard 의 후보 가운데 term 을 골랐다 (S15P31E111-239). 다음에 **같은 말**이 밑줄로 나오면 term 이 다른 후보보다
        앞에 뜬다 - 여러 개를 골랐으면 많이 고른 순이다.

        ⚠️ 후보의 순서만 바꾼다. 밑줄을 긋는 규칙(어디에 치나 · 겹칠 때 무엇을 남기나)은 그대로다 - 밑줄이 늘면 그 문장이
           5~10초 보류된다. 그래서 add_misheard(그 말에 늘 밑줄을 친다)와 따로 둔다.
        suggest() 는 받아 적기 스레드에서 돌고 이 함수는 루프 스레드에서 불린다. 제자리에서 고치지 않고 새 사전으로 바꿔 끼운다.
        """
        heard, term = surf(heard), (term or "").strip()
        if not heard or not term or count <= 0:
            return
        mine = self._picks.get(heard, {})
        self._picks = {**self._picks, heard: {**mine, term: mine.get(term, 0) + int(count)}}

    def _picked_first(self, scored: list[tuple[float, str]], heard: str) -> list[tuple[float, str]]:
        """후보(거리순)에서 heard 에 대해 고른 적 있는 용어를 앞으로. 많이 고른 순, 같으면 원래 순서. 나머지는 그대로 뒤에."""
        mine = self._picks.get(surf(heard))
        if not mine:
            return scored
        return sorted(scored, key=lambda dt: -mine.get(dt[1], 0))   # sorted 는 순서를 지킨다 (안정 정렬)

    def add_misheard(self, heard: str, term: str) -> None:
        """사용자가 고른 교정(들은 말 → 용어)을 바로 반영한다 (S15P31E111-208). 다음 문장부터 그 말이 나오면
        거리와 상관없이 의심하고 term 을 거리 0 후보로 띄운다 (같은 말에 용어집 misheard 가 이미 있으면 그 뒤다).
        term 이 사전에 없으면 후보 색인에도 넣는다. 같은 쌍은 한 번만 - 용어집 misheard_ctx 의 쌍이면 문맥 조건이 남는다.

        suggest() 는 받아 적기 스레드에서 돌고 이 함수는 루프 스레드에서 불린다. _misheard 는 제자리에서 고치지 않고
        **새 사전으로 바꿔 끼운다** - 읽는 쪽은 옛 사전이든 새 사전이든 온전한 것을 본다. 후보 색인(_by_len 등)은
        제자리에서 늘리므로 _nearest 가 한 번 떠서(list) 돈다.
        """
        heard, term = surf(heard), (term or "").strip()
        if not heard or not term:
            return
        self._add_term(term)
        have = self._misheard.get(heard, [])
        if any(m.term == term for m in have):
            return
        self._misheard = {**self._misheard, heard: [*have, _Misheard(term, ())]}

    def __len__(self) -> int:
        return len(self.terms)

    def _nearest(self, k: list[str], ratio: float, index: _Index) -> list[tuple[float, str]]:
        """열쇠 k 에서 거리 ≤ ratio 인 용어 [(거리, 용어)]."""
        kc, ke, kh = _unary(k, _CLASS), _unary(k, None), sum(x in _INDELS for x in k)
        out = []
        for length, bucket in list(index.items()):   # add_misheard(_add_term) 가 루프 스레드에서 길이를 더할 수 있다
            n = max(len(k), length) or 1
            lim = ratio * n
            if abs(len(k) - length) * _MIN_INDEL > lim:   # 길이 차이만으로 넘는다
                continue
            for tk, term, tc, te, th in bucket:
                # 하한: 짝짓지 못한 자리 1 이상, 같은 갈래인데 기호가 다른 짝 0.5 이상, ㅎ 은 0.5 덜 든다
                if n - ((kc & tc).bit_count() + (ke & te).bit_count()) / 2 - (1 - _MIN_INDEL) * (kh + th) > lim:
                    continue
                d = _edit(k, tk, lim, int(lim / (1.0 if kh + th == 0 else _MIN_INDEL))) / n
                if d <= ratio:
                    out.append((d, term))
        return out

    def _near(self, keys: list[list[str]], ratio: float, stem_key: list[str] | None) -> list[tuple[float, str]]:
        """열쇠 여럿(원래 꼴, 반복을 접은 꼴)에서 용어마다 가장 가까운 거리.
        stem_key(en, 어미를 뗀 들은 말)는 어미를 뗀 용어하고만 잰다."""
        best: dict[str, float] = {}
        pairs = [(k, self._by_len) for k in keys] + ([(stem_key, self._stem_by_len)] if stem_key else [])
        for k, index in pairs:
            for d, t in self._nearest(k, ratio, index):
                if d < best.get(t, _INF):
                    best[t] = d
        return [(d, t) for t, d in best.items()]

    def _misheard_terms(self, span: str, text: str, heard: str) -> list[str]:
        # 들은 글자(띄어쓰기 포함)가 후보와 똑같으면 뺀다 ("수신 호" 는 의심하지만 바르게 쓴 "수신호" 는 그대로)
        terms = [m.term for m in self._misheard.get(surf(span), ())
                 if m.term != heard and (not m.context or any(c in text.lower() for c in m.context))]
        return list(dict.fromkeys(terms))   # "호크레인"·"호 크레인" 처럼 겉모양이 같은 misheard 가 둘이면 한 번만

    def suggest(self, text: str) -> list[Suspect]:
        """의심 단어 목록 (앞에서부터). 가까운 구간부터 고르고, 바르게 알아들은 용어·앞에서 고른 곳과 겹치지 않게 한다."""
        known: list[tuple[int, int]] = []
        props = []
        for s, e, span in _spans(text, self.lang):
            direct = self._misheard_terms(span, text, text[s:e])
            if not direct and surf(span) in self._surfs:
                known.append((s, e))
                continue
            keys = [phone_key(span, self.lang)]
            folded = _collapse(span) if self.lang == "ko" else None
            if folded:
                keys.append(phone_key(folded, self.lang))
            stem = _en_stem(span) if self.lang == "en" else None
            stem_key = phone_key(stem, self.lang) if stem else None
            # 의심할 곳(theta 안에 용어가 있는 곳)만 후보를 cap 까지 찾는다. 대부분의 구간은 앞 단계에서 끝난다
            if not direct and not any(round(d, 3) <= self.theta
                                      for d, _ in self._near(keys, self.theta + 5e-4, stem_key)):
                continue
            scored = [(0.0, t) for t in direct]
            scored += sorted((round(d, 3), t) for d, t in self._near(keys, self.cap, stem_key) if t not in direct)
            # 밑줄을 고르는 기준(거리 · 1등 후보)은 거리순 그대로 둔다. **보여 줄 순서**만 고른 적 있는 것을 앞으로 (-239)
            props.append((scored[0][0], s - e, s, e, scored[0][1], self._picked_first(scored, text[s:e])[:self.max_cands]))

        def blocked(s: int, e: int, top: str) -> bool:
            """바르게 알아들은 용어 자리와 겹치면 막는다. 단 그 자리를 통째로 품고 1등 후보가 더 긴 용어이면
            막지 않는다 (concrete 는 맞게 들었고 concrete bump → concrete pump).
            1등 후보가 그 자리의 복수형일 뿐이면 막는다 (be material → materials)."""
            def inside(a: int, b: int) -> bool:
                held = surf(text[a:b])
                return len(surf(top)) > len(held) and surf(top) != held + "s"
            return any(s < b and a < e and not (s <= a and b <= e and inside(a, b)) for a, b in known)

        taken: list[tuple[int, int]] = []
        out = []
        for _, _, s, e, top, cands in sorted(props, key=lambda p: p[:4]):
            if blocked(s, e, top) or any(s < b and a < e for a, b in taken):
                continue
            taken.append((s, e))
            out.append(Suspect(s, e, text[s:e], tuple(Candidate(t, d) for d, t in cands)))
        return sorted(out, key=lambda u: u.start)


# ---------------------------------------------------------------- 파일에서 만들기
def _read(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or []
    if not isinstance(raw, list):
        raise ConfigError(f"용어집·은어집은 항목 목록이어야 합니다: {path}")
    return raw


def _strs(v) -> list[str]:
    return [str(x).strip() for x in (v if isinstance(v, list) else [v] if v else []) if str(x).strip()]


def _existing(paths: Iterable[str | Path | None]) -> Iterator[Path]:
    for path in paths:
        if path is not None and Path(path).is_file():
            yield Path(path)


def load_suggester(lang: Lang, paths: Iterable[str | Path | None],
                   known_paths: Iterable[str | Path | None] = (),
                   extra_misheard: Iterable[tuple[str, str]] = (),
                   picks: Iterable[tuple[str, str, int]] = (), **kwargs) -> Suggester:
    """용어집 파일들(paths)로 한 언어의 Suggester 를 만든다. 없는 파일은 건너뛴다.

    ko: 항목의 ko 와 forms 가 용어, misheard·misheard_ctx(+context) 가 바로 의심할 말.
    en: 항목의 en 이 용어, en_misheard·en_misheard_ctx(+en_context) 가 바로 의심할 말.
    known_paths(은어집): 항목의 lang 과 forms 를 바르게 들은 말로만 본다. 후보에는 넣지 않는다.
      후보에도 넣으면 짧은 은어가 보통 말과 비슷하게 들려 거짓 밑줄이 는다
      (eval/asr spkA 실제 STT 50문장: 0개 → 8개. 바로→빠루, 바람이→바라시. 2026-11-02 S15P31E111-111).
      은어를 잘못 알아들은 꼴은 은어집 항목의 misheard 에 적는다. 그 항목은 후보로 띄운다.
    extra_misheard: 단말이 저장해 둔 사용자 교정 (들은 말, 용어) 쌍 (S15P31E111-208). misheard 와 같이 바로 의심하고,
      용어가 사전에 없으면 후보로도 넣는다.
    picks: 단말이 기억해 둔 (들은 말, 고른 용어, 횟수) (S15P31E111-239). 그 말의 후보에서 고른 용어를 앞에 보인다. 밑줄은 안 늘린다.
    """
    pre = "" if lang == "ko" else f"{lang}_"   # 오인식 키: ko 는 misheard, en 은 en_misheard

    def add_misheard(item: dict, head: str) -> None:
        ctx = tuple(c.lower() for c in _strs(item.get(f"{pre}context")))
        for heard, context in [*((h, ()) for h in _strs(item.get(f"{pre}misheard"))),
                               *((h, ctx) for h in _strs(item.get(f"{pre}misheard_ctx")))]:
            misheard.setdefault(surf(heard), []).append(_Misheard(head, context))

    terms: list[str] = []
    known: list[str] = []
    misheard: dict[str, list[_Misheard]] = {}
    for path in _existing(known_paths):
        for item in _read(path):
            head = str(item.get(lang) or "").strip()
            if head:
                known += [head, *(_strs(item.get("forms")) if lang == "ko" else [])]
                if item.get(f"{pre}misheard") or item.get(f"{pre}misheard_ctx"):
                    terms.append(head)   # 관찰된 오인식이 있는 은어만 후보가 된다
                    add_misheard(item, head)
    for path in _existing(paths):
        for item in _read(path):
            head = str(item.get(lang) or "").strip()
            if not head:
                continue
            terms.append(head)
            if lang == "ko":
                terms += _strs(item.get("forms"))   # forms 는 한국어 띄어쓰기 변형
            add_misheard(item, head)
    suggester = Suggester(lang, terms, misheard, known, **kwargs)
    for heard, term in extra_misheard:
        # 실행 중에 고른 것과 **같은 길**이다 (!127 리뷰). 용어집 misheard_ctx 로 뜬 후보를 골랐으면 같은 term 이 이미 있어
        # 건너뛰고 문맥 조건이 남는다 - 따로 넣으면 문맥 없는 쌍이 하나 더 생겨 그 말이 든 모든 문장에 밑줄이 붙는다
        suggester.add_misheard(heard, term)
    for heard, term, count in picks:
        suggester.add_pick(heard, term, count)   # 단말이 기억해 둔 (들은 말, 고른 용어, 횟수). 후보 순서에만 쓴다 (-239)
    return suggester
