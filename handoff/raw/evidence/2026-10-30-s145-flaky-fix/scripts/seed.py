# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# seed.py <포트> <개수>: 다른 단말의 retained presence(offline)를 남긴다. 공유 1883 에 쌓여 있던 모양 흉내
import json, sys, time, uuid
import paho.mqtt.client as mqtt
port, n = int(sys.argv[1]), int(sys.argv[2])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
c.connect("127.0.0.1", port)
c.loop_start()
for i in range(n):
    name = f"ssafy-a{i:05x}"
    msg = {"v": 1, "type": "device_presence", "msg_id": uuid.uuid4().hex, "sender": name,
           "sent_at_ms": int(time.time() * 1000), "status": "offline"}
    info = c.publish(f"e111/v1/device/{name}/presence", json.dumps(msg), qos=1, retain=True)
info.wait_for_publish(10)
c.disconnect()
c.loop_stop()
print(f"seeded {n}")
