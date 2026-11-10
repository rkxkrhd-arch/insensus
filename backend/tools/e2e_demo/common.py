# common.py: speaker · listener 가 함께 쓰는 것. 이 도구만 쓰는 토픽, 로그, MQTT 접속, interp 경로
#
# 이 도구만 쓰는 토픽은 e111/demo/ 아래에 둔다. 계약(e111/v1/)이 아니고 단말 프로그램은 구독하지 않는다.
#   ping  e111/demo/e2e/ping/<말하는 단말>  {"seq"}                       왕복 시간(RTT)과 두 단말 시계 차를 잰다
#   ack   e111/demo/e2e/ack/<듣는 단말>     {"kind", "seq"|"msg_id", "utt", "wall_ms"}
#         kind  pong  ping 을 받음       recv  발화를 받음 (RTT 로 publish → 받음을 교차 확인)
#               done  소리를 다 냄. 말하는 쪽은 이것을 받고 다음 문장을 넣는다 (앞 발화를 기다린 시간이 섞이지 않게)
#
# ping · pong · recv 는 QoS 0 이다. QoS 1 이면 브로커가 보낸 쪽에 PUBACK 을 보내고, 그 PUBACK 의 TCP ACK 가
# 늦게 오는 동안(지연 ACK) 브로커가 다음 작은 패킷(pong)을 붙잡는다(Nagle). 노트북 mosquitto 에서 왕복이 0.7ms → 43ms 가 됐다
# (10/29). mosquitto 기본값이 set_tcp_nodelay false 이고 팀 설정(infra/scripts/mosquitto/e111.conf)도 그대로다.
# 발화(utterance)는 계약대로 QoS 1 이라 recv 의 RTT 에는 이 붙잡힘이 섞일 수 있다. 시계 확인은 ping 으로 한다.

import json
import os
import sys
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

from contract.eventlog import EventLog
from control.settings import KEEPALIVE

PING_FMT = "e111/demo/e2e/ping/{}"
ACK_FMT = "e111/demo/e2e/ack/{}"
PING_ALL = PING_FMT.format("+")
ACK_ALL = ACK_FMT.format("+")

# 계약 Stage 표에 없는 이 도구의 줄. 계약(contract/eventlog.py)을 고치지 않으려고 여기서 더한다
DEMO_STAGES = ("e2e_start", "e2e_ping", "e2e_ack")


class DemoLog(EventLog):
    """EventLog 에 DEMO_STAGES 줄을 더한다. 줄 모양은 EventLog 와 같다 (test_e2e_report.py 가 본다)."""

    def _stage_name(self, stage):
        return stage if stage in DEMO_STAGES else super()._stage_name(stage)


def open_log(out_dir, name):
    """<out>/<단말>.jsonl 에 이어 쓴다. 실행마다 session_id 가 달라서 한 파일에 여러 번 쌓아도 된다.

    원문을 남긴다. 이 도구는 대본 문장으로 돌리고, 표에 정답·STT·번역을 나란히 보여 주는 것이 일이다.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    return DemoLog(name, open(out / f"{name}.jsonl", "a", encoding="utf-8"), keep_text=True)


def use_interp():
    """interp(ai/src)를 import 경로에 넣는다. E2E_AI_SRC 가 있으면 그것, 없으면 이 저장소의 ai/src."""
    src = os.environ.get("E2E_AI_SRC") or str(Path(__file__).resolve().parents[3] / "ai" / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


def settings(config, *parts, profile=None):
    """parts(예: "mt", "tts")마다 엔진 이름과 그 엔진 설정, 엔진 밖의 threads 를 설정 경로 이름 그대로 (프로필을 합친 뒤).
    model_dir·model_path·vad_model 은 링크를 푼 실제 자리로 바꾼다. e2e_start 줄에 남겨 어느 설정·모델로 쟀는지 로그만 보고 가른다.
    (S15P31E111-157: !68 이 pi.yaml 을 quickmt·TTS 스레드 2·반복 5 로 바꿨다. 단말의 ai/models 는 다른 폴더로 가는 링크다)"""
    out = {"profile": profile or os.environ.get("INTERP_PROFILE")}
    for part in parts:
        name = config.get(f"{part}.engine")
        conf = dict(config.get(f"{part}.{name}") or {})
        for key in ("model_dir", "model_path", "vad_model"):
            if conf.get(key) is not None:
                conf[key] = str(config.path(f"{part}.{name}.{key}").resolve())
        out[f"{part}.engine"] = name
        if config.get(f"{part}.threads") is not None:
            out[f"{part}.threads"] = config.get(f"{part}.threads")
        out[f"{part}.{name}"] = conf
    return out


def err(line):
    print(line, file=sys.stderr, flush=True)


def ntp_synced():
    """timedatectl 의 NTPSynchronized. 못 읽으면 None (노트북 WSL 등)."""
    import subprocess

    try:
        out = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                             capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return {"yes": True, "no": False}.get(out.stdout.strip())


def client_id(name):
    """이 도구의 Client ID. 계약은 Client ID = 단말 번호지만 그 번호로 붙으면 같은 단말에서 도는 단말 프로그램(node.py)이
    브로커에서 끊긴다(같은 Client ID, control/pub.py ⚠️). 그래서 뒤에 -e2e 를 붙인다. sender·토픽은 단말 번호 그대로다."""
    return f"{name}-e2e"


def connect(name, host, port, topics, on_message):
    """MQTT v5 로 붙고 topics 를 QoS 1 로 구독한다. 구독이 끝날 때까지 기다린다. 다시 붙으면 다시 구독한다."""
    ready = threading.Event()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id(name), protocol=mqtt.MQTTv5)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            err(f"접속 실패: {reason_code} (다시 시도함)")
            return
        client.subscribe([(t, 1) for t in topics])

    def on_subscribe(client, userdata, mid, reason_code_list, properties):
        err(f"구독: {', '.join(topics)}")
        ready.set()

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.reconnect_delay_set(1, 8)
    try:
        client.connect(host, port, keepalive=KEEPALIVE)
    except OSError as e:
        raise SystemExit(f"브로커 접속 실패 {host}:{port}: {e}")
    client.loop_start()
    if not ready.wait(10):
        raise SystemExit(f"구독을 10초 안에 못 마침 {host}:{port}")
    return client
