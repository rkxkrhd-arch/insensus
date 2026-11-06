#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""T-NET-08 (-106): 진행자 브로커가 응답을 멈췄을 때 참여자 paho 클라이언트가 끊김을 알아채는 시간.

1호기에서 돌린다. 브로커(팀 설정, 사용자 권한으로 띄운 mosquitto)에 SIGSTOP 을 보내 응답만 멈추게 한다.
전원 차단·전파 끊김과 같은 모양이다(TCP 는 열린 채 응답이 없다). 클라이언트도 같은 기기에 둬서 시계를 하나만 쓴다.
알아채는 것은 클라이언트의 Keep Alive 타이머라서 무선 구간의 몇 ms 는 결과를 거의 바꾸지 않는다.

  ~/e111/venv-backend/bin/python tnet08_check.py --repeat 10
"""
import argparse
import os
import signal
import statistics
import subprocess
import threading
import time

import paho.mqtt.client as mqtt


def broker_pid():
    out = subprocess.run(["pgrep", "-f", "mosquitto -c /etc/mosquitto/conf.d/e111.conf"],
                         capture_output=True, text=True).stdout.split()
    if not out:
        raise SystemExit("팀 설정 브로커가 없다")
    return int(out[0])


def one(r, keepalive, timeout):
    pid = broker_pid()
    up, down, t = threading.Event(), threading.Event(), {}
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"t08-{os.getpid()}-{r}", protocol=mqtt.MQTTv5)
    c.on_connect = lambda c, u, f, rc, p: up.set()

    def on_disconnect(c, u, f, rc, p):
        if "t0" in t and "down" not in t:
            t["down"] = time.monotonic()
            t["rc"] = str(rc)
            down.set()

    c.on_disconnect = on_disconnect
    c.connect("127.0.0.1", 1883, keepalive=keepalive)
    c.loop_start()
    if not up.wait(5):
        c.loop_stop()
        return None, "접속 못 함"
    time.sleep(1 + (r * 1.7) % keepalive)  # Keep Alive 주기 안의 여러 위치에서 멈춘다
    t["t0"] = time.monotonic()
    os.kill(pid, signal.SIGSTOP)
    try:
        ok = down.wait(timeout)
    finally:
        os.kill(pid, signal.SIGCONT)
    c.loop_stop()
    try:
        c.disconnect()
    except Exception:
        pass
    time.sleep(2)  # 브로커가 밀린 일을 정리할 시간
    if not ok:
        return None, "시간 초과"
    return t["down"] - t["t0"], t.get("rc", "")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repeat", type=int, default=10)
    p.add_argument("--keepalive", type=int, default=7)
    p.add_argument("--timeout", type=float, default=40)
    a = p.parse_args()
    print(f"시작 {time.strftime('%F %T')} · {os.uname().nodename} · 브로커 pid {broker_pid()} · Keep Alive {a.keepalive}", flush=True)
    vals = []
    for r in range(a.repeat):
        dt, why = one(r, a.keepalive, a.timeout)
        if dt is None:
            print(f"  {r + 1}/{a.repeat}: {why}", flush=True)
        else:
            vals.append(dt)
            print(f"  {r + 1}/{a.repeat}: {dt:.2f}초 ({why})", flush=True)
    if vals:
        v = sorted(vals)
        print(f"  [T-NET-08 멈춤] {len(v)}/{a.repeat}회  min {v[0]:.2f} | 중앙 {statistics.median(v):.2f} | max {v[-1]:.2f} 초", flush=True)
    print(f"끝 {time.strftime('%F %T')}", flush=True)


if __name__ == "__main__":
    main()
