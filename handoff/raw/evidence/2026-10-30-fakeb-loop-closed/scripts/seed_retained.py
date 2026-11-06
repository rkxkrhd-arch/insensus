# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# seed_retained.py <backend 경로> <포트> <개수>: 브로커에 남은 retained presence 를 흉내 낸다(공유 1883 에는 95개가 있었다)
import sys
import paho.mqtt.client as mqtt
sys.path.insert(0, sys.argv[1])
from control.presence import OFFLINE, PRESENCE_FMT, _payload  # noqa: E402
port, n = int(sys.argv[2]), int(sys.argv[3])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
c.connect("localhost", port)
c.loop_start()
for i in range(n):
    name = f"ssafy-s{i:06x}"
    c.publish(PRESENCE_FMT.format(name), _payload(name, OFFLINE), qos=1, retain=True).wait_for_publish(3)
c.disconnect()
c.loop_stop()
print(f"seeded {n}")
