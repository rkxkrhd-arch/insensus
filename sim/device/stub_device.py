#!/usr/bin/env python3
"""stub_device.py — 가상 단말 임시 스텁. MQTT 프로토콜 v1(docs/04-architecture/mqtt-protocol.md, 김상해) 대로 동작한다.
백엔드 mock 이 나오면 이 파일 대신 be/ 컨테이너를 쓴다. 발언권 상태 머신은 흉내만 낸다(진행자 스텁은 요청이 오면 바로 grant).

토픽 (접두어 e111/v1):
    device/{id}/info       device_info      retained      CONNACK 직후
    device/{id}/presence   device_presence  retained+Will  online / offline (Will Delay 3s)
    floor/state            floor_state      retained      진행자만
    floor/cmd/{id}         floor_request / floor_cancel / floor_release   참여자 → 진행자
    utterance/{id}         utterance        (No Local 구독)
연결: MQTTv5, keepalive 6s, Session Expiry 60s, 재접속 1~8s, 모든 QoS 1
환경변수: E111_MQTT_HOST/PORT, E111_DEVICE_ID(없으면 컨테이너 이름 끝 숫자 → sim-NN), E111_ROLE, E111_LANG,
          E111_SAY_EVERY(초, 참여자: 발언권 요청 → grant 받으면 발화 1개 → 반납), E111_SAMPLES(/data/mt_v0.jsonl)
stdin:  say <문장> | request | release | quit
"""
import json, os, re, socket, sys, threading, time, datetime, itertools, uuid, random
import paho.mqtt.client as mqtt
from paho.mqtt.properties import Properties
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.subscribeoptions import SubscribeOptions

HOST = os.environ.get("E111_MQTT_HOST", "127.0.0.1"); PORT = int(os.environ.get("E111_MQTT_PORT", "1883"))
P = "e111/v1"
ROLE = os.environ.get("E111_ROLE", "participant"); LANG = os.environ.get("E111_LANG", "ko")
SAY_EVERY = float(os.environ.get("E111_SAY_EVERY", "0")); SAMPLES = os.environ.get("E111_SAMPLES", "/data/mt_v0.jsonl")
APP_VERSION = "stub-0.1"
host = socket.gethostname(); m = re.search(r"(\d+)$", host)
DEV = os.environ.get("E111_DEVICE_ID") or (f"sim-{int(m.group(1)):02d}" if m else f"sim-{host[:6]}")
T = {"info": f"{P}/device/{DEV}/info", "presence": f"{P}/device/{DEV}/presence", "state": f"{P}/floor/state",
     "cmd": f"{P}/floor/cmd/{DEV}", "utt": f"{P}/utterance/{DEV}"}
log = lambda *a: print(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3], f"[{DEV}/{ROLE[:3]}]", *a, flush=True)
now_ms = lambda: int(time.time() * 1000)
def msg(type_, **k): return json.dumps({"v": 1, "type": type_, "msg_id": uuid.uuid4().hex, "sender": DEV, "sent_at_ms": now_ms(), **k}, ensure_ascii=False)

# ---- 상태 ----
floor = {"epoch": None, "seq": -1, "session_id": None, "speaker": None, "turn": 0, "queue": []}
utt_index = itertools.count(1)
# 진행자 스텁 전용
mod = {"epoch": uuid.uuid4().hex[:8], "seq": 0, "session_id": None, "speaker": None, "turn": 0, "queue": []}

def load_samples():
    try:
        rows = [json.loads(l) for l in open(SAMPLES, encoding="utf-8") if l.strip() and not l.startswith("#")]
        return [r["src"] for r in rows if r.get("src_lang") == LANG] or [r["src"] for r in rows]
    except Exception as e:
        log("샘플 없음:", e); return ["테스트 발화입니다.", "This is a test utterance."]
SAMPLES_TXT = load_samples()

# ---- MQTT ----
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=DEV, protocol=mqtt.MQTTv5)
will_props = Properties(PacketTypes.WILLMESSAGE); will_props.WillDelayInterval = 3
c.will_set(T["presence"], msg("device_presence", status="offline"), qos=1, retain=True, properties=will_props)
conn_props = Properties(PacketTypes.CONNECT); conn_props.SessionExpiryInterval = 60

@c.connect_callback()
def on_connect(client, userdata, flags, rc, props=None):
    log(f"connected rc={rc} {HOST}:{PORT} lang={LANG}")
    nolocal = SubscribeOptions(qos=1, noLocal=True)
    client.subscribe([(f"{P}/floor/state", SubscribeOptions(qos=1)), (f"{P}/utterance/+", nolocal), (f"{P}/device/+/presence", SubscribeOptions(qos=1))])
    if ROLE == "moderator":
        client.subscribe([(f"{P}/floor/cmd/+", SubscribeOptions(qos=1)), (f"{P}/device/+/info", SubscribeOptions(qos=1))])
    client.publish(T["info"], msg("device_info", role=ROLE, lang=LANG, app_version=APP_VERSION), qos=1, retain=True)
    client.publish(T["presence"], msg("device_presence", status="online"), qos=1, retain=True)
    if ROLE == "moderator": mod_publish("session_start" if mod["session_id"] is None else "resync", session_start=True)

def mod_publish(kind, device=None, reason=None, session_start=False):
    if session_start and mod["session_id"] is None: mod["session_id"] = f"s-{mod['epoch']}-1"
    mod["seq"] += 1
    c.publish(T["state"], msg("floor_state", epoch=mod["epoch"], seq=mod["seq"], session_id=mod["session_id"], speaker=mod["speaker"],
                              turn=mod["turn"], queue=mod["queue"], change={"kind": kind, "device": device, "reason": reason}), qos=1, retain=True)

def on_floor_state(j):
    if j["epoch"] != floor["epoch"]: floor["epoch"] = j["epoch"]; floor["seq"] = -1
    elif j["seq"] <= floor["seq"]: return
    floor.update(seq=j["seq"], session_id=j["session_id"], speaker=j["speaker"], turn=j["turn"], queue=j["queue"])
    ch = j.get("change", {})
    log(f"floor_state seq={j['seq']} speaker={j['speaker']} turn={j['turn']} queue={j['queue']} change={ch.get('kind')}/{ch.get('reason')}")
    if j["speaker"] == DEV and ch.get("kind") == "grant": threading.Thread(target=speak_once, daemon=True).start()

def on_cmd(j):   # 진행자 스텁: 요청 오면 아무도 안 말할 때 바로 grant, 반납 오면 비우고 다음 대기자 grant
    s = j["sender"]; t = j["type"]
    if mod["session_id"] is None: log("세션 없음, 명령 무시", t, s); return
    if t == "floor_request":
        if s not in mod["queue"] and mod["speaker"] != s: mod["queue"].append(s); mod_publish("request", s)
        if mod["speaker"] is None and mod["queue"]:
            nxt = mod["queue"].pop(0); mod["speaker"] = nxt; mod["turn"] += 1; mod_publish("grant", nxt)
    elif t == "floor_cancel":
        if s in mod["queue"]: mod["queue"].remove(s); mod_publish("cancel", s)
        else: mod_publish("resync")
    elif t == "floor_release":
        if mod["speaker"] == s and j.get("turn") == mod["turn"]:
            mod["speaker"] = None; mod_publish("release", s, j.get("reason", "self"))
            if mod["queue"]:
                nxt = mod["queue"].pop(0); mod["speaker"] = nxt; mod["turn"] += 1; mod_publish("grant", nxt)
        else: mod_publish("resync")

@c.message_callback()
def on_message(client, userdata, m_):
    try: j = json.loads(m_.payload.decode("utf-8", "replace"))
    except json.JSONDecodeError: log("JSON 아님", m_.topic); return
    if j.get("v") != 1 or "type" not in j or "sender" not in j: log("필수 필드 없음, 버림", m_.topic); return
    t = m_.topic
    if t == T["state"]: on_floor_state(j)
    elif t.startswith(f"{P}/floor/cmd/") and ROLE == "moderator": on_cmd(j)
    elif t.startswith(f"{P}/utterance/"):
        if j["sender"] == DEV: return                                      # F-05 자기 발화 (No Local 이 있어도 검사)
        if j.get("session_id") != floor["session_id"]: log("다른 세션 발화 버림", j.get("session_id")); return
        log(f"← utterance {j['sender']} turn={j['turn']} idx={j['index']} [{j['lang']}] {j['text'][:80]}")
    elif t.endswith("/presence"):
        if j["sender"] != DEV: log(f"presence {j['sender']} {j['status']}")
    elif t.endswith("/info"):
        log(f"info {j['sender']} role={j.get('role')} lang={j.get('lang')} v={j.get('app_version')}")

@c.disconnect_callback()
def on_disconnect(client, userdata, flags, rc, props=None):
    log(f"disconnected rc={rc} → 마이크 닫음, 재접속 시도")

# ---- 참여자 동작 ----
def request(): c.publish(T["cmd"], msg("floor_request"), qos=1); log("→ floor_request")
def release(reason="self"): c.publish(T["cmd"], msg("floor_release", turn=floor["turn"], reason=reason), qos=1); log("→ floor_release")
def say(text):
    if floor["speaker"] != DEV: log("발언권 없음, 발화 안 보냄 (F-04-R4)"); return
    c.publish(T["utt"], msg("utterance", session_id=floor["session_id"], turn=floor["turn"], index=next(utt_index), lang=LANG, text=text[:500]), qos=1)
    log(f"→ utterance turn={floor['turn']} {text[:60]}")
def speak_once():
    time.sleep(random.uniform(0.3, 1.0)); say(random.choice(SAMPLES_TXT)); time.sleep(0.5); release("self")

def stdin_loop():
    for line in sys.stdin:
        line = line.strip()
        if line.startswith("say "): say(line[4:])
        elif line == "request": request()
        elif line == "release": release()
        elif line == "quit":
            c.publish(T["presence"], msg("device_presence", status="offline"), qos=1, retain=True); time.sleep(0.2); c.disconnect(); os._exit(0)
def auto_loop():
    while True:
        time.sleep(SAY_EVERY + random.uniform(0, 2))
        if floor["session_id"] and floor["speaker"] is None and DEV not in floor["queue"]: request()

c.reconnect_delay_set(1, 8)
c.connect(HOST, PORT, keepalive=6, clean_start=True, properties=conn_props)
threading.Thread(target=stdin_loop, daemon=True).start()
if SAY_EVERY > 0 and ROLE == "participant": threading.Thread(target=auto_loop, daemon=True).start()
try:
    c.loop_forever(retry_first_connection=True)
except KeyboardInterrupt:
    c.publish(T["presence"], msg("device_presence", status="offline"), qos=1, retain=True); c.disconnect()
