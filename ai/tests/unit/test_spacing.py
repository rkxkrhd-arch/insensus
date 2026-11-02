"""한국어 띄어쓰기 후처리: Kiwi 가 여러 낱말을 붙인 곳만 다시 띄우는 규칙 (S15P31E111-75).

Kiwi 없이 돈다. 가짜 Kiwi 가 space()·tokenize() 결과를 정해 준다.
"""
from types import SimpleNamespace

from interp.asr.spacing import KoSpacer, is_glued, split_after_particles


def tok(form, tag, start):
    return SimpleNamespace(form=form, tag=tag, start=start)


class FakeKiwi:
    def __init__(self, spaced: dict[str, str], tokens: dict[str, list]):
        self.spaced, self.tokens, self.tokenized = spaced, tokens, []

    def space(self, text, reset_whitespace=True):
        return self.spaced.get(text, text)  # 붙은 어절을 따로 다시 띄울 때 정해 두지 않았으면 그대로

    def tokenize(self, word):
        self.tokenized.append(word)
        return self.tokens.get(word, [])


def spacer(kiwi) -> KoSpacer:
    s = KoSpacer()
    s._kiwi = kiwi  # load() 는 이미 올라온 것으로 본다
    return s


# 2026-11-02 2호기 ko45: STT 원문 → Kiwi 가 앞 다섯 덩어리를 한 어절로 붙였다
KO45_STT = "일는 오전 에 자 제가 들어 오니"
KO45_TOKENS = [tok("일", "NNG", 0), tok("는", "JX", 1), tok("오전", "NNG", 2), tok("에", "JKB", 4),
               tok("자제", "NNG", 5), tok("가", "JKS", 7)]


def test_여러_덩어리를_붙인_어절은_조사_뒤에서_다시_띄운다():
    kiwi = FakeKiwi({KO45_STT: "일는오전에자제가 들어오니"}, {"일는오전에자제가": KO45_TOKENS})
    assert spacer(kiwi)(KO45_STT) == "일는 오전에 자제가 들어오니"


def test_정상적으로_붙는_어미는_그대로_둔다():
    # 바꾸 겠 습니다: 덩어리 셋, 두 글자 이상 둘 → 다시 보지만 어미 뒤에 내용어가 없다
    kiwi = FakeKiwi({"바꾸 겠 습니다": "바꾸겠습니다"},
                    {"바꾸겠습니다": [tok("바꾸", "VV", 0), tok("겠", "EP", 2), tok("습니다", "EF", 3)]})
    assert spacer(kiwi)("바꾸 겠 습니다") == "바꾸겠습니다"


def test_덩어리가_적은_어절은_분석이_틀려도_건드리지_않는다():
    # Kiwi 가 '난간을' 을 나(VV)+ㄴ(ETM)+간(NNG)+을 로 분석해도, 덩어리 둘이라 다시 보지 않는다 (난 간을 이 되면 안 된다)
    kiwi = FakeKiwi({"난간 을 잡고": "난간을 잡고"},
                    {"난간을": [tok("나", "VV", 0), tok("ㄴ", "ETM", 1), tok("간", "NNG", 1), tok("을", "JKO", 2)]})
    assert spacer(kiwi)("난간 을 잡고") == "난간을 잡고"
    assert kiwi.tokenized == []  # 분석을 부르지도 않는다


def test_두_덩어리를_붙인_것은_다시_보지_않는다():
    # 안전 교육은 → 안전교육은 처럼 두 덩어리를 붙이는 것은 Kiwi 의 정상 교정이다. 분석이 틀려도 손대지 않는다
    kiwi = FakeKiwi({"안전 교육은 시작합니다": "안전교육은 시작합니다"},
                    {"안전교육은": [tok("안전", "NNG", 0), tok("교", "JKB", 2), tok("육", "NNG", 3), tok("은", "JX", 4)]})
    assert spacer(kiwi)("안전 교육은 시작합니다") == "안전교육은 시작합니다"
    assert kiwi.tokenized == []


def test_한_글자_조각을_붙인_것은_다시_보지_않는다():
    # STT 가 음절마다 띄운 '멈 춰' 를 Kiwi 가 붙이는 것이 이 후처리의 본래 일이다
    kiwi = FakeKiwi({"잠깐 멈 춰 주세요.": "잠깐 멈춰 주세요."}, {})
    assert spacer(kiwi)("잠깐 멈 춰 주세요.") == "잠깐 멈춰 주세요."
    assert kiwi.tokenized == []


def test_kiwi_가_글자를_바꾸면_kiwi_결과를_그대로_쓴다():
    kiwi = FakeKiwi({"일는 오전 에": "일은 오전에"}, {})
    assert spacer(kiwi)("일는 오전 에") == "일은 오전에"


def test_의심_어절_판정():
    pieces = [(0, 2), (2, 4), (4, 5), (5, 6), (6, 8)]  # 일는 오전 에 자 제가
    assert is_glued(pieces, 0, 8)          # 다섯 덩어리, 두 글자 이상 셋
    assert not is_glued(pieces, 2, 5)      # 오전+에: 덩어리 둘
    assert not is_glued([(0, 1), (1, 2), (2, 3)], 0, 3)  # 한 글자 셋: 두 글자 이상이 없다
    assert not is_glued([(0, 2), (2, 3), (3, 4)], 0, 4)  # 작업+이+끝: 두 글자 이상이 하나뿐 (정상 붙이기)


def test_조사_어미_뒤_내용어에서만_자른다():
    assert split_after_particles("일는오전에자제가", KO45_TOKENS) == "일는 오전에 자제가"
    assert split_after_particles("오전에", [tok("오전", "NNG", 0), tok("에", "JKB", 2)]) == "오전에"
