# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# noise.py <포트> <초>: 다른 단말 presence 를 계속 흘린다(retained 아님, QoS 0). 붐비는 브로커 흉내
import json, sys, time, uuid
import paho.mqtt.client as mqtt
port, secs = int(sys.argv[1]), float(sys.argv[2])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
c.connect("localhost", port)
c.loop_start()
end, i = time.monotonic() + secs, 0
while time.monotonic() < end:
    name = f"ssafy-n{i % 50:06x}"
    msg = {"v": 1, "type": "device_presence", "msg_id": uuid.uuid4().hex, "sender": name,
           "sent_at_ms": int(time.time() * 1000), "status": "online"}
    c.publish(f"e111/v1/device/{name}/presence", json.dumps(msg), qos=0)
    i += 1
    time.sleep(0.002)
c.disconnect()
c.loop_stop()
print(f"noise sent {i}")
