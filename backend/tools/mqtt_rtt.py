# mqtt_rtt.py: MQTT 왕복 시간(RTT)을 잰다. 단말 → 브로커 → 같은 단말 한 바퀴 (S15P31E111-155)
#
# 같은 명령으로 SSAFY_202(진행자 Pi 주소)와 핫스팟(10.42.0.1) 위에서 재서 두 값을 나란히 놓는다.
# 연결 하나가 자기 토픽을 구독하고 같은 토픽에 보낸다. 왕복 = 받은 시각 - 보낸 시각. 이 단말 시계 하나로 잰다.
# 토픽은 e111/demo/rtt/<이름> 이다. 계약 토픽(e111/v1/)이 아니라서 단말 프로그램은 이것을 구독하지 않는다.
#
# QoS 0 과 1 을 따로 잰다. 발화는 계약대로 QoS 1 이다. QoS 1 은 PUBACK 의 지연 ACK 때문에 브로커가 다음 작은 패킷을
# 붙잡을 수 있다(Nagle, tools/e2e_demo/common.py 머리말). 그래서 두 값을 같이 적는다.
#
# 돌려 보기 (backend/ 에서)
#   ~/e111/venv-backend/bin/python -m tools.mqtt_rtt --host 10.42.0.1 --out rtt.json
#   → QoS 마다 한 줄: 보냄·받음·잃음, min·p50·p95·max ms. --out 이 있으면 같은 값을 JSON 으로
#   접속을 못 하면 종료 코드 1 이고, --out 에 {"error": …} 를 쓴다

import argparse
import json
import os
import socket
import statistics
import sys
import threading
import time

import paho.mqtt.client as mqtt

from control.settings import KEEPALIVE

TOPIC_FMT = "e111/demo/rtt/{}"
CONNECT_WAIT = 10  # 초. 접속·구독 확인을 이만큼 기다린다
GRACE = 2.0  # 초. 마지막으로 보낸 뒤 늦게 오는 것을 이만큼 더 받는다


def summarize(qos, sent, rtts_ms, dup=0):
    """한 QoS 의 결과 dict. sent 는 보낸 수, rtts_ms 는 받은 것의 왕복(ms) 목록."""
    got = sorted(rtts_ms)
    out = {"qos": qos, "sent": sent, "received": len(got), "lost": sent - len(got), "dup": dup}
    if got:
        q = statistics.quantiles(got, n=100, method="inclusive") if len(got) > 1 else [got[0]] * 99
        out.update(min=round(got[0], 2), p50=round(q[49], 2), p95=round(q[94], 2), max=round(got[-1], 2))
    return out


def line(host, r):
    """사람이 읽는 한 줄. 예: QoS 1 → 10.42.0.1: 보냄 200 받음 200 잃음 0 | ms min 4.1 p50 9.8 p95 15.0 max 21.3"""
    head = f"QoS {r['qos']} → {host}: 보냄 {r['sent']} 받음 {r['received']} 잃음 {r['lost']}"
    if r["dup"]:
        head += f" 중복 {r['dup']}"
    if "p50" not in r:
        return head
    return f"{head} | ms min {r['min']} p50 {r['p50']} p95 {r['p95']} max {r['max']}"


class Rtt:
    """연결 하나. 보낸 시각을 (회차, seq) 로 들고 있다가 같은 것이 돌아오면 왕복을 적는다."""

    def __init__(self, host, port, name):
        self.host, self.port = host, port
        self.topic = TOPIC_FMT.format(name)
        self.answered = threading.Event()  # SUBACK 이 왔다 (허락이든 거절이든)
        self.refused = None  # 구독이 거절되면 그 이유
        self.lock = threading.Lock()  # paho 네트워크 스레드와 나눠 쓰는 회차·sent·rtts
        self.run_no, self.sent, self.rtts, self.dup = 0, {}, [], 0
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"rtt-{name}-{os.getpid()}",
                                  protocol=mqtt.MQTTv5)
        self.client.on_connect = self._on_connect
        self.client.on_subscribe = self._on_subscribe
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            client.subscribe(self.topic, qos=1)  # QoS 1 로 보낸 것이 QoS 1 로 오게

    def _on_subscribe(self, client, userdata, mid, reason_codes, properties):
        # 거절도 SUBACK 으로 온다(이유 코드 0x80 이상, 예: 0x87 Not authorized). 그때는 메시지가 안 오므로 재지 않는다.
        # mosquitto 2.0.18 은 ACL 로 막아도 허락으로 답하고 배달만 거른다(11/10 확인) → 그때는 전부 '잃음' 으로 찍힌다
        bad = [str(rc) for rc in reason_codes if rc.is_failure]
        if bad:
            self.refused = f"구독 거절 {self.topic}: {', '.join(bad)}"
        self.answered.set()

    def _on_message(self, client, userdata, msg):
        now = time.perf_counter_ns()
        body = json.loads(msg.payload)
        with self.lock:
            if body["run"] != self.run_no:
                return  # 앞 회차(예: QoS 0)에 보낸 것이 늦게 왔다. 그 회차에서 이미 잃음으로 셌다
            t0 = self.sent.pop(body["seq"], None)
            if t0 is None:
                self.dup += 1  # 이 회차에서 이미 받은 것이 또 왔다(QoS 1 재전송)
            else:
                self.rtts.append((now - t0) / 1e6)

    def open(self):
        """접속하고 구독 허락까지 기다린다. 시간 안에 답이 없거나 거절이면 OSError."""
        self.client.connect(self.host, self.port, keepalive=KEEPALIVE)
        self.client.loop_start()
        if not self.answered.wait(CONNECT_WAIT):
            raise OSError(f"{CONNECT_WAIT}초 안에 접속·구독 확인이 없다")
        if self.refused:
            raise OSError(self.refused)

    def run(self, qos, count, interval, size):
        with self.lock:
            self.run_no += 1
            run_no, self.sent, self.rtts, self.dup = self.run_no, {}, [], 0
        pad = "x" * max(0, size - 40)  # 발화 하나(약 300바이트)와 비슷한 크기로
        for seq in range(count):
            body = json.dumps({"run": run_no, "seq": seq, "pad": pad})
            with self.lock:
                self.sent[seq] = time.perf_counter_ns()
            self.client.publish(self.topic, body, qos=qos)
            time.sleep(interval)
        time.sleep(GRACE)
        with self.lock:
            return summarize(qos, count, self.rtts, self.dup)

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()


def main(argv=None):
    p = argparse.ArgumentParser(description="MQTT 왕복 시간 (단말 → 브로커 → 같은 단말)")
    p.add_argument("--host", required=True)
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--name", default=socket.gethostname())
    p.add_argument("--count", type=int, default=200)
    p.add_argument("--interval", type=float, default=0.05)  # 초
    p.add_argument("--size", type=int, default=300)  # 바이트
    p.add_argument("--qos", type=int, nargs="+", choices=(0, 1), default=[0, 1])
    p.add_argument("--out")
    a = p.parse_args(argv)

    rtt = Rtt(a.host, a.port, a.name)
    result = {"host": a.host, "port": a.port, "name": a.name, "count": a.count, "interval_s": a.interval,
              "size": a.size, "start": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        rtt.open()
        result["runs"] = [rtt.run(q, a.count, a.interval, a.size) for q in a.qos]
    except OSError as e:
        result["error"] = f"{a.host}:{a.port} {e}"
        print(f"MQTT 왕복 실패: {result['error']}", file=sys.stderr)
    finally:
        rtt.close()
    for r in result.get("runs", []):
        print(line(a.host, r), flush=True)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
    return 1 if "error" in result else 0


if __name__ == "__main__":
    sys.exit(main())
