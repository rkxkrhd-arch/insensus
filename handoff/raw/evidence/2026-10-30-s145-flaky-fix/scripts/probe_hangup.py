# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# probe_hangup.py <backend> <port> <burst_kb> <runs> <before|after>
# 단말(이 프로세스 안 paho)이 못 읽는 동안 브로커에 burst_kb 만큼 쌓인 상태에서 정상 종료(DISCONNECT)한다.
# Will(offline)이 오면 실패로 센다. before = client.disconnect(); loop_stop(). after = 반쯤 닫고 EOF 까지 비우기.
import queue
import select
import socket
import sys
import threading
import time
import uuid

import paho.mqtt.client as mqtt

backend, port, burst_kb, runs, mode = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, backend)
from control.presence import OFFLINE, PRESENCE_ALL, PRESENCE_FMT, parse_presence, prepare  # noqa: E402

HOST = "localhost"
QOS = int(sys.argv[6]) if len(sys.argv) > 6 else 1


def client(cid):
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, protocol=mqtt.MQTTv5)


def drain(c, u, sock):
    try:
        sock.shutdown(socket.SHUT_WR)
        end = time.monotonic() + 1.0
        while (left := end - time.monotonic()) > 0 and select.select([sock], [], [], left)[0]:
            if not sock.recv(65536):
                return
    except OSError:
        pass


def one():
    name = f"ssafy-h{uuid.uuid4().hex[:6]}"
    events = queue.Queue()
    obs = client(f"obs-{uuid.uuid4().hex[:6]}")
    ready = threading.Event()
    obs.on_connect = lambda cl, *a: cl.subscribe(PRESENCE_ALL, qos=1)
    obs.on_subscribe = lambda *a: ready.set()
    obs.on_message = lambda cl, u, m: events.put(parse_presence(m.topic, m.payload)[0])
    obs.connect(HOST, port)
    obs.loop_start()
    assert ready.wait(5)

    flood_topic = f"e111/test/{name}/flood"
    dev = client(name)
    gate = threading.Event()
    sub = threading.Event()
    dev.on_subscribe = lambda *a: sub.set()
    dev.on_message = lambda *a: gate.wait()
    dev.connect(HOST, port, keepalive=7, properties=prepare(dev, name))
    dev.loop_start()
    dev.subscribe(flood_topic, qos=QOS)
    assert sub.wait(5)

    fl = client(f"fl-{uuid.uuid4().hex[:6]}")
    fl.connect(HOST, port)
    fl.loop_start()
    payload = b"x" * 1024
    infos = [fl.publish(flood_topic, payload, qos=QOS) for _ in range(burst_kb)]
    last = fl.publish(flood_topic, payload, qos=1)
    last.wait_for_publish(10)
    assert last.is_published()
    fl.disconnect(); fl.loop_stop()

    gate.set()
    t0 = time.monotonic()
    unread = []

    def peek(c, u, sock):
        try:
            unread.append(len(sock.recv(1 << 20, socket.MSG_PEEK | socket.MSG_DONTWAIT)))
        except OSError as e:
            unread.append(repr(e))
        if mode == "after":
            drain(c, u, sock)

    dev.on_socket_close = peek
    dev.disconnect()
    dev.loop_stop()
    took = time.monotonic() - t0

    seen = []
    end = time.monotonic() + 6.5
    while (left := end - time.monotonic()) > 0:
        try:
            got = events.get(timeout=left)
        except queue.Empty:
            break
        if got and got[0] == name:
            seen.append(got[1])
    obs.publish(PRESENCE_FMT.format(name), b"", qos=1, retain=True).wait_for_publish(3)
    obs.disconnect(); obs.loop_stop()
    print(f'  unread at close: {unread}', flush=True)
    return seen, took


bad = 0
for i in range(runs):
    seen, took = one()
    bad += OFFLINE in seen
    print(f"run {i + 1}: seen={seen} hang_up={took * 1000:.1f}ms", flush=True)
print(f"{mode} burst={burst_kb}KB will={bad}/{runs}")
