# test_receive_filter.py: 수신 거르기 시험 (S15P31E111-44 완료 조건)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests -q
#
# 시험 이름은 Jira 완료 조건의 다섯 경우 + 10/27 결정(세션 전 발화, 자기 발화 중복 기억) + 세션 바뀔 때 기억 비우기다.
# #7 언어(S15P31E111-98): 같은 언어 → 번역 안 함, 다른 언어 → 번역, 모르는 언어 → 버림.
# #4 발언자 · #5 끼어들기(S15P31E111-120)는 맨 아래. 진행자 판정(Moderator)이 낸 floor_state 를 LocalFloor 에 넣고 Turns 를 채운다.

import pytest

from control.floor import (
    Disconnect,
    Grant,
    ModeratorButton,
    Reason as FloorReason,
    Reconnect,
    Release,
    Request,
    Revoke,
    SessionEnd,
)
from control.floor_link import LocalFloor, Moderator
from control.receive_filter import Deduper, Judgement, Reason, Turns, Verdict, judge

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
    got = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_자기_발화는_재생하지_않는다(deduper):
    # F-05-R1·R2: 자기 발화 판단은 페이로드의 sender 로 한다
    got = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert (got.verdict, got.reason) == (Verdict.SELF, Reason.SELF)


def test_다른_세션_발화는_버린다(deduper):
    # F-04-R9
    got = judge(make_utt(session_id="s-0"), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_다른_세션이면_자기_발화라도_세션_칸에서_먼저_버린다(deduper):
    # 순서 #2 → #6. 처음 걸린 칸에서 멈춘다
    got = judge(make_utt(sender=ME, session_id="s-0"), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_세션_시작_전에_온_발화는_버린다(deduper):
    # 10/27 결정: session_id 가 None 이면 #2 에서 other_session
    got = judge(make_utt(), my_device=ME, session_id=None, deduper=deduper, turns=None)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_같은_메시지_두_번이면_두_번째를_버린다(deduper):
    # F-04-R5: QoS 1 은 같은 발화가 두 번 올 수 있다
    first = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    second = judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert first.verdict == Verdict.PLAY
    assert (second.verdict, second.reason) == (Verdict.DROP, Reason.DUPLICATE)


def test_msg_id가_달라도_네_값이_같으면_중복이다(deduper):
    # 키는 msg_id 가 아니라 (session_id, turn, sender, index) 다 (mqtt-protocol §6 #3)
    judge(make_utt(msg_id="m-1"), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    got = judge(make_utt(msg_id="m-2"), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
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
    judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    got = judge(make_utt(**over), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_자기_발화도_중복_기억에_들어간다(deduper):
    # 10/27 결정: 명세 순서대로 #3 이 #6 보다 먼저다
    first = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    second = judge(make_utt(sender=ME), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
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
    got = judge(broken, my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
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
    got = judge(ok, my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_같은_언어면_번역하지_않는다(deduper):
    # #7: 같으면 "번역 없이 재생" (mqtt-protocol §6)
    got = judge(make_utt(lang="ko"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko", turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=False)


def test_다른_언어면_번역한다(deduper):
    # #7: 다르면 "번역 필요" (F-02, F-04-R7)
    got = judge(make_utt(lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko", turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=True)


def test_내_언어를_모르면_번역하지_않는다(deduper):
    # my_lang 없이 부르는 곳(node.py)이 지금처럼 동작해야 한다
    got = judge(make_utt(lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK, translate=False)


def test_자기_발화는_언어가_달라도_번역하지_않는다(deduper):
    got = judge(make_utt(sender=ME, lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko", turns=None)
    assert (got.verdict, got.translate) == (Verdict.SELF, False)


def test_버린_발화는_언어가_달라도_번역하지_않는다(deduper):
    got = judge(make_utt(session_id="s-0", lang="en"), my_device=ME, session_id=SESSION, deduper=deduper, my_lang="ko", turns=None)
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


# ---- #4 발언자 · #5 끼어들기 (S15P31E111-120) ----

MOD = "ssafy-01"  # 진행자
X = "ssafy-03"
Y = "ssafy-04"
Z = "ssafy-05"


class Room:
    """진행자 하나와 이 단말(ME)의 LocalFloor·Turns·Deduper. Node.take_state 와 같은 순서로 넣는다."""

    def __init__(self, keep=None):
        self.mod = Moderator(MOD, epoch="e0000001")
        self.view = LocalFloor(ME)
        self.turns = Turns(self.view) if keep is None else Turns(self.view, keep=keep)
        self.deduper = Deduper()
        self.do(self.mod.session_start())

    def do(self, *events, heard=True):
        """진행자가 사건을 판정한다. heard=False 면 이 단말은 그 floor_state 를 못 받는다."""
        for event in events:
            msg = self.mod.handle(event)
            if msg and heard:
                self.take(msg)

    def take(self, msg):
        if self.view.apply(msg):
            self.deduper.start_session(self.view.session_id)
            self.turns.update()

    def reconnect(self):
        """다시 접속하면 retained floor_state 하나만 받는다."""
        self.view.link_lost()
        self.take(self.mod.snapshot())

    def hear(self, sender, turn, index=1):
        session_id = self.view.session_id
        data = make_utt(sender=sender, turn=turn, index=index, session_id=session_id)
        return judge(data, my_device=ME, session_id=session_id, deduper=self.deduper, turns=self.turns)


def granted(device):
    """요청 → 승인. 이 세션의 다음 발언이 device 것이 된다."""
    return Request(device), Grant(device)


def test_발언자의_발화는_재생한다():
    room = Room()
    room.do(*granted(X))
    assert room.hear(X, 1) == Judgement(Verdict.PLAY, Reason.OK)


def test_그_발언의_발언자가_아니면_버린다():
    # #4: sender 가 그 turn 의 발언자였나 (D-08)
    room = Room()
    room.do(*granted(X))
    got = room.hear(Y, 1)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.NOT_SPEAKER)
    assert X in got.detail  # 로그에 그 발언의 발언자를 남긴다


def test_끼어들기_직후_늦게_온_발화는_버린다():
    # #5: F-06-R8, F-07-R13. 끼어들기는 회수와 진행자 발언 시작이 알림 하나다(발언 2)
    room = Room()
    room.do(*granted(X))
    assert room.hear(X, 1, index=1).verdict == Verdict.PLAY
    room.do(ModeratorButton())
    assert room.hear(X, 1, index=2) == Judgement(Verdict.DROP, Reason.BARGE_IN)
    assert room.hear(MOD, 2) == Judgement(Verdict.PLAY, Reason.OK)  # 끼어든 진행자 발언은 받는다


@pytest.mark.parametrize(
    "end",
    [
        pytest.param(Release(X, 1, FloorReason.SELF), id="self"),
        pytest.param(Release(X, 1, FloorReason.TIMEOUT), id="timeout"),
    ],
)
def test_반납_시간_초과_직후_늦게_온_발화는_받는다(end):
    # 반납·시간 초과는 진행 중이던 문장을 확정해 보낸다 (D-32). 끼어들기 · 진행자 회수 · 끊김 회수는 위아래 시험이 본다
    room = Room()
    room.do(*granted(X), end)
    assert room.hear(X, 1, index=2) == Judgement(Verdict.PLAY, Reason.OK)


def test_진행자_회수_직후_늦게_온_발화는_버리고_다음_발언자는_받는다():
    # 회수 때 받아 둔 발화의 재생도 멈춘다 (device_link.py STOPS). 늦은 것을 받으면 멈춘 소리 뒤에 그 사람 말이 다시
    # 들린다. 회수 직전에 보내 회수 알림보다 늦게 닿은 문장이다 (S15P31E111-242)
    room = Room()
    room.do(*granted(X))
    assert room.hear(X, 1, index=1).verdict == Verdict.PLAY
    room.do(Revoke(X))
    assert room.hear(X, 1, index=2) == Judgement(Verdict.DROP, Reason.MODERATOR)
    room.do(*granted(Y))
    assert room.hear(X, 1, index=3).reason == Reason.MODERATOR  # 다음 발언이 시작돼도 계속 버린다
    assert room.hear(Y, 2) == Judgement(Verdict.PLAY, Reason.OK)


def test_끊김으로_회수된_발언의_문장이_재접속_뒤에_오면_버린다():
    # 끊긴 단말이 들고 있던 QoS 1 문장은 다시 붙을 때 나온다. 그때는 이미 지난 말이다 (S15P31E111-168)
    room = Room()
    room.do(*granted(X))
    assert room.hear(X, 1, index=1).verdict == Verdict.PLAY
    room.do(Disconnect(X), Reconnect(X))
    got = room.hear(X, 1, index=2)
    assert (got.verdict, got.reason.value) == (Verdict.DROP, "disconnect")


def test_다음_발언이_시작돼도_끊김으로_회수된_발언은_계속_버린다():
    room = Room()
    room.do(*granted(X), Disconnect(X), *granted(Y))
    assert room.hear(X, 1).reason.value == "disconnect"
    assert room.hear(Y, 2).verdict == Verdict.PLAY


def test_세션_종료_뒤_늦게_온_발화는_세션_칸에서_버린다():
    # 세션이 끝나면 지금 세션이 없다. #5 전에 #2 가 버린다 (F-04-R9)
    room = Room()
    room.do(*granted(X))
    session_id = room.view.session_id
    room.do(SessionEnd())
    data = make_utt(sender=X, turn=1, index=2, session_id=session_id)
    got = judge(data, my_device=ME, session_id=room.view.session_id, deduper=room.deduper, turns=room.turns)
    assert (got.verdict, got.reason) == (Verdict.DROP, Reason.OTHER_SESSION)


def test_반납_뒤_다음_발언이_승인돼도_앞_발언의_마지막_문장은_받는다():
    # 반납과 마지막 문장 사이에 진행자가 다음 사람을 승인할 수 있다
    room = Room()
    room.do(*granted(X), Release(X, 1, FloorReason.SELF), *granted(Y))
    assert room.hear(X, 1, index=2) == Judgement(Verdict.PLAY, Reason.OK)
    assert room.hear(Y, 2) == Judgement(Verdict.PLAY, Reason.OK)


def test_다음_발언이_시작돼도_끼어들기로_끝난_발언은_계속_버린다():
    room = Room()
    room.do(*granted(X), ModeratorButton(), ModeratorButton(), *granted(Y))  # X 끼어들기 → 진행자 반납 → Y
    assert room.hear(X, 1).reason == Reason.BARGE_IN
    assert room.hear(Y, 3).verdict == Verdict.PLAY


def test_승인_알림을_못_받아도_끼어들기_알림으로_발언자를_안다():
    room = Room()
    room.do(*granted(X), heard=False)
    room.do(ModeratorButton())
    assert room.hear(X, 1).reason == Reason.BARGE_IN
    assert room.hear(Y, 1).reason == Reason.NOT_SPEAKER


def test_발언권_상태보다_먼저_온_발화는_재생하고_이유를_남긴다():
    # 순서가 뒤바뀐 도착: 발화와 floor_state 는 토픽·발행자가 달라 순서가 보장되지 않는다(mqtt-protocol §6)
    room = Room()
    room.do(Request(X))
    early = room.hear(X, 1, index=1)
    assert (early.verdict, early.reason) == (Verdict.PLAY, Reason.OK)
    assert early.detail  # 몇 번 일어나는지 센다 (D-08)
    room.do(Grant(X))
    assert room.hear(X, 1, index=2) == Judgement(Verdict.PLAY, Reason.OK)
    assert room.hear(Y, 1).reason == Reason.NOT_SPEAKER


def test_재접속으로_못_본_지난_발언의_발화는_버린다():
    # 재접속하면 브로커가 쌓아 둔 발화를 한꺼번에 보낼 수 있다. 발언자를 모르면 #4 를 할 수 없다
    room = Room()
    room.do(*granted(X))
    room.view.link_lost()
    room.do(Release(X, 1, FloorReason.SELF), *granted(Y), Release(Y, 2, FloorReason.SELF), *granted(Z), heard=False)
    room.reconnect()
    assert room.hear(Y, 2) == Judgement(Verdict.DROP, Reason.UNKNOWN_TURN)
    assert room.hear(Z, 3).verdict == Verdict.PLAY  # 지금 발언은 retained floor_state 로 안다
    assert room.hear(X, 1).verdict == Verdict.PLAY  # 끊기기 전에 본 발언은 기억한다


def test_오래된_발언은_잊는다():
    room = Room(keep=2)
    room.do(*granted(X), ModeratorButton(), ModeratorButton(), *granted(Y))  # 발언 1 X · 2 진행자 · 3 Y
    assert room.hear(X, 1).reason == Reason.UNKNOWN_TURN
    assert room.hear(MOD, 2).verdict == Verdict.PLAY


def test_세션이_바뀌면_발언_기억을_비운다():
    # 새 세션의 발언 1은 지난 세션의 발언 1과 다른 발언이다
    room = Room()
    room.do(*granted(X), SessionEnd(), room.mod.session_start())
    room.do(*granted(Y))
    assert room.hear(Y, 1) == Judgement(Verdict.PLAY, Reason.OK)


def test_자기_발언의_발화는_4를_지나_자기_발화가_된다():
    room = Room()
    room.do(*granted(ME))
    assert (room.hear(ME, 1).verdict, room.hear(ME, 1, index=2).reason) == (Verdict.SELF, Reason.SELF)


def test_turns_를_None_으로_넘기면_4와_5를_건너뛴다(deduper):
    got = judge(make_utt(sender=Y, turn=7), my_device=ME, session_id=SESSION, deduper=deduper, turns=None)
    assert got == Judgement(Verdict.PLAY, Reason.OK)


def test_turns_를_빠뜨리면_그_자리에서_터진다(deduper):
    # 기본값이 있으면 새로 부르는 곳이 빠뜨려도 #4·#5 를 조용히 건너뛴다 (!48 리뷰)
    with pytest.raises(TypeError, match="turns"):
        judge(make_utt(), my_device=ME, session_id=SESSION, deduper=deduper)


@pytest.mark.parametrize("reason", [None, "모름", 3, ["barge_in"], {"x": 1}])
def test_모르는_회수_사유는_끝난_이유를_모르는_것으로_둔다(reason):
    # parse_state 는 change.reason 을 검사하지 않는다. 여기서 터지면 루프가 멈춘다
    view = LocalFloor(ME)
    turns = Turns(view)
    change = {"kind": "revoke", "device": X, "reason": reason}
    view.apply({"epoch": "e1", "seq": 1, "sender": MOD, "session_id": SESSION, "speaker": None, "turn": 1, "queue": [], "change": change})
    turns.update()
    assert turns.get(1) == (X, None)
