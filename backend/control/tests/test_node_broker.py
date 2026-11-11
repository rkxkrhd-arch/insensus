# test_node_broker.py: node.py 시험 — 진짜 브로커에 붙는다 (S15P31E111-45 T-NET-01·02, -104 발언권)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_node_broker.py -v
#   E111_TEST_MQTT_PORT=1884 .venv/bin/python -m pytest backend/control/tests/test_node_broker.py -v   # 다른 브로커
#
# needs_broker: 노트북 브로커(HOST:PORT)에 붙는다. needs_mosquitto: 시험이 mosquitto 를 빈 포트에 직접 띄우고 끈다
#
# ⚠️ floor/state 토픽은 하나라서, 같은 브로커에서 진짜 진행자 단말이 돌고 있으면 이 시험과 섞인다.

import json
import os
import queue
import re
import shutil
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

from control.device_info import INFO_FMT
from control.floor_link import FLOOR_STATE, MODERATOR, PARTICIPANT
from control.node import LINK, RECEIVED, make_client
from control.presence import PRESENCE_FMT, WILL_DELAY
from control.pub import TOPIC_FMT, make_utterance
from control.settings import KEEPALIVE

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


_broker_skip = pytest.mark.skipif(not broker_up(), reason=f"브로커 없음 {HOST}:{PORT}")


def needs_broker(test):
    """노트북 브로커(HOST:PORT) 하나를 같이 쓰는 시험. floor/state 토픽이 하나라 둘이 같이 돌면 섞인다.
    그래서 pytest-xdist(-n N --dist loadgroup)에서도 한 워커에서 차례로 돈다 (-214). needs_mosquitto 시험은 빈 포트에 각자 띄운다"""
    return pytest.mark.xdist_group("shared_broker")(_broker_skip(test))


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
        self.log = tmp_path / "mosquitto.log"  # e111.conf 가 log_dest stdout. 접속 줄에 Keep Alive 가 찍힌다
        self.proc = None

    def start(self, timeout=5):
        with open(self.log, "a", encoding="utf-8") as log:
            self.proc = subprocess.Popen([MOSQUITTO, "-c", str(self.conf)], stdout=log, stderr=subprocess.STDOUT)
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
    """python -m control.node 하나. 표준 오류를 줄 단위로 모은다."""

    def __init__(self, name, role=PARTICIPANT, stdin=subprocess.PIPE, host=HOST, port=PORT, lang="ko", extra=()):
        self.name = name
        where = ["--host", host, "--port", str(port)] if host else []  # host=None 이면 공통 설정에서 읽는다 (-139)
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "control.node", "--name", name, "--role", role, *where, "--lang", lang, *extra],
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
                raise AssertionError(f"{self.name} 표준 오류에 '{prefix}' 가 {timeout}초 안에 {count}번 안 나옴: {self.err_seen}")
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

    def kill(self):
        """SIGKILL. 브로커는 Will Delay 뒤 Will(offline)을 보낸다."""
        self.proc.kill()
        self.proc.wait(timeout=5)

    def finish(self):
        """SIGTERM 으로 끝내고 표준 출력 줄을 돌려준다. 입력을 닫아도 받기는 계속하므로 신호로 끝낸다."""
        if self.proc.poll() is not None:
            return self.proc.stdout.read().splitlines()
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.send_signal(signal.SIGTERM)
        out = self.proc.stdout.read()
        assert self.proc.wait(timeout=5) == 0  # 신호 처리기가 없으면 -15 로 죽는다
        return out.splitlines()


def clear_retained(topics):
    """브로커에 남은 retained 를 지운다(빈 payload)."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
    client.connect(HOST, PORT, keepalive=KEEPALIVE)
    client.loop_start()
    for topic in topics:
        client.publish(topic, b"", qos=1, retain=True).wait_for_publish(3)
    client.disconnect()
    client.loop_stop()


def new_names():
    """새 단말 번호 (진행자, A, B)."""
    tag = uuid.uuid4().hex[:6]
    return f"ssafy-m{tag}", f"ssafy-a{tag}", f"ssafy-b{tag}"


@pytest.fixture
def names():
    """시험마다 새 단말 번호 (진행자, A, B). 끝나면 남긴 retained 를 지운다."""
    made = new_names()
    yield made
    clear_retained([fmt.format(n) for n in made for fmt in (PRESENCE_FMT, INFO_FMT)] + [FLOOR_STATE])


def start(mod_name, *participants, listener=None, **where):
    """진행자를 먼저 띄워 지난 floor_state 를 덮어쓴 뒤 참여자를 띄우고 세션을 시작한다. where: host·port."""
    mod = NodeProcess(mod_name, MODERATOR, **where)
    mod.wait_err("발언권: resync")
    nodes = [NodeProcess(n, **where) for n in participants]
    if listener:
        nodes.append(NodeProcess(listener, stdin=subprocess.DEVNULL, **where))
    for node in nodes:
        node.wait_err("나: 세션 대기")
    mod.say("/start")
    for node in nodes:
        node.wait_err("발언권: session_start")
    return mod, nodes


def grant(mod, node):
    """참여자 버튼 → 진행자 승인 → 참여자 발언 중."""
    node.say("/btn")
    mod.wait_err(f"발언권: request {node.name}")
    mod.say(f"/grant {node.name}")
    node.wait_err("나: 발언 중")


def finish_all(*nodes):
    return [node.finish() for node in nodes]


@needs_broker
def test_요청_승인_발화_반납(names):
    # T-NET-01·02
    m, a, b = names
    mod, (pa, pb) = start(m, a, b)
    try:
        grant(mod, pa)
        pa.say("출구는 어디에 있나요?")
        pa.wait_err("보냄 #1")
        pa.say("/btn")
        mod.wait_err(f"발언권: release {a} self")
        pa.wait_err(f"발언권: release {a} self")
        pa.say("반납한 뒤 발화")
        pa.wait_err("못 보냄: 마이크 닫힘")
        time.sleep(1)  # QoS 1 이 늦게 한 번 더 오는지 볼 시간
    finally:
        mod_out, a_out, b_out = finish_all(mod, pa, pb)

    assert mod_out == [f"[{a}] 출구는 어디에 있나요?"]
    assert b_out == [f"[{a}] 출구는 어디에 있나요?"]
    assert a_out == []


@needs_broker
def test_보낸_발화는_상대_단말에서_재생되고_언어가_다르면_번역_표시가_붙는다(names):
    # -99: A 단말의 Spoken → 상대 단말의 Play. 자기 단말에는 Play 가 없다
    m, a, b = names
    mod = NodeProcess(m, MODERATOR)
    mod.wait_err("발언권: resync")
    pa, pb = NodeProcess(a), NodeProcess(b, lang="en")
    try:
        for node in (pa, pb):
            node.wait_err("나: 세션 대기")
        mod.say("/start")
        for node in (pa, pb):
            node.wait_err("발언권: session_start")
        grant(mod, pa)
        pa.say("출구는 어디에 있나요?")
        pa.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        mod_out, a_out, b_out = finish_all(mod, pa, pb)

    assert b_out == [f"[{a}] 출구는 어디에 있나요? (번역 ko→en)"]
    assert mod_out == [f"[{a}] 출구는 어디에 있나요?"]
    assert a_out == []


@needs_broker
def test_발언권_없이_친_발화는_보내지_않는다(names):
    m, a, b = names
    mod, (pa, pb) = start(m, a, b)
    try:
        pa.say("승인 전 발화")
        pa.wait_err("못 보냄: 마이크 닫힘")
        time.sleep(0.5)
    finally:
        mod_out, _, b_out = finish_all(mod, pa, pb)
    assert mod_out == b_out == []


@needs_broker
def test_끼어들기(names):
    # ADR-0002, 처리표 #12
    m, a, b = names
    mod, (pa, pb) = start(m, a, b)
    try:
        grant(mod, pa)
        mod.say("/btn")
        for node in (pa, pb):
            node.wait_err(f"발언권: revoke {a} barge_in · 발언자 {m} · 발언 2")
        pa.wait_err("나: 대기")
        mod.say("여기는 진행자입니다")
        mod.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        _, a_out, b_out = finish_all(mod, pa, pb)
    assert a_out == b_out == [f"[{m}] 여기는 진행자입니다"]


@needs_broker
def test_진행자_화면으로_세션_승인_회수_종료(names):
    # -137: 가짜 B 의 /screen 이 화면 조작 사건(Screen*)으로 A 에 들어간다. 진짜 화면 앱과 같은 길이다
    m, a, b = names
    mod = NodeProcess(m, MODERATOR)
    mod.wait_err("발언권: resync")
    pa, pb = NodeProcess(a), NodeProcess(b)
    try:
        for node in (pa, pb):
            node.wait_err("나: 세션 대기")
        mod.say("/screen start")
        for node in (pa, pb):
            node.wait_err("발언권: session_start")
        pa.say("/btn")
        mod.wait_err(f"발언권: request {a}")
        mod.say(f"/screen grant {a}")
        pa.wait_err("나: 발언 중")
        pa.say("화면 승인으로 보낸 발화")
        pa.wait_err("보냄 #1")
        time.sleep(0.5)  # 발화가 닿을 시간. 회수 뒤에 닿은 발화는 버린다 (D-32)
        mod.say(f"/screen revoke {a}")
        for node in (pa, pb):
            node.wait_err(f"발언권: revoke {a} moderator · 발언자 - · 발언 1")
        pa.wait_err("나: 대기")
        mod.say(f"/screen revoke {a}")  # 두 번 누름
        mod.wait_err(f"화면 조작 거부: ScreenRevoke(device='{a}') no_speaker")
        pa.say("/screen grant " + b)  # 참여자 단말의 화면 조작은 버린다
        pa.wait_err("화면 조작 거부: ScreenGrant")
        mod.say("/screen end")
        for node in (pa, pb):
            node.wait_err("발언권: session_end")
        time.sleep(1)
    finally:
        mod_out, a_out, b_out = finish_all(mod, pa, pb)
    assert mod_out == b_out == [f"[{a}] 화면 승인으로 보낸 발화"]
    assert a_out == []
    assert not [line for line in mod.err_seen if line.startswith("발언권: grant") and b in line]


@needs_broker
def test_끊기면_발언자는_회수되고_대기열에서_빠지며_다시_켜면_상태를_다시_받는다(names):
    # 처리표 #9 · #10 · #14
    m, a, b = names
    mod, (pa, pb) = start(m, a, b)
    again = None
    try:
        grant(mod, pa)
        pb.say("/btn")
        mod.wait_err(f"발언권: request {b}")
        pa.kill()
        pb.kill()
        mod.wait_err(f"발언권: revoke {a} disconnect", timeout=WILL_DELAY + 5)
        mod.wait_err(f"발언권: dequeue {b} disconnect", timeout=5)
        again = NodeProcess(a)
        mod.wait_err(f"presence: {a} online")
        again.wait_err("나: 대기")
    finally:
        finish_all(*(n for n in (mod, again) if n))


@needs_broker
def test_입력이_바로_끝난_받기_전용_단말도_계속_찍는다(names):
    # < /dev/null 이나 서비스로 띄운 단말. 입력이 끝나도 프로세스가 살아 있고 받은 발화를 찍어야 한다
    m, a, _ = names
    mod, (listener,) = start(m, listener=a)
    try:
        listener.wait_err("입력 끝, 받기는 계속")
        assert listener.proc.poll() is None  # 아직 살아 있다
        mod.say("/btn")
        mod.wait_err("나: 발언 중")
        mod.say("하나")
        mod.say("둘")
        mod.wait_err("보냄 #2")
        time.sleep(1)
    finally:
        _, listener_out = finish_all(mod, listener)

    assert listener_out == [f"[{m}] 하나", f"[{m}] 둘"]


@needs_broker
def test_같은_번호로_두_단말이_붙으면_진행자가_경고한다(names):
    # -121. 둘이 서로 끊으며 약 1초마다 번갈아 붙는다
    m, a, _ = names
    mod = NodeProcess(m, MODERATOR)
    mod.wait_err("발언권: resync")
    first, second = NodeProcess(a), NodeProcess(a)
    try:
        mod.wait_err(f"경고: 단말 번호 겹침 {a}", timeout=10)
    finally:
        first.kill()
        second.kill()
        finish_all(mod)


@needs_broker
def test_진행자가_둘이면_서로_경고하고_하나가_끝나면_푼다(names):
    m, other, a = names
    first = NodeProcess(m, MODERATOR)
    first.wait_err("발언권: resync")
    second, normal = NodeProcess(other, MODERATOR), NodeProcess(a)  # 참여자는 경고를 바꾸지 않는다
    try:
        warning = f"경고: 진행자 둘 {','.join(sorted((m, other)))}"
        first.wait_err(warning)
        second.wait_err(warning)
        finish_all(second, normal)
        first.wait_err("경고 풀림")
    finally:
        finish_all(first, second, normal)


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
        clear_retained([fmt.format(n) for n in ("ssafy-91", "ssafy-92") for fmt in (PRESENCE_FMT, INFO_FMT)])

    def received(events):
        return [v for k, v in drain(events) if k == RECEIVED]

    assert len(received(other_events)) == 1  # 보내기는 됐다
    assert received(me_events) == []  # 나에게는 안 돌아왔다


@needs_mosquitto
def test_브로커를_다시_켜면_발언권까지_다시_구독하고_그_뒤_발화를_한_번_받는다(tmp_path):
    # F-12-R10. 참여자는 floor/state, 진행자는 floor/cmd 를 다시 구독해야 요청·승인이 이어진다
    # ⚠️ mosquitto 는 꺼질 때 Will 을 바로 보낸다. 진행자가 받으면 발언자를 회수한다(#9). 받는지는 정하지 않는다
    broker = Broker(tmp_path)
    broker.start()
    m, a, b = new_names()
    mod, (pa, pb) = start(m, a, listener=b, host=Broker.HOST, port=broker.port)
    try:
        grant(mod, pa)
        broker.stop()
        for node in (mod, pa, pb):
            node.wait_err("끊김:")
            node.wait_err("TCP 연결 실패:")
        pa.wait_err("나: 연결 끊김")
        broker.start()
        for node in (mod, pa, pb):
            node.wait_err("구독:", timeout=10, count=2)
        mod.say("/btn")  # 회수됐든 아니든 진행자가 발언한 뒤 반납한다
        mod.say("/btn")
        pa.wait_err(f"발언권: release {m} self")
        pa.say("/btn")
        mod.wait_err(f"발언권: request {a}", count=2)
        mod.say(f"/grant {a}")
        pa.wait_err("나: 발언 중", count=2)
        pa.say("다시 붙은 뒤")
        pa.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        mod_out, a_out, b_out = finish_all(mod, pa, pb)
        broker.stop()

    assert mod_out == b_out == [f"[{a}] 다시 붙은 뒤"]
    assert a_out == []


@needs_mosquitto
def test_공통_설정의_주소와_끊김_값으로_돌고_끊김_종류를_계측_로그에_남긴다(tmp_path):
    # -139 F-12-R11·R13. 두 단말 모두 --host 없이 공통 설정으로 붙는다. Keep Alive 3초, Will Delay 1초
    broker = Broker(tmp_path)
    broker.start()
    common = tmp_path / "common.json"
    common.write_text(json.dumps({
        "schema": 1,
        "mqtt": {"host": Broker.HOST, "port": broker.port, "keepalive_s": 3},
        "link": {"will_delay_s": 1, "reconnect_max_s": 2},
    }), encoding="utf-8")
    from_common = {"host": None, "extra": ("--common", str(common), "--log")}
    m, a, _ = new_names()
    mod = NodeProcess(m, MODERATOR, **from_common)
    pa = None
    try:
        mod.wait_err("발언권: resync")
        pa = NodeProcess(a, **from_common)
        pa.wait_err("나: 세션 대기")

        mod.kill()  # 진행자 앱만 멈춤. 브로커는 산다
        killed = time.monotonic()
        pa.wait_err(f"presence: {m} offline", timeout=WILL_DELAY + 3)
        took = pa.times_of(f"presence: {m} offline")[0] - killed
        mod = NodeProcess(m, MODERATOR, **from_common)
        pa.wait_err(f"presence: {m} online", count=2)  # 첫 줄은 켤 때 받은 retained 다

        broker.stop()  # 진행자 Pi 전체가 꺼진 것과 같다. 브로커가 사라진다
        pa.wait_err("끊김:")
        broker.start()
        pa.wait_err("접속:", timeout=10, count=2)
    finally:
        a_out = pa.finish() if pa else []
        mod.finish()
        broker.stop()

    print(f"\n[진행자 SIGKILL → 참여자 offline] {took:.2f}초 (공통 설정 Will Delay 1, 기본 {WILL_DELAY})")
    assert 0.8 <= took < WILL_DELAY - 2
    assert re.search(rf"as {a} \(p5, c\d, k3\)", broker.log.read_text(encoding="utf-8"))

    logged = [json.loads(line) for line in a_out if line.startswith("{")]
    links = [(line["stage"], line["extra"]["kind"], line["extra"].get("peer"))
             for line in logged if line["stage"].startswith("link_")]
    assert links[0] == ("link_up", "broker", None)
    # 브로커가 꺼질 때 mosquitto 가 진행자 Will 을 바로 보내기도 한다. 그래서 순서만 본다
    want = iter(links)
    assert all(step in want for step in [
        ("link_down", "moderator", m), ("link_up", "moderator", m),  # 진행자 앱만 멈춤
        ("link_down", "broker", None), ("link_up", "broker", None),  # 진행자 Pi 전체
    ]), links


@needs_mosquitto
def test_브로커가_처음부터_없어도_기다렸다가_붙는다(tmp_path):
    broker = Broker(tmp_path)  # 아직 안 켠다
    m, _, b = new_names()
    listener = NodeProcess(b, stdin=subprocess.DEVNULL, host=Broker.HOST, port=broker.port)
    mod = None
    try:
        listener.wait_err("TCP 연결 실패:", count=2)
        assert listener.proc.poll() is None
        broker.start()
        listener.wait_err("구독:", timeout=10)
        mod = NodeProcess(m, MODERATOR, host=Broker.HOST, port=broker.port)
        listener.wait_err("나: 세션 대기")
        mod.say("/start")
        listener.wait_err("발언권: session_start")
        mod.say("/btn")
        mod.wait_err("나: 발언 중")
        mod.say("기다린 뒤")
        mod.wait_err("보냄 #1")
        time.sleep(1)
    finally:
        if mod:
            mod.finish()
        listener_out = listener.finish()
        broker.stop()

    assert listener_out == [f"[{m}] 기다린 뒤"]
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
