# pub.py: 발화 원문 하나를 utterance 메시지로 만들어 한 번 보내고 끝난다 (-20, 보내는 쪽)
#
# 돌려 보기 (backend/ 에서 모듈로 실행한다. sub.py 와 같은 방식)
#   창 1: cd backend && ~/e111/venv-backend/bin/python -m control.sub --name ssafy-02
#   창 2: cd backend && ~/e111/venv-backend/bin/python -m control.pub --name ssafy-01 --text "출구는 어디에 있나요?"
#   → 창 1에 [ssafy-01] 출구는 어디에 있나요?
#
# 보내기는 paho 공식 도우미 publish.single을 쓴다 (README "Publish → Single", examples/publish_single.py).
# 접속 → 보내기 → (QoS 1이면 브로커의 PUBACK을 받은 뒤) 끊기를 한 번에 해 준다.
# 공식 예제의 기본값은 MQTT 3.1.1, Keep Alive 60이라 우리 Pi 브로커(max_keepalive 10)에서
# identifier rejected로 막힌다. 그래서 protocol, keepalive, client_id를 우리 값으로 넘긴다.
#
# ⚠️ sub.py와 같은 --name 으로 돌리면 브로커가 먼저 붙어 있던 쪽(sub.py)을 끊는다(같은 Client ID).

import argparse
import json
import time
import uuid

import paho.mqtt.client as mqtt
import paho.mqtt.publish as publish
from paho.mqtt import MQTTException  # client 모듈이 아니라 paho.mqtt 패키지에 있다

TOPIC_FMT = "e111/v1/utterance/{}"  # 끝에 보내는 단말 번호. 쓸 때 TOPIC_FMT.format("ssafy-01")
PORT = 1883
KEEPALIVE = 6  # 10 이하여야 Pi 브로커(max_keepalive 10)에서 안 막힌다


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--name", required=True)  # 내 단말 번호 = Client ID = sender
    parser.add_argument("--text", required=True)
    parser.add_argument("--lang", default="ko")
    parser.add_argument("--session", default="s-test-1")
    parser.add_argument("--turn", type=int, default=1)  # type=int가 없으면 "1"(글자)로 들어온다
    parser.add_argument("--index", type=int, default=1)
    return parser.parse_args()


def make_utterance(sender, session_id, turn, index, lang, text, voice=None):
    """mqtt-protocol §4.1 공통 필드 + §4.6 utterance 필드 10개를 채운 dict.

    voice: 말한 사람이 고른 합성 목소리 ("female" / "male", control/settings.py VOICES). 듣는 단말이 이 목소리로
           낸다. None 이면 칸을 만들지 않는다 - §4.6 의 10개 그대로라 옛 단말과 똑같은 메시지다.
    """
    msg = {
        "v": 1,
        "type": "utterance",
        "msg_id": uuid.uuid4().hex,  # 겹치지 않는 16진 32글자
        "sender": sender,
        "sent_at_ms": int(time.time() * 1000),  # 지금 시각(밀리초). Java의 System.currentTimeMillis()
        "session_id": session_id,
        "turn": turn,
        "index": index,
        "lang": lang,
        "text": text,
    }
    if voice is not None:
        msg["voice"] = voice
    return msg


def main():
    args = parse_args()
    msg = make_utterance(args.name, args.session, args.turn, args.index, args.lang, args.text)
    payload = json.dumps(msg, ensure_ascii=False)  # ensure_ascii=False: 한글을 \uXXXX로 바꾸지 않는다

    try:
        publish.single(
            TOPIC_FMT.format(args.name),
            payload,
            qos=1,  # 발화는 QoS 1, retained 아님(사건이지 상태가 아님) — mqtt-protocol §2
            hostname=args.host,
            port=PORT,
            client_id=args.name,
            keepalive=KEEPALIVE,
            protocol=mqtt.MQTTv5,
        )
    except (OSError, MQTTException) as e:
        # OSError: 브로커에 아예 닿지 않음(주소 틀림, 브로커 꺼짐)
        # MQTTException: 닿았지만 브로커가 접속을 거절함
        raise SystemExit(f"못 보냄: {e}")

    print(f"보냄: {payload}")


if __name__ == "__main__":
    main()
