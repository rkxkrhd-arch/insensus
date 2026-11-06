#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""MQTT 왕복 시간·끊김 감지 측정 (E111, mqtt-protocol v1 값).

토픽은 e111/bench/* 만 쓴다. 실제 프로토콜 토픽(e111/v1/*)은 건드리지 않는다.

  rtt     같은 클라이언트가 보내고 받는다. 단말 → 브로커 → 단말 한 바퀴.
          단말 2대가 같은 AP에 붙어 있으면 "발언 단말 → 진행자 브로커 → 청취 단말"과
          같은 무선 구간을 지난다.
  detect  자식 프로세스를 단말처럼 접속시킨 뒤 죽이거나(crash, SIGKILL: TCP가 닫힘)
          멈춰서(hang, SIGSTOP: TCP는 열린 채 응답만 없음 = 전원 차단·전파 끊김과 같음)
          offline(Will)이 도착할 때까지 걸린 시간을 잰다. 시계는 한 기기 것만 쓴다.
  device  detect가 띄우는 자식. 직접 쓸 일은 없다.
"""
import argparse
import os
import signal
import socket
import statistics
import subprocess
import sys
import threading
import time

import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties

KEEPALIVE = 6        # mqtt-protocol §5. --keepalive 로 바꾼다 (-100, 10/27)
WILL_DELAY = 3       # --will-delay 로 바꾼다 (-100, 10/27 2차)
SESSION_EXPIRY = 60


def new_client(cid):
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, protocol=mqtt.MQTTv5)


def connect(c, host, port, will_topic=None):
    props = Properties(PacketTypes.CONNECT)
    props.SessionExpiryInterval = SESSION_EXPIRY
    if will_topic:
        wp = Properties(PacketTypes.WILLMESSAGE)
        wp.WillDelayInterval = WILL_DELAY
        c.will_set(will_topic, "offline", qos=1, retain=False, properties=wp)
    c.connect(host, port, keepalive=KEEPALIVE, clean_start=True, properties=props)


def pct(v, p):
    if len(v) == 1:
        return v[0]
    return statistics.quantiles(v, n=100, method="inclusive")[p - 1]


def rtt(a):
    me = socket.gethostname()
    topic = f"e111/bench/rtt/{me}/{os.getpid()}"
    got, ready, done = {}, threading.Event(), threading.Event()
    sent = {}

    def on_connect(c, u, flags, rc, props):
        c.subscribe(topic, qos=1)

    def on_subscribe(c, u, mid, rcs, props):
        ready.set()

    def on_message(c, u, m):
        i = int(m.payload[:8])
        got[i] = (time.perf_counter_ns() - sent[i]) / 1e6
        if len(got) == a.n:
            done.set()

    c = new_client(f"bench-rtt-{me}-{os.getpid()}")
    c.on_connect, c.on_subscribe, c.on_message = on_connect, on_subscribe, on_message
    connect(c, a.host, a.port)
    c.loop_start()
    if not ready.wait(5):
        sys.exit("구독 실패: 브로커 주소·포트 확인")
    pad = b"x" * max(0, a.size - 8)
    for i in range(a.n):
        sent[i] = time.perf_counter_ns()
        c.publish(topic, b"%08d" % i + pad, qos=1)
        time.sleep(a.interval)
    done.wait(5)
    c.disconnect()
    c.loop_stop()
    v = sorted(got.values())
    if not v:
        sys.exit("하나도 못 받음")
    print(f"[rtt] {me} -> {a.host}:{a.port}  QoS1 {a.size}B x {a.n}개, {a.interval*1000:.0f}ms 간격")
    print(f"  받음 {len(v)}/{a.n} (유실 {a.n - len(v)})")
    print(f"  ms  min {v[0]:.1f} | p50 {pct(v, 50):.1f} | p95 {pct(v, 95):.1f} | p99 {pct(v, 99):.1f} | max {v[-1]:.1f}")


def device(a):
    topic = f"e111/bench/presence/{a.tag}"
    c = new_client(f"bench-dev-{a.tag}")

    def on_connect(c, u, flags, rc, props):
        print("connected", flush=True)

    c.on_connect = on_connect
    connect(c, a.host, a.port, will_topic=topic)
    c.loop_forever()


def detect(a):
    sig = signal.SIGKILL if a.mode == "crash" else signal.SIGSTOP
    me = socket.gethostname()
    res = []
    for r in range(a.repeat):
        tag = f"{me}-{os.getpid()}-{r}"
        topic = f"e111/bench/presence/{tag}"
        got, ready, t = threading.Event(), threading.Event(), {}

        def on_connect(c, u, flags, rc, props):
            c.subscribe(topic, qos=1)

        def on_subscribe(c, u, mid, rcs, props):
            ready.set()

        def on_message(c, u, m):
            if m.payload == b"offline":
                t["off"] = time.monotonic()
                got.set()

        w = new_client(f"bench-watch-{tag}")
        w.on_connect, w.on_subscribe, w.on_message = on_connect, on_subscribe, on_message
        connect(w, a.host, a.port)
        w.loop_start()
        ready.wait(5)
        child = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "device", "--host", a.host,
             "--port", str(a.port), "--tag", tag, "--keepalive", str(KEEPALIVE),
             "--will-delay", str(WILL_DELAY)],
            stdout=subprocess.PIPE, text=True)
        if child.stdout.readline().strip() != "connected":
            sys.exit("자식 접속 실패")
        # Keep Alive 주기 안의 아무 시점에 끊기도록 매번 다르게 기다린다
        time.sleep(1 + (r * 1.7) % KEEPALIVE)
        t0 = time.monotonic()
        os.kill(child.pid, sig)
        ok = got.wait(a.timeout)
        dt = t["off"] - t0 if ok else None
        child.kill()
        child.wait()
        w.disconnect()
        w.loop_stop()
        res.append(dt)
        print(f"  {r + 1}/{a.repeat}: {'%.2f초' % dt if ok else '시간 초과'}", flush=True)
        time.sleep(1)
    v = sorted(x for x in res if x is not None)
    print(f"[detect:{a.mode}] {me} -> {a.host}:{a.port}  Keep Alive {KEEPALIVE}s, Will Delay {WILL_DELAY}s")
    if v:
        print(f"  {len(v)}/{a.repeat}회 감지  min {v[0]:.2f} | 중앙 {statistics.median(v):.2f} | max {v[-1]:.2f} 초")


def main():
    global KEEPALIVE, WILL_DELAY
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["rtt", "detect", "device"])
    p.add_argument("--host", default="192.168.30.58")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("-n", type=int, default=200)
    p.add_argument("--interval", type=float, default=0.05)
    p.add_argument("--size", type=int, default=300, help="발화 원문 JSON 크기 근사")
    p.add_argument("--mode", choices=["crash", "hang"], default="hang")
    p.add_argument("--repeat", type=int, default=5)
    p.add_argument("--timeout", type=float, default=25)
    p.add_argument("--tag")
    p.add_argument("--keepalive", type=int, default=KEEPALIVE, help="Keep Alive 초. 브로커 max_keepalive 10 이하")
    p.add_argument("--will-delay", type=int, default=WILL_DELAY, help="Will Delay 초")
    a = p.parse_args()
    KEEPALIVE = a.keepalive
    WILL_DELAY = a.will_delay
    {"rtt": rtt, "detect": detect, "device": device}[a.cmd](a)


if __name__ == "__main__":
    main()
