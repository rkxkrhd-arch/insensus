# sub.py: utterance 토픽을 구독해서 받은 발화 원문을 찍는다 (-20, 받는 쪽)
#
# 돌려 보기
#   창 1: ~/e111/venv-backend/bin/python backend/control/sub.py --name ssafy-02
#   창 2: ~/e111/venv-backend/bin/python backend/control/pub.py --name ssafy-01 --text "출구는 어디에 있나요?"
#   → 창 1에 [ssafy-01] 출구는 어디에 있나요?
#
# 깨진 JSON이나 우리 utterance 모양이 아닌 메시지는 "버림: 이유"를 찍고 넘어간다(죽지 않는다).
# 흐름은 paho 공식 README "Subscriber example"과 같다: 콜백 등록 → connect → loop_forever.
# 공식 예제 기본값(MQTT 3.1.1, Keep Alive 60)은 Pi 브로커(max_keepalive 10)에서 막히므로 MQTTv5, Keep Alive 6을 쓴다.

import argparse
import json

import paho.mqtt.client as mqtt
from paho.mqtt.subscribeoptions import SubscribeOptions

TOPIC = "e111/v1/utterance/+"  # + = 보낸 단말 번호 자리 아무거나
PORT = 1883
KEEPALIVE = 6  # 10 이하여야 Pi 브로커(max_keepalive 10)에서 안 막힌다
MAX_TEXT = 500  # 발화 원문 최대 글자 수. ⚠️ 잠정값 (mqtt-protocol §4.6)

# utterance 필수 필드와 타입 (mqtt-protocol §4.1 공통 + §4.6). 모르는 필드는 버리지 않고 무시한다(§4.1)
REQUIRED = {
    "v": int,
    "type": str,
    "msg_id": str,
    "sender": str,
    "sent_at_ms": int,
    "session_id": str,
    "turn": int,
    "index": int,
    "lang": str,
    "text": str,
}


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--name", required=True)  # 내 단말 번호 = Client ID
    return parser.parse_args()


def on_connect(client, userdata, flags, reason_code, properties):
    # 실패했으면 구독하지 않는다. loop_forever()가 다시 접속하고, 성공하면 여기가 다시 불린다.
    # 구독을 여기서 하는 이유: 재접속할 때마다 다시 구독되게 하려고 (mqtt-protocol §8)
    if reason_code.is_failure:
        print(f"접속 실패: {reason_code} (다시 시도함)")
        return
    print(f"접속: {reason_code}")
    client.subscribe(TOPIC, options=SubscribeOptions(qos=1, noLocal=True))


def on_subscribe(client, userdata, mid, reason_code_list, properties):
    # 토픽 하나만 구독했으니 결과도 하나
    if reason_code_list[0].is_failure:
        print(f"구독 거절: {reason_code_list[0]}")
    else:
        print(f"구독: {TOPIC} (QoS {reason_code_list[0].value})")


def check_utterance(data):
    """수신 검증 1번 "스키마가 맞나"(mqtt-protocol §6). 문제가 있으면 이유를, 없으면 None을 돌려준다."""
    if not isinstance(data, dict):
        return "dict 아님"

    if data.get("type") != "utterance":
        return "utterance 아님"

    for key, typ in REQUIRED.items():
        if key not in data:
            return f"{key} 없음"

        # 파이썬에서 bool은 int의 자식이라 isinstance(True, int)가 True다. true/false를 먼저 거른다
        if isinstance(data[key], bool):
            return f"{key} 타입 틀림"

        if not isinstance(data[key], typ):
            return f"{key} 타입 틀림"

    # 여기부터는 필드가 있고 타입이 맞다는 게 보장되므로 data["키"]로 바로 꺼낸다
    if data["v"] != 1:
        return "v가 1이 아님"

    if not data["text"].strip():
        return "text 빔"

    for key in ("turn", "index"):
        if data[key] < 1:
            return f"{key} 값이 1보다 작음"

    if len(data["text"]) > MAX_TEXT:
        return "text가 너무 김"

    return None


def on_message(client, userdata, msg):
    try:
        raw = msg.payload.decode("utf-8")
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        # 못 읽는 바이트는 �로 바꿔서라도 보여 준다. 앞 80글자만
        print(f"JSON 아님: {msg.payload.decode('utf-8', errors='replace')[:80]}")
        return

    reason = check_utterance(data)
    if reason:
        print(f"버림: {reason}")
        return

    print(f"[{data['sender']}] {data['text']}")


def main():
    args = parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=args.name, protocol=mqtt.MQTTv5)
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message

    # 브로커에 아예 못 닿으면(꺼짐, 주소 틀림) 여기서 OSError가 난다. on_connect는 불리지도 않는다.
    # 닿았는데 브로커가 거절하는 경우는 on_connect의 reason_code로 따로 본다.
    try:
        client.connect(args.host, PORT, keepalive=KEEPALIVE)
    except OSError as e:
        raise SystemExit(f"시스템 접속 실패: {e}")

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("끝")
        client.disconnect()


if __name__ == "__main__":
    main()
