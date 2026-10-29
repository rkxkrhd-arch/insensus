# test_presence.py: presence 메시지 모양과 읽기 시험 — 브로커 없이 돈다 (S15P31E111-103)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_presence.py -q
#
# prepare·announce_online·say_offline 은 paho 대신 가짜 클라이언트에 불러서 무엇을 넘겼는지만 본다.
# 브로커가 실제로 Will 을 보내는지는 test_presence_broker.py 가 본다.

import json

import paho.mqtt.client as mqtt
import pytest
from paho.mqtt.packettypes import PacketTypes

from control.presence import (
    OFFLINE,
    OFFLINE_WAIT,
    ONLINE,
    PRESENCE_FMT,
    REQUIRED,
    SESSION_EXPIRY,
    WILL_DELAY,
    announce_online,
    parse_presence,
    prepare,
    presence_message,
    say_offline,
)

ME = "ssafy-02"
TOPIC = PRESENCE_FMT.format(ME)


class FakeInfo:
    """paho MQTTMessageInfo 흉내. PUBACK 을 받았는지(acked)를 정해 둔다."""

    def __init__(self, rc, acked):
        self.rc = rc
        self.acked = acked
        self.waited = None  # wait_for_publish 에 넘긴 timeout. 안 불렸으면 None

    def wait_for_publish(self, timeout=None):
        self.waited = timeout

    def is_published(self):
        return self.acked


class FakeClient:
    """will_set·publish 에 넘긴 값을 적어 두는 가짜 paho 클라이언트"""

    def __init__(self, rc=mqtt.MQTT_ERR_SUCCESS, acked=True):
        self.rc = rc
        self.acked = acked
        self.will = None
        self.published = []
        self.infos = []

    def will_set(self, topic, payload, qos, retain, properties):
        self.will = {"topic": topic, "payload": payload, "qos": qos, "retain": retain, "properties": properties}

    def publish(self, topic, payload, qos, retain):
        self.published.append({"topic": topic, "payload": payload, "qos": qos, "retain": retain})
        self.infos.append(FakeInfo(self.rc, self.acked))
        return self.infos[-1]


def make_presence(**over):
    """정상 device_presence 한 개. 바꿀 필드만 over 로 준다. (mqtt-protocol §4.3 모양)"""
    data = {
        "v": 1,
        "type": "device_presence",
        "msg_id": "m-1",
        "sender": ME,
        "sent_at_ms": 1_792_960_000_000,
        "status": ONLINE,
    }
    data.update(over)
    return json.dumps(data).encode()


def make_presence_without(key):
    data = json.loads(make_presence())
    del data[key]
    return json.dumps(data).encode()


# ---- 만들기 ----


def test_메시지는_공통_필드와_status_를_가진다():
    msg = presence_message(ME, ONLINE)
    assert set(msg) == set(REQUIRED)
    assert (msg["v"], msg["type"], msg["sender"], msg["status"]) == (1, "device_presence", ME, ONLINE)
    assert len(msg["msg_id"]) == 32 and int(msg["msg_id"], 16) >= 0  # uuid4 16진 32자 (§4.1)
    assert isinstance(msg["sent_at_ms"], int)


def test_모르는_status_는_만들지_않는다():
    with pytest.raises(ValueError):
        presence_message(ME, "away")


def test_prepare_는_Will_offline_을_retained_QoS1_Will_Delay_5초로_맡긴다():
    client = FakeClient()
    props = prepare(client, ME)

    will = client.will
    assert (will["topic"], will["qos"], will["retain"]) == (TOPIC, 1, True)
    assert parse_presence(will["topic"], will["payload"]) == ((ME, OFFLINE), None)
    assert will["properties"].packetType == PacketTypes.WILLMESSAGE
    assert will["properties"].WillDelayInterval == WILL_DELAY == 5

    assert props.packetType == PacketTypes.CONNECT
    assert props.SessionExpiryInterval == SESSION_EXPIRY == 60


def test_prepare_는_공통_설정의_Will_Delay_와_Session_Expiry_를_받는다():
    client = FakeClient()
    props = prepare(client, ME, will_delay=1, session_expiry=30)  # node.py 가 settings.py 에서 읽은 값 (-139)
    assert (client.will["properties"].WillDelayInterval, props.SessionExpiryInterval) == (1, 30)


def test_announce_online_은_retained_QoS1_로_보낸다():
    client = FakeClient()
    announce_online(client, ME)

    [sent] = client.published
    assert (sent["topic"], sent["qos"], sent["retain"]) == (TOPIC, 1, True)
    assert parse_presence(sent["topic"], sent["payload"]) == ((ME, ONLINE), None)


def test_say_offline_은_retained_QoS1_로_보내고_PUBACK_을_기다린다():
    client = FakeClient(acked=True)
    assert say_offline(client, ME) is True

    [sent] = client.published
    assert (sent["topic"], sent["qos"], sent["retain"]) == (TOPIC, 1, True)
    assert parse_presence(sent["topic"], sent["payload"]) == ((ME, OFFLINE), None)
    assert client.infos[0].waited == OFFLINE_WAIT  # 끝없이 기다리지 않는다 (D-17 종료는 바로)


def test_say_offline_은_PUBACK_을_못_받으면_False():
    client = FakeClient(acked=False)
    assert say_offline(client, ME, timeout=0.2) is False
    assert client.infos[0].waited == 0.2


def test_say_offline_은_연결이_없으면_기다리지_않고_False():
    # 브로커가 이미 끊김을 알고 있으니 Will 이 대신 나간다
    client = FakeClient(rc=mqtt.MQTT_ERR_NO_CONN)
    assert say_offline(client, ME) is False
    assert client.infos[0].waited is None


# ---- 읽기 ----


@pytest.mark.parametrize("status", [ONLINE, OFFLINE])
def test_정상_presence_는_단말_번호와_status_를_돌려준다(status):
    assert parse_presence(TOPIC, make_presence(status=status)) == ((ME, status), None)


def test_만든_메시지를_그대로_읽는다():
    payload = json.dumps(presence_message(ME, OFFLINE), ensure_ascii=False)
    assert parse_presence(TOPIC, payload) == ((ME, OFFLINE), None)


def test_모르는_필드는_무시한다():
    # §4.1 받는 쪽은 모르는 필드를 무시한다
    assert parse_presence(TOPIC, make_presence(battery=80)) == ((ME, ONLINE), None)


@pytest.mark.parametrize(
    "topic",
    [
        "e111/v1/device/ssafy-02/info",
        "e111/v1/device/presence",
        "e111/v1/device//presence",
        "e111/v1/device/a/b/presence",
        "e111/v2/device/ssafy-02/presence",
        "e111/v1/utterance/ssafy-02",
    ],
)
def test_presence_토픽이_아니면_버린다(topic):
    assert parse_presence(topic, make_presence()) == (None, "presence 토픽 아님")


@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        (b"{", "JSON 아님"),
        (b"\xff\xfe\xfd", "JSON 아님"),
        (b"", "JSON 아님"),  # 빈 retained = 지우기. 지운 토픽은 버린다
        (b"[]", "dict 아님"),
        (make_presence(type="device_info"), "device_presence 아님"),
        (make_presence(v=2), "v가 1이 아님"),
        (make_presence(v=True), "v 타입 틀림"),
        (make_presence(sent_at_ms="1"), "sent_at_ms 타입 틀림"),
        (make_presence(status=1), "status 타입 틀림"),
    ],
    ids=["깨진JSON", "UTF8아님", "빈payload", "목록", "다른type", "v2", "v_bool", "시각_글자", "status_숫자"],
)
def test_모양이_틀리면_버린다(payload, reason):
    assert parse_presence(TOPIC, payload) == (None, reason)


@pytest.mark.parametrize("key", sorted(set(REQUIRED) - {"type"}))
def test_필수_필드가_없으면_버린다(key):
    assert parse_presence(TOPIC, make_presence_without(key)) == (None, f"{key} 없음")


def test_모르는_status_는_버린다():
    assert parse_presence(TOPIC, make_presence(status="away")) == (None, "모르는 status: away")


def test_토픽과_sender_가_다르면_버린다():
    payload = make_presence(sender="ssafy-03")
    assert parse_presence(TOPIC, payload) == (None, "토픽과 sender 다름")
