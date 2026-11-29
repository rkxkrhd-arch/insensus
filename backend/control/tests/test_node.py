# test_node.py: node.py 시험 — 브로커 없이 (S15P31E111-45, 발언권 연결 -104)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests -q
#
# 브로커가 있어야 하는 시험(진행자 1 + 참여자 2, No Local)은 test_node_broker.py 에 있다.
# pytest-asyncio 를 더하지 않으려고 비동기 시험은 asyncio.run 으로 감싼다.

import asyncio
import json
import threading
import time

import paho.mqtt.client as mqtt
import pytest
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

import control.node as node_mod
from contract.events import (
    CommandResult,
    DeviceStatus,
    LangChanged,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    Spoken,
)
from control.device_info import INFO_FMT, info_message
from control.device_link import DeviceLink
from control.fake_b import FakeB
from control.floor import Change, FloorState, Kind, Reason
from control.floor_link import CMD_FMT, FLOOR_STATE, MODERATOR, PARTICIPANT, cmd_message, state_message
from control.node import (
    CMD,
    FROM_B,
    INFO,
    INPUT_END,
    LINK,
    LINK_DOWN,
    LINK_UP,
    PRESENCE,
    RECEIVED,
    STATE,
    STATUS_KO,
    STOP,
    TYPED,
    Node,
    consume,
    make_client,
    parse_args,
)
from control.presence import PRESENCE_FMT, presence_message
from control.pub import make_utterance

ME = "ssafy-02"
MOD = "ssafy-01"
OTHER = "ssafy-03"
SESSION = "s-1"
EPOCH = "e0000001"


def payload_of(sender="ssafy-01", session_id=SESSION, turn=1, index=1, text="출구는 어디에 있나요?"):
    return json.dumps(make_utterance(sender, session_id, turn, index, "ko", text), ensure_ascii=False).encode()


def state_of(
    session_id=SESSION, speaker=None, turn=0, queue=(), kind=Kind.RESYNC, device=None, reason=None, epoch=EPOCH, seq=1
):
    """진행자 MOD 가 보낸 floor_state dict."""
    notice = FloorState(session_id, speaker, turn, tuple(queue), Change(kind, device, reason))
    return state_message(MOD, epoch, seq, notice)


SPEAKING = state_of(speaker="ssafy-01", turn=1)  # 발화 기본값(ssafy-01 의 발언 1)이 발언 중
# 가짜 B 가 찍는 줄. node_in() 은 세션 중이라 link.start 가 SessionStarted 를 먼저 보낸다
STARTED = f"세션 로그 시작: {SESSION}"


def node_in(state=None, name=ME, **kwargs):
    """floor_state 하나를 받은 참여자 단말. 기본은 세션 중."""
    node = Node(name, **kwargs)
    node.take_state(state or state_of())
    return node


def fake_message(payload, topic="e111/v1/utterance/ssafy-01"):
    msg = mqtt.MQTTMessage(topic=topic.encode())
    msg.payload = payload
    return msg


class FakeClient:
    """publish·subscribe 부른 것만 기록한다. 브로커에 붙지 않는다."""

    def __init__(self, rc=mqtt.MQTT_ERR_SUCCESS):
        self.rc = rc
        self.published = []  # (토픽, dict, qos, retain)
        self.subscribed = []

    def publish(self, topic, payload, qos, retain=False):
        self.published.append((topic, json.loads(payload), qos, retain))
        info = mqtt.MQTTMessageInfo(len(self.published))
        info.rc = self.rc
        return info

    def subscribe(self, topic, options=None):
        self.subscribed.append(topic)

    def sent(self, topic):
        return [m for t, m, _, _ in self.published if t == topic]


def run_consume(events_from_threads, node, client, device=None):
    """루프를 돌리고, 다른 스레드들에서 make_client 의 콜백·put 을 불러 사건을 넣는다.

    events_from_threads(put, paho) : 루프 밖 스레드에서 부를 함수. 다 넣은 뒤 STOP 을 넣는다 (Ctrl+C 와 같다).
    device : B. 없으면 표준 입력 없는 가짜 B (Play 를 표준 출력에 찍는다)
    """

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        paho = make_client(node.name, put, node.role)  # 진짜 콜백을 쓴다. connect 는 안 한다
        link = DeviceLink(node, device or FakeB(node.lang))
        link.start(lambda event: put((FROM_B, event)))
        t = threading.Thread(target=events_from_threads, args=(put, paho), name="fake-paho")
        t.start()
        await asyncio.wait_for(consume(inbox, node, client, link), timeout=2)
        t.join()

    asyncio.run(scenario())


def feed(*events):
    """사건 목록을 차례로 넣고 STOP 을 넣는 events_from_threads."""

    def from_threads(put, paho):
        for event in events:
            put(event)
        put((STOP, None))

    return from_threads


def said(text, turn, lang="ko", voice=None):
    """B 가 넘긴 보낼 발화 사건."""
    return FROM_B, Spoken(turn, lang, text, "l-1", voice)


def test_paho_스레드에서_온_메시지를_루프_스레드에서_거른다(monkeypatch):
    # paho 콜백 → call_soon_threadsafe → 루프 안에서 거른다
    judged_on = []
    real_judge = node_mod.judge

    def spy(*args, **kwargs):
        judged_on.append(threading.current_thread().name)
        return real_judge(*args, **kwargs)

    monkeypatch.setattr(node_mod, "judge", spy)
    callback_on = []

    def from_paho(put, paho):
        callback_on.append(threading.current_thread().name)
        paho.on_message(paho, None, fake_message(payload_of()))
        put((STOP, None))

    run_consume(from_paho, node_in(SPEAKING), FakeClient())

    assert callback_on == ["fake-paho"]
    assert judged_on == [threading.main_thread().name]  # asyncio.run 의 루프는 이 스레드에서 돈다


def test_받은_발화를_판정대로_찍는다(capsys):
    # PLAY 는 표준 출력, SELF 는 안 찍음, DROP 은 표준 오류
    def from_paho(put, paho):
        paho.on_message(paho, None, fake_message(payload_of()))  # PLAY
        paho.on_message(paho, None, fake_message(payload_of()))  # 같은 것 한 번 더 → duplicate
        paho.on_message(paho, None, fake_message(payload_of(sender=ME, turn=2)))  # 자기 발화 → SELF. 발언 1 이면 #4 에 먼저 걸린다
        paho.on_message(paho, None, fake_message(payload_of(session_id="s-0")))  # 다른 세션
        paho.on_message(paho, None, fake_message(b"{not json"))
        put((STOP, None))

    run_consume(from_paho, node_in(SPEAKING), FakeClient())

    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요?"]
    assert err.splitlines() == [STARTED, "버림: duplicate", "버림: other_session", "버림: JSON 아님"]


def test_화면에서_바꾼_언어는_다음에_받는_발화의_번역_판정부터_쓴다(capsys):
    # S15P31E111-203. B 가 LangChanged 를 올리면 A 의 내 언어(receive_filter #7)가 바뀐다. 가짜 B 는 옮길 때 「번역」을 붙여 찍는다
    def from_paho(put, paho):
        paho.on_message(paho, None, fake_message(payload_of(index=1)))  # ko 발화, 내 언어 en → 옮긴다
        put((FROM_B, LangChanged("ko")))
        paho.on_message(paho, None, fake_message(payload_of(index=2)))  # 내 언어 ko → 그대로
        put((STOP, None))

    node = node_in(SPEAKING, lang="en")
    run_consume(from_paho, node, FakeClient())

    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요? (번역 ko→en)", "[ssafy-01] 출구는 어디에 있나요?"]
    assert "언어: en → ko (다음에 받는 발화부터)" in err.splitlines()
    assert node.lang == "ko"


def test_모르는_언어는_버리고_내_언어를_그대로_둔다(capsys):
    # 값 검사는 만드는 쪽(B 의 PUT)이 한다. 여기까지 오면 B 쪽 잘못이라 한 줄 남기고 버린다
    node = node_in(SPEAKING, lang="en")
    run_consume(feed((FROM_B, LangChanged("fr"))), node, FakeClient())

    assert node.lang == "en"
    assert "버림: 모르는 언어 'fr'" in capsys.readouterr().err.splitlines()


def test_입력이_끝나도_받기는_계속한다(capsys):
    # 받기 전용 단말(< /dev/null, 서비스)은 입력이 바로 끝난다. 그 뒤에 온 발화도 찍어야 한다
    def from_paho(put, paho):
        put((INPUT_END, None))
        paho.on_message(paho, None, fake_message(payload_of()))
        put((STOP, None))

    run_consume(from_paho, node_in(SPEAKING), FakeClient())

    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요?"]
    assert err.splitlines() == [STARTED, "입력 끝, 받기는 계속 (Ctrl+C 로 끝)"]


def test_모양이_틀리면_이유까지_찍는다():
    bad = json.dumps({**make_utterance("ssafy-01", SESSION, 1, 1, "ko", "x"), "turn": "1"}).encode()
    assert node_in().receive(bad) == (None, "버림: schema turn 타입 틀림")


def test_자기_발화는_아무것도_찍지_않는다():
    # T-NET-02: No Local 이 안 먹어 돌아와도 judge 의 #6 에서 막는다
    assert node_in().receive(payload_of(sender=ME)) == (None, None)


def test_세션_전에는_발화를_받지_않는다():
    node = Node(ME)  # floor_state 를 아직 못 받았다
    assert node.receive(payload_of()) == (None, "버림: other_session")


def test_floor_state_로_세션이_바뀌면_중복_기억을_비운다():
    node = node_in()
    assert node.receive(payload_of())[0] is not None
    node.take_state(state_of(session_id="s-2", seq=2))
    node.take_state(state_of(session_id=SESSION, seq=3))  # 같은 세션 id 가 다시 와도 기억은 비워졌다
    assert node.receive(payload_of())[0].text == "출구는 어디에 있나요?"


def test_끼어들기로_끝난_발언의_늦은_발화는_버린다():
    # -120 #4·#5: floor_state 로 발언 기억을 채운다
    node = node_in(state_of(speaker="ssafy-03", turn=1, kind=Kind.GRANT, device="ssafy-03"))
    assert node.receive(payload_of(sender="ssafy-03")) == (Play("ssafy-03", 1, 1, "ko", "출구는 어디에 있나요?", False, None), None)
    node.take_state(state_of(speaker=MOD, turn=2, kind=Kind.REVOKE, device="ssafy-03", reason=Reason.BARGE_IN, seq=2))
    assert node.receive(payload_of(sender="ssafy-03", index=2)) == (None, "버림: barge_in")
    assert node.receive(payload_of(sender="ssafy-04", turn=2)) == (None, "버림: not_speaker 발언자 ssafy-01")


def test_발언권_상태보다_먼저_온_발화는_B_에_넘기고_표준_오류에_남긴다():
    node = node_in()  # 세션 시작. 발언 0, 발언자 없음
    play = Play("ssafy-01", 1, 1, "ko", "출구는 어디에 있나요?", False, None)
    assert node.receive(payload_of()) == (play, "발언 1 이 발언권 상태보다 먼저 옴")


def test_발언_중이면_친_줄마다_발화를_보내고_발언_번호는_floor_state_의_값이다(capsys):
    node = node_in(state_of(speaker="ssafy-01", turn=3), name="ssafy-01", lang="en")
    client = FakeClient()
    run_consume(feed(said("하나", 3, "en"), said("둘", 3, "en")), node, client)

    assert [(t, q, r) for t, _, q, r in client.published] == [("e111/v1/utterance/ssafy-01", 1, False)] * 2
    sent = client.sent("e111/v1/utterance/ssafy-01")
    assert [(m["sender"], m["session_id"], m["turn"], m["index"], m["lang"], m["text"]) for m in sent] == [
        ("ssafy-01", SESSION, 3, 1, "en", "하나"),
        ("ssafy-01", SESSION, 3, 2, "en", "둘"),
    ]
    assert capsys.readouterr().err.splitlines() == [STARTED, "보냄 #1: 하나", "보냄 #2: 둘"]


def test_단말의_목소리_설정은_발화에_실려_나가고_없으면_칸이_없다(capsys):
    """Spoken.voice → utterance.voice. 듣는 단말이 이 목소리로 낸다. None 이면 §4.6 의 10개 그대로다 (옛 단말과 같은 모양)."""
    node = node_in(state_of(speaker="ssafy-01", turn=3), name="ssafy-01")
    client = FakeClient()
    run_consume(feed(said("하나", 3, voice="male"), said("둘", 3)), node, client)

    sent = client.sent("e111/v1/utterance/ssafy-01")
    assert [m.get("voice") for m in sent] == ["male", None]
    assert "voice" not in sent[1]


@pytest.mark.parametrize(("sent", "got"), [("male", "male"), ("female", "female"), (None, None), ("robot", None), (3, None)])
def test_받은_발화의_목소리는_아는_값만_Play_에_싣는다(sent, got):
    """모르는 값·없는 칸은 None - 듣는 단말 설정으로 낸다 (receive_filter 는 모르는 필드를 버리지 않는다)."""
    node = node_in(state_of(speaker="ssafy-03", turn=1, kind=Kind.GRANT, device="ssafy-03"))
    msg = make_utterance("ssafy-03", SESSION, 1, 1, "ko", "출구는 어디에 있나요?")
    if sent is not None:
        msg["voice"] = sent
    play, _ = node.receive(json.dumps(msg, ensure_ascii=False).encode())
    assert play == Play("ssafy-03", 1, 1, "ko", "출구는 어디에 있나요?", False, got)


def test_발언_번호가_바뀌면_발화_번호를_1부터_다시_센다():
    node = node_in(state_of(speaker=ME, turn=1))
    assert node.next_utterance("a")["index"] == 1
    assert node.next_utterance("b")["index"] == 2
    node.take_state(state_of(speaker=ME, turn=4, seq=2))
    msg = node.next_utterance("c")
    assert (msg["turn"], msg["index"]) == (4, 1)


def test_발언자가_아니면_발화를_보내지_않는다(capsys):
    # F-04-R4
    client = FakeClient()
    run_consume(feed(said("하나", 1)), node_in(state_of(speaker="ssafy-03", turn=1)), client)
    assert client.published == []
    assert capsys.readouterr().err.splitlines() == [STARTED, "못 보냄: 발언권 없음 (나: 대기)"]


def test_연결이_없으면_다시_접속할_때_보낸다고_알린다(capsys):
    node = node_in(state_of(speaker=ME, turn=1))
    run_consume(feed(said("하나", 1)), node, FakeClient(rc=mqtt.MQTT_ERR_NO_CONN))
    assert capsys.readouterr().err.splitlines() == [STARTED, "연결 없음 #1: 다시 접속하면 보낸다"]


def test_참여자_버튼은_요청_취소를_보내고_표시를_바로_바꾼다(capsys):
    client = FakeClient()
    run_consume(feed((TYPED, "/btn"), (TYPED, "/btn")), node_in(), client)

    assert [(t, m["type"], q, r) for t, m, q, r in client.published] == [
        (CMD_FMT.format(ME), "floor_request", 1, False),
        (CMD_FMT.format(ME), "floor_cancel", 1, False),
    ]
    assert capsys.readouterr().err.splitlines() == [
        STARTED,
        "보냄: floor_request",
        "나: 요청 중",
        "보냄: floor_cancel",
        "나: 대기",
    ]


def test_발언_중_버튼은_발언_번호를_실은_반납이고_마이크를_바로_닫는다(capsys):
    client = FakeClient()
    b = FakeB("ko")
    run_consume(feed((TYPED, "/btn")), node_in(state_of(speaker=ME, turn=7)), client, b)

    [msg] = client.sent(CMD_FMT.format(ME))
    assert (msg["type"], msg["turn"], msg["reason"]) == ("floor_release", 7, "self")
    assert b._turn is None  # 진행자 확인 전에 닫았다
    assert capsys.readouterr().err.splitlines()[-1] == "나: 대기"


def test_세션_전_버튼은_무시한다(capsys):
    client = FakeClient()
    run_consume(feed((TYPED, "/btn")), node_in(state_of(session_id=None)), client)
    assert client.published == []
    assert capsys.readouterr().err.splitlines() == ["버튼 무시 (나: 세션 대기)"]


def test_floor_state_를_받으면_내_상태를_덮어쓴다(capsys):
    granted = state_of(speaker=ME, turn=1, kind=Kind.GRANT, device=ME, seq=2)
    old = state_of(seq=1)  # 옛 seq

    def from_paho(put, paho):
        paho.on_message(paho, None, fake_message(json.dumps(granted).encode(), FLOOR_STATE))
        paho.on_message(paho, None, fake_message(json.dumps(old).encode(), FLOOR_STATE))
        put((STOP, None))

    node = node_in(state_of(seq=1))
    run_consume(from_paho, node, FakeClient())

    assert (node.view.speaker, node.view.turn, node.view.seq) == (ME, 1, 2)
    assert capsys.readouterr().err.splitlines() == [
        STARTED,
        f"발언권: grant {ME} · 발언자 {ME} · 발언 1 · 대기열 - · 세션 {SESSION} (#2)",
        "나: 발언 중",
    ]


def test_브로커와_끊기면_연결_끊김이고_다시_온_retained_로_돌아와_발언권을_내놓는다(capsys):
    # paho 는 on_connect 에서 LINK_UP 을 넣은 뒤에 retained 를 넘긴다
    same = state_of(speaker=ME, turn=1, seq=1)
    node = node_in(same)

    def from_paho(put, paho):
        put((LINK_DOWN, "Unspecified error"))
        put(said("끊긴 동안 발화", 1))
        put((LINK_UP, "Success"))
        paho.on_message(paho, None, fake_message(json.dumps(same).encode(), FLOOR_STATE))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_paho, node, client)

    assert len(client.published) == 1
    topic, cmd, qos, _ = client.published[0]
    assert (topic, qos, cmd["type"], cmd["turn"], cmd["reason"]) == (
        CMD_FMT.format(ME), 1, "floor_release", 1, "disconnect",
    )
    err = capsys.readouterr().err.splitlines()
    assert err[:4] == [STARTED, "끊김: Unspecified error", "나: 연결 끊김", "못 보냄: 발언권 없음 (나: 연결 끊김)"]
    assert err[-1] == "나: 대기"
    assert "나: 발언 중" not in err


def test_진행자는_브로커와_끊겼다_돌아오면_자기_발언을_이어_간다(capsys):
    # D-89 ② 는 참여자만이다. 진행자 쪽 동작은 그대로 둔다
    node = moderator()
    client = FakeClient()
    run_consume(feed((LINK_UP, "Success"), (TYPED, "/start"), (TYPED, "/btn")), node, client)
    assert node.view.status == DeviceStatus.SPEAKING
    turn = node.view.turn
    capsys.readouterr()

    client = FakeClient()
    run_consume(feed((LINK_DOWN, "Unspecified error"), (LINK_UP, "Success")), node, client)

    assert node.view.status == DeviceStatus.SPEAKING
    assert (node.moderator.floor.speaker, node.view.turn) == (node.name, turn)
    assert changes(client) == [("resync", None, None, node.name, turn, [])]
    assert capsys.readouterr().err.splitlines()[-1] == "나: 발언 중"
    assert client.sent(CMD_FMT.format(node.name)) == []


def test_진행자가_offline_이면_연결_끊김이고_새_floor_state_로_돌아온다(capsys):
    node = node_in(state_of(speaker=ME, turn=1))
    restarted = state_of(session_id=None, epoch="e0000002", seq=1)

    def from_paho(put, paho):
        for status in ("offline", "online"):
            paho.on_message(paho, None, fake_message(json.dumps(presence_message(MOD, status)).encode(),
                                                     PRESENCE_FMT.format(MOD)))
        put(said("진행자 없는 동안 발화", 1))
        paho.on_message(paho, None, fake_message(json.dumps(restarted).encode(), FLOOR_STATE))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_paho, node, client)
    assert client.published == []
    assert capsys.readouterr().err.splitlines() == [
        STARTED,
        f"presence: {MOD} offline",
        "나: 연결 끊김",
        f"presence: {MOD} online",
        "못 보냄: 발언권 없음 (나: 연결 끊김)",
        "발언권: resync · 발언자 - · 발언 0 · 대기열 - · 세션 - (#1)",
        f"세션 로그 끝: {SESSION}",  # 진행자가 다시 켜져 세션이 없어졌다
        "나: 세션 대기",
    ]


def test_새_floor_state_가_online_보다_먼저_와도_돌아온다():
    node = node_in()
    node.view.presence(MOD, "offline")
    node.take_state(state_of(epoch="e0000002"))
    assert node.view.status == DeviceStatus.DISCONNECTED  # 아직 offline 표시
    node.view.presence(MOD, "online")
    assert node.view.status == DeviceStatus.IDLE


def test_상태_한글_표는_DeviceStatus_를_다_덮는다():
    assert set(STATUS_KO) == set(DeviceStatus)


def test_자기_presence_는_거른다(capsys):
    def from_paho(put, paho):
        paho.on_message(paho, None, fake_message(json.dumps(presence_message(ME, "offline")).encode(),
                                                 PRESENCE_FMT.format(ME)))
        put((STOP, None))

    node = node_in()
    run_consume(from_paho, node, FakeClient())
    assert node.view.offline == set()
    assert capsys.readouterr().err.splitlines() == [STARTED]


def moderator(epoch=EPOCH):
    """브로커에 붙은 진행자 단말. 접속 전 거부는 test_진행자는_첫_접속_전에… 가 따로 본다."""
    node = Node(MOD, role=MODERATOR, epoch=epoch)
    node.link_down = False  # LINK_UP 을 넣으면 스냅숏이 하나 더 나가 seq 와 보낸 목록이 달라진다
    return node


def cmd_bytes(type_, sender=ME, **kwargs):
    return json.dumps(cmd_message(sender, type_, **kwargs)).encode()


def on_cmd(paho, payload, sender=ME):
    paho.on_message(paho, None, fake_message(payload, CMD_FMT.format(sender)))


def changes(client):
    """보낸 floor_state 의 (kind, device, reason, speaker, turn, queue). retained·QoS 1 도 본다."""
    out = []
    for topic, msg, qos, retain in client.published:
        if topic == FLOOR_STATE:
            assert (qos, retain, msg["sender"], msg["epoch"]) == (1, True, MOD, EPOCH)
            c = msg["change"]
            out.append((c["kind"], c["device"], c["reason"], msg["speaker"], msg["turn"], msg["queue"]))
    return out


def test_진행자는_접속하면_새_epoch_로_세션_없음을_알린다():
    client = FakeClient()
    run_consume(feed((LINK_UP, "Success")), moderator(), client)
    [msg] = client.sent(FLOOR_STATE)
    assert (msg["epoch"], msg["seq"], msg["session_id"], msg["change"]["kind"]) == (EPOCH, 1, None, "resync")


def test_진행자는_명령을_판정해_retained_로_알린다():
    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request"))
        put((TYPED, f"/grant {ME}"))
        on_cmd(paho, cmd_bytes("floor_release", turn=1, reason="self"))
        put((STOP, None))

    client = FakeClient()
    node = moderator()
    run_consume(from_threads, node, client)

    assert changes(client) == [
        ("session_start", None, None, None, 0, []),
        ("request", ME, None, None, 0, [ME]),
        ("grant", ME, None, ME, 1, []),
        ("release", ME, "self", None, 1, []),
    ]
    assert [m["seq"] for m in client.sent(FLOOR_STATE)] == [1, 2, 3, 4]
    assert client.sent(FLOOR_STATE)[0]["session_id"] == f"s-{EPOCH}-1"
    assert node.view.session_id == f"s-{EPOCH}-1"


def test_진행자_버튼은_끼어들기이고_진행자가_발화를_보낸다():
    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request"))
        put((TYPED, f"/grant {ME}"))
        put((TYPED, "/btn"))
        put(said("여기는 진행자입니다", 2))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_threads, moderator(), client)

    assert changes(client)[-1] == ("revoke", ME, "barge_in", MOD, 2, [])
    [utt] = client.sent("e111/v1/utterance/ssafy-01")
    assert (utt["turn"], utt["index"], utt["text"]) == (2, 1, "여기는 진행자입니다")


def test_진행자_거부는_보내지_않고_그대로라고_찍는다(capsys):
    client = FakeClient()
    run_consume(feed((TYPED, "/start"), (TYPED, f"/grant {ME}")), moderator(), client)  # 대기열에 없는 단말
    assert len(client.sent(FLOOR_STATE)) == 1
    assert capsys.readouterr().err.splitlines()[-1] == f"그대로: /grant {ME} (not_in_queue)"


def test_옛_취소가_QoS_1_로_다시_와도_새_발언을_끝내지_않는다(capsys):
    old_cancel = cmd_bytes("floor_cancel")

    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request"))
        on_cmd(paho, old_cancel)
        on_cmd(paho, cmd_bytes("floor_request"))
        put((TYPED, f"/grant {ME}"))
        on_cmd(paho, old_cancel)  # 다시 옴
        put((STOP, None))

    client = FakeClient()
    node = moderator()
    run_consume(from_threads, node, client)

    assert changes(client)[-1] == ("grant", ME, None, ME, 1, [])
    assert node.moderator.floor.speaker == ME
    assert capsys.readouterr().err.splitlines()[-1] == f"버림: 같은 명령 다시 옴 Cancel {ME}"


def test_진행자는_다른_자리에서_온_명령을_버린다(capsys):
    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request", sender="ssafy-03"), sender=ME)
        put((STOP, None))

    client = FakeClient()
    run_consume(from_threads, moderator(), client)
    assert len(client.sent(FLOOR_STATE)) == 1
    assert capsys.readouterr().err.splitlines()[-1] == "버림: 명령 토픽과 sender 다름"


# ---- 진행자 화면 조작 (-137, IF-C02 · IF-C12) ----


class ResultB(FakeB):
    """가짜 B. 받은 명령 결과(CommandResult)를 적어 둔다."""

    def __init__(self, lang="ko"):
        super().__init__(lang)
        self.results = []

    def handle(self, event):
        if isinstance(event, CommandResult):
            self.results.append(event)
        super().handle(event)

    def reasons(self):
        return [r.reason for r in self.results]


def test_진행자는_화면_조작_다섯을_판정해_알리고_조작마다_결과를_하나_돌려준다():
    ops = [ScreenSessionStart(), ScreenGrant(ME), ScreenRevoke(ME)]
    ops += [ScreenToggle(1), ScreenToggle(2), ScreenSessionEnd()]

    def from_threads(put, paho):
        put((FROM_B, ops[0]))
        on_cmd(paho, cmd_bytes("floor_request"))
        for op in ops[1:]:
            put((FROM_B, op))
        put((STOP, None))

    client, b = FakeClient(), ResultB()
    run_consume(from_threads, moderator(), client, b)

    assert changes(client) == [
        ("session_start", None, None, None, 0, []),
        ("request", ME, None, None, 0, [ME]),
        ("grant", ME, None, ME, 1, []),
        ("revoke", ME, "moderator", None, 1, []),
        ("grant", MOD, None, MOD, 2, []),  # 토글: 진행자 발언 시작
        ("release", MOD, "self", None, 2, []),  # 토글: 진행자 반납
        ("session_end", None, None, None, 2, []),
    ]
    assert client.sent(FLOOR_STATE)[0]["session_id"] == f"s-{EPOCH}-1"  # 세션 ID 는 A 가 만든다 (A-10)
    assert [(r.accepted, r.reason) for r in b.results] == [(True, None)] * len(ops)
    assert all(r.command is op for r, op in zip(b.results, ops, strict=True))  # 받은 순서대로, 넘긴 객체 그대로


def test_참여자_단말에_온_화면_조작은_버리고_not_moderator_로_돌려준다(capsys):
    op = ScreenGrant(ME)
    client, b = FakeClient(), ResultB()
    run_consume(feed((FROM_B, op)), node_in(), client, b)
    assert client.published == []
    assert b.results == [CommandResult(op, False, RejectReason.NOT_MODERATOR)]
    assert f"버림: 참여자 단말의 화면 조작 {op!r}" in capsys.readouterr().err.splitlines()


def test_회수를_두_번_눌러도_그_사이_승인된_다음_발언자는_회수하지_않는다(capsys):
    def from_threads(put, paho):
        put((FROM_B, ScreenSessionStart()))
        on_cmd(paho, cmd_bytes("floor_request"))
        on_cmd(paho, cmd_bytes("floor_request", sender=OTHER), sender=OTHER)
        put((FROM_B, ScreenGrant(ME)))
        put((FROM_B, ScreenRevoke(ME)))
        put((FROM_B, ScreenGrant(OTHER)))
        put((FROM_B, ScreenRevoke(ME)))  # 첫 누름 때 본 발언자를 싣고 한 번 더 왔다
        put((STOP, None))

    client, b, node = FakeClient(), ResultB(), moderator()
    run_consume(from_threads, node, client, b)

    assert changes(client)[-1] == ("grant", OTHER, None, OTHER, 2, [])
    assert node.moderator.floor.speaker == OTHER
    assert b.reasons() == [None, None, None, None, RejectReason.NOT_SPEAKER]
    assert f"그대로: ScreenRevoke(device='{ME}') (not_speaker)" in capsys.readouterr().err.splitlines()


def test_같은_발언_번호의_토글은_한_번만_바꾸고_승인_뒤_늦게_온_토글은_끼어들지_않는다():
    def from_threads(put, paho):
        put((FROM_B, ScreenSessionStart()))
        put((FROM_B, ScreenToggle(0)))
        put((FROM_B, ScreenToggle(0)))  # 같은 누름이 두 번 왔다
        put((FROM_B, ScreenToggle(1)))
        on_cmd(paho, cmd_bytes("floor_request"))
        put((FROM_B, ScreenGrant(ME)))
        put((FROM_B, ScreenToggle(1)))  # 화면이 승인 전 발언 번호를 보고 눌렀다
        put((STOP, None))

    client, b = FakeClient(), ResultB()
    run_consume(from_threads, moderator(), client, b)

    assert changes(client) == [
        ("session_start", None, None, None, 0, []),
        ("grant", MOD, None, MOD, 1, []),
        ("release", MOD, "self", None, 1, []),
        ("request", ME, None, None, 1, [ME]),
        ("grant", ME, None, ME, 2, []),
    ]
    assert b.reasons() == [None, None, RejectReason.STALE_TURN, None, None, RejectReason.STALE_TURN]


def test_진행자는_첫_접속_전에_세션_시작을_거부하고_접속하면_받는다(capsys):
    # 보내도 브로커가 없다. 받아들이면 화면에는 세션이 열렸는데 참여자는 모른다 (S15P31E111-168)
    client, b = FakeClient(), ResultB()
    run_consume(
        feed(
            (FROM_B, ScreenSessionStart()),
            (TYPED, "/start"),
            (LINK_UP, "접속: Success"),
            (FROM_B, ScreenSessionStart()),
        ),
        Node(MOD, role=MODERATOR, epoch=EPOCH),
        client,
        b,
    )

    assert [c[0] for c in changes(client)] == ["resync", "session_start"]  # 접속 때 스냅숏, 그다음 세션 시작
    assert client.sent(FLOOR_STATE)[1]["session_id"] == f"s-{EPOCH}-1"  # 거부한 시작은 세션 번호를 쓰지 않는다
    assert b.reasons() == [RejectReason.DISCONNECTED, None]
    assert "그대로: /start (disconnected)" in capsys.readouterr().err.splitlines()


def test_진행자는_브로커와_끊긴_동안_버튼과_화면_조작을_거부하고_다시_붙으면_받는다(capsys):
    # D-91 ①: 끊긴 동안 보낸 상태는 참여자에게 닿지 않는다. 다시 붙으면 같은 epoch 로 지금 상태를 다시 알린다
    client, b = FakeClient(), ResultB()
    run_consume(
        feed(
            (LINK_UP, "접속: Success"),
            (TYPED, "/start"),
            (LINK_DOWN, "끊김: Unspecified error"),
            (FROM_B, ScreenToggle(0)),
            (TYPED, "/btn"),
            (FROM_B, ScreenSessionEnd()),
            (LINK_UP, "접속: Success"),
            (FROM_B, ScreenToggle(0)),
        ),
        moderator(),
        client,
        b,
    )

    kinds = [c[:2] for c in changes(client)]
    assert kinds == [("resync", None), ("session_start", None), ("resync", None), ("grant", MOD)]
    assert client.sent(FLOOR_STATE)[2]["session_id"] == f"s-{EPOCH}-1"  # 세션은 그대로다
    assert b.reasons() == [RejectReason.DISCONNECTED, RejectReason.DISCONNECTED, None]
    assert "그대로: /btn (disconnected)" in capsys.readouterr().err.splitlines()


def test_발언자가_offline_이면_회수하고_online_이면_다시_알린다():
    # 처리표 #9 · #14
    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request"))
        put((TYPED, f"/grant {ME}"))
        for status in ("offline", "online"):
            paho.on_message(paho, None, fake_message(json.dumps(presence_message(ME, status)).encode(),
                                                     PRESENCE_FMT.format(ME)))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_threads, moderator(), client)
    assert changes(client)[-2:] == [
        ("revoke", ME, "disconnect", None, 1, []),
        ("resync", None, None, None, 1, []),
    ]


def test_대기열의_단말이_offline_이면_뺀다():
    # 처리표 #10
    def from_threads(put, paho):
        put((TYPED, "/start"))
        on_cmd(paho, cmd_bytes("floor_request"))
        paho.on_message(paho, None, fake_message(json.dumps(presence_message(ME, "offline")).encode(),
                                                 PRESENCE_FMT.format(ME)))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_threads, moderator(), client)
    assert changes(client)[-1] == ("dequeue", ME, "disconnect", None, 0, [])


def test_진행자는_다른_진행자가_접속하면_경고한다(capsys):
    other = "ssafy-03"
    events = [
        (INFO, (INFO_FMT.format(other), json.dumps(info_message(other, MODERATOR, "ko", "x")).encode())),
        (PRESENCE, (PRESENCE_FMT.format(other), json.dumps(presence_message(other, "online")).encode())),
        (PRESENCE, (PRESENCE_FMT.format(other), json.dumps(presence_message(other, "offline")).encode())),
    ]
    node = moderator()
    run_consume(feed(*events), node, FakeClient())
    err = capsys.readouterr().err
    assert f"경고: 진행자 둘 {MOD},{other}" in err
    assert err.rstrip().endswith("경고 풀림")


def test_단말_번호_겹침_경고는_사건이_없어도_시간이_지나면_풀린다(capsys):
    node = moderator()
    node.roster.hold = 0.05

    def from_threads(put, paho):
        for run_id in ("A", "B", "A"):
            put((INFO, (INFO_FMT.format(ME), json.dumps(info_message(ME, PARTICIPANT, "ko", run_id)).encode())))
        time.sleep(0.3)  # 사건 없이 시간만 지난다
        put((STOP, None))

    run_consume(from_threads, node, FakeClient())
    warnings = [line for line in capsys.readouterr().err.splitlines() if line.startswith("경고")]
    assert warnings == [f"경고: 단말 번호 겹침 {ME}", "경고 풀림"]


def test_presence_로_돌려받은_초_뒤에도_recheck_를_부른다(monkeypatch):
    # Roster 는 presence 에서도 초를 돌려줄 수 있다고 약속한다. 버리면 _pending 이 남아 겹침 경고가 안 풀린다
    node = moderator()
    rechecked = []
    monkeypatch.setattr(node.roster, "presence", lambda device, status: 0.01)
    monkeypatch.setattr(node.roster, "recheck", lambda: rechecked.append(True))

    def from_threads(put, paho):
        put((PRESENCE, (PRESENCE_FMT.format(ME), json.dumps(presence_message(ME, "online")).encode())))
        time.sleep(0.2)
        put((STOP, None))

    run_consume(from_threads, node, FakeClient())
    assert rechecked == [True]


def test_참여자_명령은_참여자가_받아도_판정하지_않는다():
    client = FakeClient()
    run_consume(feed((CMD, (CMD_FMT.format("ssafy-03"), cmd_bytes("floor_request", sender="ssafy-03")))),
                node_in(), client)
    assert client.published == []


@pytest.mark.parametrize(
    "role, own",
    [
        pytest.param(PARTICIPANT, (FLOOR_STATE,), id="participant"),
        pytest.param(MODERATOR, ("e111/v1/floor/cmd/+", "e111/v1/device/+/info"), id="moderator"),
    ],
)
def test_접속하면_역할별로_구독하고_device_info_와_online_을_알린다(role, own):
    events = []
    client = make_client(ME, events.append, role)
    fake = FakeClient()

    client.on_connect(fake, None, None, ReasonCode(PacketTypes.CONNACK, "Success"), None)

    [subs] = fake.subscribed
    assert [(t, o.QoS, o.noLocal) for t, o in subs] == [
        ("e111/v1/utterance/+", 1, True),
        ("e111/v1/device/+/presence", 1, False),
        *[(t, 1, False) for t in own],
    ]
    info, online = fake.published
    assert (info[0], info[1]["role"], info[2], info[3]) == (INFO_FMT.format(ME), role, 1, True)
    assert (online[0], online[1]["status"], online[2], online[3]) == (PRESENCE_FMT.format(ME), "online", 1, True)
    assert events == [(LINK_UP, "Success")]


def test_접속이_거절되면_구독하지_않는다():
    events = []
    client = make_client(ME, events.append)
    fake = FakeClient()

    client.on_connect(fake, None, None, ReasonCode(PacketTypes.CONNACK, "Not authorized"), None)

    assert fake.subscribed == []
    assert events == [(LINK, "접속 실패: Not authorized (다시 시도함)")]


def test_TCP_연결이_실패하면_알리고_다시_시도한다():
    events = []
    client = make_client(ME, events.append)
    client.connect_async("localhost", 1884)  # 주소만 정한다. 접속은 안 한다

    client.on_connect_fail(client, None)

    assert events == [(LINK, "TCP 연결 실패: localhost:1884 (다시 시도함)")]


def test_재접속_간격은_1초부터_두_배씩_최대_8초다(monkeypatch):
    # ⚠️ paho 2.1.0 내부 함수를 가짜 시계로 부른다. paho 를 올려 깨지면 재접속 간격 처리가 바뀌었는지 본다
    clock = [0.0]

    def sleep(seconds):
        clock[0] += seconds

    monkeypatch.setattr(mqtt, "time_func", lambda: clock[0])
    monkeypatch.setattr(mqtt, "time", type("FakeTime", (), {"sleep": staticmethod(sleep)}))
    client = make_client(ME, lambda event: None)

    waits = []
    for _ in range(6):
        start = clock[0]
        client._reconnect_wait()
        waits.append(clock[0] - start)

    assert waits == [1, 2, 4, 8, 8, 8]


def test_paho_콜백은_토픽으로_종류만_나눠_넘긴다():
    # on_message 안에서는 거르지 않는다. 바이트 그대로 루프에 넘긴다
    events = []
    client = make_client(ME, events.append, MODERATOR)
    for topic in ("e111/v1/utterance/ssafy-01", FLOOR_STATE, CMD_FMT.format(ME), PRESENCE_FMT.format(ME),
                  INFO_FMT.format(ME)):
        client.on_message(client, None, fake_message(b"{not json", topic))
    assert events == [
        (RECEIVED, b"{not json"),
        (STATE, b"{not json"),
        (CMD, (CMD_FMT.format(ME), b"{not json")),
        (PRESENCE, (PRESENCE_FMT.format(ME), b"{not json")),
        (INFO, (INFO_FMT.format(ME), b"{not json")),
    ]


def test_끊기면_LINK_DOWN_사건을_넘긴다():
    events = []
    client = make_client(ME, events.append)
    client.on_disconnect(client, None, None, ReasonCode(PacketTypes.DISCONNECT, "Unspecified error"), None)
    assert events == [(LINK_DOWN, "Unspecified error")]


def test_역할은_기본이_참여자이고_세션과_발언_번호_인자는_없다():
    assert parse_args(["--name", ME]).role == PARTICIPANT
    with pytest.raises(SystemExit):
        parse_args(["--name", ME, "--session", "s-1"])
