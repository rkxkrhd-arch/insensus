# test_button_press.py: 버튼 누름(ButtonPress)과 장치 실패(DeviceFault)의 A 판정 — 브로커 없이 (S15P31E111-167)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_button_press.py -q
#
# node.consume 을 진짜로 돌리고, B 자리에는 받은 사건을 적어 두는 RecordingB 를 둔다 (test_device_link.py 와 같은 모양).
# FROM_B 사건은 진짜 B → A 입구(device_link.entry)로 넣는다. ToControl 에 빠지면 여기서 터진다.

import asyncio
import json
import threading

import paho.mqtt.client as mqtt
import pytest

from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceFault,
    DeviceState,
    DeviceStatus,
    EndReason,
    FaultKind,
    FloorView,
    MicClose,
    MicOpen,
    Play,
    RejectReason,
    SilenceReached,
    Spoken,
)
from control.device_link import DeviceLink
from control.floor import Change, FloorState, Kind
from control.floor_link import CMD_FMT, FLOOR_STATE, MODERATOR, cmd_message, parse_cmd, state_message
from control.node import CMD, FROM_B, LINK_DOWN, PRESENCE, RECEIVED, STATE, STOP, TYPED, Node, consume
from control.presence import PRESENCE_FMT, presence_message
from control.pub import make_utterance

ME, MOD, OTHER = "ssafy-02", "ssafy-01", "ssafy-03"
SESSION, EPOCH = "s-1", "e0000001"
LIMIT = 10.0
MINE = f"e111/v1/utterance/{ME}"
MY_CMD = CMD_FMT.format(ME)

REQUEST, CANCEL, RELEASE = ButtonIntent.REQUEST, ButtonIntent.CANCEL, ButtonIntent.RELEASE
WRONG_STATE, NO_SESSION, DISCONNECTED = RejectReason.WRONG_STATE, RejectReason.NO_SESSION, RejectReason.DISCONNECTED


class RecordingB:
    """받은 A → B 사건을 적는다."""

    def __init__(self):
        self.got = []
        self.to_control = None

    def start(self, to_control):
        self.to_control = to_control

    def handle(self, event):
        self.got.append(event)

    def close(self):
        pass

    def of(self, *types):
        return [e for e in self.got if isinstance(e, types)]


class FakeClient:
    def __init__(self):
        self.published = []  # (토픽, dict, qos, retain)

    def publish(self, topic, payload, qos, retain=False):
        self.published.append((topic, json.loads(payload), qos, retain))
        info = mqtt.MQTTMessageInfo(len(self.published))
        info.rc = mqtt.MQTT_ERR_SUCCESS
        return info

    def sent(self, topic):
        return [m for t, m, _, _ in self.published if t == topic]

    def delivery(self, topic):
        return [(qos, retain) for t, _, qos, retain in self.published if t == topic]


def state(seq, speaker=None, turn=5, queue=(), kind=Kind.RESYNC, device=None, reason=None, session_id=SESSION):
    """진행자 MOD 가 보낸 floor_state 사건."""
    notice = FloorState(session_id, speaker, turn, tuple(queue), Change(kind, device, reason))
    return STATE, json.dumps(state_message(MOD, EPOCH, seq, notice)).encode()


def run(node, *events):
    """consume 을 돌린다. 브로커에 붙은 단말로 시작한다. 루프 밖 스레드에서 events 를 차례로 넣고 STOP 을 넣는다."""
    node.link_down = False  # LINK_UP 을 넣으면 진행자 스냅숏이 하나 더 나가 seq 와 보낸 목록이 달라진다
    b, client = RecordingB(), FakeClient()

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, LIMIT)
        link.start(lambda event: put((FROM_B, event)))

        def outside():
            for kind, value in events:
                if kind == FROM_B:
                    b.to_control(value)
                else:
                    put((kind, value))
            put((STOP, None))

        t = threading.Thread(target=outside, name="outside")
        t.start()
        await asyncio.wait_for(consume(inbox, node, client, link), timeout=2)
        t.join()

    asyncio.run(scenario())
    return b, client


def press(intent=None, turn=None):
    return FROM_B, ButtonPress(intent, turn)


def cmds(client):
    """이 단말이 보낸 발언권 명령 (type, turn, reason)."""
    return [(m["type"], m.get("turn"), m.get("reason")) for m in client.sent(MY_CMD)]


def changes(client):
    """진행자가 보낸 floor_state 의 (kind, device, reason, speaker)."""
    out = []
    for m in client.sent(FLOOR_STATE):
        c = m["change"]
        out.append((c["kind"], c["device"], c["reason"], m["speaker"]))
    return out


def results(b):
    return [(r.accepted, r.reason) for r in b.of(CommandResult)]


def status_of(b):
    return b.of(DeviceState)[-1].status


def moderator():
    """브로커에 붙은 진행자 단말. 접속 전 거부는 test_node.py 가 본다."""
    node = Node(MOD, role=MODERATOR, epoch=EPOCH)
    node.link_down = False
    return node


def cmd_from(type_, **kwargs):
    """참여자 ME 가 보낸 발언권 명령 사건. 진행자 단말이 받는다."""
    return CMD, (MY_CMD, json.dumps(cmd_message(ME, type_, **kwargs)).encode())


IDLE = state(1)
REQUESTING = state(1, queue=(ME,), kind=Kind.REQUEST, device=ME)
SPEAKING = state(1, speaker=ME, kind=Kind.GRANT, device=ME)
BEFORE = {
    "idle": [IDLE],
    "requesting": [REQUESTING],
    "speaking": [SPEAKING],
    "session-wait": [state(1, session_id=None)],
    "disconnected": [IDLE, (LINK_DOWN, "끊김")],
}


# ---- 참여자: 상태 × 입력 ----


MATRIX = [
    # 물리 버튼: 뜻은 A 가 상태로 정한다
    ("idle", None, "floor_request", None, DeviceStatus.REQUESTING),
    ("requesting", None, "floor_cancel", None, DeviceStatus.IDLE),
    ("speaking", None, "floor_release", None, DeviceStatus.IDLE),
    ("session-wait", None, None, NO_SESSION, DeviceStatus.SESSION_WAIT),
    ("disconnected", None, None, DISCONNECTED, DeviceStatus.DISCONNECTED),
    # 화면 신청
    ("idle", REQUEST, "floor_request", None, DeviceStatus.REQUESTING),
    ("requesting", REQUEST, None, WRONG_STATE, DeviceStatus.REQUESTING),
    ("speaking", REQUEST, None, WRONG_STATE, DeviceStatus.SPEAKING),
    ("session-wait", REQUEST, None, NO_SESSION, DeviceStatus.SESSION_WAIT),
    ("disconnected", REQUEST, None, DISCONNECTED, DeviceStatus.DISCONNECTED),
    # 화면 취소. 대기에서 요청으로 뒤집히지 않는다. 발언 중이면 반납이다 (ADR-0004)
    ("idle", CANCEL, None, WRONG_STATE, DeviceStatus.IDLE),
    ("requesting", CANCEL, "floor_cancel", None, DeviceStatus.IDLE),
    ("speaking", CANCEL, "floor_release", None, DeviceStatus.IDLE),
    ("session-wait", CANCEL, None, NO_SESSION, DeviceStatus.SESSION_WAIT),
    ("disconnected", CANCEL, None, DISCONNECTED, DeviceStatus.DISCONNECTED),
    # 화면 종료
    ("idle", RELEASE, None, WRONG_STATE, DeviceStatus.IDLE),
    ("requesting", RELEASE, None, WRONG_STATE, DeviceStatus.REQUESTING),
    ("speaking", RELEASE, "floor_release", None, DeviceStatus.IDLE),
    ("session-wait", RELEASE, None, NO_SESSION, DeviceStatus.SESSION_WAIT),
    ("disconnected", RELEASE, None, DISCONNECTED, DeviceStatus.DISCONNECTED),
]


@pytest.mark.parametrize(
    "before, intent, sent, reason, after",
    MATRIX,
    ids=[f"{case[0]}-{case[1].value if case[1] else 'physical'}" for case in MATRIX],
)
def test_참여자_상태와_입력의_조합(before, intent, sent, reason, after):
    op = ButtonPress(intent)
    b, client = run(Node(ME), *BEFORE[before], (FROM_B, op))

    assert [c[0] for c in cmds(client)] == ([sent] if sent else [])
    assert status_of(b) == after
    if intent is None:
        assert b.of(CommandResult) == []  # 물리 버튼은 화면 조작이 아니다
    else:
        [result] = b.of(CommandResult)
        assert result == CommandResult(op, reason is None, reason)
        assert result.command is op  # B 는 넘긴 사건과 is 로 맞춰 제 cmd_id 를 찾는다


@pytest.mark.parametrize("intent", [None, CANCEL, RELEASE], ids=["physical", "cancel", "release"])
def test_발언_중_반납은_지금_발언_번호를_싣고_마이크를_바로_닫는다(intent):
    b, client = run(Node(ME), SPEAKING, press(intent))
    assert cmds(client) == [("floor_release", 5, "self")]
    assert client.delivery(MY_CMD) == [(1, False)]  # QoS 1, retained 아님 (§2)
    assert b.of(MicOpen, MicClose) == [MicOpen(5, LIMIT), MicClose(EndReason.SELF)]


@pytest.mark.parametrize(
    "before",
    [
        pytest.param([], id="first-state-not-yet"),
        pytest.param([state(1, session_id=None), (LINK_DOWN, "끊김")], id="link-down-before-session"),
        pytest.param(
            [IDLE, (PRESENCE, (PRESENCE_FMT.format(MOD), json.dumps(presence_message(MOD, "offline")).encode()))],
            id="moderator-offline",
        ),
    ],
)
def test_끊긴_단말은_세션과_상관없이_disconnected_로_거부한다(before):
    b, client = run(Node(ME), *before, press(REQUEST))
    assert cmds(client) == []
    assert results(b) == [(False, DISCONNECTED)]


def test_거부와_무시는_표준_오류에_사유를_남긴다(capsys):
    op, physical = ButtonPress(CANCEL), ButtonPress()
    run(Node(ME), IDLE, (FROM_B, op), (LINK_DOWN, "끊김"), (FROM_B, physical))
    err = capsys.readouterr().err.splitlines()
    assert f"그대로: {op!r} (wrong_state)" in err
    assert f"그대로: {physical!r} (disconnected)" in err


# ---- 진행자 ----


def test_진행자_물리_버튼은_발언을_켜고_끄고_결과를_돌려주지_않는다():
    b, client = run(moderator(), (TYPED, "/start"), press(), press())
    assert changes(client)[1:] == [("grant", MOD, None, MOD), ("release", MOD, "self", None)]
    assert b.of(CommandResult) == []


def test_진행자_물리_버튼은_참여자가_말하는_중이면_끼어든다():
    b, client = run(
        moderator(), (TYPED, "/start"), cmd_from("floor_request"), (TYPED, f"/grant {ME}"), press()
    )
    assert changes(client)[-1] == ("revoke", ME, "barge_in", MOD)
    assert b.of(CommandResult) == []


@pytest.mark.parametrize(
    "before, line",
    [
        pytest.param([], "(no_session)", id="no-session"),
        pytest.param([(TYPED, "/start"), (LINK_DOWN, "끊김")], "(disconnected)", id="link-down"),
    ],
)
def test_진행자_물리_버튼이_거부돼도_결과를_돌려주지_않는다(before, line, capsys):
    op = ButtonPress()
    b, client = run(moderator(), *before, (FROM_B, op))
    assert len(client.sent(FLOOR_STATE)) == len(before[:1])
    assert b.of(CommandResult) == []
    assert f"그대로: {op!r} {line}" in capsys.readouterr().err.splitlines()


@pytest.mark.parametrize("intent", list(ButtonIntent), ids=lambda i: i.value)
@pytest.mark.parametrize(
    "before",
    [
        pytest.param([], id="no-session"),
        pytest.param([(TYPED, "/start")], id="idle"),
        pytest.param([(TYPED, "/start"), (TYPED, "/btn")], id="speaking"),
    ],
)
def test_진행자_단말에_온_글자_뜻은_상태와_상관없이_거부한다(before, intent):
    op = ButtonPress(intent)
    b, client = run(moderator(), *before, (FROM_B, op))
    assert len(client.sent(FLOOR_STATE)) == len(before)  # 아무 상태도 알리지 않았다
    assert b.of(CommandResult) == [CommandResult(op, False, WRONG_STATE)]


# ---- 엇갈림 ----


@pytest.mark.parametrize(
    "confirmed",
    [
        pytest.param([], id="before-confirm"),
        pytest.param([state(2, kind=Kind.RELEASE, device=ME, reason=EndReason.TIMEOUT)], id="after-confirm"),
    ],
)
def test_무음_반납_뒤_온_종료는_거부하고_반납을_다시_보내지_않는다(confirmed):
    b, client = run(Node(ME), SPEAKING, (FROM_B, SilenceReached(5)), *confirmed, press(RELEASE))
    assert cmds(client) == [("floor_release", 5, "timeout")]
    assert results(b) == [(False, WRONG_STATE)]
    assert b.of(MicClose) == [MicClose(EndReason.TIMEOUT)]


@pytest.mark.parametrize("intent", [None, REQUEST], ids=["physical", "request"])
def test_무음_반납_뒤_진행자_확인_전에_누르면_요청이다(intent):
    # B 에는 이미 대기로 알렸다. 화면과 LED 가 보여 준 상태로 판정한다
    b, client = run(Node(ME), SPEAKING, (FROM_B, SilenceReached(5)), press(intent))
    assert cmds(client) == [("floor_release", 5, "timeout"), ("floor_request", None, None)]
    assert status_of(b) == DeviceStatus.REQUESTING
    assert results(b) == ([] if intent is None else [(True, None)])


@pytest.mark.parametrize("turn", [None, 5], ids=["no-turn", "same-turn"])
def test_끼어들기_뒤_온_종료는_거부한다(turn):
    barge = state(2, speaker=MOD, turn=6, kind=Kind.REVOKE, device=ME, reason=EndReason.BARGE_IN)
    b, client = run(Node(ME), SPEAKING, barge, press(RELEASE, turn))
    assert cmds(client) == []
    assert results(b) == [(False, WRONG_STATE)]
    assert b.of(MicClose) == [MicClose(EndReason.BARGE_IN)]


def test_버튼_신청_뒤_화면_신청은_취소로_뒤집히지_않는다():
    b, client = run(Node(ME), IDLE, press(), press(REQUEST))
    assert [c[0] for c in cmds(client)] == ["floor_request"]
    assert results(b) == [(False, WRONG_STATE)]
    assert status_of(b) == DeviceStatus.REQUESTING


def test_버튼_취소_뒤_화면_취소는_요청으로_뒤집히지_않는다():
    b, client = run(Node(ME), REQUESTING, press(), press(CANCEL))
    assert [c[0] for c in cmds(client)] == ["floor_cancel"]
    assert results(b) == [(False, WRONG_STATE)]
    assert status_of(b) == DeviceStatus.IDLE


def test_승인이_먼저_닿은_뒤_온_화면_취소는_반납이다():
    # ADR-0004. 화면은 요청 중을 보고 눌렀다. 이 단말은 이미 승인을 받아 마이크를 열었다
    grant = state(2, speaker=ME, turn=6, kind=Kind.GRANT, device=ME)
    b, client = run(Node(ME), REQUESTING, grant, press(CANCEL))
    assert cmds(client) == [("floor_release", 6, "self")]
    assert results(b) == [(True, None)]
    assert b.of(MicOpen, MicClose) == [MicOpen(6, LIMIT), MicClose(EndReason.SELF)]


def test_취소를_보낸_뒤_승인이_닿아도_진행자가_반납으로_끝내면_마이크를_닫는다():
    grant = state(2, speaker=ME, turn=6, kind=Kind.GRANT, device=ME)
    released = state(3, turn=6, kind=Kind.RELEASE, device=ME, reason=EndReason.SELF)
    b, client = run(Node(ME), REQUESTING, press(CANCEL), grant, released)
    assert [c[0] for c in cmds(client)] == ["floor_cancel"]
    assert results(b) == [(True, None)]
    assert b.of(MicOpen, MicClose) == [MicOpen(6, LIMIT), MicClose(EndReason.SELF)]
    assert status_of(b) == DeviceStatus.IDLE


def test_진행자는_승인_뒤_도착한_취소를_반납으로_끝낸다():
    _, client = run(moderator(), (TYPED, "/start"), cmd_from("floor_request"), (TYPED, f"/grant {ME}"), cmd_from("floor_cancel"))
    assert changes(client)[-1] == ("release", ME, "self", None)


@pytest.mark.parametrize(
    "intent, turn, sent, reason",
    [
        pytest.param(RELEASE, 4, None, RejectReason.STALE_TURN, id="release-old-turn"),
        pytest.param(RELEASE, 6, None, RejectReason.STALE_TURN, id="release-new-turn"),
        pytest.param(RELEASE, 5, ("floor_release", 5, "self"), None, id="release-same-turn"),
        pytest.param(RELEASE, None, ("floor_release", 5, "self"), None, id="release-no-turn"),
        pytest.param(CANCEL, 4, ("floor_release", 5, "self"), None, id="cancel-not-checked"),  # 종료에서만 본다
    ],
)
def test_종료는_실린_발언_번호가_다르면_거부하고_마이크를_닫지_않는다(intent, turn, sent, reason):
    b, client = run(Node(ME), SPEAKING, press(intent, turn))
    assert cmds(client) == ([sent] if sent else [])
    assert results(b) == [(reason is None, reason)]
    assert b.of(MicClose) == ([] if reason else [MicClose(EndReason.SELF)])


def test_물리_버튼은_실린_발언_번호를_보지_않는다():
    b, client = run(Node(ME), SPEAKING, press(None, 4))
    assert cmds(client) == [("floor_release", 5, "self")]
    assert b.of(CommandResult) == []


@pytest.mark.parametrize(
    "turn, sent, reason",
    [
        pytest.param(5, None, RejectReason.STALE_TURN, id="with-turn"),
        pytest.param(None, ("floor_release", 6, "self"), None, id="no-turn-known-limit"),
    ],
)
def test_재승인_뒤_늦은_종료는_번호가_있어야_거른다(turn, sent, reason):
    # 결정 기록의 「남은 1장면」: 종료가 닿기 전에 반납 · 재요청 · 재승인이 끝났다.
    # 지금 화면 앱은 번호를 안 싣는다. 그래서 새 발언이 끝난다. 이 줄이 그 한계를 적어 둔다
    released = state(2, kind=Kind.RELEASE, device=ME, reason=EndReason.TIMEOUT)
    regrant = state(3, speaker=ME, turn=6, kind=Kind.GRANT, device=ME)
    b, client = run(Node(ME), SPEAKING, released, regrant, press(RELEASE, turn))
    assert cmds(client) == ([sent] if sent else [])
    assert results(b) == [(reason is None, reason)]


# ---- 장치 실패 ----


@pytest.mark.parametrize("kind", list(FaultKind), ids=lambda k: k.value)
def test_장치_실패면_마이크를_바로_닫고_device_fault_로_반납한다(kind, capsys):
    confirmed = state(2, kind=Kind.RELEASE, device=ME, reason=EndReason.DEVICE_FAULT)
    b, client = run(Node(ME), SPEAKING, (FROM_B, DeviceFault(kind, 5)), confirmed)

    assert cmds(client) == [("floor_release", 5, "device_fault")]
    assert client.delivery(MY_CMD) == [(1, False)]  # QoS 1, retained 아님 (§2)
    assert b.of(MicClose) == [MicClose(EndReason.DEVICE_FAULT)]  # 확인이 와도 다시 닫지 않는다
    assert status_of(b) == DeviceStatus.IDLE
    err = capsys.readouterr().err.splitlines()
    assert f"장치 실패: {kind.value} (발언 5)" in err
    assert "보냄: floor_release device_fault" in err


def test_장치_실패_반납은_진행자_확인_전에도_대기로_알린다():
    b, _ = run(Node(ME), SPEAKING, (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 5)))
    assert status_of(b) == DeviceStatus.IDLE


@pytest.mark.parametrize(
    "before, fault",
    [
        pytest.param([IDLE], DeviceFault(FaultKind.MIC_OPEN, 5), id="idle"),
        pytest.param([REQUESTING], DeviceFault(FaultKind.MIC_OPEN, 5), id="requesting"),
        pytest.param([state(1, session_id=None)], DeviceFault(FaultKind.STT_LOAD, None), id="session-wait"),
        pytest.param([SPEAKING], DeviceFault(FaultKind.MIC_OPEN, 4), id="speaking-late-turn"),
        pytest.param([SPEAKING], DeviceFault(FaultKind.STT_LOAD, None), id="speaking-no-turn"),
    ],
)
def test_지금_발언의_것이_아닌_장치_실패는_로그만_남긴다(before, fault, capsys):
    b, client = run(Node(ME), *before, (FROM_B, fault))
    assert cmds(client) == []
    assert b.of(MicClose) == []
    assert f"장치 실패: {fault.kind.value} (발언 {fault.turn}). 지금 발언이 아니라 반납하지 않는다" in capsys.readouterr().err.splitlines()


def test_같은_발언의_장치_실패가_두_번_와도_반납은_한_번이다():
    fault = (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 5))
    b, client = run(Node(ME), SPEAKING, fault, fault)
    assert cmds(client) == [("floor_release", 5, "device_fault")]
    assert b.of(MicClose) == [MicClose(EndReason.DEVICE_FAULT)]


def test_장치_실패_반납_뒤_온_마지막_문장은_보낸다():
    # D-32: 반납이면 닫을 때 하던 문장을 보낸다
    b, client = run(Node(ME), SPEAKING, (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 5)), (FROM_B, Spoken(5, "ko", "마지막 문장", "l-1", None)))
    assert [m["text"] for m in client.sent(MINE)] == ["마지막 문장"]


def test_장치_실패로_끝난_발언의_문장은_다른_단말이_재생한다():
    # 수신 판정은 끼어들기만 버린다 (receive_filter.judge)
    late = json.dumps(make_utterance(ME, SESSION, 5, 1, "ko", "마지막 문장")).encode()
    grant = state(1, speaker=ME, kind=Kind.GRANT, device=ME)
    released = state(2, kind=Kind.RELEASE, device=ME, reason=EndReason.DEVICE_FAULT)
    b, _ = run(Node(OTHER), grant, released, (RECEIVED, late))
    assert b.of(Play) == [Play(ME, 5, 1, "ko", "마지막 문장", False, None)]


def test_진행자_자기_장치_실패는_바로_반납하고_화면에_사유를_넘긴다():
    b, client = run(moderator(), (TYPED, "/start"), (TYPED, "/btn"), (FROM_B, DeviceFault(FaultKind.MIC_OPEN, 1)))
    assert changes(client)[-1] == ("release", MOD, "device_fault", None)
    assert b.of(MicClose) == [MicClose(EndReason.DEVICE_FAULT)]
    view = b.of(FloorView)[-1]
    assert (view.ended, view.reason) == (MOD, EndReason.DEVICE_FAULT)


def test_참여자_장치_실패_반납은_진행자_화면에_사유로_넘어간다():
    b, client = run(
        moderator(),
        (TYPED, "/start"),
        cmd_from("floor_request"),
        (TYPED, f"/grant {ME}"),
        cmd_from("floor_release", turn=1, reason="device_fault"),
    )
    assert changes(client)[-1] == ("release", ME, "device_fault", None)
    view = b.of(FloorView)[-1]
    assert (view.speaker, view.ended, view.reason) == (None, ME, EndReason.DEVICE_FAULT)


def test_늦은_장치_실패_반납은_다음_발언을_끝내지_않는다():
    b, client = run(
        moderator(),
        (TYPED, "/start"),
        cmd_from("floor_request"),
        (TYPED, f"/grant {ME}"),
        (TYPED, f"/revoke {ME}"),
        cmd_from("floor_request"),
        (TYPED, f"/grant {ME}"),
        cmd_from("floor_release", turn=1, reason="device_fault"),
    )
    assert changes(client)[-1] == ("resync", None, None, ME)
    assert b.of(FloorView)[-1].speaker == ME


def test_명령_파싱이_장치_실패_반납을_받는다():
    msg = cmd_message(ME, "floor_release", 3, "device_fault")
    (event, msg_id), problem = parse_cmd(MY_CMD, json.dumps(msg).encode())
    assert problem is None
    assert (event.device, event.turn, event.reason.value, msg_id) == (ME, 3, "device_fault", msg["msg_id"])
