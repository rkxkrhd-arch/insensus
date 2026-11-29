# test_floor_link.py: floor_link.py 시험 (S15P31E111-104)

import json

import pytest

from contract.events import DeviceStatus
from control.floor import Cancel, Change, FloorState, Grant, Kind, Reason, Release, Request, SessionEnd
from control.floor_link import (
    CMD_FMT,
    CmdDeduper,
    LocalFloor,
    Moderator,
    cmd_message,
    parse_cmd,
    parse_state,
    state_message,
)

MOD = "ssafy-01"
A = "ssafy-02"
EPOCH = "e0000001"


def raw(msg):
    return json.dumps(msg).encode()


def state(session_id="s-1", speaker=None, turn=0, queue=(), epoch=EPOCH, seq=1, kind=Kind.RESYNC):
    return state_message(MOD, epoch, seq, FloorState(session_id, speaker, turn, tuple(queue), Change(kind)))


def test_반납_명령에만_발언_번호와_사유를_싣는다():
    req = cmd_message(A, "floor_request")
    rel = cmd_message(A, "floor_release", 7, "timeout")
    assert set(req) == {"v", "type", "msg_id", "sender", "sent_at_ms"}
    assert (rel["type"], rel["turn"], rel["reason"]) == ("floor_release", 7, "timeout")
    assert req["msg_id"] != rel["msg_id"]


@pytest.mark.parametrize(
    "type_, kwargs, event",
    [
        pytest.param("floor_request", {}, Request(A), id="request"),
        pytest.param("floor_cancel", {}, Cancel(A), id="cancel"),
        pytest.param("floor_release", {"turn": 3, "reason": "self"}, Release(A, 3, Reason.SELF), id="release"),
        pytest.param(
            "floor_release", {"turn": 3, "reason": "disconnect"}, Release(A, 3, Reason.DISCONNECT), id="give-back"
        ),
    ],
)
def test_명령을_floor_사건으로_바꾼다(type_, kwargs, event):
    msg = cmd_message(A, type_, **kwargs)
    assert parse_cmd(CMD_FMT.format(A), raw(msg)) == ((event, msg["msg_id"]), None)


@pytest.mark.parametrize(
    "topic, change, reason",
    [
        pytest.param("e111/v1/floor/state", {}, "명령 토픽 아님", id="topic"),
        pytest.param("e111/v1/floor/cmd/a/b", {}, "명령 토픽 아님", id="topic-depth"),
        pytest.param(CMD_FMT.format("ssafy-03"), {}, "토픽과 sender 다름", id="other-seat"),
        pytest.param(CMD_FMT.format(A), {"type": "floor_grant"}, "발언권 명령 아님", id="type"),
        pytest.param(CMD_FMT.format(A), {"v": 2}, "v가 1이 아님", id="version"),
        pytest.param(CMD_FMT.format(A), {"msg_id": None}, "msg_id 타입 틀림", id="msg-id"),
        pytest.param(CMD_FMT.format(A), {"turn": None}, "turn 타입 틀림", id="release-turn"),
        pytest.param(CMD_FMT.format(A), {"turn": True}, "turn 타입 틀림", id="release-turn-bool"),
        pytest.param(CMD_FMT.format(A), {"reason": "moderator"}, "모르는 반납 사유: moderator", id="release-reason"),
    ],
)
def test_모양이_틀린_명령은_이유와_함께_버린다(topic, change, reason):
    msg = {**cmd_message(A, "floor_release", 3, "self"), **change}
    assert parse_cmd(topic, raw(msg)) == (None, reason)


def test_JSON_이_아닌_명령은_버린다():
    assert parse_cmd(CMD_FMT.format(A), b"{not json") == (None, "JSON 아님")
    assert parse_cmd(CMD_FMT.format(A), b"[1]") == (None, "dict 아님")


def test_같은_msg_id_는_두_번째부터_걸린다():
    seen = CmdDeduper()
    assert seen.seen("a") is False
    assert seen.seen("a") is True
    assert seen.seen("b") is False


def test_기억은_최근_것만_남긴다():
    seen = CmdDeduper(size=2)
    for msg_id in ("a", "b", "c"):
        seen.seen(msg_id)
    assert seen.seen("a") is False  # 가장 오래된 것은 잊었다
    assert seen.seen("c") is True


def test_floor_state_는_floor_알림에_epoch_seq_를_붙인다():
    notice = FloorState("s-1", A, 7, ("ssafy-03",), Change(Kind.REVOKE, A, Reason.BARGE_IN))
    msg = state_message(MOD, EPOCH, 42, notice)
    assert {k: msg[k] for k in ("type", "sender", "epoch", "seq", "session_id", "speaker", "turn", "queue")} == {
        "type": "floor_state",
        "sender": MOD,
        "epoch": EPOCH,
        "seq": 42,
        "session_id": "s-1",
        "speaker": A,
        "turn": 7,
        "queue": ["ssafy-03"],
    }
    assert msg["change"] == {"kind": "revoke", "device": A, "reason": "barge_in"}
    assert parse_state(raw(msg)) == (msg, None)


def test_세션_없음_발언자_없음은_null_로_보낸다():
    msg = state(session_id=None)
    assert (msg["session_id"], msg["speaker"], msg["change"]["reason"]) == (None, None, None)
    assert parse_state(raw(msg))[1] is None


@pytest.mark.parametrize(
    "change, reason",
    [
        pytest.param({"type": "utterance"}, "floor_state 아님", id="type"),
        pytest.param({"seq": "1"}, "seq 타입 틀림", id="seq"),
        pytest.param({"session_id": 1}, "session_id 타입 틀림", id="session"),
        pytest.param({"queue": [A, 3]}, "queue 타입 틀림", id="queue"),
        pytest.param({"change": {}}, "change.kind 없음", id="change"),
        pytest.param({"v": 2}, "v가 1이 아님", id="version"),
    ],
)
def test_모양이_틀린_floor_state_는_버린다(change, reason):
    assert parse_state(raw({**state(), **change})) == (None, reason)


def test_speaker_가_빠진_floor_state_는_버린다():
    msg = state()
    del msg["speaker"]
    assert parse_state(raw(msg)) == (None, "speaker 없음")


def test_세션_id_는_epoch_와_세션_번호다():
    mod = Moderator(MOD, EPOCH)
    first = mod.handle(mod.session_start())
    assert first["session_id"] == f"s-{EPOCH}-1"
    assert mod.handle(mod.session_start()) is None  # 세션 중 시작은 무시
    mod.handle(SessionEnd())
    assert mod.handle(mod.session_start())["session_id"] == f"s-{EPOCH}-2"


def test_만들기만_하고_판정에_넣지_않은_세션_시작은_번호를_쓰지_않는다():
    # 진행자가 브로커와 끊긴 동안 화면의 세션 시작은 판정 전에 거부된다 (D-91, node.moderate)
    mod = Moderator(MOD, EPOCH)
    mod.session_start()
    assert mod.handle(mod.session_start())["session_id"] == f"s-{EPOCH}-1"


def test_보낼_때마다_seq_가_1씩_는다():
    mod = Moderator(MOD, EPOCH)
    seqs = [mod.snapshot()["seq"], mod.handle(mod.session_start())["seq"], mod.handle(Request(A))["seq"]]
    assert seqs == [1, 2, 3]


def test_알릴_것이_없으면_seq_를_쓰지_않는다():
    mod = Moderator(MOD, EPOCH)
    assert mod.handle(Grant(A)) is None  # 세션 전
    assert mod.snapshot()["seq"] == 1


def test_스냅숏은_상태를_그대로_다시_알린다():
    mod = Moderator(MOD, EPOCH)
    mod.handle(mod.session_start())
    mod.handle(Request(A))
    snap = mod.snapshot()
    assert (snap["queue"], snap["change"]["kind"]) == ([A], "resync")


def test_epoch_는_진행자마다_새로_만든다():
    assert Moderator(MOD).epoch != Moderator(MOD).epoch
    assert len(Moderator(MOD).epoch) == 8


def test_같은_취소가_다시_오면_판정하지_않는다():
    mod = Moderator(MOD, EPOCH)
    mod.handle(mod.session_start())
    for event, msg_id in ((Request(A), "r1"), (Cancel(A), "c1"), (Request(A), "r2")):
        assert not mod.is_duplicate(msg_id)
        mod.handle(event)
    mod.handle(Grant(A))
    assert mod.is_duplicate("c1")
    assert mod.floor.speaker == A


def test_처음_받기_전에는_연결_끊김이다():
    view = LocalFloor(A)
    assert view.status == DeviceStatus.DISCONNECTED
    assert view.button() is None
    assert not view.can_speak()


def test_같은_epoch_의_옛_seq_와_같은_seq_는_버린다():
    view = LocalFloor(A)
    assert view.apply(state(seq=5))
    assert not view.apply(state(seq=4, speaker=A))
    assert not view.apply(state(seq=5, speaker=A))
    assert view.speaker is None


def test_epoch_가_바뀌면_seq_가_작아도_받는다():
    view = LocalFloor(A)
    view.apply(state(seq=9))
    assert view.apply(state(epoch="e0000002", seq=1, session_id=None))
    assert (view.epoch, view.seq, view.status) == ("e0000002", 1, DeviceStatus.SESSION_WAIT)


def test_링크가_끊겼다_돌아오면_같은_seq_의_retained_를_받는다():
    view = LocalFloor(A)
    view.apply(state(seq=3))
    view.link_lost()
    assert view.status == DeviceStatus.DISCONNECTED
    view.link_up()
    assert view.apply(state(seq=3))
    assert view.status == DeviceStatus.IDLE


# ---- 돌아온 발언자 (D-89 ②) ----


def speaking_view(turn=1):
    """접속해서 승인받아 발언 중인 단말."""
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=1))
    view.apply(state(seq=2, speaker=A, turn=turn))
    assert (view.status, view.give_back()) == (DeviceStatus.SPEAKING, None)
    return view


def test_다시_켠_단말의_첫_상태가_나를_발언자로_두면_내놓고_마이크를_열지_않는다():
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=5, speaker=A, turn=3))
    assert not view.can_speak()
    assert view.status == DeviceStatus.IDLE
    assert view.give_back() == ("floor_release", 3, "disconnect")
    assert view.give_back() is None  # 한 번만 보낸다


def test_연결만_끊겼다_돌아와_같은_발언이_남아_있으면_내놓는다():
    view = speaking_view()
    view.link_lost()
    view.link_up()
    view.apply(state(seq=2, speaker=A, turn=1))
    assert view.status == DeviceStatus.IDLE
    assert view.give_back() == ("floor_release", 1, "disconnect")


def test_끊겼다_돌아왔을_때_이미_회수됐으면_보낼_것이_없다():
    view = speaking_view()
    view.link_lost()
    view.link_up()
    view.apply(state(seq=3, turn=1))
    assert view.status == DeviceStatus.IDLE
    assert view.give_back() is None


def test_끊긴_사이_새로_승인되면_내놓지_않고_마이크를_연다():
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=1, turn=1, queue=(A,)))
    view.link_lost()
    view.link_up()
    view.apply(state(seq=2, speaker=A, turn=2))
    assert view.status == DeviceStatus.SPEAKING
    assert view.give_back() is None


def test_끊긴_사이_세션이_바뀌었으면_번호가_같아도_내놓지_않는다():
    view = speaking_view()
    view.link_lost()
    view.link_up()
    view.apply(state(session_id="s-2", seq=3, speaker=A, turn=1))
    assert view.status == DeviceStatus.SPEAKING
    assert view.give_back() is None


def test_내놓은_뒤_진행자가_알기_전에_온_상태로_마이크가_다시_열리지_않는다():
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=5, speaker=A, turn=3))
    view.give_back()
    view.apply(state(seq=6, speaker=A, turn=3))  # online 을 받은 진행자의 resync 가 내놓기보다 먼저 온다
    assert view.status == DeviceStatus.IDLE
    assert view.give_back() is None


def test_내놓은_뒤_버튼을_누르면_요청이고_다시_승인되면_말한다():
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=5, speaker=A, turn=3))
    assert view.button() == ("floor_request", None, None)
    view.apply(state(seq=6, turn=3, queue=(A,)))
    assert view.status == DeviceStatus.REQUESTING
    view.apply(state(seq=7, speaker=A, turn=4))
    assert view.status == DeviceStatus.SPEAKING


def test_진행자_offline_뒤_돌아온_상태로는_내놓지_않는다():
    # 내 링크는 살아 있었다. 끊겼던 것은 진행자다. 기존 동작 그대로 말을 잇는다
    view = speaking_view()
    view.presence(MOD, "offline")
    assert view.status == DeviceStatus.DISCONNECTED
    view.presence(MOD, "online")
    view.apply(state(seq=3, speaker=A, turn=1))
    assert view.status == DeviceStatus.SPEAKING
    assert view.give_back() is None


def test_접속_뒤_첫_상태만_본다():
    view = LocalFloor(A)
    view.link_up()
    view.apply(state(seq=1))
    view.link_lost()  # 끊겼어도 link_up 전에는 접속이 아니다
    view.apply(state(seq=2, speaker=A, turn=1))
    assert view.status == DeviceStatus.SPEAKING
    assert view.give_back() is None


def test_같은_seq_로_버린_상태는_첫_상태로_세지_않는다():
    view = speaking_view()
    view.link_up()
    assert not view.apply(state(seq=2, speaker=A, turn=1))
    assert view.give_back() is None


def test_내놓는_명령이_진행자를_거쳐_끊김_회수로_돌아온다():
    # CI 에는 mosquitto 가 없다. 메시지 왕복을 브로커 없이 한 번 더 본다. 실제 브로커는 test_speaker_return_broker.py
    mod = Moderator(MOD, EPOCH)
    mod.handle(mod.session_start())
    mod.handle(Request(A))
    granted = mod.handle(Grant(A))

    view = LocalFloor(A)
    view.link_up()
    view.apply(granted)
    type_, turn, reason = view.give_back()
    msg = cmd_message(A, type_, turn, reason)
    (event, _), problem = parse_cmd(CMD_FMT.format(A), raw(msg))
    assert problem is None
    done = mod.handle(event)

    assert (done["speaker"], done["turn"]) == (None, 1)
    assert done["change"] == {"kind": "revoke", "device": A, "reason": "disconnect"}
    assert parse_state(raw(done))[1] is None
    view.apply(done)
    assert view.status == DeviceStatus.IDLE


@pytest.mark.parametrize(
    "speaker, queue, status",
    [
        pytest.param(None, (), DeviceStatus.IDLE, id="idle"),
        pytest.param(None, (A,), DeviceStatus.REQUESTING, id="queued"),
        pytest.param(A, (), DeviceStatus.SPEAKING, id="speaking"),
        pytest.param(MOD, (), DeviceStatus.IDLE, id="other-speaking"),
    ],
)
def test_내_상태는_speaker_와_queue_로_정한다(speaker, queue, status):
    view = LocalFloor(A)
    view.apply(state(speaker=speaker, queue=queue, turn=1))
    assert view.status == status


def test_버튼은_대기에서_요청_요청_중에서_취소_발언_중에서_반납():
    view = LocalFloor(A)
    view.apply(state(turn=4))
    assert view.button() == ("floor_request", None, None)
    assert view.status == DeviceStatus.REQUESTING
    assert view.button() == ("floor_cancel", None, None)
    assert view.status == DeviceStatus.IDLE

    view.apply(state(speaker=A, turn=5, seq=2))
    assert view.can_speak()
    assert view.button() == ("floor_release", 5, "self")
    assert view.status == DeviceStatus.IDLE
    assert not view.can_speak()


def test_승인_없이는_발언_중이_되지_않는다():
    view = LocalFloor(A)
    view.apply(state())
    view.button()
    assert not view.can_speak()


def test_다음_floor_state_가_오면_버튼_표시를_덮어쓴다():
    view = LocalFloor(A)
    view.apply(state(queue=(A,), seq=1))
    view.button()
    assert view.status == DeviceStatus.IDLE
    view.apply(state(queue=(A,), seq=2))  # 취소가 아직 안 닿았다
    assert view.status == DeviceStatus.REQUESTING


def released(turn=5):
    """발언 중에 버튼으로 반납한 단말. 진행자는 아직 그 반납을 모른다."""
    view = LocalFloor(A)
    view.apply(state(speaker=A, turn=turn, seq=1))
    assert view.button() == ("floor_release", turn, "self")
    return view


def test_반납이_닿기_전에_낸_floor_state_로_발언_중이_되지_않는다():
    # 진행자가 내 반납보다 먼저 받은 요청을 알렸다 (S15P31E111-168)
    view = released()
    assert view.apply(state(speaker=A, turn=5, queue=("ssafy-03",), seq=2))
    assert view.queue == ("ssafy-03",)  # 받아들이기는 한다
    assert view.status == DeviceStatus.IDLE
    assert not view.can_speak()


def test_재접속해_반납_전_retained_를_받아도_발언_중이_되지_않는다():
    view = released()
    view.link_lost()
    assert view.apply(state(speaker=A, turn=5, seq=1))
    assert view.status == DeviceStatus.IDLE
    assert not view.can_speak()


def test_반납을_기다리는_동안_다시_요청한_표시도_남는다():
    view = released()
    assert view.button() == ("floor_request", None, None)
    view.apply(state(speaker=A, turn=5, seq=2))
    assert view.status == DeviceStatus.REQUESTING


@pytest.mark.parametrize(
    "moved, status",
    [
        pytest.param({"turn": 5}, DeviceStatus.IDLE, id="release"),
        pytest.param({"turn": 5, "queue": (A,)}, DeviceStatus.REQUESTING, id="queued"),
        pytest.param({"speaker": MOD, "turn": 6}, DeviceStatus.IDLE, id="barge-in"),
        pytest.param({"speaker": A, "turn": 6}, DeviceStatus.SPEAKING, id="next-turn"),
        pytest.param({"speaker": A, "turn": 5, "session_id": "s-2"}, DeviceStatus.SPEAKING, id="next-session"),
    ],
)
def test_상태가_다음으로_넘어가면_버튼_표시를_푼다(moved, status):
    view = released()
    view.apply(state(seq=2, **moved))
    assert view.status == status
    # 푼 뒤에는 표시가 남지 않는다. 같은 값의 floor_state 가 다시 와도 그대로다
    view.apply(state(seq=3, **moved))
    assert view.status == status


def test_세션_전_버튼은_무시한다():
    view = LocalFloor(A)
    view.apply(state(session_id=None))
    assert view.button() is None
    assert view.status == DeviceStatus.SESSION_WAIT


def test_진행자가_offline_이면_연결_끊김이고_버튼을_무시한다():
    view = LocalFloor(A)
    view.apply(state(speaker=A, turn=1))
    view.presence(MOD, "offline")
    assert view.status == DeviceStatus.DISCONNECTED
    assert view.button() is None
    view.presence(MOD, "online")
    assert view.status == DeviceStatus.DISCONNECTED  # 새 floor_state 를 기다린다
    view.apply(state(epoch="e0000002", session_id=None))
    assert view.status == DeviceStatus.SESSION_WAIT


def test_다른_참여자의_offline_은_내_상태를_바꾸지_않는다():
    view = LocalFloor(A)
    view.apply(state(speaker=A, turn=1))
    view.presence("ssafy-03", "offline")
    assert view.status == DeviceStatus.SPEAKING
