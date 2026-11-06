#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""MQTT ↔ gemma-translator 연동 시험 (E111). 토픽은 e111/bench/* 만 쓴다.

  serve  청취 단말 역할. 모델을 한 번 올려 두고 e111/bench/utt/+ 를 받는다.
         내 발화는 거르고(F-05), 언어가 같으면 번역 없이 넘기고, 다르면 번역해서
         e111/bench/mt/{나} 로 결과를 보낸다.
  say    발언 단말 역할. 한 줄 칠 때마다 발화로 보내고, 번역 결과가 돌아오면
         보낸 순간부터 받은 순간까지(무선 + 번역) 시간을 같은 시계로 잰다.

  serve는 gemma-translator venv로, paho는 venv-backend 것을 빌려 쓴다:
    cd ~/e111/gemma-translator
    PYTHONPATH=~/e111/venv-backend/lib/python3.13/site-packages HF_HUB_OFFLINE=1 \
      venv/bin/python ~/e111/bench/mt_bridge.py serve --lang en
  say는 venv-backend만 있으면 된다:
    ~/e111/venv-backend/bin/python ~/e111/bench/mt_bridge.py say --lang ko
"""
import argparse
import json
import os
import queue
import socket
import sys
import threading
import time
import uuid

import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties

KEEPALIVE = 6
LANG_NAME = {"ko": "Korean", "en": "English"}
ME = socket.gethostname()  # --name으로 바꿀 수 있다


def new_client(role):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                    client_id=f"bench-{role}-{ME}-{os.getpid()}", protocol=mqtt.MQTTv5)
    return c


def connect(c, host):
    props = Properties(PacketTypes.CONNECT)
    props.SessionExpiryInterval = 60
    c.connect(host, 1883, keepalive=KEEPALIVE, clean_start=True, properties=props)


class Translator:
    """mt_smoke.py와 같은 호출. 모델은 한 번만 올린다."""

    def __init__(self, fake):
        self.fake = fake
        if fake:
            return
        import litert_lm
        self.lm = litert_lm
        model = os.path.join(os.environ.get("LITERT_LM_DIR", os.path.expanduser("~/.litert-lm")),
                             "models", "gemma4-e2b", "model.litertlm")
        t0 = time.perf_counter()
        self.engine = litert_lm.Engine(model, backend=litert_lm.Backend.CPU())
        print(f"모델 로딩 {time.perf_counter() - t0:.1f}초", flush=True)

    def __call__(self, text, src, dst):
        if self.fake:
            time.sleep(0.2)
            return f"[fake {src}->{dst}] {text}", 0
        system = f"Translate {LANG_NAME[src]} to {LANG_NAME[dst]}. Output only the translation."
        sampler = self.lm.SamplerConfig(top_k=1, seed=0)
        out, first = [], None
        t0 = time.perf_counter()
        with self.engine.create_conversation(
                messages=[self.lm.Message.system(system)], sampler_config=sampler) as conv:
            for chunk in conv.send_message_async(text):
                for item in chunk.get("content", []):
                    if item.get("type") == "text" and item.get("text"):
                        first = first or time.perf_counter()
                        out.append(item["text"])
        ttft = round(1000 * (first - t0)) if first else None
        return "".join(out).strip(), ttft


def serve(a):
    mt = Translator(a.fake)
    jobs = queue.Queue()

    def on_connect(c, u, flags, rc, props):
        c.subscribe("e111/bench/utt/+", qos=1)
        print(f"[{ME}] 대기 중: 내 언어 {a.lang}, 브로커 {a.host}", flush=True)

    def on_message(c, u, m):
        # paho 네트워크 스레드에서는 꺼내기만 하고, 번역은 메인 스레드에서 한다
        jobs.put((time.perf_counter(), m.payload))

    c = new_client("mt")
    c.on_connect, c.on_message = on_connect, on_message
    connect(c, a.host)
    c.loop_start()
    try:
        while True:
            t_in, raw = jobs.get()
            try:
                u = json.loads(raw)
            except ValueError:
                print("  스키마 아님, 버림", flush=True)
                continue
            if u.get("sender") == ME:
                continue                                  # 내 발화는 재생하지 않는다
            if u["lang"] == a.lang:
                out, ttft = u["text"], 0                  # 같은 언어면 번역 없이
            else:
                out, ttft = mt(u["text"], u["lang"], a.lang)
            mt_ms = round(1000 * (time.perf_counter() - t_in))
            print(f"  {u['sender']} ({u['lang']}) {u['text']}\n"
                  f"   -> ({a.lang}) {out}   첫 토큰 {ttft}ms, 번역 {mt_ms}ms", flush=True)
            c.publish(f"e111/bench/mt/{ME}", json.dumps(
                {"id": u["id"], "by": ME, "lang": a.lang, "text": out,
                 "ttft_ms": ttft, "mt_ms": mt_ms}, ensure_ascii=False), qos=1)
    except KeyboardInterrupt:
        pass
    c.disconnect()
    c.loop_stop()


def say(a):
    pending, ready = {}, threading.Event()

    def on_connect(c, u, flags, rc, props):
        c.subscribe("e111/bench/mt/+", qos=1)

    def on_subscribe(c, u, mid, rcs, props):
        ready.set()

    def on_message(c, u, m):
        r = json.loads(m.payload)
        t0 = pending.get(r["id"])
        if t0 is None:
            return
        e2e = round(1000 * (time.perf_counter() - t0))
        print(f"   <- {r['by']} ({r['lang']}) {r['text']}\n"
              f"      전체 {e2e}ms = 번역 {r['mt_ms']}ms + 무선·대기 {e2e - r['mt_ms']}ms",
              flush=True)

    c = new_client("say")
    c.on_connect, c.on_subscribe, c.on_message = on_connect, on_subscribe, on_message
    connect(c, a.host)
    c.loop_start()
    ready.wait(5)
    print(f"[{ME}] {a.lang}로 한 줄씩 치면 보낸다. 끝내려면 Ctrl+D", flush=True)
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        mid = uuid.uuid4().hex[:8]
        pending[mid] = time.perf_counter()
        c.publish(f"e111/bench/utt/{ME}", json.dumps(
            {"id": mid, "sender": ME, "lang": a.lang, "text": text}, ensure_ascii=False), qos=1)
    time.sleep(a.wait)
    c.disconnect()
    c.loop_stop()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["serve", "say"])
    p.add_argument("--host", default="192.168.30.58")
    p.add_argument("--lang", choices=sorted(LANG_NAME), required=True)
    p.add_argument("--fake", action="store_true", help="모델 없이 MQTT만 시험")
    p.add_argument("--wait", type=float, default=15, help="say: 입력이 끝난 뒤 결과를 기다릴 초")
    p.add_argument("--name", help="단말 이름(기본: 호스트 이름)")
    a = p.parse_args()
    global ME
    ME = a.name or ME
    {"serve": serve, "say": say}[a.cmd](a)


if __name__ == "__main__":
    main()
