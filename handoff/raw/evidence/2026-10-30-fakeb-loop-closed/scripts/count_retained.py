# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# count_retained.py <포트>: 남은 retained presence 를 단말 이름 앞 7자·status 로 센다
import collections, json, sys, time, uuid
import paho.mqtt.client as mqtt
rows = []
def on_message(c, u, m):
    if m.retain and m.payload:
        rows.append((m.topic.split("/")[3][:7], json.loads(m.payload)["status"]))
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"count-{uuid.uuid4().hex[:6]}", protocol=mqtt.MQTTv5)
c.on_connect = lambda cl, u, f, rc, p: cl.subscribe("e111/v1/device/+/presence", qos=1)
c.on_message = on_message
c.connect("localhost", int(sys.argv[1])); c.loop_start(); time.sleep(1.5); c.disconnect(); c.loop_stop()
print(dict(collections.Counter(rows)) or "없음")
