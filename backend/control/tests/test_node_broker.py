# test_node_broker.py: node.py 시험 — 진짜 브로커에 붙는다 (S15P31E111-45, T-NET-01·02 의 노트북판)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_node_broker.py -v
#   E111_TEST_MQTT_PORT=1884 .venv/bin/python -m pytest backend/control/tests/test_node_broker.py -v   # 다른 브로커
#
# needs_broker: 노트북 브로커(HOST:PORT)에 붙는다. needs_mosquitto: 시험이 mosquitto 를 빈 포트에 직접 띄우고 끈다

import json
import os
import queue
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

from control.node import KEEPALIVE, LINK, RECEIVED, make_client
from control.pub import TOPIC_FMT, make_utterance

HOST = os.environ.get("E111_TEST_MQTT_HOST", "localhost")
PORT = int(os.environ.get("E111_TEST_MQTT_PORT", "1883"))
BACKEND = Path(__file__).resolve().parents[2]
E111_CONF = BACKEND.parent / "infra/scripts/mosquitto/e111.conf"
MOSQUITTO = shutil.which("mosquitto")


def broker_up(host=HOST, port=PORT):
    try:
        socket.create_connection((host, port), timeout=1).close()
        return True
    except OSError:
        return False


needs_broker = pytest.mark.skipif(not broker_up(), reason=f"브로커 없음 {HOST}:{PORT}")
needs_mosquitto = pytest.mark.skipif(MOSQUITTO is None, reason="mosquitto 실행 파일 없음")


class Broker:
    """시험 전용 mosquitto. e111.conf 에서 listener 만 빈 포트로 바꾼다. persistence false 라 다시 켜면 구독이 사라진다."""

    HOST = "127.0.0.1"

    def __init__(self, tmp_path):
        with socket.socket() as s:
            s.bind((self.HOST, 0))
            self.port = s.getsockname()[1]
        lines = [f"listener {self.port} {self.HOST}" if line.startswith("listener ") else line
                 for line in E111_CONF.read_text(encoding="utf-8").splitlines()]
        self.conf = tmp_path / "e111-test.conf"
        self.conf.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.proc = None

    def start(self, timeout=5):
        self.proc = subprocess.Popen([MOSQUITTO, "-c", str(self.conf)],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + timeout
        while not broker_up(self.HOST, self.port):
            if time.monotonic() > end or self.proc.poll() is not None:
                raise AssertionError(f"mosquitto 가 {self.HOST}:{self.port} 에서 안 뜸 (종료 코드 {self.proc.poll()})")
            time.sleep(0.05)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)


class NodeProcess:
    """python -m control.node 하나. 표준 오류를 줄 단위로 모아 '구독:' 이 뜰 때까지 기다릴 수 있다."""

    def __init__(self, name, session, stdin=subprocess.PIPE, host=HOST, port=PORT):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "control.node", "--name", name, "--host", host,
             "--port", str(port), "--session", session],
            cwd=BACKEND, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        self.err_lines = queue.Queue()
        self.err_seen = []  # 지금까지 읽은 줄. 기다리는 순서와 찍힌 순서가 달라도 찾게
        self.err_at = []  # err_seen 각 줄을 읽은 시각
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        for line in self.proc.stderr:
            self.err_lines.put((time.monotonic(), line.rstrip("\n")))

    def wait_err(self, prefix, timeout=5, count=1):
        """prefix 로 시작하는 줄이 count 번 나올 때까지 기다린다."""
        end = time.monotonic() + timeout
        while len(self.times_of(prefix)) < count:
            left = end - time.monotonic()
            if left <= 0:
                raise AssertionError(f"표준 오류에 '{prefix}' 가 {timeout}초 안에 {count}번 안 나옴: {self.err_seen}")
            try:
                at, line = self.err_lines.get(timeout=left)
            except queue.Empty:
                continue
            self.err_at.append(at)
            self.err_seen.append(line)

    def times_of(self, prefix):
        return [at for at, line in zip(self.err_at, self.err_seen) if line.startswith(prefix)]

    def say(self, text):
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def finish(self):
        """SIGTERM 으로 끝내고 표준 출력 줄을 돌려준다. 입력을 닫아도 받기는 계속하므로 신호로 끝낸다."""
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.send_signal(signal.SIGTERM)
        out = self.proc.stdout.read()
        assert self.proc.wait(timeout=5) == 0  # 신호 처리기가 없으면 -15 로 죽는다
        return out.splitlines()


@needs_broker
def test_발화_하나가_상대에게_한_번_찍히고_자기에게는_안_찍힌다():
    session = f"s-test-{uuid.uuid4().hex[:8]}"  # 브로커에 남은 다른 시험 메시지와 섞이지 않게
    a = NodeProcess("ssafy-01", session)
    b = NodeProcess("ssafy-02", session)
    try:
        a.wait_err("구독:")
        b.wait_err("구독:")
        a.say("출구는 어디에 있나요?")
        a.wait_err("보냄 #1")
        time.sleep(1)  # QoS 1 이 늦게 한 번 더 오는지 볼 시간
    finally:
        a_out = a.finish()
        b_out = b.finish()

    assert b_out == ["[ssafy-01] 출구는 어디에 있나요?"]  # T-NET-01: 정확히 1번
    assert a_out == []  # T-NET-02: 자기 단말에는 안 찍힘


@needs_broker
def test_입력이_바로_끝난_받기_전용_단말도_계속_찍는다():
    # < /dev/null 이나 서비스로 띄운 단말. 입력이 끝나도 프로세스가 살아 있고 받은 발화를 찍어야 한다
    session = f"s-test-{uuid.uuid4().hex[:8]}"
    listener = NodeProcess("ssafy-02", session, stdin=subprocess.DEVNULL)
    a = NodeProcess("ssafy-01", session)
    try:
        listener.wait_err("구독:")
        listener.wait_err("입력 끝, 받기는 계속")
        a.wait_err("구독:")
        assert listener.proc.poll() is None  # 아직 살아 있다
        a.say("하나")
        a.say("둘")
        a.wait_err("보냄 #2")
        time.sleep(1)
    finally:
        a.finish()
        listener_out = listener.finish()

    assert listener_out == ["[ssafy-01] 하나", "[ssafy-01] 둘"]


@needs_broker
def test_No_Local_이면_브로커가_내_발화를_돌려보내지_않는다():
    # node.py 는 자기 발화를 찍지 않으므로 No Local 이 먹었는지 겉으로 안 보인다. 브로커 쪽을 따로 본다.
    # 나(ssafy-91)는 No Local 로 구독, 대조군(ssafy-92)도 같은 make_client. 내가 보낸 것이 대조군에만 가야 한다.
    me_events, other_events = queue.Queue(), queue.Queue()
    me = make_client("ssafy-91", me_events.put)
    other = make_client("ssafy-92", other_events.put)
    for client in (me, other):
        client.connect(HOST, PORT, keepalive=KEEPALIVE)
        client.loop_start()
    try:
        for events in (me_events, other_events):
            wait_link(events, "구독:")
        payload = json.dumps(make_utterance("ssafy-91", "s-nolocal", 1, 1, "ko", "돌아오면 안 됨"))
        me.publish(TOPIC_FMT.format("ssafy-91"), payload, qos=1).wait_for_publish(timeout=3)
        time.sleep(1)
    finally:
        for client in (me, other):
            client.disconnect()
            client.loop_stop()

    def received(events):
        return [v for k, v in drain(events) if k == RECEIVED]

    assert len(received(other_events)) == 1  # 보내기는 됐다
    assert received(me_events) == []  # 나에게는 안 돌아왔다


@needs_mosquitto
def test_브로커를_다시_켜면_다시_구독하고_그_뒤_발화를_한_번_받는다(tmp_path):
    # F-12-R10
    broker = Broker(tmp_path)
    broker.start()
    session = f"s-test-{uuid.uuid4().hex[:8]}"
    a = NodeProcess("ssafy-01", session, host=Broker.HOST, port=broker.port)
    b = NodeProcess("ssafy-02", session, stdin=subprocess.DEVNULL, host=Broker.HOST, port=broker.port)
    try:
        a.wait_err("구독:")
        b.wait_err("구독:")
        broker.stop()
        for node in (a, b):
            node.wait_err("끊김:")
            node.wait_err("TCP 연결 실패:")
        broker.start()
        for node in (a, b):
            node.wait_err("구독:", timeout=10, count=2)
        assert a.proc.poll() is None and b.proc.poll() is None
        a.say("다시 붙은 뒤")
        a.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        a_out = a.finish()
        b_out = b.finish()
        broker.stop()

    assert b_out == ["[ssafy-01] 다시 붙은 뒤"]
    assert a_out == []


@needs_mosquitto
def test_브로커가_처음부터_없어도_기다렸다가_붙는다(tmp_path):
    broker = Broker(tmp_path)  # 아직 안 켠다
    session = f"s-test-{uuid.uuid4().hex[:8]}"
    listener = NodeProcess("ssafy-02", session, stdin=subprocess.DEVNULL, host=Broker.HOST, port=broker.port)
    a = None
    try:
        listener.wait_err("TCP 연결 실패:", count=2)
        assert listener.proc.poll() is None
        broker.start()
        listener.wait_err("구독:", timeout=10)
        a = NodeProcess("ssafy-01", session, host=Broker.HOST, port=broker.port)
        a.wait_err("구독:")
        a.say("기다린 뒤")
        a.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        if a:
            a.finish()
        listener_out = listener.finish()
        broker.stop()

    assert listener_out == ["[ssafy-01] 기다린 뒤"]
    # F-12-R9. 상한 8초는 test_node.py 가 가짜 시계로 본다
    tries = listener.times_of("TCP 연결 실패:")[:2] + listener.times_of("접속:")[:1]
    gaps = [later - earlier for earlier, later in zip(tries, tries[1:])]
    assert gaps == pytest.approx([1, 2], abs=0.3)


def drain(events):
    items = []
    while not events.empty():
        items.append(events.get_nowait())
    return items


def wait_link(events, prefix, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            kind, value = events.get(timeout=end - time.monotonic())
        except queue.Empty:
            break
        if kind == LINK and value.startswith(prefix):
            return
    raise AssertionError(f"'{prefix}' 가 {timeout}초 안에 안 옴")
