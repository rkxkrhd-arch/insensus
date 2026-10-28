# node.py: 단말 하나 = 프로세스 하나. 보내기·받기·거르기를 asyncio 루프 하나에서 한다 (S15P31E111-45)
#
# 돌려 보기 (backend/ 에서 모듈로 실행한다. sub.py 와 같은 방식)
#   창 1: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-01 --host localhost --session s-1
#   창 2: cd backend && ~/e111/venv-backend/bin/python -m control.node --name ssafy-02 --host localhost --session s-1
#   창 1에 "출구는 어디에 있나요?" 를 치고 Enter
#   → 창 2에 [ssafy-01] 출구는 어디에 있나요?  가 한 번 찍힌다 (T-NET-01). 창 1에는 안 찍힌다 (T-NET-02)
#   끝내기: Ctrl+C 또는 SIGTERM. Ctrl+D(입력 끝)는 보내기만 끝내고 받기는 계속한다
#   받기 전용: `... < /dev/null` 이나 서비스로 띄워도 입력이 바로 끝날 뿐 받기는 계속한다
#
# 표준 출력에는 재생할 발화([보낸 단말] 원문)만 찍는다. 접속·보냄·버림은 표준 오류로 간다.
# 그래서 `... 2>/dev/null` 로 돌리면 "찍힌 발화"만 남아 횟수를 셀 수 있다.
#
# 스레드는 셋이고, 상태를 만지는 것은 루프 스레드 하나뿐이다 (mqtt-protocol §8, python-backend.md §3)
#
#   paho 네트워크 스레드   on_connect·on_message …  ─┐
#   입력 스레드            표준 입력 한 줄           ─┼─ loop.call_soon_threadsafe(inbox.put_nowait, 사건)
#                                                    │
#   루프 스레드 (메인)     await inbox.get() ← ──────┘   거르기(judge)·Deduper·발화 번호·찍기·보내기
#
#   다른 스레드는 사건을 큐에 넣기만 한다. 그래서 락이 없다. 나중에 버튼(GPIO) 스레드도 같은 자리에 붙는다.
#
# 표준 입력을 왜 따로 스레드에서 읽는가
#   루프 안에서 input() 을 부르면 루프가 멈춰 그동안 받은 발화를 못 찍는다.
#   asyncio.to_thread(input) 은 Ctrl+C 때 끝나지 않는 readline 을 기다리느라 종료가 걸린다
#   (asyncio.run 은 끝날 때 기본 실행기 스레드를 기다린다). 데몬 스레드는 프로세스와 같이 끝난다.
#
# ⚠️ 보내는 쪽을 껐다 켜면 발화 번호가 다시 1부터다. 받는 쪽이 (세션, 발언, 보낸 단말, 발화 번호)를
#    기억하므로 같은 --session·--turn 이면 "버림: duplicate" 가 난다. 정상이다. --turn 을 올리거나 --session 을 바꾼다.
# 발언권(floor_state)이 아직 없어서 발언 번호는 --turn 으로 받는다. 발언권이 붙으면 진행자가 매긴 값을 쓴다.

import argparse
import asyncio
import json
import signal
import sys
import threading

import paho.mqtt.client as mqtt
from paho.mqtt.subscribeoptions import SubscribeOptions

from control.pub import TOPIC_FMT, make_utterance
from control.receive_filter import Deduper, Verdict, judge
from control.sub import TOPIC

PORT = 1883
KEEPALIVE = 6  # 10 이하여야 Pi 브로커(max_keepalive 10)에서 안 막힌다. 올릴지는 T-NET-03 실측 뒤
# F-12-R9. paho 기본 상한(120초)이면 브로커가 다시 떠도 2분 가까이 늦게 붙는다
RECONNECT_MIN = 1
RECONNECT_MAX = 8

# 루프 큐에 들어가는 사건 (종류, 값)
RECEIVED = "received"  # paho: 발화가 왔다. 값 = payload(bytes)
TYPED = "typed"  # 입력 스레드: 한 줄을 쳤다. 값 = 원문(str)
INPUT_END = "input_end"  # 입력 스레드: 입력이 끝났다(Ctrl+D). 값 = None. 받기는 계속한다
LINK = "link"  # paho: 접속·구독·끊김. 값 = 표준 오류에 찍을 한 줄
STOP = "stop"  # 신호: Ctrl+C·SIGTERM. 값 = None. consume 이 돌아온다


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)  # 내 단말 번호 = Client ID = sender
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=PORT)  # 노트북에서 브로커를 하나 더 띄워 시험할 때만
    parser.add_argument("--session", required=True)  # 지금 세션. 이 세션 발화만 받는다(F-04-R9)
    parser.add_argument("--turn", type=int, default=1)  # 보낼 발화의 발언 번호
    parser.add_argument("--lang", default="ko")
    return parser.parse_args(argv)


class Node:
    """루프 스레드에서만 만지는 단말 상태. 다른 스레드는 이것을 모른다."""

    def __init__(self, name, session_id, turn=1, lang="ko"):
        self.name = name
        self.session_id = session_id
        self.turn = turn
        self.lang = lang
        self.index = 0  # 마지막으로 보낸 발화 번호. 첫 발화가 1
        self.deduper = Deduper()
        self.deduper.start_session(session_id)  # 이전 세션의 중복 기억을 비운다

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
        """내가 보낼 발화 하나. 부를 때마다 발화 번호가 1씩 는다."""
        self.index += 1
        return make_utterance(self.name, self.session_id, self.turn, self.index, self.lang, text)


def make_client(name, put):
    """paho 클라이언트를 만든다. 콜백은 paho 네트워크 스레드에서 돌고, put 으로 사건을 넘기기만 한다.

    put: 다른 스레드에서 불러도 되는 함수. 사건 (종류, 값) 하나를 받는다.
    """
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name, protocol=mqtt.MQTTv5)
    client.reconnect_delay_set(min_delay=RECONNECT_MIN, max_delay=RECONNECT_MAX)

    def on_connect_fail(client, userdata):
        put((LINK, f"TCP 연결 실패: {client.host}:{client.port} (다시 시도함)"))

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            put((LINK, f"접속 실패: {reason_code} (다시 시도함)"))
            return
        # 구독은 여기서 한다. 재접속할 때마다 다시 구독되게 (mqtt-protocol §8)
        # noLocal: 내가 보낸 것을 브로커가 나에게 돌려보내지 않는다(MQTT 5). 그래도 sender 검사는 judge 가 한다(F-05-R1)
        client.subscribe(TOPIC, options=SubscribeOptions(qos=1, noLocal=True))
        put((LINK, f"접속: {reason_code}"))

    def on_subscribe(client, userdata, mid, reason_code_list, properties):
        rc = reason_code_list[0]  # 토픽 하나만 구독했으니 결과도 하나
        put((LINK, f"구독 거절: {rc}" if rc.is_failure else f"구독: {TOPIC} (QoS {rc.value}, No Local)"))

    def on_disconnect(client, userdata, flags, reason_code, properties):
        put((LINK, f"끊김: {reason_code}"))

    def on_message(client, userdata, msg):
        # 여기서 거르거나 찍지 않는다. 루프로 넘기기만 한다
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


async def consume(inbox, node, client):
    """루프 스레드의 일. 큐에서 사건을 하나씩 꺼내 처리한다. STOP 이 오면 돌아온다."""
    while True:
        kind, value = await inbox.get()

        if kind == RECEIVED:
            out, warn = node.receive(value)
            if out:
                print(out, flush=True)
            if warn:
                err(warn)

        elif kind == TYPED:
            msg = node.next_utterance(value)
            payload = json.dumps(msg, ensure_ascii=False)
            # QoS 1, retained 아님 (mqtt-protocol §2). paho 는 다른 스레드에서 publish 를 불러도 된다
            info = client.publish(TOPIC_FMT.format(node.name), payload, qos=1)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                err(f"보냄 #{msg['index']}: {value}")
            elif info.rc == mqtt.MQTT_ERR_NO_CONN:
                # paho 가 메시지를 들고 있다가 다시 접속하면 보낸다 (client.py publish, QoS 1 이상)
                err(f"연결 없음 #{msg['index']}: 다시 접속하면 보낸다")
            else:
                err(f"못 보냄 #{msg['index']}: {mqtt.error_string(info.rc)}")

        elif kind == LINK:
            err(value)

        elif kind == INPUT_END:
            err("입력 끝, 받기는 계속 (Ctrl+C 로 끝)")

        elif kind == STOP:
            return


async def run(args, stdin=sys.stdin):
    loop = asyncio.get_running_loop()
    inbox = asyncio.Queue()

    def put(event):
        # 어느 스레드에서 불러도 된다. 큐에 넣는 일 자체는 루프 스레드가 한다
        loop.call_soon_threadsafe(inbox.put_nowait, event)

    # Ctrl+C·SIGTERM 도 사건 하나로 받는다. 신호 처리기는 루프 스레드에서 돈다
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, inbox.put_nowait, (STOP, None))

    node = Node(args.name, args.session, args.turn, args.lang)
    client = make_client(args.name, put)

    # 실패해도 끝내지 않는다. 주소가 틀려도 loop_start 스레드가 계속 다시 시도한다 (F-12-R9)
    # ⚠️ connect_async 로 첫 시도까지 맡기면 paho 2.1.0 에서 첫 간격이 1초가 아니라 3초다
    try:
        client.connect(args.host, args.port, keepalive=KEEPALIVE)
    except OSError:
        client.on_connect_fail(client, None)

    client.loop_start()  # paho 네트워크 스레드. 끊기면 이 스레드가 다시 접속한다
    threading.Thread(target=read_lines, args=(stdin, put), daemon=True).start()
    err(f"{args.name}: 세션 {args.session}, 발언 {args.turn}. 한 줄 = 발화 하나, Ctrl+C 로 끝")

    try:
        await consume(inbox, node, client)
    finally:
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
