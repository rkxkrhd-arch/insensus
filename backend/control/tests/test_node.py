# test_node.py: node.py 시험 — 브로커 없이 (S15P31E111-45)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests -q
#
# 브로커가 있어야 하는 시험(노드 두 개, No Local)은 test_node_broker.py 에 있다.
# pytest-asyncio 를 더하지 않으려고 비동기 시험은 asyncio.run 으로 감싼다.

import asyncio
import io
import json
import threading

import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

import control.node as node_mod
from control.node import INPUT_END, LINK, RECEIVED, STOP, TYPED, Node, consume, make_client, read_lines
from control.pub import make_utterance

ME = "ssafy-02"
SESSION = "s-1"


def payload_of(sender="ssafy-01", session_id=SESSION, turn=1, index=1, text="출구는 어디에 있나요?"):
    return json.dumps(make_utterance(sender, session_id, turn, index, "ko", text), ensure_ascii=False).encode()


def fake_message(payload):
    msg = mqtt.MQTTMessage(topic=b"e111/v1/utterance/ssafy-01")
    msg.payload = payload
    return msg


class FakeClient:
    """publish·subscribe 부른 것만 기록한다. 브로커에 붙지 않는다."""

    def __init__(self, rc=mqtt.MQTT_ERR_SUCCESS):
        self.rc = rc
        self.published = []
        self.subscribed = []

    def publish(self, topic, payload, qos):
        self.published.append((topic, json.loads(payload), qos))
        info = mqtt.MQTTMessageInfo(len(self.published))
        info.rc = self.rc
        return info

    def subscribe(self, topic, options):
        self.subscribed.append((topic, options))


def run_consume(events_from_threads, node, client):
    """루프를 돌리고, 다른 스레드들에서 make_client 의 콜백·put 을 불러 사건을 넣는다.

    events_from_threads(put, paho) : 루프 밖 스레드에서 부를 함수. 다 넣은 뒤 STOP 을 넣는다 (Ctrl+C 와 같다).
    """

    async def scenario():
        loop = asyncio.get_running_loop()
        inbox = asyncio.Queue()

        def put(event):
            loop.call_soon_threadsafe(inbox.put_nowait, event)

        paho = make_client(node.name, put)  # 진짜 콜백을 쓴다. connect 는 안 한다
        t = threading.Thread(target=events_from_threads, args=(put, paho), name="fake-paho")
        t.start()
        await asyncio.wait_for(consume(inbox, node, client), timeout=2)
        t.join()

    asyncio.run(scenario())


def test_paho_스레드에서_온_메시지를_루프_스레드에서_거른다(monkeypatch):
    # 완료 조건 2: paho 콜백 → call_soon_threadsafe → 루프 안에서 거른다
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

    run_consume(from_paho, Node(ME, SESSION), FakeClient())

    assert callback_on == ["fake-paho"]
    assert judged_on == [threading.main_thread().name]  # asyncio.run 의 루프는 이 스레드에서 돈다


def test_받은_발화를_판정대로_찍는다(capsys):
    # PLAY 는 표준 출력, SELF 는 안 찍음, DROP 은 표준 오류
    def from_paho(put, paho):
        paho.on_message(paho, None, fake_message(payload_of()))  # PLAY
        paho.on_message(paho, None, fake_message(payload_of()))  # 같은 것 한 번 더 → duplicate
        paho.on_message(paho, None, fake_message(payload_of(sender=ME, index=9)))  # 자기 발화 → SELF
        paho.on_message(paho, None, fake_message(payload_of(session_id="s-0")))  # 다른 세션
        paho.on_message(paho, None, fake_message(b"{not json"))
        put((STOP, None))

    run_consume(from_paho, Node(ME, SESSION), FakeClient())

    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요?"]
    assert err.splitlines() == ["버림: duplicate", "버림: other_session", "버림: JSON 아님"]


def test_입력이_끝나도_받기는_계속한다(capsys):
    # 받기 전용 단말(< /dev/null, 서비스)은 입력이 바로 끝난다. 그 뒤에 온 발화도 찍어야 한다
    def from_paho(put, paho):
        put((INPUT_END, None))
        paho.on_message(paho, None, fake_message(payload_of()))
        put((STOP, None))

    run_consume(from_paho, Node(ME, SESSION), FakeClient())

    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요?"]
    assert err.splitlines() == ["입력 끝, 받기는 계속 (Ctrl+C 로 끝)"]


def test_모양이_틀리면_이유까지_찍는다():
    bad = json.dumps({**make_utterance("ssafy-01", SESSION, 1, 1, "ko", "x"), "turn": "1"}).encode()
    assert Node(ME, SESSION).receive(bad) == (None, "버림: schema turn 타입 틀림")


def test_자기_발화는_아무것도_찍지_않는다():
    # T-NET-02: No Local 이 안 먹어 돌아와도 judge 의 #6 에서 막는다
    assert Node(ME, SESSION).receive(payload_of(sender=ME)) == (None, None)


def test_시작할_때_그_세션으로_중복_기억을_시작한다(monkeypatch):
    started = []

    class SpyDeduper(node_mod.Deduper):
        def start_session(self, session_id):
            started.append(session_id)
            super().start_session(session_id)

    monkeypatch.setattr(node_mod, "Deduper", SpyDeduper)
    node = Node(ME, "s-7")
    assert started == ["s-7"]
    # 기억이 빈 채로 시작한다: 첫 발화는 통과
    assert node.receive(payload_of(session_id="s-7"))[0] == "[ssafy-01] 출구는 어디에 있나요?"


def test_친_줄마다_발화를_하나씩_보내고_발화_번호가_는다(capsys):
    def from_input(put, paho):
        put((TYPED, "하나"))
        put((TYPED, "둘"))
        put((STOP, None))

    client = FakeClient()
    run_consume(from_input, Node("ssafy-01", SESSION, turn=3, lang="en"), client)

    assert [(t, q) for t, _, q in client.published] == [("e111/v1/utterance/ssafy-01", 1)] * 2
    sent = [m for _, m, _ in client.published]
    assert [(m["sender"], m["session_id"], m["turn"], m["index"], m["lang"], m["text"]) for m in sent] == [
        ("ssafy-01", SESSION, 3, 1, "en", "하나"),
        ("ssafy-01", SESSION, 3, 2, "en", "둘"),
    ]
    assert capsys.readouterr().err.splitlines() == ["보냄 #1: 하나", "보냄 #2: 둘"]


def test_연결이_없으면_다시_접속할_때_보낸다고_알린다(capsys):
    def from_input(put, paho):
        put((TYPED, "하나"))
        put((STOP, None))

    run_consume(from_input, Node("ssafy-01", SESSION), FakeClient(rc=mqtt.MQTT_ERR_NO_CONN))
    assert capsys.readouterr().err.splitlines() == ["연결 없음 #1: 다시 접속하면 보낸다"]


def test_접속하면_No_Local_로_구독한다():
    # 완료 조건 3
    events = []
    client = make_client(ME, events.append)
    fake = FakeClient()

    client.on_connect(fake, None, None, ReasonCode(PacketTypes.CONNACK, "Success"), None)

    [(topic, options)] = fake.subscribed
    assert topic == "e111/v1/utterance/+"
    assert (options.QoS, options.noLocal) == (1, True)
    assert events == [(LINK, "접속: Success")]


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


def test_paho_콜백은_사건을_넘기기만_한다():
    # on_message 안에서는 거르지 않는다. 바이트 그대로 루프에 넘긴다
    events = []
    client = make_client(ME, events.append)
    client.on_message(client, None, fake_message(b"{not json"))
    assert events == [(RECEIVED, b"{not json")]


def test_빈_줄은_보내지_않고_입력이_끝나면_알린다():
    events = []
    read_lines(io.StringIO("하나\n\n   \n 둘 \n"), events.append)
    assert events == [(TYPED, "하나"), (TYPED, "둘"), (INPUT_END, None)]
