# test_mqtt_log.py: node.py 가 쓰는 mqtt_pub · mqtt_recv · mqtt_drop 줄 — 브로커 없이 (S15P31E111-55)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_mqtt_log.py -q

import io
import json

import paho.mqtt.client as mqtt
import pytest

from contract.eventlog import EventLog
from contract.events import Spoken
from control.device_link import DeviceLink
from control.floor import Change, FloorState, Kind
from control.floor_link import state_message
from control.node import Node, on_device, parse_args
from control.pub import make_utterance
from control.receive_filter import Reason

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


def say(node, client, local_id="l-1"):
    """B 가 Spoken 하나를 넘긴 것처럼 on_device 를 부른다. 발언 중이면 link.start 에서 마이크가 열린다."""
    link = DeviceLink(node, NullB())
    link.start(lambda event: None)
    on_device(node, client, link, Spoken(node.view.turn, node.lang, "출구는 어디에 있나요?", local_id))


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
