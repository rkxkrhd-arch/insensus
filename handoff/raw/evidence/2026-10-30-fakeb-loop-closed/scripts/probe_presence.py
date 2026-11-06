# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# probe_presence.py <backend 경로> <포트> <판 수>
# test_정상_종료하면_offline_이_바로_오고_Will_은_안_간다 와 같은 순서를 N판 돈다. 그 단말에서 온 presence 를
# (SIGTERM 기준 시각, status, retain, sent_at_ms, msg_id 앞 8자) 로 모두 찍는다.
# Will 페이로드는 connect() 전에 만든다(presence.prepare) → sent_at_ms 가 online 보다 이르면 Will 이다.
import json
import queue
import signal
import subprocess
import sys
import threading
import time
import uuid

import paho.mqtt.client as mqtt

backend, port, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
sys.path.insert(0, backend)
from control.presence import PRESENCE_ALL, WILL_DELAY, parse_presence  # noqa: E402

HOST = "localhost"
KEEPALIVE = 7


def observer(events):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"obs-{uuid.uuid4().hex[:8]}", protocol=mqtt.MQTTv5)
    ready = threading.Event()
    c.on_connect = lambda cl, u, f, rc, p: cl.subscribe(PRESENCE_ALL, qos=1)
    c.on_subscribe = lambda *a: ready.set()

    def on_message(cl, u, msg):
        got, _ = parse_presence(msg.topic, msg.payload)
        if got:
            data = json.loads(msg.payload)
            events.put((time.monotonic(), got[0], got[1], msg.retain, data["sent_at_ms"], data["msg_id"][:8]))
    c.on_message = on_message
    c.connect(HOST, port, keepalive=KEEPALIVE)
    c.loop_start()
    assert ready.wait(5)
    return c


bad = 0
for i in range(1, n + 1):
    name = f"ssafy-p{uuid.uuid4().hex[:6]}"
    events = queue.Queue()
    obs = observer(events)
    proc = subprocess.Popen([sys.executable, "-m", "control.presence", "--name", name, "--host", HOST, "--port", str(port),
                             "--keepalive", str(KEEPALIVE)], cwd=backend, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    seen = []
    end = time.monotonic() + 5
    while time.monotonic() < end:  # online 을 기다린다
        try:
            e = events.get(timeout=0.1)
        except queue.Empty:
            continue
        if e[1] == name:
            seen.append(e)
            if e[2] == "online":
                break
    t0 = time.monotonic()
    proc.send_signal(signal.SIGTERM)
    _, err = proc.communicate(timeout=5)
    time.sleep(WILL_DELAY + 1.5)
    while not events.empty():
        e = events.get_nowait()
        if e[1] == name:
            seen.append(e)
    obs.disconnect()
    obs.loop_stop()
    offlines = [e for e in seen if e[2] == "offline"]
    online_ms = next((e[4] for e in seen if e[2] == "online"), None)
    rows = [f"{e[0]-t0:+.3f}s {e[2]} r={int(e[3])} sent_at={'connect 전(Will)' if online_ms and e[4] < online_ms else 'SIGTERM 뒤'} id={e[5]}"
            for e in seen]
    flag = "EXTRA" if len(offlines) != 1 else "ok"
    bad += flag == "EXTRA"
    print(f"{i:3d} {flag} {name} rc={proc.returncode} err={err.strip().splitlines()[-1:]} | " + " ; ".join(rows), flush=True)
    # 남은 retained 를 지운다
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
    c.connect(HOST, port)
    c.loop_start()
    c.publish(f"e111/v1/device/{name}/presence", b"", qos=1, retain=True).wait_for_publish(3)
    c.disconnect()
    c.loop_stop()
print(f"EXTRA {bad}/{n}")
