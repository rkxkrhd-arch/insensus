# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# stray.py <backend 경로> <포트> <초>: 다른 실행의 참여자 자리. 0.2초마다 발화 하나를 보낸다
import json, sys, time, uuid
import paho.mqtt.client as mqtt
sys.path.insert(0, sys.argv[1])
from control.pub import TOPIC_FMT, make_utterance  # noqa: E402
port, secs = int(sys.argv[2]), float(sys.argv[3])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
c.connect("localhost", port)
c.loop_start()
name, i, end = f"ssafy-a{uuid.uuid4().hex[:6]}", 0, time.monotonic() + secs
while time.monotonic() < end:
    i += 1
    c.publish(TOPIC_FMT.format(name), json.dumps(make_utterance(name, "s-other", 1, i, "ko", "출구는 어디에 있나요?")), qos=1)
    time.sleep(0.2)
c.disconnect(); c.loop_stop()
