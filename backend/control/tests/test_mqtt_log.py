# test_mqtt_log.py: node.py 가 쓰는 mqtt_pub · mqtt_recv · mqtt_drop 줄 — 브로커 없이 (S15P31E111-55)
#                   mqtt_unsent · link_down · link_up 줄 (S15P31E111-139)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_mqtt_log.py -q

import asyncio
import io
import json

import paho.mqtt.client as mqtt
import pytest

from contract.eventlog import EventLog
from contract.events import Spoken
from control.device_link import DeviceLink
from control.floor import Change, FloorState, Kind
from control.floor_link import MODERATOR, state_message
from control.node import (
    LINK_DOWN,
    LINK_UP,
    PRESENCE,
    STOP,
    Node,
    consume,
    on_device,
    on_state,
    parse_args,
    make_node,
    publish_state,
    send_utterance,
)
from control.presence import PRESENCE_FMT, presence_message
from control.pub import make_utterance
from control.receive_filter import MAX_TEXT, Reason

ME = "ssafy-02"
OTHER = "ssafy-03"
MOD = "ssafy-01"
SESSION = "s-1"
EPOCH = "e0000001"


class FakeClient:
    def __init__(self, rc=mqtt.MQTT_ERR_SUCCESS):
        self.rc = rc
        self.payloads = []

    def publish(self, topic, payload, qos, retain=False):
        self.payloads.append(payload.encode())
        info = mqtt.MQTTMessageInfo(len(self.payloads))
        info.rc = self.rc
        return info


class NullB:
    """B 자리. A → B 사건은 버린다."""

    def start(self, to_control):
        pass

    def handle(self, event):
        pass

    def close(self):
        pass


def say(node, client, local_id="l-1", text="출구는 어디에 있나요?"):
    """B 가 Spoken 하나를 넘긴 것처럼 on_device 를 부른다. 발언 중이면 link.start 에서 마이크가 열린다."""
    link = DeviceLink(node, NullB())
    link.start(lambda event: None)
    on_device(node, client, link, Spoken(node.view.turn, node.lang, text, local_id, None))


def logged_node(name, speaker=OTHER):
    """계측 로그를 StringIO 에 쓰는 단말. 세션 중이고 발언 번호는 1, 발언자는 payload_of 의 발신자다.

    발언자가 없으면 받는 쪽이 그 발언을 몰라 첫 발화를 버린다(!48 unknown_turn). 발언권 없음을 볼 때만 None 을 준다.
    """
    out = io.StringIO()
    node = Node(name, log=EventLog(name, out))
    node.take_state(state_message(MOD, EPOCH, 1, FloorState(SESSION, speaker, 1, (), Change(Kind.RESYNC))))
    return node, out


def lines(out):
    return [json.loads(s) for s in out.getvalue().splitlines()]


def payload_of(sender=OTHER, session_id=SESSION, turn=1, index=1):
    return json.dumps(make_utterance(sender, session_id, turn, index, "ko", "출구는 어디에 있나요?")).encode()


def test_보낸_줄과_받은_줄이_utt_와_msg_id_로_이어진다():
    sender, sender_out = logged_node(OTHER, speaker=OTHER)
    client = FakeClient()
    say(sender, client, local_id="a1b2")
    receiver, receiver_out = logged_node(ME, speaker=OTHER)
    receiver.receive(client.payloads[0])

    [pub] = lines(sender_out)
    [recv] = lines(receiver_out)
    assert (pub["device"], pub["stage"], recv["device"], recv["stage"]) == (OTHER, "mqtt_pub", ME, "mqtt_recv")
    assert pub["utt"] == recv["utt"] == f"{SESSION}/1/{OTHER}/1"
    assert pub["extra"]["msg_id"] == recv["extra"]["msg_id"]
    assert pub["extra"]["rc"] == 0
    assert pub["local_id"] == "a1b2"  # B 의 asr_done 줄과 이 값으로 잇는다
    assert recv["local_id"] is None  # local_id 는 보낸 단말 안에서만 쓰는 이름이라 MQTT 로 안 간다
    assert recv["extra"]["translate"] is False


def test_연결_없이_보내면_rc_4():
    sender, out = logged_node(OTHER, speaker=OTHER)
    say(sender, FakeClient(rc=mqtt.MQTT_ERR_NO_CONN))
    [pub] = lines(out)
    assert pub["extra"]["rc"] == mqtt.MQTT_ERR_NO_CONN == 4


def test_발언권_없이_안_보낸_발화는_줄이_없다():
    sender, out = logged_node(OTHER, speaker=None)
    client = FakeClient()
    say(sender, client)
    assert (client.payloads, lines(out)) == ([], [])


def bad_turn():
    msg = make_utterance(OTHER, SESSION, 1, 1, "ko", "출구는 어디에 있나요?")
    msg["turn"] = "1"
    return json.dumps(msg).encode()


@pytest.mark.parametrize(
    "payload, speaker, reason, utt, detail",
    [
        (b"{not json", OTHER, Reason.SCHEMA, None, "JSON 아님"),
        (bad_turn(), OTHER, Reason.SCHEMA, None, "turn 타입 틀림"),
        (payload_of(session_id="s-0"), OTHER, Reason.OTHER_SESSION, f"s-0/1/{OTHER}/1", None),
        # 자기 발화가 돌아오는 것은 내가 발언자일 때다. 아니면 #4(not_speaker)에서 먼저 걸린다 (!48)
        (payload_of(sender=ME), ME, Reason.SELF, f"{SESSION}/1/{ME}/1", None),
    ],
    # 이름을 고정한다: payload 에 msg_id·시각이 들어가 수집할 때마다 이름이 달라진다. pytest-xdist 는 워커끼리 이름이 다르면 멈춘다 (-214)
    ids=["not_json", "bad_turn_type", "other_session", "self"],
)
def test_버림_이유는_수신_거르기_이름이다(payload, speaker, reason, utt, detail):
    node, out = logged_node(ME, speaker)
    node.receive(payload)

    [drop] = lines(out)
    assert drop["stage"] == "mqtt_drop"
    assert drop["extra"]["reason"] == reason.value
    assert drop["utt"] == utt
    assert drop["extra"].get("detail") == detail


def test_중복은_recv_다음_drop():
    node, out = logged_node(ME)
    node.receive(payload_of())
    node.receive(payload_of())  # QoS 1 재전송. msg_id 가 달라도 키가 같으면 중복이다

    recv, drop = lines(out)
    assert (recv["stage"], drop["stage"]) == ("mqtt_recv", "mqtt_drop")
    assert drop["extra"]["reason"] == Reason.DUPLICATE.value
    assert recv["utt"] == drop["utt"]


def test_받은_것_하나에_줄_하나():
    node, out = logged_node(ME)
    arrivals = [payload_of(index=1), payload_of(index=2), payload_of(index=2), b"\xff", payload_of(sender=ME)]
    for payload in arrivals:
        node.receive(payload)
    assert [line["stage"] for line in lines(out)] == ["mqtt_recv", "mqtt_recv"] + ["mqtt_drop"] * 3


def test_log_를_안_주면_안_쓴다(capsys):
    assert parse_args(["--name", ME]).log is False
    assert parse_args(["--name", ME, "--log"]).log is True
    Node(ME).receive(payload_of())
    assert capsys.readouterr().out == ""


def test_한도를_넘는_text_는_보내지_않고_mqtt_unsent_를_쓴다(capsys):
    # mqtt-protocol §4.6. 받는 쪽이 schema 로 버릴 것을 보내지 않는다. 한도는 받는 쪽 검사와 같은 상수다
    sender, out = logged_node(OTHER, speaker=OTHER)
    client = FakeClient()
    say(sender, client, "l-1", "가" * (MAX_TEXT + 1))
    say(sender, client, "l-2", "나" * MAX_TEXT)

    unsent, pub = lines(out)
    assert (unsent["stage"], unsent["utt"], unsent["local_id"]) == ("mqtt_unsent", f"{SESSION}/1/{OTHER}/1", "l-1")
    assert (unsent["extra"]["reason"], unsent["extra"]["chars"]) == ("too_long", MAX_TEXT + 1)
    assert (pub["stage"], pub["utt"]) == ("mqtt_pub", f"{SESSION}/1/{OTHER}/2")  # 안 보낸 1번은 빈다
    assert len(client.payloads) == 1
    assert f"못 보냄 #1: text {MAX_TEXT + 1}자, 한도 {MAX_TEXT}자" in capsys.readouterr().err.splitlines()

    receiver, receiver_out = logged_node(ME, speaker=OTHER)
    receiver.receive(client.payloads[0])
    assert [line["stage"] for line in lines(receiver_out)] == ["mqtt_recv"]  # 한도 그대로는 받는 쪽도 받는다


def consumed(node, *events):
    """사건을 루프 큐에 넣고 consume 을 돌린다. paho 스레드 없이 node.py 가 사건마다 쓰는 줄을 본다."""

    async def scenario():
        inbox = asyncio.Queue()
        for event in (*events, (STOP, None)):
            inbox.put_nowait(event)
        link = DeviceLink(node, NullB())
        link.start(lambda event: None)
        await consume(inbox, node, FakeClient(), link)

    asyncio.run(scenario())


def presence_of(device, status):
    return PRESENCE, (PRESENCE_FMT.format(device), json.dumps(presence_message(device, status)).encode())


def link_lines(out):
    return [(line["stage"], line["extra"]) for line in lines(out) if line["stage"].startswith("link_")]


def test_브로커_끊김과_접속은_kind_broker_이고_표준_오류_줄은_그대로다(capsys):
    node, out = logged_node(ME)
    consumed(node, (LINK_DOWN, "Unspecified error"), (LINK_UP, "Success"))
    assert link_lines(out) == [
        ("link_down", {"kind": "broker", "reason": "Unspecified error"}),
        ("link_up", {"kind": "broker", "reason": "Success"}),
    ]
    err = capsys.readouterr().err.splitlines()
    assert ("끊김: Unspecified error" in err, "접속: Success" in err) == (True, True)


def test_참여자는_진행자_presence_를_moderator_로_가르고_바뀔_때만_쓴다():
    # F-12-R11: broker 끊김 = 진행자 Pi 전체, moderator offline = 진행자 앱만
    node, out = logged_node(ME)  # 진행자는 floor_state 를 보낸 MOD
    consumed(
        node,
        presence_of(MOD, "online"),  # 켤 때 받는 retained. 처음 본 것이라 안 쓴다
        presence_of(OTHER, "online"),
        presence_of(MOD, "offline"),
        presence_of(OTHER, "offline"),
        presence_of(MOD, "online"),
        presence_of(MOD, "online"),  # 재접속 때 다시 온 retained. 바뀌지 않았다
        presence_of(ME, "offline"),  # 자기 것은 거른다
    )
    assert link_lines(out) == [
        ("link_down", {"kind": "moderator", "peer": MOD}),
        ("link_down", {"kind": "peer", "peer": OTHER}),
        ("link_up", {"kind": "moderator", "peer": MOD}),
    ]


def test_진행자는_참여자_끊김_판정과_재접속을_peer_로_쓴다():
    # F-12-R14: 단말 번호(peer), 종류(stage), 진행자 단말 시각(wall_ms)
    out = io.StringIO()
    node = Node(MOD, role=MODERATOR, epoch=EPOCH, log=EventLog(MOD, out))
    consumed(node, (LINK_UP, "Success"), presence_of(ME, "online"), presence_of(ME, "offline"), presence_of(ME, "online"))
    assert link_lines(out) == [
        ("link_up", {"kind": "broker", "reason": "Success"}),
        ("link_down", {"kind": "peer", "peer": ME}),
        ("link_up", {"kind": "peer", "peer": ME}),
    ]
    assert all(isinstance(line["wall_ms"], int) for line in lines(out))


# ---------------------------------------------------------------- floor_pub · floor_recv (-183)


def test_진행자가_보낸_floor_state_는_floor_pub_한_줄이다():
    out = io.StringIO()
    node = Node(MOD, role=MODERATOR, epoch=EPOCH, log=EventLog(MOD, out))
    client = FakeClient()
    msg = state_message(MOD, EPOCH, 3, FloorState(SESSION, ME, 5, (OTHER,), Change(Kind.GRANT, ME)))
    publish_state(node, client, msg)
    [line] = lines(out)
    assert (line["stage"], line["session"], line["turn"]) == ("floor_pub", SESSION, 5)
    assert line["extra"] == {"epoch": EPOCH, "seq": 3, "kind": "grant", "target": ME, "reason": None}


def test_받아들인_floor_state_는_floor_recv_한_줄이다():
    node, out = logged_node(ME)
    msg = state_message(MOD, EPOCH, 2, FloorState(SESSION, ME, 5, (), Change(Kind.GRANT, ME)))
    on_state(node, FakeClient(), json.dumps(msg).encode())
    [line] = lines(out)
    assert (line["stage"], line["session"], line["turn"]) == ("floor_recv", SESSION, 5)
    assert line["extra"] == {"epoch": EPOCH, "seq": 2, "sender": MOD, "kind": "grant", "target": ME, "reason": None}


def test_안_받아들인_floor_state_는_줄이_없다():
    node, out = logged_node(ME)  # 이미 seq 1 을 받았다. 같은 seq 는 안 받는다
    msg = state_message(MOD, EPOCH, 1, FloorState(SESSION, ME, 5, (), Change(Kind.GRANT, ME)))
    on_state(node, FakeClient(), json.dumps(msg).encode())
    assert lines(out) == []


# ---------------------------------------------------------------- 사람용 줄의 원문 (-183)


def test_진짜_B_판의_보냄_줄은_글자_수만_쓴다(capsys):
    node = Node(ME, show_text=False)
    node.take_state(state_message(MOD, EPOCH, 1, FloorState(SESSION, ME, 1, (), Change(Kind.RESYNC))))
    send_utterance(node, FakeClient(), node.next_utterance("안전모를 쓰세요"))
    err = capsys.readouterr().err
    assert "보냄 #1: 8자" in err
    assert "안전모" not in err


def test_가짜_B_판의_보냄_줄은_원문을_그대로_쓴다(capsys):
    node = Node(ME)
    node.take_state(state_message(MOD, EPOCH, 1, FloorState(SESSION, ME, 1, (), Change(Kind.RESYNC))))
    send_utterance(node, FakeClient(), node.next_utterance("안전모를 쓰세요"))
    assert "보냄 #1: 안전모를 쓰세요" in capsys.readouterr().err


def test_log_text_깃발이_있다():
    args = parse_args(["--name", ME, "--role", "participant", "--lang", "ko", "--log-text"])
    assert args.log_text is True
    assert parse_args(["--name", ME, "--role", "participant", "--lang", "ko"]).log_text is False


def test_session_id_가_빠진_floor_state_는_parse_state_가_막아_줄이_없다():
    """mqtt_log.floor_received 가 msg["session_id"] 를 바로 읽는다. 그 전에 parse_state 가 막아야 단말이 안 죽는다."""
    node, out = logged_node(ME)
    msg = state_message(MOD, EPOCH, 2, FloorState(SESSION, ME, 5, (), Change(Kind.GRANT, ME)))
    del msg["session_id"]
    on_state(node, FakeClient(), json.dumps(msg).encode())
    assert lines(out) == []


def run_args(*extra):
    return parse_args(["--name", ME, "--role", "participant", "--lang", "ko", *extra])


def test_진짜_B_판은_log_text_없이_보냄_줄에_원문을_안_쓴다():
    assert make_node(run_args(), device=object()).show_text is False
    assert make_node(run_args("--log-text"), device=object()).show_text is True


def test_가짜_B_판은_보냄_줄에_원문을_쓴다():
    assert make_node(run_args(), device=None).show_text is True


def test_make_node_는_받은_로그를_쓰고_없으면_깃발대로_만든다():
    given = EventLog(ME, io.StringIO())
    assert make_node(run_args(), device=None, log=given).log is given
    made = make_node(run_args("--log-text"), device=None).log
    assert made.keep_text is True and made.enabled is False
    assert make_node(run_args("--log"), device=None).log.enabled is True
