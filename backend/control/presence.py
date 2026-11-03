# presence.py: 단말 접속 현황(device_presence)과 Will (S15P31E111-103)
#
# 정본: docs/04-architecture/mqtt-protocol.md §3 토픽, §4.1 공통 필드, §4.3 device_presence, §5 끊김 감지
#       (저장소에서 docs 를 빼는 중이라 `git show ee2224e:docs/04-architecture/mqtt-protocol.md` 로 읽는다)
#       10/26 결정 D-17: 응답이 없으면 10초 이상 기다린 뒤 끊김, 프로그램 종료는 바로.
#
# 한 단말의 흐름 (node.py 가 부르는 순서)
#
#   props = prepare(client, name)              connect() 전에. Will(offline)을 맡기고 CONNECT Properties 를 받는다
#   client.connect(host, port, keepalive=7, properties=props)
#   on_connect 안에서: client.subscribe(PRESENCE_ALL, qos=1) · announce_online(client, name)
#   on_message 안에서: parse_presence(msg.topic, msg.payload) → 루프 사건으로 넘긴다
#   끝낼 때: say_offline(client, name) → hang_up(client)
#
#   정상 종료      offline 을 직접 보낸다 → DISCONNECT(0x00). 브로커는 Will 을 버린다
#                 브로커가 DISCONNECT 를 읽고 닫을 때까지 연결을 열어 둔다(hang_up)
#   강제 종료      프로세스가 죽어 TCP 가 닫힌다 → 브로커가 바로 알고 Will Delay(5초) 뒤 offline
#   멈춤·전원 차단  TCP 는 열린 채 응답만 없다 → Keep Alive×1.5 뒤 끊고, 다시 Will Delay 뒤 offline
#
# Keep Alive 는 이 모듈에 두지 않는다. 부르는 쪽(node.py)이 정한다. Keep Alive 7 (-100 실측: 멈춤 10.7~16.7초, 종료 5.1~6.0초)
# node.py 는 Keep Alive·Will Delay·Session Expiry 를 공통 설정에서 읽는다. 아래 값은 파일이 없을 때 쓴다 (settings.py)
#
# 이 단말만 presence 를 띄워 보기 (backend/ 에서 모듈로 실행한다. sub.py 와 같은 방식)
#   창 1: cd backend && ~/e111/venv-backend/bin/python -m control.presence --name ssafy-01
#   창 2: cd backend && ~/e111/venv-backend/bin/python -m control.presence --name ssafy-02
#   → 창 1에 [ssafy-02] online. 창 2를 Ctrl+C 하면 바로 [ssafy-02] offline,
#     kill -9 로 죽이면 약 5초 뒤 [ssafy-02] offline (Will)

import argparse
import json
import select
import signal
import socket
import sys
import threading
import time
import uuid

import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties

PRESENCE_FMT = "e111/v1/device/{}/presence"  # 끝에 단말 번호. 쓸 때 PRESENCE_FMT.format("ssafy-01")
PRESENCE_ALL = PRESENCE_FMT.format("+")  # 구독 필터. + = 단말 번호 자리 아무거나

WILL_DELAY = 5  # 초. 5초 안에 다시 붙으면 offline 이 안 나간다(헛경보 방지). -100 실측(T-NET-03)
SESSION_EXPIRY = 60  # 초. Will Delay 이상이어야 Will Delay 가 의미 있다 ⚠️ §5
OFFLINE_WAIT = 1.0  # 초. 정상 종료 때 offline 의 PUBACK 을 기다리는 최대 시간 ⚠️ 우리가 정한 값
CLOSE_WAIT = 1.0  # 초. 정상 종료 때 DISCONNECT 뒤 브로커가 연결을 닫기를 기다리는 최대 시간 ⚠️ 우리가 정한 값

ONLINE = "online"
OFFLINE = "offline"

# device_presence 필수 필드와 타입 (§4.1 공통 + §4.3). 모르는 필드는 버리지 않고 무시한다(§4.1)
REQUIRED = {
    "v": int,
    "type": str,
    "msg_id": str,
    "sender": str,
    "sent_at_ms": int,
    "status": str,
}


def presence_message(name, status):
    """§4.1 공통 필드 + §4.3 status 를 채운 dict. status 는 ONLINE 이나 OFFLINE"""
    if status not in (ONLINE, OFFLINE):
        raise ValueError(f"status 는 {ONLINE}·{OFFLINE} 중 하나: {status!r}")
    return {
        "v": 1,
        "type": "device_presence",
        "msg_id": uuid.uuid4().hex,
        "sender": name,
        "sent_at_ms": int(time.time() * 1000),
        "status": status,
    }


def _payload(name, status):
    return json.dumps(presence_message(name, status), ensure_ascii=False)


def prepare(client, name, will_delay=WILL_DELAY, session_expiry=SESSION_EXPIRY):
    """connect() 전에 부른다. Will(offline)을 맡기고 CONNECT 에 실을 Properties 를 돌려준다.

    Will 페이로드는 지금 만들어 두므로 msg_id·sent_at_ms 가 실제 끊긴 때와 다르다.
    받는 쪽은 Will 의 시각을 쓰지 않는다(§4.3).
    paho 는 맡긴 Will 과 connect() 에 준 Properties 를 기억했다가 다시 접속할 때도 그대로 쓴다.
    node.py 는 두 값을 공통 설정에서 읽어 넘긴다 (settings.py, F-12-R13)
    """
    will_props = Properties(PacketTypes.WILLMESSAGE)
    will_props.WillDelayInterval = will_delay
    client.will_set(PRESENCE_FMT.format(name), _payload(name, OFFLINE), qos=1, retain=True,
                    properties=will_props)

    connect_props = Properties(PacketTypes.CONNECT)
    connect_props.SessionExpiryInterval = session_expiry
    return connect_props


def announce_online(client, name):
    """접속할 때마다(on_connect 안에서) 부른다. online 을 retained·QoS 1 로 보낸다.

    retained 라서 늦게 붙은 단말도 구독하자마자 이 값을 받는다(§2 상태는 retained).
    돌려주는 것: paho MQTTMessageInfo
    """
    return client.publish(PRESENCE_FMT.format(name), _payload(name, ONLINE), qos=1, retain=True)


def say_offline(client, name, timeout=OFFLINE_WAIT):
    """정상 종료 때 offline 을 직접 보내고 PUBACK 을 기다린다. 받았으면 True. 부른 뒤 hang_up() 한다.

    기다리는 이유: DISCONNECT(0x00)를 받은 브로커는 Will 을 버린다. offline 이 브로커에 닿기 전에
    끊으면 아무도 offline 을 받지 못한다. 기다림은 timeout 까지만 한다(D-17 "종료는 바로").
    paho 네트워크 스레드(loop_start)가 돌고 있어야 PUBACK 을 받는다. 그 스레드 안(콜백)에서는 부르지 않는다.
    """
    info = client.publish(PRESENCE_FMT.format(name), _payload(name, OFFLINE), qos=1, retain=True)
    if info.rc != mqtt.MQTT_ERR_SUCCESS:
        # 연결이 이미 없다. 브로커도 곧 끊김을 알고 Will(offline)을 대신 보낸다
        return False
    info.wait_for_publish(timeout)
    return info.is_published()


def hang_up(client, timeout=CLOSE_WAIT):
    """정상 종료 때 say_offline 다음에 부른다. DISCONNECT 를 보내고, 브로커가 그것을 읽고 닫은 뒤에 닫는다.

    DISCONNECT 를 쓰자마자 닫으면, 브로커가 그 앞의 PUBACK 에 답해 다음 QoS 1 을 쓰다 Broken pipe 를 만난다.
    그러면 DISCONNECT 를 읽기 전에 끊김으로 처리하고 Will 을 보낸다(S15P31E111-145). 그래서 쓰기 쪽만 닫고,
    브로커가 닫을 때까지 받은 것을 버린다. 기다림은 timeout 까지만 한다(D-17 "종료는 바로").
    """
    client.on_socket_close = lambda client, userdata, sock: _drain(sock, timeout)
    client.disconnect()
    client.loop_stop()  # loop_start 스레드가 DISCONNECT 를 쓰고 _drain 을 마칠 때까지 기다린다


def _drain(sock, timeout):
    # paho 는 DISCONNECT 를 다 쓴 뒤, 소켓을 닫기 직전에 on_socket_close 를 부른다
    try:
        sock.shutdown(socket.SHUT_WR)
        end = time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0 and select.select([sock], [], [], left)[0]:
            if not sock.recv(65536):  # 브로커가 닫았다
                return
    except OSError:
        pass  # 브로커가 먼저 끊었다. 기다릴 것이 없다


def parse_presence(topic, payload):
    """받은 presence 하나를 읽는다. ((단말 번호, status), None) 이나 (None, 버릴 이유) 를 돌려준다.

    순수 로직이다(-44 receive_filter 와 같은 방식). 내 단말 것을 거를지는 부르는 쪽이 정한다.
    토픽 끝 단말 번호와 페이로드 sender 가 다르면 버린다. retained 값은 토픽마다 하나라
    다른 단말 자리에 남은 상태를 믿을 수 없다.
    """
    head, tail = PRESENCE_FMT.split("{}")
    device = topic.removeprefix(head).removesuffix(tail)
    if not device or "/" in device or topic != PRESENCE_FMT.format(device):
        return None, "presence 토픽 아님"

    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "JSON 아님"

    if not isinstance(data, dict):
        return None, "dict 아님"

    if data.get("type") != "device_presence":
        return None, "device_presence 아님"

    for key, typ in REQUIRED.items():
        if key not in data:
            return None, f"{key} 없음"

        # 파이썬에서 bool은 int의 자식이라 isinstance(True, int)가 True다. true/false를 먼저 거른다
        if isinstance(data[key], bool) or not isinstance(data[key], typ):
            return None, f"{key} 타입 틀림"

    if data["v"] != 1:
        return None, "v가 1이 아님"

    if data["status"] not in (ONLINE, OFFLINE):
        return None, f"모르는 status: {data['status'][:20]}"

    if data["sender"] != device:
        return None, "토픽과 sender 다름"

    return (device, data["status"]), None


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)  # 내 단말 번호 = Client ID = sender
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--keepalive", type=int, default=7)  # -100 실측(T-NET-03) 값. node.py 와 같게
    return parser.parse_args(argv)


def err(line):
    print(line, file=sys.stderr, flush=True)


def main():
    """presence 만 하는 단말. 다른 단말의 online·offline 을 표준 출력에 찍는다."""
    args = parse_args()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=args.name, protocol=mqtt.MQTTv5)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            err(f"접속 실패: {reason_code} (다시 시도함)")
            return
        client.subscribe(PRESENCE_ALL, qos=1)  # 재접속 때도 다시 구독되게 여기서 (§8)
        announce_online(client, args.name)
        err(f"접속: {reason_code}")

    def on_message(client, userdata, msg):
        got, problem = parse_presence(msg.topic, msg.payload)
        if problem:
            err(f"버림: {problem}")
        elif got[0] != args.name:
            print(f"[{got[0]}] {got[1]}", flush=True)

    client.on_connect = on_connect
    client.on_message = on_message

    try:
        client.connect(args.host, args.port, keepalive=args.keepalive, properties=prepare(client, args.name))
    except OSError as e:
        raise SystemExit(f"브로커 접속 실패: {e}")

    # Ctrl+C·SIGTERM 은 멈춤 신호로만 받는다. offline 은 아래 메인 스레드에서 보낸다
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    client.loop_start()
    stop.wait()
    acked = say_offline(client, args.name)
    hang_up(client)
    err("끝: offline 보냄" if acked else "끝: offline PUBACK 못 받음")


if __name__ == "__main__":
    main()
