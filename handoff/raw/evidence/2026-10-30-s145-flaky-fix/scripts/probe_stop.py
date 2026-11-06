# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# probe_stop.py <backend> <burst_kb> <runs> <before|after> [qos]
# 판마다 자기 mosquitto 를 띄운다. 단말이 못 읽는 동안 burst_kb 를 쌓고, 브로커를 SIGSTOP 한 채 정상 종료한 뒤 SIGCONT.
# "브로커가 바빠 단말의 DISCONNECT 를 늦게 읽는" 순간을 확정적으로 만든다. Will(offline)이 오면 실패.
import os
import queue
import select
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import paho.mqtt.client as mqtt

backend, burst_kb, runs, mode = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
QOS = int(sys.argv[5]) if len(sys.argv) > 5 else 0
sys.path.insert(0, backend)
from control.presence import OFFLINE, PRESENCE_ALL, parse_presence, prepare, say_offline  # noqa: E402

HOST = "127.0.0.1"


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


def broker():
    s = socket.socket()
    s.bind((HOST, 0))
    port = s.getsockname()[1]
    s.close()
    d = tempfile.mkdtemp()
    conf = os.path.join(d, "m.conf")
    log = os.path.join(d, "m.log")
    with open(conf, "w") as f:
        f.write(f"listener {port} {HOST}\nallow_anonymous true\npersistence false\nlog_dest file {log}\n"
                "log_type error\nlog_type warning\nlog_type notice\nlog_type information\nconnection_messages true\n")
    proc = subprocess.Popen(["/usr/sbin/mosquitto", "-c", conf])
    end = time.monotonic() + 5
    while time.monotonic() < end:
        try:
            socket.create_connection((HOST, port), timeout=0.2).close()
            return proc, port, log
        except OSError:
            time.sleep(0.02)
    raise SystemExit("broker did not start")


def one():
    proc, port, log = broker()
    try:
        name = f"ssafy-s{uuid.uuid4().hex[:6]}"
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
        for _ in range(burst_kb):
            fl.publish(flood_topic, payload, qos=QOS)
        last = fl.publish(flood_topic, payload, qos=1)
        last.wait_for_publish(10)
        assert last.is_published()
        fl.disconnect()
        fl.loop_stop()

        unread = []

        def peek(c, u, sock):
            try:
                unread.append(len(sock.recv(1 << 22, socket.MSG_PEEK | socket.MSG_DONTWAIT)))
            except OSError as e:
                unread.append(repr(e))
            if mode == "after":
                drain(c, u, sock)

        dev.on_socket_close = peek
        logs = []
        dev.on_log = lambda c, u, level, buf: logs.append(buf)

        def hang_up():
            dev.disconnect()
            dev.loop_stop()

        proc.send_signal(signal.SIGSTOP)
        gate.set()
        t0 = time.monotonic()
        acked = say_offline(dev, name, timeout=0.2)
        t = threading.Thread(target=hang_up)
        t.start()
        time.sleep(0.3)
        proc.send_signal(signal.SIGCONT)
        t.join(5)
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
        obs.disconnect()
        obs.loop_stop()
        with open(log) as f:
            lines = [ln.strip() for ln in f if name in ln and "New " not in ln]
        tail = [f'acked={acked}'] + [x[:40] for x in logs[-5:] if 'DISCONNECT' in x or 'PUBLISH (d0, q1, r1' in x]
        return seen, took, unread, lines + tail
    finally:
        proc.send_signal(signal.SIGCONT)
        proc.terminate()
        proc.wait(5)


bad = 0
for i in range(runs):
    seen, took, unread, lines = one()
    bad += OFFLINE in seen
    print(f"run {i + 1}: seen={seen} hang_up={took * 1000:.0f}ms unread={unread} broker={lines}", flush=True)
print(f"{mode} burst={burst_kb}KB qos={QOS} will={bad}/{runs}")
