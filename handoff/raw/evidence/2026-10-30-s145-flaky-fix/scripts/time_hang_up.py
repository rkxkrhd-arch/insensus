# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# time_hang_up.py <backend> <포트> <판 수> [retained 개수]: 멈추지 않은 브로커에서 say_offline → hang_up 걸린 시간
import statistics, sys, threading, time, uuid
import paho.mqtt.client as mqtt
backend, port, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
sys.path.insert(0, backend)
from control.presence import PRESENCE_ALL, announce_online, hang_up, prepare, say_offline  # noqa: E402
took = []
for _ in range(n):
    name = f"ssafy-m{uuid.uuid4().hex[:6]}"
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name, protocol=mqtt.MQTTv5)
    sub = threading.Event()
    c.on_subscribe = lambda *a: sub.set()
    c.connect("127.0.0.1", port, keepalive=7, properties=prepare(c, name))
    c.loop_start()
    c.subscribe(PRESENCE_ALL, qos=1)
    sub.wait(5)
    announce_online(c, name).wait_for_publish(3)
    assert say_offline(c, name)
    t0 = time.perf_counter()
    hang_up(c)
    took.append((time.perf_counter() - t0) * 1000)
    c2 = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)  # retained 지우기
    c2.connect("127.0.0.1", port); c2.loop_start()
    c2.publish(f"e111/v1/device/{name}/presence", b"", qos=1, retain=True).wait_for_publish(3)
    c2.disconnect(); c2.loop_stop()
print(f"hang_up ms: n={n} median={statistics.median(took):.2f} max={max(took):.2f} min={min(took):.2f}")
