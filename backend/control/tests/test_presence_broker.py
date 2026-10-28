# test_presence_broker.py: presence·Will 시험 — 진짜 브로커에 붙는다 (S15P31E111-103 완료 조건의 노트북판)
#
# 돌려 보기 (브로커에 못 붙으면 skip 한다)
#   .venv/bin/python -m pytest backend/control/tests/test_presence_broker.py -v -s   # -s: Will 도착 시간을 찍는다
#   E111_TEST_MQTT_PORT=1884 .venv/bin/python -m pytest backend/control/tests/test_presence_broker.py -v   # 다른 브로커
#
# 단말 역할은 `python -m control.presence` 자식 프로세스다. 관찰자는 이 프로세스 안의 paho 클라이언트다.
# 시험마다 단말 번호를 새로 만들고, 끝나면 브로커에 남은 retained 를 지운다.

import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import paho.mqtt.client as mqtt
import pytest

from control.presence import OFFLINE, ONLINE, PRESENCE_ALL, PRESENCE_FMT, WILL_DELAY, parse_presence

HOST = os.environ.get("E111_TEST_MQTT_HOST", "localhost")
PORT = int(os.environ.get("E111_TEST_MQTT_PORT", "1883"))
KEEPALIVE = 7  # -100 실측 값
BACKEND = Path(__file__).resolve().parents[2]


def broker_up():
    try:
        socket.create_connection((HOST, PORT), timeout=1).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not broker_up(), reason=f"브로커 없음 {HOST}:{PORT}")


class Observer:
    """presence 를 구독해 받은 것을 (도착 시각, 단말, status, retained) 로 모은다"""

    def __init__(self):
        self.events = queue.Queue()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"obs-{uuid.uuid4().hex[:8]}",
                                  protocol=mqtt.MQTTv5)
        subscribed = threading.Event()

        def on_connect(client, userdata, flags, reason_code, properties):
            client.subscribe(PRESENCE_ALL, qos=1)

        def on_subscribe(client, userdata, mid, reason_code_list, properties):
            subscribed.set()

        def on_message(client, userdata, msg):
            got, problem = parse_presence(msg.topic, msg.payload)
            if got:  # 다른 시험이 남긴 것·지우기(빈 payload)는 건너뛴다
                self.events.put((time.monotonic(), got[0], got[1], msg.retain))

        self.client.on_connect = on_connect
        self.client.on_subscribe = on_subscribe
        self.client.on_message = on_message
        self.client.connect(HOST, PORT, keepalive=KEEPALIVE)
        self.client.loop_start()
        assert subscribed.wait(5), "관찰자 구독 실패"

    def wait_for(self, device, status, timeout):
        """그 단말의 status 가 올 때까지 기다린다. (도착 시각, retained) 를 돌려준다"""
        end = time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0:
            try:
                at, dev, st, retain = self.events.get(timeout=left)
            except queue.Empty:
                break
            if (dev, st) == (device, status):
                return at, retain
        raise AssertionError(f"{device} {status} 가 {timeout}초 안에 안 옴")

    def collect(self, device, seconds):
        """seconds 동안 기다리며 그 단말에서 온 status 를 모두 모은다"""
        time.sleep(seconds)
        seen = []
        while not self.events.empty():
            _, dev, st, _ = self.events.get_nowait()
            if dev == device:
                seen.append(st)
        return seen

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()


class DeviceProcess:
    """python -m control.presence 하나 = presence 만 하는 단말"""

    def __init__(self, name):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "control.presence", "--name", name, "--host", HOST,
             "--port", str(PORT), "--keepalive", str(KEEPALIVE)],
            cwd=BACKEND, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )

    def stop(self):
        """정상 종료(SIGTERM)로 끝낸다. SIGKILL 로 끝내면 retained 를 지운 뒤에 Will 이 나가 다시 남는다"""
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
        try:
            self.proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.communicate()


@pytest.fixture
def name():
    """시험마다 새 단말 번호. 끝나면 브로커에 남은 retained presence 를 지운다"""
    device = f"ssafy-t{uuid.uuid4().hex[:6]}"
    yield device
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
    client.connect(HOST, PORT, keepalive=KEEPALIVE)
    client.loop_start()
    client.publish(PRESENCE_FMT.format(device), b"", qos=1, retain=True).wait_for_publish(3)
    client.disconnect()
    client.loop_stop()


def test_접속하면_online_이_가고_늦게_구독해도_retained_로_받는다(name):
    obs = Observer()
    dev = DeviceProcess(name)
    try:
        obs.wait_for(name, ONLINE, timeout=5)

        late = Observer()  # online 을 보낸 뒤에 구독한 단말
        try:
            _, retain = late.wait_for(name, ONLINE, timeout=3)
        finally:
            late.close()
        assert retain is True
    finally:
        dev.stop()
        obs.close()


def test_강제_종료하면_Will_Delay_뒤_Will_offline_이_온다(name, record_property):
    obs = Observer()
    dev = DeviceProcess(name)
    try:
        obs.wait_for(name, ONLINE, timeout=5)
        killed_at = time.monotonic()
        dev.proc.kill()  # SIGKILL: offline 을 보낼 틈이 없다. TCP 는 커널이 닫는다

        arrived_at, _ = obs.wait_for(name, OFFLINE, timeout=WILL_DELAY + KEEPALIVE * 1.5 + 3)
        took = arrived_at - killed_at
        record_property("will_offline_s", round(took, 2))
        print(f"\n[SIGKILL → Will offline] {took:.2f}초 (Keep Alive {KEEPALIVE}, Will Delay {WILL_DELAY})")

        # Will Delay 가 걸렸다는 증거: Will Delay 보다 빨리 오지 않는다. -100 실측 crash(Will Delay 5)는 5.09~6.03초
        assert WILL_DELAY - 0.2 <= took <= WILL_DELAY + 2

        late = Observer()  # Will 이 남긴 retained offline 을 늦게 붙은 단말도 받는다
        try:
            _, retain = late.wait_for(name, OFFLINE, timeout=3)
        finally:
            late.close()
        assert retain is True
    finally:
        dev.stop()
        obs.close()


def test_정상_종료하면_offline_이_바로_오고_Will_은_안_간다(name, record_property):
    obs = Observer()
    dev = DeviceProcess(name)
    try:
        obs.wait_for(name, ONLINE, timeout=5)
        stopped_at = time.monotonic()
        dev.proc.send_signal(signal.SIGTERM)

        arrived_at, _ = obs.wait_for(name, OFFLINE, timeout=2)
        took = arrived_at - stopped_at
        record_property("sigterm_offline_s", round(took, 2))
        print(f"\n[SIGTERM → offline] {took:.2f}초")
        assert took < 1.0  # D-17 종료는 바로

        _, err = dev.proc.communicate(timeout=5)
        assert dev.proc.returncode == 0  # 신호 처리기가 없으면 -15 로 죽는다
        assert "끝: offline 보냄" in err

        # Will 이 나갔다면 Will Delay 뒤에 offline 이 하나 더 온다
        assert obs.collect(name, WILL_DELAY + 1.5) == []
    finally:
        dev.stop()
        obs.close()
