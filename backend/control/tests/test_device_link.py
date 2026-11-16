# test_device_link.py: A·B 경계 시험 — 브로커 없이 (S15P31E111-99)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_device_link.py -q
#
# node.consume 을 진짜로 돌리고, B 자리에는 받은 사건을 적어 두는 RecordingB 를 둔다.
# 2단말 시험(Spoken → 상대 단말의 Play)은 test_node_broker.py 에 있다.

import asyncio
import json
import threading
import time

import paho.mqtt.client as mqtt
import pytest

from contract.events import (
    CommandResult,
    DeviceState,
    DeviceStatus,
    DeviceWarning,
    EndReason,
    FloorView,
    MicClose,
    MicOpen,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    SessionEnded,
    SessionStarted,
    SilenceReached,
    Spoken,
    StopPlay,
    WarningKind,
)
from control.device_info import INFO_FMT, info_message
from control.device_link import DeviceLink, entry
from control.floor import Change, FloorState, Kind
from control.floor_link import CMD_FMT, FLOOR_STATE, PARTICIPANT, cmd_message, state_message
from control.node import (
    CMD,
    FROM_B,
    INFO,
    LINK_DOWN,
    LINK_UP,
    MODERATOR,
    PRESENCE,
    RECEIVED,
    STATE,
    STOP,
    TYPED,
    Node,
    consume,
)
from control.presence import PRESENCE_FMT, presence_message
from control.pub import make_utterance

ME, MOD, OTHER = "ssafy-02", "ssafy-01", "ssafy-03"
SESSION, EPOCH = "s-1", "e0000001"
LIMIT = 10.0
MINE = f"e111/v1/utterance/{ME}"


class RecordingB:
    """받은 A → B 사건과 그 스레드를 적는다."""

    def __init__(self):
        self.got = []
        self.threads = set()
        self.to_control = None
        self.closed = False

    def start(self, to_control):
        self.to_control = to_control

    def handle(self, event):
        self.got.append(event)
        self.threads.add(threading.current_thread().name)

    def close(self):
        self.closed = True

    def of(self, *types):
        return [e for e in self.got if isinstance(e, types)]


class FakeClient:
    def __init__(self):
        self.published = []  # (토픽, dict)

    def publish(self, topic, payload, qos, retain=False):
        self.published.append((topic, json.loads(payload)))
        info = mqtt.MQTTMessageInfo(len(self.published))
        info.rc = mqtt.MQTT_ERR_SUCCESS
        return info

    def sent(self, topic):
        return [m for t, m in self.published if t == topic]


def state(seq, speaker=None, turn=0, queue=(), kind=Kind.RESYNC, device=None, reason=None, session_id=SESSION):
    """진행자 MOD 가 보낸 floor_state 의 바이트."""
    notice = FloorState(session_id, speaker, turn, tuple(queue), Change(kind, device, reason))
    return STATE, json.dumps(state_message(MOD, EPOCH, seq, notice)).encode()


def presence(device, status):
    return PRESENCE, (PRESENCE_FMT.format(device), json.dumps(presence_message(device, status)).encode())


def info(device, role=PARTICIPANT, run_id="r-a"):
    """device 가 보낸 device_info 의 바이트. 진행자 단말만 받는다."""
    return INFO, (INFO_FMT.format(device), json.dumps(info_message(device, role, "ko", run_id)).encode())


def speaking(name=ME, turn=1, lang="ko"):
    """발언 중인 참여자 단말."""
    node = Node(name, lang=lang)
    node.take_state(json.loads(state(1, speaker=name, turn=turn, kind=Kind.GRANT, device=name)[1]))
    return node


def moderator():
    """브로커에 붙은 진행자 단말. 접속 전 거부는 test_node.py 가 본다."""
    node = Node(MOD, role=MODERATOR, epoch=EPOCH)
    node.link_down = False
    return node


def said(text, turn, lang="ko"):
    return FROM_B, Spoken(turn, lang, text, "l-1", None)


def run(node, *events, b=None, limit=LIMIT, from_threads=None):
    """consume 을 돌린다. 루프 밖 스레드에서 events 를 차례로 넣고 STOP 을 넣는다.

    from_threads(put, to_control): 있으면 events 대신 이것을 루프 밖 스레드에서 부른다.
    """
    b = b or RecordingB()
    client = FakeClient()

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        link = DeviceLink(node, b, limit)
        link.start(lambda event: put((FROM_B, event)))

        def feed(put, to_control):
            for event in events:
                put(event)

        def outside():
            (from_threads or feed)(put, b.to_control)
            put((STOP, None))

        t = threading.Thread(target=outside, name="outside")
        t.start()
        await asyncio.wait_for(consume(inbox, node, client, link), timeout=2)
        t.join()

    asyncio.run(scenario())
    return b, client


def statuses(b):
    return [e.status for e in b.of(DeviceState)]


# ---- A → B: 발언권이 바뀌면 ----


def test_무음_한도_기본값은_10초다():
    # 11/09 Pi 실기기 시험 뒤 20초에서 되돌렸다. 화면 앱도 10초로 그린다 (S15P31E111-196)
    b = RecordingB()
    DeviceLink(speaking(turn=1), b).start(lambda event: None)
    assert b.of(MicOpen) == [MicOpen(1, 10.0)]


def test_승인되면_마이크를_열고_반납이_확인되면_닫는다():
    b, _ = run(
        Node(ME),
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        state(3, turn=1, kind=Kind.RELEASE, device=ME, reason=EndReason.SELF),
    )
    assert b.of(MicOpen, MicClose) == [MicOpen(1, LIMIT), MicClose(EndReason.SELF)]
    assert statuses(b) == [DeviceStatus.DISCONNECTED, DeviceStatus.IDLE, DeviceStatus.SPEAKING, DeviceStatus.IDLE]
    assert b.threads == {threading.main_thread().name}  # A → B 는 루프 스레드에서만


def test_한_사건에서는_마이크_단말_상태_화면_순서로_보낸다():
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START), state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME))
    i = b.got.index(MicOpen(1, LIMIT))
    assert b.got[i + 1] == DeviceState(DeviceStatus.SPEAKING, False, MOD)
    assert isinstance(b.got[i + 2], FloorView) and b.got[i + 2].speaker == ME
    assert len(b.got) == i + 3


def test_끼어들기면_다른_단말은_재생을_멈추고_회수된_단말은_마이크만_닫는다():
    events = (
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        state(3, speaker=MOD, turn=2, kind=Kind.REVOKE, device=ME, reason=EndReason.BARGE_IN),
    )
    other, _ = run(Node(OTHER), *events)
    me, _ = run(Node(ME), *events)

    assert other.of(StopPlay) == [StopPlay(ME)]
    assert other.got.index(StopPlay(ME)) < len(other.got) - 1  # 화면보다 먼저
    assert other.of(MicOpen, MicClose) == []
    assert me.of(StopPlay) == []
    assert me.of(MicClose) == [MicClose(EndReason.BARGE_IN)]


def test_진행자가_회수하면_다른_단말은_재생을_멈추고_회수된_단말은_마이크만_닫는다():
    # 11/16 ssafy-02(진행자)에서 회수 뒤 ssafy-03 의 소리가 11초 더 났다 (S15P31E111-242)
    events = (
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        state(3, turn=1, kind=Kind.REVOKE, device=ME, reason=EndReason.MODERATOR),
    )
    other, _ = run(Node(OTHER), *events)
    me, _ = run(Node(ME), *events)

    assert other.of(StopPlay) == [StopPlay(ME)]
    assert other.got.index(StopPlay(ME)) < len(other.got) - 1  # 화면보다 먼저
    assert me.of(StopPlay) == []
    assert me.of(MicClose) == [MicClose(EndReason.MODERATOR)]


def test_진행자_단말이_화면에서_회수해도_제_재생을_멈춘다():
    # 11/16 에 소리가 이어진 쪽은 진행자 단말 자신이다. floor_state 를 받는 것이 아니라 제가 정한 변화를 본다
    cmd = json.dumps(cmd_message(ME, "floor_request")).encode()
    b, client = run(moderator(), (TYPED, "/start"), (CMD, (CMD_FMT.format(ME), cmd)),
                    (FROM_B, ScreenGrant(ME)), (FROM_B, ScreenRevoke(ME)))
    assert [m["change"]["kind"] for m in client.sent(FLOOR_STATE)][-2:] == ["grant", "revoke"]
    assert b.of(StopPlay) == [StopPlay(ME)]


def heard(sender, turn, index=1, session_id=SESSION):
    """다른 단말이 보낸 발화의 바이트. 수신 판정을 지나면 B 에 Play 로 간다."""
    return RECEIVED, json.dumps(make_utterance(sender, session_id, turn, index, "ko", "x")).encode()


def test_세션이_끝나면_그_세션에서_들은_사람_모두의_재생을_세션_끝_알림보다_먼저_멈춘다():
    # 11/16 사용자 요청 「세션 종료 때도 소리 끊어보자」 (S15P31E111-242). 진행자 발화도 멈춘다
    b, _ = run(
        Node(OTHER),
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=MOD, turn=1, kind=Kind.GRANT, device=MOD),
        heard(MOD, 1),
        state(3, turn=1, kind=Kind.RELEASE, device=MOD, reason=EndReason.SELF),  # 반납은 안 멈춘다
        state(4, speaker=ME, turn=2, kind=Kind.GRANT, device=ME),
        heard(ME, 2),
        state(5, turn=2, kind=Kind.SESSION_END, device=ME, reason=EndReason.SESSION_END, session_id=None),
        state(6, kind=Kind.SESSION_START, session_id="s-2"),
        state(7, kind=Kind.SESSION_END, session_id=None),  # 새 세션에서는 아무도 안 들었다
    )
    assert b.of(StopPlay) == [StopPlay(MOD), StopPlay(ME)]
    assert b.got.index(StopPlay(ME)) < b.got.index(SessionEnded(SESSION))


def test_진행자_단말도_세션을_끝내면_제_재생을_멈춘다():
    cmd = json.dumps(cmd_message(ME, "floor_request")).encode()
    session = f"s-{EPOCH}-1"  # 진행자가 만든 첫 세션 (test_node.py)
    b, _ = run(moderator(), (TYPED, "/start"), (CMD, (CMD_FMT.format(ME), cmd)), (FROM_B, ScreenGrant(ME)),
               heard(ME, 1, session_id=session), (TYPED, "/end"))
    assert len(b.of(Play)) == 1
    assert b.of(StopPlay) == [StopPlay(ME)]
    assert b.got.index(StopPlay(ME)) < b.got.index(SessionEnded(session))


def test_연결이_끊겨도_세션은_그대로라_재생을_멈추지_않는다():
    b, _ = run(
        Node(OTHER),
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        heard(ME, 1),
        (LINK_DOWN, "끊김"),
    )
    assert len(b.of(Play)) == 1
    assert b.of(StopPlay) == []


@pytest.mark.parametrize(
    ("kind", "reason"),
    [
        pytest.param(Kind.REVOKE, EndReason.DISCONNECT, id="disconnect"),
        pytest.param(Kind.RELEASE, EndReason.SELF, id="self"),
        pytest.param(Kind.RELEASE, EndReason.TIMEOUT, id="timeout"),
    ],
)
def test_끊김_회수와_반납에는_재생을_멈추지_않는다(kind, reason):
    # 진행자가 끊은 것이 아니다. 이미 받은 말은 끝까지 들려준다 (device_link.py STOPS)
    b, _ = run(
        Node(OTHER),
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        state(3, turn=1, kind=kind, device=ME, reason=reason),
    )
    assert b.of(StopPlay) == []


def test_다시_켠_발언자는_마이크를_열지_않고_한_번_내놓는다():
    # D-89 ②. retained 뒤에 online 을 받은 진행자의 resync 가 내놓기보다 먼저 와도 열리지 않는다
    b, client = run(
        Node(ME),
        (LINK_UP, "Success"),
        state(7, speaker=ME, turn=3, kind=Kind.GRANT, device=ME),
        state(8, speaker=ME, turn=3),
        state(9, turn=3, kind=Kind.REVOKE, device=ME, reason=EndReason.DISCONNECT),
    )
    assert b.of(MicOpen, MicClose) == []
    assert DeviceStatus.SPEAKING not in statuses(b)
    assert statuses(b)[-1] == DeviceStatus.IDLE
    cmds = client.sent(CMD_FMT.format(ME))
    assert [(m["type"], m["turn"], m["reason"]) for m in cmds] == [("floor_release", 3, "disconnect")]


def test_연결만_끊겼다_돌아온_발언자는_마이크를_다시_열지_않는다():
    granted = state(2, speaker=ME, turn=1, kind=Kind.GRANT, device=ME)
    b, client = run(
        Node(ME),
        (LINK_UP, "Success"),
        state(1, kind=Kind.SESSION_START),
        granted,
        (LINK_DOWN, "끊김"),
        (LINK_UP, "Success"),
        granted,
        said("돌아온 뒤 문장", 1),
    )
    assert b.of(MicOpen) == [MicOpen(1, LIMIT)]
    assert b.of(MicClose) == [MicClose(EndReason.DISCONNECT)]
    assert client.sent(MINE) == []
    assert [m["reason"] for m in client.sent(CMD_FMT.format(ME))] == ["disconnect"]


def test_돌아온_발언자의_끝난_사유가_다른_단말_화면에_간다():
    b, _ = run(
        Node(OTHER),
        state(1, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),
        state(2, turn=1, kind=Kind.REVOKE, device=ME, reason=EndReason.DISCONNECT),
    )
    last = b.of(FloorView)[-1]
    assert (last.speaker, last.ended, last.reason) == (None, ME, EndReason.DISCONNECT)


def test_같은_floor_state_를_다시_받아도_재생_멈춤은_한_번():
    barge = state(3, speaker=MOD, turn=2, kind=Kind.REVOKE, device=ME, reason=EndReason.BARGE_IN)
    b, _ = run(Node(OTHER), state(1, kind=Kind.SESSION_START), barge, (LINK_DOWN, "끊김"), barge)
    assert b.of(StopPlay) == [StopPlay(ME)]


def test_값이_같으면_단말_상태와_화면을_다시_보내지_않는다():
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START), state(2), state(3))
    assert len(b.of(DeviceState)) == 2  # 처음(연결 끊김) + 대기
    assert len(b.of(FloorView)) == 2  # 처음 + session_start. resync 둘은 화면에 같은 값이다


def test_화면용_정보에_접속_현황과_끝난_발언을_싣는다():
    b, _ = run(
        Node(ME),
        presence(OTHER, "online"),
        presence(MOD, "online"),
        presence("ssafy-04", "offline"),
        presence(ME, "offline"),  # 자기 것은 뺀다
        state(1, kind=Kind.SESSION_START),
        state(2, speaker=OTHER, turn=1, queue=(ME,), kind=Kind.GRANT, device=OTHER),
        state(3, turn=1, queue=(ME,), kind=Kind.RELEASE, device=OTHER, reason=EndReason.TIMEOUT),
    )
    assert b.of(FloorView)[-1] == FloorView(
        session_id=SESSION,
        speaker=None,
        turn=1,
        queue=(ME,),
        online=(MOD, OTHER),
        offline=("ssafy-04",),
        leaving=(),
        warnings=(),
        ended=OTHER,
        reason=EndReason.TIMEOUT,
    )


def test_진행자_단말은_대기열에_요청이_있으면_알린다():
    cmd = json.dumps(cmd_message(ME, "floor_request")).encode()
    b, _ = run(moderator(), (TYPED, "/start"), (CMD, (CMD_FMT.format(ME), cmd)))
    assert b.of(DeviceState)[-1] == DeviceState(DeviceStatus.IDLE, True, MOD)


# ---- A → B: 진행자 단말 번호 (S15P31E111-198) ----


def test_참여자_단말은_floor_state_를_받기_전엔_진행자를_모르고_받으면_보낸_단말을_싣는다():
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START))
    assert b.of(DeviceState) == [
        DeviceState(DeviceStatus.DISCONNECTED, False, None),
        DeviceState(DeviceStatus.IDLE, False, MOD),
    ]


def test_진행자_단말은_제_번호를_싣는다():
    b, _ = run(moderator(), (TYPED, "/start"))
    assert [d.moderator for d in b.of(DeviceState)] == [None, MOD]


def test_진행자가_바뀌면_상태가_같아도_단말_상태를_다시_보낸다():
    notice = FloorState(SESSION, None, 0, (), Change(Kind.RESYNC))
    other_mod = STATE, json.dumps(state_message("ssafy-05", "e0000002", 1, notice)).encode()
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START), other_mod)
    assert b.of(DeviceState)[-2:] == [
        DeviceState(DeviceStatus.IDLE, False, MOD),
        DeviceState(DeviceStatus.IDLE, False, "ssafy-05"),
    ]


def test_연결이_끊겨도_마지막_진행자_번호는_그대로_싣는다():
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START), (LINK_DOWN, "끊김"))
    assert b.of(DeviceState)[-1] == DeviceState(DeviceStatus.DISCONNECTED, False, MOD)


# ---- A → B: 화면용 경고 ----


def warnings_sent(b):
    """보낸 FloorView 의 warnings. 다른 칸 때문에 다시 보낸 것은 하나로 접는다."""
    out = []
    for view in b.of(FloorView):
        if not out or out[-1] != view.warnings:
            out.append(view.warnings)
    return out


def test_진행자_단말은_경고가_걸리고_풀릴_때마다_화면용_정보를_다시_보낸다():
    b, _ = run(
        Node(MOD, role=MODERATOR, epoch=EPOCH),
        presence(OTHER, "online"),
        info(OTHER, MODERATOR),
        presence(OTHER, "offline"),
    )
    assert warnings_sent(b) == [(), (DeviceWarning(WarningKind.TWO_MODERATORS, (MOD, OTHER)),), ()]


def test_번호_겹침이_시간이_지나_풀려도_화면용_정보를_다시_보낸다():
    # 겹침은 사건 없이 풀린다. Roster 가 돌려준 초 뒤에 루프 타이머가 RECHECK 를 넣고, 그 뒤 sync 가 보낸다
    node = Node(MOD, role=MODERATOR, epoch=EPOCH)
    node.roster.hold = 0.05  # 30초를 기다리지 않는다

    def from_threads(put, to_control):
        for run_id in ("r-a", "r-b", "r-a"):  # run_id 가 A→B→A 로 되돌아오면 겹침이다
            put(info(ME, run_id=run_id))
        time.sleep(0.3)

    b, _ = run(node, from_threads=from_threads)
    assert warnings_sent(b) == [(), (DeviceWarning(WarningKind.SAME_NUMBER, (ME,)),), ()]


def test_참여자_단말은_경고를_늘_빈_값으로_보낸다():
    b, _ = run(Node(ME), info(OTHER, MODERATOR), info(MOD, MODERATOR), state(1, kind=Kind.SESSION_START))
    assert {view.warnings for view in b.of(FloorView)} == {()}


# ---- A → B: 세션 시작 · 종료 ----


def sessions(b):
    return b.of(SessionStarted, SessionEnded)


def test_세션이_시작되고_끝나면_한_번씩_알린다():
    b, _ = run(
        Node(ME),
        state(1, kind=Kind.SESSION_START),
        state(2),  # 같은 세션의 resync
        (LINK_DOWN, "끊김"),
        state(2),  # 다시 붙어 retained 를 또 받는다
        state(3, kind=Kind.SESSION_END, session_id=None),
        state(4, session_id=None),
    )
    assert sessions(b) == [SessionStarted(SESSION), SessionEnded(SESSION)]


def test_다른_세션으로_바로_바뀌면_끝을_먼저_알린다():
    # 끊긴 동안 진행자가 세션을 끝내고 새로 열면 사이의 "세션 없음" 을 못 본다
    b, _ = run(Node(ME), state(1, kind=Kind.SESSION_START), state(5, kind=Kind.SESSION_START, session_id="s-2"))
    assert sessions(b) == [SessionStarted(SESSION), SessionEnded(SESSION), SessionStarted("s-2")]


def test_켜질_때_이미_세션_중이면_시작을_한_번_알린다():
    # 첫 floor_state 가 retained 다. 세션 시작 알림(kind=session_start)은 보지 못했다
    b, _ = run(Node(ME), state(7, speaker=OTHER, turn=3), state(7, speaker=OTHER, turn=3), state(8, turn=3))
    assert sessions(b) == [SessionStarted(SESSION)]


def test_진행자_단말도_자기_세션의_시작과_끝을_알린다():
    b, _ = run(moderator(), (TYPED, "/start"), (TYPED, "/end"), (TYPED, "/start"))
    first, second = f"s-{EPOCH}-1", f"s-{EPOCH}-2"
    assert sessions(b) == [SessionStarted(first), SessionEnded(first), SessionStarted(second)]


def test_마이크_사건은_제_세션_안에_든다():
    # 세션 시작 → 마이크 열기 … 마이크 닫기 → 세션 끝. 화면용 정보도 세션 시작 뒤다
    b, _ = run(
        Node(ME),
        state(1, speaker=ME, turn=1, kind=Kind.GRANT, device=ME),  # 켜질 때 이미 발언 중
        state(2, turn=1, kind=Kind.SESSION_END, device=ME, reason=EndReason.SESSION_END, session_id=None),
    )
    assert b.of(SessionStarted, SessionEnded, MicOpen, MicClose) == [
        SessionStarted(SESSION),
        MicOpen(1, LIMIT),
        MicClose(EndReason.SESSION_END),
        SessionEnded(SESSION),
    ]
    in_session = next(i for i, e in enumerate(b.got) if isinstance(e, FloorView) and e.session_id == SESSION)
    assert b.got.index(SessionStarted(SESSION)) < in_session


# ---- A → B: 받은 발화 ----


def test_받은_발화는_B에_재생_지시로_넘기고_언어가_다르면_번역_표시를_단다():
    def utterance(sender, lang, index):
        return RECEIVED, json.dumps(make_utterance(sender, SESSION, 1, index, lang, "x")).encode()

    node = Node(ME, lang="ko")
    node.take_state(json.loads(state(1, speaker=MOD, turn=1)[1]))
    b, _ = run(node, utterance(MOD, "en", 1), utterance(MOD, "ko", 2), utterance(ME, "ko", 1))
    assert b.of(Play) == [Play(MOD, 1, 1, "en", "x", True, None), Play(MOD, 1, 2, "ko", "x", False, None)]  # 자기 발화는 없다


def test_끊김으로_회수된_발언의_문장이_재접속_뒤에_와도_재생하지_않는다(capsys):
    def utterance(index):
        return RECEIVED, json.dumps(make_utterance(OTHER, SESSION, 1, index, "ko", "x")).encode()

    b, _ = run(
        Node(ME),
        state(1, speaker=OTHER, turn=1, kind=Kind.GRANT, device=OTHER),
        utterance(1),
        state(2, turn=1, kind=Kind.REVOKE, device=OTHER, reason=EndReason.DISCONNECT),
        state(3, turn=1),  # 그 단말이 다시 붙어 진행자가 상태를 다시 알렸다
        utterance(2),
    )
    assert b.of(Play) == [Play(OTHER, 1, 1, "ko", "x", False, None)]
    assert "버림: disconnect" in capsys.readouterr().err.splitlines()


# ---- B → A: 보낼 발화 ----


def test_발언_중이면_B가_실은_발언_번호와_언어로_보낸다(capsys):
    _, client = run(speaking(turn=3), said("hello", 3, "en"), said("bye", 3, "en"))
    assert [(m["turn"], m["index"], m["lang"], m["text"]) for m in client.sent(MINE)] == [
        (3, 1, "en", "hello"),
        (3, 2, "en", "bye"),
    ]
    assert capsys.readouterr().err.splitlines() == ["보냄 #1: hello", "보냄 #2: bye"]


def test_발언권_없이_온_발화는_보내지_않는다(capsys):
    node = Node(ME)
    node.take_state(json.loads(state(1)[1]))
    _, client = run(node, said("하나", 1))
    assert client.published == []
    assert capsys.readouterr().err.splitlines() == ["못 보냄: 발언권 없음 (나: 대기)"]


@pytest.mark.parametrize(
    "close",
    [
        pytest.param((TYPED, "/btn"), id="self"),
        pytest.param((FROM_B, SilenceReached(7)), id="timeout"),
    ],
)
def test_본인_반납이나_시간_초과로_닫은_뒤_온_마지막_문장은_보낸다(close):
    # D-32: 닫을 때 하던 문장 하나가 늦게 온다
    _, client = run(speaking(turn=7), said("앞 문장", 7), close, said("마지막 문장", 7))
    assert [(m["turn"], m["index"], m["text"]) for m in client.sent(MINE)] == [(7, 1, "앞 문장"), (7, 2, "마지막 문장")]


@pytest.mark.parametrize("reason", [EndReason.MODERATOR, EndReason.BARGE_IN, EndReason.DISCONNECT])
def test_회수된_뒤에_온_문장은_버린다(reason, capsys):
    # F-04-R4
    speaker = MOD if reason == EndReason.BARGE_IN else None
    _, client = run(
        speaking(turn=7),
        state(2, speaker=speaker, turn=8 if speaker else 7, kind=Kind.REVOKE, device=ME, reason=reason),
        said("늦은 문장", 7),
    )
    assert client.sent(MINE) == []
    assert capsys.readouterr().err.splitlines()[-1] == "못 보냄: 발언권 없음 (나: 대기)"


def test_세션이_끝난_뒤에_온_문장은_버린다():
    _, client = run(
        speaking(turn=7),
        state(2, turn=7, kind=Kind.SESSION_END, device=ME, reason=EndReason.SESSION_END, session_id=None),
        said("늦은 문장", 7),
    )
    assert client.sent(MINE) == []


def test_새_세션의_발언_1_도_발화_번호를_1부터_센다():
    node = speaking(turn=1)
    assert node.next_utterance("a", 1)["index"] == 1
    node.take_state(json.loads(state(2, session_id="s-2", speaker=ME, turn=1, kind=Kind.GRANT, device=ME)[1]))
    assert node.next_utterance("b", 1)["index"] == 1


# ---- B → A: 무음 신호 ----


def test_무음_신호면_마이크를_바로_닫고_시간_초과_반납을_보낸다(capsys):
    b, client = run(
        speaking(turn=4),
        (FROM_B, SilenceReached(4)),
        state(2, turn=4, kind=Kind.RELEASE, device=ME, reason=EndReason.TIMEOUT),
    )
    [msg] = client.sent(CMD_FMT.format(ME))
    assert (msg["type"], msg["turn"], msg["reason"]) == ("floor_release", 4, "timeout")
    assert b.of(MicClose) == [MicClose(EndReason.TIMEOUT)]  # 확인이 와도 다시 닫지 않는다
    assert statuses(b)[-1] == DeviceStatus.IDLE
    assert "보냄: floor_release timeout" in capsys.readouterr().err.splitlines()


def test_늦은_무음_신호는_버린다(capsys):
    _, client = run(speaking(turn=4), (FROM_B, SilenceReached(3)), (FROM_B, SilenceReached(4)), (FROM_B, SilenceReached(4)))
    assert len(client.sent(CMD_FMT.format(ME))) == 1
    err = capsys.readouterr().err.splitlines()
    assert err.count("버림: 늦은 무음 신호 (발언 3)") == 1
    assert err.count("버림: 늦은 무음 신호 (발언 4)") == 1  # 둘째 신호. 마이크는 이미 닫혔다


def test_본인_반납_뒤_반납_전_floor_state_가_와도_마이크를_다시_열지_않는다():
    # 진행자가 내 반납보다 먼저 받은 요청을 알렸다. 그 뒤 반납이 반영된다 (S15P31E111-168)
    b, _ = run(
        speaking(turn=4),
        (TYPED, "/btn"),
        state(2, speaker=ME, turn=4, queue=(OTHER,), kind=Kind.REQUEST, device=OTHER),
        state(3, turn=4, queue=(OTHER,), kind=Kind.RELEASE, device=ME, reason=EndReason.SELF),
    )
    assert b.of(MicOpen, MicClose) == [MicOpen(4, LIMIT), MicClose(EndReason.SELF)]
    assert statuses(b) == [DeviceStatus.SPEAKING, DeviceStatus.IDLE]
    assert b.of(FloorView)[-1].queue == (OTHER,)  # 화면에는 새 대기열이 간다


def test_본인_반납이_반영된_뒤_다시_승인되면_마이크를_연다():
    b, _ = run(
        speaking(turn=4),
        (TYPED, "/btn"),
        state(2, speaker=ME, turn=4),
        state(3, turn=4, kind=Kind.RELEASE, device=ME, reason=EndReason.SELF),
        state(4, speaker=ME, turn=5, kind=Kind.GRANT, device=ME),
    )
    assert b.of(MicOpen, MicClose) == [MicOpen(4, LIMIT), MicClose(EndReason.SELF), MicOpen(5, LIMIT)]


def test_시간_초과_반납_뒤에도_진행자가_발언자로_두면_마이크를_다시_연다():
    b, _ = run(speaking(turn=4), (FROM_B, SilenceReached(4)), state(2, speaker=ME, turn=4))
    assert b.of(MicOpen, MicClose)[-2:] == [MicClose(EndReason.TIMEOUT), MicOpen(4, LIMIT)]


def test_진행자의_무음_신호는_진행자_단말에서_바로_반납한다():
    b, client = run(moderator(), (TYPED, "/start"), (TYPED, "/btn"), (FROM_B, SilenceReached(1)))
    c = client.sent(FLOOR_STATE)[-1]["change"]
    assert (c["kind"], c["device"], c["reason"]) == ("release", MOD, "timeout")
    assert b.of(MicOpen, MicClose) == [MicOpen(1, LIMIT), MicClose(EndReason.TIMEOUT)]


# ---- B → A 입구 ----


def test_B_입구는_루프_밖_여러_스레드에서_불러도_루프_스레드에서_처리한다():
    node = speaking(turn=1)
    handled_on = []
    real = node.next_utterance

    def spy(*args):
        handled_on.append(threading.current_thread().name)
        return real(*args)

    node.next_utterance = spy

    def from_threads(put, to_control):
        def asr(n):
            for i in range(25):
                to_control(Spoken(1, "ko", f"{n}-{i}", f"{n}-{i}", None))

        workers = [threading.Thread(target=asr, args=(n,), name=f"asr-{n}") for n in range(4)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()

    _, client = run(node, from_threads=from_threads)
    sent = client.sent(MINE)
    assert sorted(m["index"] for m in sent) == list(range(1, 101))
    assert set(handled_on) == {threading.main_thread().name}
    for n in range(4):  # 한 스레드가 넣은 순서는 지킨다
        mine = [m["text"] for m in sent if m["text"].startswith(f"{n}-")]
        assert mine == [f"{n}-{i}" for i in range(25)]


def test_B_입구에_A_로_가는_사건이_아니면_그_자리에서_터진다():
    got = []
    to_control = entry(got.append)
    with pytest.raises(TypeError):
        to_control(MicOpen(1, LIMIT))
    assert got == []


def test_화면_조작은_B_입구로_받아_판정하고_결과를_하나_돌려준다(capsys):
    op = ScreenGrant(ME)
    b, client = run(moderator(), from_threads=lambda put, to_control: to_control(op))
    [result] = b.of(CommandResult)
    assert result == CommandResult(op, False, RejectReason.NO_SESSION)
    assert result.command is op  # B 는 넘긴 사건과 is 로 맞춰 제 cmd_id 를 찾는다
    assert client.published == []
    assert capsys.readouterr().err.splitlines() == [f"그대로: {op!r} (no_session)"]
