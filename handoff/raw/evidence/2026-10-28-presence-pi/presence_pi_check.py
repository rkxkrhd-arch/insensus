#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""-103 presence.py 를 Pi 에서 그대로 띄워 끊김 감지를 잰다 (10/28, f8bd5e3: Keep Alive 7, Will Delay 5).

단말(presence.py 자식 프로세스)과 관찰자를 같은 Pi 에 둔다. 시계는 한 기기 것만 쓴다.
브로커는 다른 Pi(팀 설정 e111.conf). 토픽은 e111/v1/device/<이름>/presence, 회마다 이름을 바꾸고 끝나면 retained 를 지운다.

  crash    SIGKILL  TCP 가 닫힌다 → Will Delay 뒤 Will(offline)
  hang     SIGSTOP  TCP 는 열린 채 응답만 없다 → Keep Alive×1.5 뒤 끊고 Will Delay 뒤 offline
  term     SIGTERM  presence.py 가 offline 을 직접 보내고 끊는다 → 바로 offline
  restart  SIGKILL 1초 뒤 같은 이름으로 다시 켠다 → Will Delay 안에 붙었으니 offline 이 나가면 안 된다(헛경보)

  cd ~/e111-103/backend && PYTHONPATH=. ~/e111/venv-backend/bin/python ../presence_pi_check.py --host 192.168.30.58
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

from control.presence import OFFLINE, ONLINE, PRESENCE_FMT, WILL_DELAY, parse_presence

SIG = {"crash": signal.SIGKILL, "hang": signal.SIGSTOP, "term": signal.SIGTERM}


class Watch:
    """한 단말 이름의 presence 를 지켜본다. (status, 도착 시각) 을 쌓는다."""

    def __init__(self, host, port, name):
        self.name, self.got, self.lock = name, [], threading.Lock()
        self.topic = PRESENCE_FMT.format(name)
        self.ready = threading.Event()
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"watch-{name}", protocol=mqtt.MQTTv5)
        self.c.on_connect = lambda c, u, f, rc, p: c.subscribe(self.topic, qos=1)
        self.c.on_subscribe = lambda c, u, mid, rcs, p: self.ready.set()
        self.c.on_message = self._on_message
        self.c.connect(host, port, keepalive=7)
        self.c.loop_start()
        self.ready.wait(5)

    def _on_message(self, c, u, m):
        got, _ = parse_presence(m.topic, m.payload)
        if got and got[0] == self.name:
            with self.lock:
                self.got.append((got[1], time.monotonic(), m.retain))

    def first(self, status, after, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self.lock:
                for s, t, _ in self.got:
                    if s == status and t >= after:
                        return t
            time.sleep(0.01)
        return None

    def close(self):
        # 이 이름의 retained 를 지운다 (빈 payload, retained)
        self.c.publish(self.topic, b"", qos=1, retain=True).wait_for_publish(2)
        self.c.disconnect()
        self.c.loop_stop()


def spawn(args, name):
    return subprocess.Popen(
        [sys.executable, "-m", "control.presence", "--name", name, "--host", args.host, "--port", str(args.port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def one(args, mode, r):
    name = f"ssafy-t{mode[0]}{r:02d}"
    w = Watch(args.host, args.port, name)
    child = spawn(args, name)
    t_start = time.monotonic()
    if w.first(ONLINE, t_start, 10) is None:
        child.kill(); child.wait(); w.close()
        return "online 못 받음"
    time.sleep(1 + (r * 1.7) % 7)  # Keep Alive 주기 안의 여러 위치에서 끊는다
    t0 = time.monotonic()
    if mode == "restart":
        child.kill(); child.wait()
        time.sleep(1.0)
        child = spawn(args, name)
        t_re = time.monotonic()
        on = w.first(ONLINE, t_re, 10)
        off = w.first(OFFLINE, t0, WILL_DELAY + 3)
        child.send_signal(signal.SIGTERM)
        child.wait(5)
        w.close()
        if off is not None:
            return f"헛경보: offline {off - t0:.2f}초"
        return f"헛경보 없음 (다시 online {on - t0:.2f}초)" if on else "다시 online 못 받음"
    os.kill(child.pid, SIG[mode])
    off = w.first(OFFLINE, t0, args.timeout)
    if mode == "term":
        child.wait(5)
    else:
        child.kill(); child.wait()
    w.close()
    return off - t0 if off is not None else "시간 초과"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", required=True)
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--repeat", type=int, default=10)
    p.add_argument("--restart-repeat", type=int, default=5)
    p.add_argument("--timeout", type=float, default=25)
    p.add_argument("--modes", default="crash,hang,term,restart")
    a = p.parse_args()
    import control.presence as pr
    print(f"시작 {time.strftime('%F %T')} · {socket.gethostname()} → {a.host}:{a.port} · "
          f"presence.py Will Delay {pr.WILL_DELAY}, --keepalive 기본 {pr.parse_args(['--name', 'x']).keepalive}", flush=True)
    for mode in a.modes.split(","):
        n = a.restart_repeat if mode == "restart" else a.repeat
        print(f"== {mode} × {n}", flush=True)
        vals = []
        for r in range(n):
            res = one(a, mode, r)
            if isinstance(res, float):
                vals.append(res)
                print(f"  {r + 1}/{n}: {res:.2f}초", flush=True)
            else:
                print(f"  {r + 1}/{n}: {res}", flush=True)
            time.sleep(1)
        if vals:
            v = sorted(vals)
            print(f"  [{mode}] {len(v)}/{n}회  min {v[0]:.2f} | 중앙 {statistics.median(v):.2f} | max {v[-1]:.2f} 초", flush=True)
    print(f"끝 {time.strftime('%F %T')}", flush=True)


if __name__ == "__main__":
    main()
