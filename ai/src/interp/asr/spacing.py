"""한국어 띄어쓰기 정리 (후처리).

SenseVoice 는 한국어를 토큰 단위로 띄어 쓴다 (예: "작업 이 끝나 는 공 고를").
번역(Gemma)과 화면 자막에 그대로 넘기면 읽기 어렵고 번역 품질에도 좋지 않아,
공백을 모두 지운 뒤 Kiwi 형태소 분석기(kiwipiepy)의 띄어쓰기 교정으로 다시 띄운다.

글자는 바꾸지 않고 공백만 바꾸므로 CER 은 그대로이고 어절 WER 만 달라진다 (112.8% → 29.6%, 2026-10-22).
kiwipiepy 가 없으면 경고를 한 번 남기고 원문을 그대로 돌려준다.

Kiwi 기본 설정은 오타·복합어 사전까지 올려 메모리를 약 500MB 더 쓴다. 띄어쓰기에는 필요 없으므로
light=True 로 빼면 +308MB 다 (2026-10-22 PC 측정). Pi 에서는 Gemma 와 메모리를 나눠 쓰므로 light 가 기본이다.

user_words 에 용어집·은어집 단어를 주면 Kiwi 사용자 사전에 넣는다 (user_words.py). 현장 용어가 한 어절로 붙는다
(타워 크레인 신호 수는 → 타워크레인 신호수는). STT 시험 50문장 어절 오류율 31.6% → 29.7% (2026-10-28 PC, light).

⚠️ STT 가 틀린 글에서는 Kiwi 가 여러 낱말을 한 어절로 붙여 버린다 (S15P31E111-75, 2026-11-02).
  STT "일는 오전 에 자 제가 들어 오니" → Kiwi "일는오전에자제가 들어오니"
그래서 Kiwi 가 **여러 덩어리(그중 두 글자 이상이 둘 넘게)를 한 어절로 붙인 곳만** 다시 본다.
그 어절 안에서 조사·어미 바로 뒤에 내용어(명사·동사 등)가 오면 거기를 띄운다 → "일는 오전에 자제가".
모든 어절에 이 규칙을 걸면 Kiwi 가 멀쩡한 낱말을 틀리게 분석한 곳까지 쪼갠다 (난간을 → 난 간을) — 그래서 의심스러운 곳만.
eval/asr 한국어 50문장 × 읽는 방법 2가지(100개), 2호기 SenseVoice 원문으로: 어절 오류율 28.8% → 28.4%, 나빠진 문장 0.
"""
from __future__ import annotations

import logging
import threading
from itertools import pairwise

from ..common.logging import log_event
from .user_words import add_user_words

logger = logging.getLogger("interp.asr")

# 다시 볼 어절: 원문의 덩어리를 이만큼 이상 붙였고, 그중 두 글자 이상인 덩어리가 이만큼 이상일 때.
# "바꾸 겠 습니다", "오후 에는" 처럼 정상적으로 붙는 것은 조사·어미 뒤에 내용어가 없어서 그대로 남는다.
GLUED_MIN_PIECES = 3
GLUED_MIN_LONG = 2
# 이 품사 뒤에 아래 품사가 붙어 있으면 띄운다 (한국어 띄어쓰기: 조사·어미 다음은 새 어절)
_BREAK_AFTER = frozenset({"JKS", "JKC", "JKG", "JKO", "JKB", "JKV", "JKQ", "JX", "JC", "EF", "EC", "ETM"})
_CONTENT = frozenset({"NNG", "NNP", "NNB", "NR", "NP", "VV", "VA", "MAG", "MM", "SN", "XR"})


_TRAILING = ".,?!…~\"'”’)]"
_SENTENCE_END = ".?!…"


def _ending_ends_at(tokens, edge: int) -> bool:
    """edge 자리에서 끝나는 형태소 가운데 종결 어미(EF)가 있나. tokens 는 Kiwi tokenize(어절) 결과."""
    return any(t.tag.split("-")[0] == "EF" and t.start + getattr(t, "len", len(t.form)) == edge for t in tokens)


def collapse_doubled_endings(text: str, endings: tuple[str, ...], tokenize) -> tuple[str, str]:
    """어절 끝에 종결 어미의 마지막 글자가 한 번 더 붙은 곳을 줄인다 (S15P31E111-232). (고친 글, 지운 글자들) 을 준다.

    안녕하세요요 → 안녕하세요.  STT 가 문장 끝 어미를 겹쳐 받아 적는 오류다. 뜻이 안 바뀌어서 밑줄로 묻지 않고 바로 고친다 -
    물으면 문장이 5~10초 보류된다. **Kiwi 띄어쓰기를 거친 글**에 건다 (KoSpacer.dedupe).

    줄이는 곳은 둘이고, 둘 다 **겹친 글자 바로 앞에서 종결 어미(EF)가 끝날 때만**이다 (tokenize = Kiwi tokenize).
      ① 어절 몸통(뒤 문장부호를 뗀 것)이 「어미 + 어미 끝 글자」 로 끝난다            괜찮아요요 → 괜찮아요
      ② Kiwi 가 겹친 글자를 따로 떼어 놓았다 - 한 글자짜리 어절이 문장 끝에 있고 앞 어절이 그 어미로 끝난다
                                                                               알겠습니다 다. → 알겠습니다.
    ⚠️ 글자만 보면 정상 말이 줄어든다 (!144 리뷰, 진짜 Kiwi 로 확인). 「요」 로 끝나는 명사 + 존댓말 「요」 (수요요 · 개요요 · 가요요)와
       Kiwi 가 붙여 쓴 「저요요」(저 요요)가 그렇다 - 이들은 겹친 글자 앞이 명사·조사라 EF 검사에서 갈린다.
    ⚠️ ② 는 **문장 끝에서만** 본다. 가운데의 「습니다 다 감사합니다」 는 부사 「다」 일 수 있다.
    ⚠️ endings 에 「다」 를 넣지 않는다 - 「저기가 바다다」. 「니다」 처럼 어미 꼴 전체를 적는다. tokenize 가 None 이면 안 줄인다.
    """
    if not endings or tokenize is None:
        return text, ""
    words, removed = text.split(" "), []
    i = 0
    while i < len(words):
        core = words[i].rstrip(_TRAILING)
        tail = words[i][len(core):]
        if i > 0 and len(core) == 1 and (i == len(words) - 1 or any(c in _SENTENCE_END for c in tail)):
            prev = words[i - 1]
            if any(prev.endswith(e) and e[-1] == core for e in endings) and _ending_ends_at(tokenize(prev), len(prev)):
                words[i - 1] = prev + tail      # ② 떼어 놓인 글자를 지우고 문장부호는 앞 어절에 붙인다
                del words[i]
                removed.append(core)
                continue
        for ending in endings:
            doubled = ending + ending[-1]
            if core.endswith(doubled) and len(core) > len(doubled) and _ending_ends_at(tokenize(core), len(core) - 1):
                words[i] = core[:-1] + tail     # ①
                removed.append(core[-1])
                break
        i += 1
    return " ".join(words), "".join(removed)


def _piece_spans(text: str) -> list[tuple[int, int]]:
    """공백을 뺀 글자 위치로 본 덩어리(공백으로 나뉜 조각)의 [(시작, 끝)]."""
    out, pos = [], 0
    for w in text.split():
        out.append((pos, pos + len(w)))
        pos += len(w)
    return out


def is_glued(pieces: list[tuple[int, int]], start: int, end: int) -> bool:
    """[start, end) 어절이 원문 덩어리 여럿을 붙인 의심스러운 어절인가."""
    covered = [(a, b) for a, b in pieces if a < end and start < b]
    return len(covered) >= GLUED_MIN_PIECES and sum(1 for a, b in covered if b - a >= 2) >= GLUED_MIN_LONG


def split_after_particles(word: str, tokens) -> str:
    """word 안에서 조사·어미 바로 뒤에 내용어가 오는 자리를 띄운다. tokens 는 Kiwi tokenize(word) 결과."""
    cuts = sorted({b.start for a, b in pairwise(tokens)
                   if a.tag.split("-")[0] in _BREAK_AFTER and b.tag.split("-")[0] in _CONTENT and 0 < b.start < len(word)})
    if not cuts:
        return word
    bounds = [0, *cuts, len(word)]
    return " ".join(word[a:b] for a, b in pairwise(bounds) if word[a:b])


class KoSpacer:
    def __init__(self, light: bool = True, user_words: list[str] | None = None):
        self.light = light
        self.user_words = user_words or []
        self.user_words_added = 0
        self._kiwi = None
        self._unavailable = False
        self.error: str | None = None
        self._lock = threading.Lock()

    def load(self) -> bool:
        """모델을 메모리에 올린다 (처음 한 번, PC 약 2초). 쓸 수 있으면 True."""
        with self._lock:
            if self._kiwi is None and not self._unavailable:
                try:
                    from kiwipiepy import Kiwi

                    kwargs = {"num_workers": 1}  # 인식 스레드와 CPU 를 다투지 않게
                    if self.light:
                        kwargs.update(load_typo_dict=False, load_multi_dict=False)
                    kiwi = Kiwi(**kwargs)
                    self.user_words_added = add_user_words(kiwi, self.user_words)
                    # 첫 호출에만 내부 초기화로 약 1초가 걸린다 → 로딩 때 미리 한 번 돌린다
                    kiwi.space("작업이끝나면모여주세요", reset_whitespace=True)
                    self._kiwi = kiwi
                except Exception as e:  # noqa: BLE001 — 미설치·지원하지 않는 플랫폼. 띄어쓰기 없이 계속 간다
                    self._unavailable = True
                    self.error = f"{type(e).__name__}: {e}"
                    log_event(logger, "ko_spacing_unavailable", logging.WARNING, error=self.error)
            return self._kiwi is not None

    def __call__(self, text: str) -> str:
        if not text.strip() or not self.load():
            return text
        spaced = self._kiwi.space(text, reset_whitespace=True)  # 기존 공백을 무시하고 처음부터 다시 띄운다
        return self._unglue(text, spaced)

    def _unglue(self, text: str, spaced: str) -> str:
        """Kiwi 가 원문 덩어리 여럿을 한 어절로 붙인 곳만 조사·어미 뒤에서 다시 띄운다 (머리 주석)."""
        if "".join(text.split()) != "".join(spaced.split()):
            return spaced  # 글자가 바뀌었으면 위치를 맞출 수 없다. Kiwi 결과 그대로
        pieces, out, pos = _piece_spans(text), [], 0
        for word in spaced.split(" "):
            start, pos = pos, pos + len(word)
            if is_glued(pieces, start, pos):
                # 붙은 어절만 따로 한 번 더 띄운 뒤, 남은 조각마다 조사·어미 뒤를 본다 (2호기 비교에서 고른 방식)
                out += [split_after_particles(w, self._kiwi.tokenize(w)) for w in self._kiwi.space(word, reset_whitespace=True).split()]
            else:
                out.append(word)
        return " ".join(out)

    def dedupe(self, spaced: str, endings: tuple[str, ...]) -> tuple[str, str]:
        """띄어 쓴 글의 겹친 종결 어미를 줄인다 (collapse_doubled_endings). Kiwi 를 못 올렸으면 그대로 둔다 - 품사를 못 보면 정상 말을 해친다."""
        if not endings or not spaced.strip() or not self.load():
            return spaced, ""
        return collapse_doubled_endings(spaced, endings, self._kiwi.tokenize)
