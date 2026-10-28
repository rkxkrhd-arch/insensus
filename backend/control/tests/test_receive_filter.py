# test_receive_filter.py: 수신 거르기 시험 (S15P31E111-44 완료 조건)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests -q
#
# 시험 이름은 Jira 완료 조건의 다섯 경우 + 10/27 결정(세션 전 발화, 자기 발화 중복 기억) + 세션 바뀔 때 기억 비우기다.
# #7 언어(S15P31E111-98): 같은 언어 → 번역 안 함, 다른 언어 → 번역, 모르는 언어 → 버림.

import pytest

from control.receive_filter import Deduper, Judgement, Reason, Verdict, judge

ME = "ssafy-02"
SESSION = "s-1"


def make_utt(**over):
    """정상 utterance 한 개. 바꿀 필드만 over 로 준다. (mqtt-protocol §4.6 모양)"""
    data = {
        "v": 1,
        "type": "utterance",
        "msg_id": "m-1",
        "sender": "ssafy-01",
        "sent_at_ms": 1_792_960_000_000,
        "session_id": SESSION,
        "turn": 1,
        "index": 1,
        "lang": "ko",
        "text": "출구는 어디에 있나요?",
    }
    data.update(over)
    return data


def make_utt_without(key):
    data = make_utt()
    del data[key]
    return data


@pytest.fixture
def deduper():
    d = Deduper()
    d.start_session(SESSION)
    return d


def test_정상_발화는_재생한다(deduper):
    got = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_자기_발화는_재생하지_않는다(deduper):
    # F-05-R1·R2: 자기 발화 판단은 페이로드의 sender 로 한다
    got = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.SELF, Reason.SELF)


def test_다른_세션_발화는_버린다(deduper):
    # F-04-R9
    got = judge(make_utt(session_id="s-0"), my_device=ME, session_id=SESSION, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_다른_세션이면_자기_발화라도_세션_칸에서_먼저_버린다(deduper):
    # 순서 #2 → #6. 처음 걸린 칸에서 멈춘다
    got = judge(make_utt(sender=ME, session_id="s-0"), my_device=ME, session_id=SESSION, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_세션_시작_전에_온_발화는_버린다(deduper):
    # 10/27 결정: session_id 가 None 이면 #2 에서 other_session
    got = judge(make_utt(), my_device=ME, session_id=None, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_같은_메시지_두_번이면_두_번째를_버린다(deduper):
    # F-04-R5: QoS 1 은 같은 발화가 두 번 올 수 있다
    first = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper)
    second = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper)
    assert first.verdict == Verdict.PLAY
    assert (second.verdict, second.reason) == (Verdict.DROP, Reason.DUPLICATE)


def test_msg_id가_달라도_네_값이_같으면_중복이다(deduper):
    # 키는 msg_id 가 아니라 (session_id, turn, sender, index) 다 (mqtt-protocol §6 #3)
    judge(make_utt(msg_id="m-1"), my_device=ME, session_id=SESSION, deduper=deduper)
    got = judge(make_utt(msg_id="m-2"), my_device=ME, session_id=SESSION, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.DUPLICATE)


@pytest.mark.parametrize(
    "over",
    [
        pytest.param({"index": 2}, id="index"),
        pytest.param({"turn": 2}, id="turn"),
        pytest.param({"sender": "ssafy-03"}, id="sender"),
    ],
)
def test_네_값_중_하나라도_다르면_중복이_아니다(deduper, over):
    judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper)
    got = judge(make_utt(**over), my_device=ME, session_id=SESSION, deduper=deduper)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_자기_발화도_중복_기억에_들어간다(deduper):
    # 10/27 결정: 명세 순서대로 #3 이 #6 보다 먼저다
    first = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper)
    second = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper)
    assert first.verdict == Verdict.SELF
    assert (second.verdict, second.reason) == (Verdict.DROP, Reason.DUPLICATE)


@pytest.mark.parametrize(
    "broken",
    [
        pytest.param("문자열", id="not-dict-str"),
        pytest.param(123, id="not-dict-int"),
        pytest.param(["s-1"], id="not-dict-list"),
        pytest.param(None, id="not-dict-None"),
        pytest.param({"type": "floor_state"}, id="not-utterance"),
        pytest.param(make_utt_without("msg_id"), id="missing-field"),
        pytest.param(make_utt(turn="1"), id="wrong-type"),
        pytest.param(make_utt(turn=True), id="bool-as-int"),
        pytest.param(make_utt(v=2), id="v-not-1"),
        pytest.param(make_utt(text="   "), id="blank-text"),
        pytest.param(make_utt(turn=0), id="turn-0"),
        pytest.param(make_utt(index=0), id="index-0"),
        pytest.param(make_utt(text="가" * 501), id="text-501"),
        pytest.param(make_utt(lang="ja"), id="lang-ja"),
    ],
)
def test_모양이_틀리면_버린다(deduper, broken):
    got = judge(broken, my_device=ME, session_id=SESSION, deduper=deduper)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.SCHEMA)
    assert got.detail  # 로그에 남길 이유


@pytest.mark.parametrize(
    "ok",
    [
        pytest.param(make_utt(text="가" * 500), id="text-500"),
        pytest.param(make_utt(extra="x"), id="unknown-field"),
    ],
)
def test_경계와_모르는_필드는_통과한다(deduper, ok):
    got = judge(ok, my_device=ME, session_id=SESSION, deduper=deduper)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_같은_언어면_번역하지_않는다(deduper):
    # #7: 같으면 "번역 없이 재생" (mqtt-protocol §6)
    got = judge(make_utt(lang="ko"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko")
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=False)


def test_다른_언어면_번역한다(deduper):
    # #7: 다르면 "번역 필요" (F-02, F-04-R7)
    got = judge(make_utt(lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko")
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=True)


def test_내_언어를_모르면_번역하지_않는다(deduper):
    # my_lang 없이 부르는 곳(node.py)이 지금처럼 동작해야 한다
    got = judge(make_utt(lang="en"), my_device=ME, session_id=SESSION, deduper=deduper)
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=False)


def test_자기_발화는_언어가_달라도_번역하지_않는다(deduper):
    got = judge(make_utt(sender=ME, lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko")
    assert (got.verdict, got.translate) == (Verdict.SELF, False)


def test_버린_발화는_언어가_달라도_번역하지_않는다(deduper):
    got = judge(make_utt(session_id="s-0", lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko")
    assert (got.verdict, got.translate) == (Verdict.DROP, False)


def test_세션이_바뀌면_중복_기억을_비운다():
    d = Deduper()
    d.start_session("s-1")
    key = ("s-1", 1, "ssafy-01", 1)
    assert d.seen(key) is False
    assert d.seen(key) is True
    d.start_session("s-2")
    assert d.seen(key) is False


def test_같은_세션으로_다시_시작하면_기억을_지우지_않는다():
    # 기억은 "세션이 바뀌면" 비운다 (mqtt-protocol §6 끝 줄). 같은 id 로 다시 불러도 중복은 걸러야 한다
    d = Deduper()
    d.start_session("s-1")
    key = ("s-1", 1, "ssafy-01", 1)
    d.seen(key)
    d.start_session("s-1")
    assert d.seen(key) is True
