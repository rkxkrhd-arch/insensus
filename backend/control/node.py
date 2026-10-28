# node.py: 단말 하나 = 프로세스 하나. 보내기·받기·거르기를 asyncio 루프 하나에서 한다 (S15P31E111-45)
# 발언권(-104): 진행자는 floor/cmd 를 판정해 floor/state 를 보내고, 참여자는 floor/state 를 따른다
#
# 돌려 보기 (backend/ 에서 모듈로 실행한다. sub.py 와 같은 방식)
#   창 1: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-01 --role moderator
#   창 2: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-02
#   창 1 /start → 창 2 /btn → 창 1 /grant ssafy-02 → 창 2 에 친 줄이 창 1 에 [ssafy-02] … 로 한 번 찍힌다
#   끝내기: Ctrl+C 또는 SIGTERM. Ctrl+D(입력 끝)는 보내기만 끝내고 받기는 계속한다
#   받기 전용: `... < /dev/null` 이나 서비스로 띄워도 입력이 바로 끝날 뿐 받기는 계속한다
#
# 입력: / 로 시작하면 명령, 아니면 발화(발언 중일 때만 보냄, F-04-R4)
#   참여자 /btn · 진행자 /btn /start /end /grant <단말> /revoke <단말>. 진행자 조작은 MQTT 를 거치지 않는다(D-06)
#
# 표준 출력에는 재생할 발화([보낸 단말] 원문)만 찍는다. 접속·발언권·보냄·버림은 표준 오류로 간다.
# 그래서 `... 2>/dev/null` 로 돌리면 "찍힌 발화"만 남아 횟수를 셀 수 있다.
#
# 스레드는 셋이고, 상태를 만지는 것은 루프 스레드 하나뿐이다 (mqtt-protocol §8, python-backend.md §3)
#
#   paho 네트워크 스레드   on_connect·on_message …  ─┐
#   입력 스레드            표준 입력 한 줄           ─┼─ loop.call_soon_threadsafe(inbox.put_nowait, 사건)
#                                                    │
#   루프 스레드 (메인)     await inbox.get() ← ──────┘   발언권 판정·거르기(judge)·Deduper·발화 번호·찍기·보내기
#
#   다른 스레드는 사건을 큐에 넣기만 한다. 그래서 락이 없다. 나중에 버튼(GPIO) 스레드도 같은 자리에 붙는다.
#
# 표준 입력을 왜 따로 스레드에서 읽는가
#   루프 안에서 input() 을 부르면 루프가 멈춰 그동안 받은 발화를 못 찍는다.
#   asyncio.to_thread(input) 은 Ctrl+C 때 끝나지 않는 readline 을 기다리느라 종료가 걸린다
#   (asyncio.run 은 끝날 때 기본 실행기 스레드를 기다린다). 데몬 스레드는 프로세스와 같이 끝난다.
#
# ⚠️ 발언 중에 보내는 쪽을 다시 켜면 발화 번호가 1부터라 받는 쪽에서 "버림: duplicate" 가 난다

import argparse
import asyncio
import json
import signal
import sys
import threading

import paho.mqtt.client as mqtt
from paho.mqtt.subscribeoptions import SubscribeOptions

from contract.events import DeviceStatus
from control.floor import Disconnect, Grant, ModeratorButton, Reconnect, Revoke, SessionEnd
from control.floor_link import (
    CMD_ALL,
    CMD_FMT,
    FLOOR_STATE,
    MODERATOR,
    PARTICIPANT,
    LocalFloor,
    Moderator,
    cmd_message,
    parse_cmd,
    parse_state,
)
from control.presence import OFFLINE, PRESENCE_ALL, announce_online, parse_presence, prepare, say_offline
from control.pub import TOPIC_FMT, make_utterance
from control.receive_filter import Deduper, Verdict, judge
from control.sub import TOPIC

PORT = 1883
KEEPALIVE = 7  # 10 이하여야 Pi 브로커(max_keepalive 10)에서 안 막힌다 (T-NET-03)
# F-12-R9. paho 기본 상한(120초)이면 브로커가 다시 떠도 2분 가까이 늦게 붙는다
RECONNECT_MIN = 1
RECONNECT_MAX = 8

# 표준 오류에 찍는 사람용 이름. 화면·LED 는 DeviceStatus 를 그대로 받는다
STATUS_KO = {
    DeviceStatus.SESSION_WAIT: "세션 대기",
    DeviceStatus.IDLE: "대기",
    DeviceStatus.REQUESTING: "요청 중",
    DeviceStatus.SPEAKING: "발언 중",
    DeviceStatus.DISCONNECTED: "연결 끊김",
}

# 루프 큐에 들어가는 사건 (종류, 값)
RECEIVED = "received"  # paho: 발화가 왔다. 값 = payload(bytes)
STATE = "state"  # paho: floor_state. 값 = payload(bytes)
CMD = "cmd"  # paho: 발언권 명령 (진행자만). 값 = (토픽, payload)
PRESENCE = "presence"  # paho: presence. 값 = (토픽, payload)
TYPED = "typed"  # 입력 스레드: 한 줄을 쳤다. 값 = 원문(str)
INPUT_END = "input_end"  # 입력 스레드: 입력이 끝났다(Ctrl+D). 값 = None. 받기는 계속한다
LINK = "link"  # paho: 구독 결과·접속 실패. 값 = 표준 오류에 찍을 한 줄
LINK_UP = "link_up"  # paho: 접속했다. 값 = 한 줄
LINK_DOWN = "link_down"  # paho: 끊겼다. 값 = 한 줄
STOP = "stop"  # 신호: Ctrl+C·SIGTERM. 값 = None. consume 이 돌아온다


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)  # 내 단말 번호 = Client ID = sender
    parser.add_argument("--role", choices=(MODERATOR, PARTICIPANT), default=PARTICIPANT)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=PORT)  # 노트북에서 브로커를 하나 더 띄워 시험할 때만
    parser.add_argument("--lang", default="ko")
    return parser.parse_args(argv)


class Node:
    """루프 스레드에서만 만지는 단말 상태. 다른 스레드는 이것을 모른다."""

    def __init__(self, name, role=PARTICIPANT, lang="ko", epoch=None):
        self.name = name
        self.role = role
        self.lang = lang
        self.view = LocalFloor(name)  # 진행자 단말도 자기가 보낸 상태를 여기에 넣는다
        self.moderator = Moderator(name, epoch) if role == MODERATOR else None  # ADR-0004
        self.index = 0  # 마지막으로 보낸 발화 번호
        self.index_turn = None
        self.deduper = Deduper()

    @property
    def session_id(self):
        return self.view.session_id

    def take_state(self, data):
        """floor_state 하나를 받는다. 받아들였으면 True."""
        if not self.view.apply(data):
            return False
        self.deduper.start_session(self.view.session_id)
        return True

    def receive(self, payload):
        """받은 바이트 하나를 거른다. (표준 출력 줄, 표준 오류 줄)을 돌려준다. 안 찍을 쪽은 None."""
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "버림: JSON 아님"

        got = judge(data, my_device=self.name, session_id=self.session_id, deduper=self.deduper)
        if got.verdict == Verdict.PLAY:
            return f"[{data['sender']}] {data['text']}", None
        if got.verdict == Verdict.SELF:
            return None, None  # 자기 발화는 찍지 않는다 (T-NET-02)
        return None, f"버림: {got.reason.value} {got.detail}".rstrip()

    def next_utterance(self, text):
        """내가 보낼 발화 하나. 세션·발언 번호는 floor_state 값(D-07), 발화 번호는 발언마다 1부터."""
        if self.view.turn != self.index_turn:
            self.index_turn = self.view.turn
            self.index = 0
        self.index += 1
        return make_utterance(self.name, self.session_id, self.view.turn, self.index, self.lang, text)


def subscriptions(role):
    """역할별 구독 목록 (mqtt-protocol §3)."""
    subs = [
        # noLocal: 내가 보낸 것을 브로커가 나에게 돌려보내지 않는다(MQTT 5). 그래도 sender 검사는 judge 가 한다(F-05-R1)
        (TOPIC, SubscribeOptions(qos=1, noLocal=True)),
        (PRESENCE_ALL, SubscribeOptions(qos=1)),
    ]
    # 진행자는 floor/state 를 구독하지 않는다. 보낼 때 자기 LocalFloor 에 넣는다
    subs.append((CMD_ALL, SubscribeOptions(qos=1)) if role == MODERATOR else (FLOOR_STATE, SubscribeOptions(qos=1)))
    return subs


def make_client(name, put, role=PARTICIPANT):
    """paho 클라이언트를 만든다. 콜백은 paho 네트워크 스레드에서 돌고, put 으로 사건을 넘기기만 한다.

    put: 다른 스레드에서 불러도 되는 함수. 사건 (종류, 값) 하나를 받는다.
    """
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name, protocol=mqtt.MQTTv5)
    client.reconnect_delay_set(min_delay=RECONNECT_MIN, max_delay=RECONNECT_MAX)
    subs = subscriptions(role)

    def on_connect_fail(client, userdata):
        put((LINK, f"TCP 연결 실패: {client.host}:{client.port} (다시 시도함)"))

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            put((LINK, f"접속 실패: {reason_code} (다시 시도함)"))
            return
        # 구독은 여기서 한다. 재접속할 때마다 다시 구독되게 (mqtt-protocol §8)
        client.subscribe(subs)
        announce_online(client, name)
        put((LINK_UP, f"접속: {reason_code}"))

    def on_subscribe(client, userdata, mid, reason_code_list, properties):
        failed = [f"{t} {rc}" for (t, _), rc in zip(subs, reason_code_list) if rc.is_failure]
        if failed:
            put((LINK, f"구독 거절: {', '.join(failed)}"))
        else:
            put((LINK, f"구독: {', '.join(t for t, _ in subs)} (QoS 1, {TOPIC} 은 No Local)"))

    def on_disconnect(client, userdata, flags, reason_code, properties):
        put((LINK_DOWN, f"끊김: {reason_code}"))

    def on_message(client, userdata, msg):
        # 여기서 거르거나 찍지 않는다. 토픽으로 종류만 나눠 루프로 넘긴다
        if msg.topic == FLOOR_STATE:
            put((STATE, msg.payload))
        elif mqtt.topic_matches_sub(CMD_ALL, msg.topic):
            put((CMD, (msg.topic, msg.payload)))
        elif mqtt.topic_matches_sub(PRESENCE_ALL, msg.topic):
            put((PRESENCE, (msg.topic, msg.payload)))
        else:
            put((RECEIVED, msg.payload))

    client.on_connect_fail = on_connect_fail
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    return client


def read_lines(stream, put):
    """입력 스레드 본체. 한 줄 = 발화 하나. 빈 줄은 보내지 않는다(F-01: 빈 결과는 넘기지 않는다)."""
    for line in stream:
        text = line.strip()
        if text:
            put((TYPED, text))
    put((INPUT_END, None))


def err(line):
    print(line, file=sys.stderr, flush=True)


def state_line(view):
    """발언권 상태 한 줄. 예: 발언권: grant ssafy-02 · 발언자 ssafy-02 · 발언 1 · 대기열 - · 세션 s-…-1 (#3)"""
    change = view.change or {}
    what = " ".join(str(v) for v in (change.get("kind"), change.get("device"), change.get("reason")) if v)
    return (
        f"발언권: {what} · 발언자 {view.speaker or '-'} · 발언 {view.turn} · "
        f"대기열 {','.join(view.queue) or '-'} · 세션 {view.session_id or '-'} (#{view.seq})"
    )


def publish_state(node, client, msg):
    """진행자: floor_state 를 retained·QoS 1 로 보내고 내 LocalFloor 에도 넣는다."""
    client.publish(FLOOR_STATE, json.dumps(msg, ensure_ascii=False), qos=1, retain=True)
    node.take_state(msg)
    err(state_line(node.view))


def send_utterance(node, client, text):
    if not node.view.can_speak():
        err(f"못 보냄: 발언권 없음 (나: {STATUS_KO[node.view.status]})")
        return
    msg = node.next_utterance(text)
    payload = json.dumps(msg, ensure_ascii=False)
    # QoS 1, retained 아님 (mqtt-protocol §2). paho 는 다른 스레드에서 publish 를 불러도 된다
    info = client.publish(TOPIC_FMT.format(node.name), payload, qos=1)
    if info.rc == mqtt.MQTT_ERR_SUCCESS:
        err(f"보냄 #{msg['index']}: {text}")
    elif info.rc == mqtt.MQTT_ERR_NO_CONN:
        # paho 가 메시지를 들고 있다가 다시 접속하면 보낸다 (client.py publish, QoS 1 이상)
        err(f"연결 없음 #{msg['index']}: 다시 접속하면 보낸다")
    else:
        err(f"못 보냄 #{msg['index']}: {mqtt.error_string(info.rc)}")


def run_command(node, client, line):
    """/ 로 시작하는 입력 한 줄. 진행자는 판정 사건으로, 참여자는 발언권 명령으로 바꾼다."""
    word, _, arg = line[1:].partition(" ")
    arg = arg.strip()
    mod = node.moderator

    if mod is None:
        if word != "btn":
            err(f"모르는 명령: {line} (참여자는 /btn)")
            return
        cmd = node.view.button()
        if cmd is None:
            err(f"버튼 무시 (나: {STATUS_KO[node.view.status]})")
            return
        type_, turn, reason = cmd
        msg = cmd_message(node.name, type_, turn, reason)
        # QoS 1, retained 아님 (§2)
        client.publish(CMD_FMT.format(node.name), json.dumps(msg, ensure_ascii=False), qos=1)
        err(f"보냄: {type_}")
        return

    if word == "btn":
        event = ModeratorButton()
    elif word == "start":
        event = mod.session_start()
    elif word == "end":
        event = SessionEnd()
    elif word == "grant" and arg:
        event = Grant(arg)
    elif word == "revoke" and arg:
        event = Revoke(arg)
    else:
        err(f"모르는 명령: {line} (진행자는 /btn /start /end /grant <단말> /revoke <단말>)")
        return
    msg = mod.handle(event)
    if msg is None:
        err(f"그대로: {line}")
    else:
        publish_state(node, client, msg)


def on_cmd(node, client, topic, payload):
    """진행자: 참여자가 보낸 발언권 명령 하나를 판정한다."""
    mod = node.moderator
    if mod is None:
        return
    got, problem = parse_cmd(topic, payload)
    if problem:
        err(f"버림: 명령 {problem}")
        return
    event, msg_id = got
    if mod.is_duplicate(msg_id):
        err(f"버림: 같은 명령 다시 옴 {type(event).__name__} {event.device}")  # QoS 1 재전송
        return
    msg = mod.handle(event)
    if msg is not None:
        publish_state(node, client, msg)


def on_presence(node, client, topic, payload):
    got, problem = parse_presence(topic, payload)
    if problem:
        err(f"버림: presence {problem}")
        return
    device, status = got
    if device == node.name:
        return  # 다시 켜면 브로커에 남은 자기 offline 을 받는다
    err(f"presence: {device} {status}")
    node.view.presence(device, status)
    if node.moderator:
        event = Disconnect(device) if status == OFFLINE else Reconnect(device)  # #9·#10 / #14
        msg = node.moderator.handle(event)
        if msg is not None:
            publish_state(node, client, msg)


def on_state(node, payload):
    data, problem = parse_state(payload)
    if problem:
        err(f"버림: floor_state {problem}")
        return
    if node.take_state(data):
        err(state_line(node.view))


async def consume(inbox, node, client):
    """루프 스레드의 일. 큐에서 사건을 하나씩 꺼내 처리한다. STOP 이 오면 돌아온다."""
    while True:
        kind, value = await inbox.get()
        before = node.view.status

        if kind == RECEIVED:
            out, warn = node.receive(value)
            if out:
                print(out, flush=True)
            if warn:
                err(warn)

        elif kind == TYPED:
            if value.startswith("/"):
                run_command(node, client, value)
            else:
                send_utterance(node, client, value)

        elif kind == STATE:
            on_state(node, value)

        elif kind == CMD:
            on_cmd(node, client, *value)

        elif kind == PRESENCE:
            on_presence(node, client, *value)

        elif kind == LINK:
            err(value)

        elif kind == LINK_UP:
            err(value)
            if node.moderator:
                # 앱 시작이면 새 epoch 로 지난 retained 를 덮어쓴다 (§4.4)
                publish_state(node, client, node.moderator.snapshot())

        elif kind == LINK_DOWN:
            err(value)
            node.view.link_lost()  # 마이크를 바로 닫는다 (§5)

        elif kind == INPUT_END:
            err("입력 끝, 받기는 계속 (Ctrl+C 로 끝)")

        elif kind == STOP:
            return

        if node.view.status != before:
            err(f"나: {STATUS_KO[node.view.status]}")


async def run(args, stdin=sys.stdin):
    loop = asyncio.get_running_loop()
    inbox = asyncio.Queue()

    def put(event):
        # 어느 스레드에서 불러도 된다. 큐에 넣는 일 자체는 루프 스레드가 한다
        loop.call_soon_threadsafe(inbox.put_nowait, event)

    # Ctrl+C·SIGTERM 도 사건 하나로 받는다. 신호 처리기는 루프 스레드에서 돈다
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, inbox.put_nowait, (STOP, None))

    node = Node(args.name, args.role, args.lang)
    client = make_client(args.name, put, args.role)
    props = prepare(client, args.name)  # Will 과 Session Expiry. connect() 전에

    # 실패해도 끝내지 않는다. 주소가 틀려도 loop_start 스레드가 계속 다시 시도한다 (F-12-R9)
    # ⚠️ connect_async 로 첫 시도까지 맡기면 paho 2.1.0 에서 첫 간격이 1초가 아니라 3초다
    try:
        client.connect(args.host, args.port, keepalive=KEEPALIVE, properties=props)
    except OSError:
        client.on_connect_fail(client, None)

    client.loop_start()  # paho 네트워크 스레드. 끊기면 이 스레드가 다시 접속한다
    threading.Thread(target=read_lines, args=(stdin, put), daemon=True).start()
    err(f"{args.name}: {args.role}. 한 줄 = 발화 하나, / 로 시작하면 명령, Ctrl+C 로 끝")

    try:
        await consume(inbox, node, client)
    finally:
        # 정상 종료는 offline 을 보내고 끊는다(D-17). PUBACK 을 최대 1초 기다리지만 루프는 이미 끝났다
        say_offline(client, args.name)
        client.disconnect()
        client.loop_stop()


def main():
    args = parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        pass  # 신호 처리기를 달기 전(시작 직후)의 Ctrl+C. asyncio.run 이 run() 을 취소해 끝낸다
    err("끝")


if __name__ == "__main__":
    main()
