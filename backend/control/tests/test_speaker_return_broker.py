# test_speaker_return_broker.py: 돌아온 발언자 시험 — 진짜 mosquitto (S15P31E111-184, D-89 ②)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_speaker_return_broker.py -v
#
# Will Delay(5초) 안에 돌아온 발언자는 진행자가 끊긴 줄 모른다. 그래서 스스로 내놓는 것을 실제 브로커로 본다.
# 끊을 단말은 LinkCut 을 거쳐 브로커에 붙는다.
# ⚠️ CI(test-backend)에는 mosquitto 가 없어 여기는 건너뛴다. 브로커 없는 판정 시험은 test_floor_link.py 에 있다.

import select
import socket
import subprocess
import threading
import time

import pytest
from test_node_broker import Broker, NodeProcess, grant, needs_mosquitto, new_names

from control.floor_link import MODERATOR
from control.presence import WILL_DELAY

# 돌아와서 내놓으면 이 안에 끝난다. Will Delay 보다 짧아야 Will 이 한 회수가 아니라고 말할 수 있다
GIVE_BACK_WITHIN = WILL_DELAY - 2


def close_all(*socks):
    for s in socks:
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        s.close()


class LinkCut:
    """단말과 브로커 사이의 TCP 중계. cut: TCP 와 포트를 닫는다. pause: TCP 를 연 채 전달만 멈춘다."""

    def __init__(self, target_port):
        self.target = target_port
        with socket.socket() as s:
            s.bind((Broker.HOST, 0))
            self.port = s.getsockname()[1]
        self.pairs = []
        self.flowing = threading.Event()
        self.flowing.set()
        self.listener = None
        self.open()

    def open(self):
        self.listener = socket.socket()
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((Broker.HOST, self.port))
        self.listener.listen()
        threading.Thread(target=self._accept, args=(self.listener,), daemon=True).start()

    def _accept(self, listener):
        while True:
            try:
                down, _ = listener.accept()
            except OSError:
                return
            up = socket.create_connection((Broker.HOST, self.target))
            self.pairs.append((down, up))
            threading.Thread(target=self._relay, args=(down, up), daemon=True).start()

    def _relay(self, a, b):
        try:
            while True:
                self.flowing.wait()
                for s in select.select([a, b], [], [], 0.05)[0]:
                    if not self.flowing.is_set():
                        break
                    data = s.recv(65536)
                    if not data:
                        return  # 한쪽이 닫으면 반대쪽도 닫아야 브로커가 끊김을 안다 (SIGKILL)
                    (b if s is a else a).sendall(data)
        except (OSError, ValueError):
            pass
        finally:
            close_all(a, b)

    def pause(self):
        self.flowing.clear()

    def cut(self):
        close_all(self.listener)  # shutdown 이 있어야 다른 스레드의 accept 가 깬다. close 만 하면 포트가 계속 받는다
        for pair in self.pairs:
            close_all(*pair)
        self.pairs = []
        self.flowing.set()  # 닫은 뒤에 푼다. 먼저 풀면 멈춰 둔 문장이 브로커로 빠져나간다


class Room:
    """진행자 M, 말하는 단말 A, 듣는 단말 B. moderator_cut 이면 A 대신 M 이 LinkCut 을 거친다."""

    def __init__(self, tmp_path, moderator_cut=False):
        self.broker = Broker(tmp_path)
        self.broker.start()
        self.link = LinkCut(self.broker.port)
        self.m, self.a, self.b = new_names()
        self.mod_port = self.link.port if moderator_cut else self.broker.port
        self.a_port = self.broker.port if moderator_cut else self.link.port
        self.nodes = []
        self.mod = self.node(self.m, self.mod_port, MODERATOR)
        self.mod.wait_err("발언권: resync")
        self.pa = self.node(self.a, self.a_port)
        self.pb = self.node(self.b, self.broker.port, stdin=subprocess.DEVNULL)
        for node in (self.pa, self.pb):
            node.wait_err("나: 세션 대기")
        self.mod.say("/start")
        for node in (self.pa, self.pb):
            node.wait_err("발언권: session_start")

    def node(self, name, port, role="participant", stdin=subprocess.PIPE):
        node = NodeProcess(name, role, stdin=stdin, host=Broker.HOST, port=port)
        self.nodes.append(node)
        return node

    def close(self):
        for node in self.nodes:
            if node.proc.poll() is None:
                node.proc.kill()
        self.link.cut()
        self.broker.stop()

    @property
    def revoked(self):
        return f"발언권: revoke {self.a} disconnect · 발언자 - · 발언 1"


@pytest.fixture
def room(tmp_path):
    made = Room(tmp_path)
    yield made
    made.close()


@pytest.fixture
def moderator_room(tmp_path):
    made = Room(tmp_path, moderator_cut=True)
    yield made
    made.close()


def said_before_cut(room, text="끊기기 전"):
    """A 가 발언 중이고 문장 하나가 브로커까지 갔다."""
    grant(room.mod, room.pa)
    room.pa.say(text)
    room.pa.wait_err("보냄 #1")
    time.sleep(0.3)


def speak_again(room, node, opened):
    """A 가 다시 신청해 승인받고 말한다. opened: 이 프로세스에서 마이크가 열린 횟수(이번 포함)."""
    node.say("/btn")
    room.mod.wait_err(f"발언권: request {room.a}", count=2)
    room.mod.say(f"/grant {room.a}")
    node.wait_err("나: 발언 중", count=opened)  # 발언권: grant 줄은 retained 로도 찍힌다. 그것을 기다리면 승인 전에 말한다
    node.say("다시 말한다")


def ended(node):
    """SIGTERM 으로 끝내고 (표준 출력 줄, 표준 오류 줄 전부)."""
    out = node.finish()
    node.wait_err("끝")
    return out, node.err_seen


@needs_mosquitto
def test_다시_켠_발언자는_발언권을_내놓고_마이크를_열지_않는다(room):
    # 고치기 전: 진행자는 끊긴 줄 모르고, 마이크가 열리고, 발화 번호가 1부터라 B 가 duplicate 로 버린다 (!61)
    m, a = room.mod, room.a
    said_before_cut(room)
    room.pa.kill()
    again = room.node(a, room.a_port)

    m.wait_err(room.revoked, timeout=GIVE_BACK_WITHIN)
    room.pb.wait_err(room.revoked)
    again.wait_err("나: 대기")
    assert "나: 발언 중" not in again.err_seen
    again.say("돌아온 뒤 발화")
    again.wait_err("못 보냄: 마이크 닫힘")

    speak_again(room, again, opened=1)
    again.wait_err("보냄 #1")
    time.sleep(1)
    b_out, b_err = ended(room.pb)
    _, m_err = ended(m)  # A 보다 먼저 끝낸다. A 가 끝나며 보내는 offline 을 받지 않게
    _, a_err = ended(again)

    assert b_out == [f"[{a}] 끊기기 전", f"[{a}] 다시 말한다"]
    assert "버림: duplicate" not in b_err
    assert a_err.count("나: 발언 중") == 1  # 다시 승인받은 뒤 한 번
    assert f"presence: {a} offline" not in m_err  # Will 로 회수한 것이 아니다


@needs_mosquitto
def test_연결만_끊겼다_돌아온_발언자도_내놓는다(room):
    # 프로세스가 살아 있어 발화 번호는 이어진다. 끊긴 사이 말은 사라지고 진행자는 모른다. 그래서 같은 규칙이다
    m, pa, a = room.mod, room.pa, room.a
    said_before_cut(room)
    room.link.cut()
    pa.wait_err("끊김:")
    pa.wait_err("나: 연결 끊김")
    room.link.open()  # paho 는 약 1초 뒤 다시 시도한다

    m.wait_err(room.revoked, timeout=GIVE_BACK_WITHIN)
    room.pb.wait_err(room.revoked)
    pa.wait_err("나: 대기")
    pa.say("돌아온 뒤 발화")
    pa.wait_err("못 보냄: 마이크 닫힘")

    speak_again(room, pa, opened=2)
    pa.wait_err("보냄 #1", count=2)  # 새 발언이라 1 부터
    time.sleep(1)
    b_out, _ = ended(room.pb)
    _, m_err = ended(m)
    _, a_err = ended(pa)

    assert b_out == [f"[{a}] 끊기기 전", f"[{a}] 다시 말한다"]
    assert a_err.count("나: 발언 중") == 2  # 처음 승인, 다시 승인. 돌아왔을 때는 열리지 않았다
    assert f"presence: {a} offline" not in m_err


@needs_mosquitto
def test_끊기는_순간_보낸_문장은_돌아올_때_한_번_재생된다(room):
    # 브로커에 안 닿은 QoS 1 문장. 다시 보내는 문장이 내놓기보다 앞서므로 B 는 발언이 끝나기 전에 받는다
    pa, a = room.pa, room.a
    grant(room.mod, pa)
    room.link.pause()
    pa.say("끊기는 순간")
    pa.wait_err("보냄 #1")
    time.sleep(0.2)
    room.link.cut()
    pa.wait_err("끊김:")
    room.link.open()

    room.mod.wait_err(room.revoked, timeout=GIVE_BACK_WITHIN)
    room.pb.wait_err(room.revoked)
    time.sleep(0.5)
    b_out, _ = ended(room.pb)

    assert b_out == [f"[{a}] 끊기는 순간"]


@needs_mosquitto
def test_끊긴_사이_승인되면_돌아와서_그대로_말한다(room):
    # 내놓는 것은 끊기기 전 발언이다. 새 발언 번호는 아직 말한 적이 없다
    m, pa, a = room.mod, room.pa, room.a
    pa.say("/btn")
    m.wait_err(f"발언권: request {a}")
    room.link.cut()
    pa.wait_err("끊김:")
    m.say(f"/grant {a}")
    m.wait_err(f"발언권: grant {a}")
    room.link.open()

    pa.wait_err("나: 발언 중", timeout=GIVE_BACK_WITHIN)
    pa.say("승인 뒤 발화")
    pa.wait_err("보냄 #1")
    time.sleep(1)
    b_out, _ = ended(room.pb)
    _, m_err = ended(m)

    assert b_out == [f"[{a}] 승인 뒤 발화"]
    assert not [line for line in m_err if line.startswith(f"발언권: revoke {a}")]


@needs_mosquitto
def test_진행자는_연결이_돌아오면_발언을_이어_간다(moderator_room):
    # 판정하는 쪽이 자기 발언을 내놓을 상대가 없다. 기존 동작 그대로다
    room = moderator_room
    m, mod = room.m, room.mod
    mod.say("/btn")
    mod.wait_err("나: 발언 중")
    mod.say("끊기기 전")
    mod.wait_err("보냄 #1")
    time.sleep(0.3)
    room.link.cut()
    mod.wait_err("끊김:")
    mod.wait_err("나: 연결 끊김")
    room.link.open()

    mod.wait_err("나: 발언 중", count=2, timeout=GIVE_BACK_WITHIN)
    mod.say("돌아온 뒤")
    mod.wait_err("보냄 #2")
    time.sleep(1)
    b_out, _ = ended(room.pb)
    _, m_err = ended(mod)

    assert b_out == [f"[{m}] 끊기기 전", f"[{m}] 돌아온 뒤"]
    assert not [line for line in m_err if " release " in line or " revoke " in line]


@needs_mosquitto
def test_진행자_앱을_다시_켜면_발언이_사라지고_새_세션에서_1부터_센다(moderator_room):
    # 기존 동작 그대로다. 진행자 판정 상태는 메모리에 있어 다시 켜면 세션이 없다
    room = moderator_room
    m, mod = room.m, room.mod
    mod.say("/btn")
    mod.wait_err("나: 발언 중")
    mod.say("다시 켜기 전")
    mod.wait_err("보냄 #1")
    time.sleep(0.3)
    mod.kill()
    again = room.node(m, room.mod_port, MODERATOR)

    room.pb.wait_err("나: 세션 대기", count=2, timeout=GIVE_BACK_WITHIN)
    again.say("/start")
    room.pb.wait_err("발언권: session_start", count=2)
    again.say("/btn")
    again.wait_err("나: 발언 중")
    again.say("새 세션")
    again.wait_err("보냄 #1")
    time.sleep(1)
    b_out, _ = ended(room.pb)

    assert b_out == [f"[{m}] 다시 켜기 전", f"[{m}] 새 세션"]


@needs_mosquitto
def test_진행자_연결이_끊겼다_돌아와도_참여자_발언은_회수하지_않는다(moderator_room):
    # 진행자가 다시 붙으면 retained online 을 다시 받는다. 돌아온 쪽은 참여자가 아니라 진행자다
    room = moderator_room
    mod, pa, a = room.mod, room.pa, room.a
    said_before_cut(room)
    room.link.cut()
    mod.wait_err("끊김:")
    room.link.open()

    mod.wait_err("접속:", count=2, timeout=GIVE_BACK_WITHIN)
    mod.wait_err(f"presence: {a} online", count=2)
    pa.say("진행자가 돌아온 뒤")
    pa.wait_err("보냄 #2")
    time.sleep(1)
    b_out, _ = ended(room.pb)
    _, m_err = ended(mod)

    assert b_out == [f"[{a}] 끊기기 전", f"[{a}] 진행자가 돌아온 뒤"]
    assert not [line for line in m_err if line.startswith(f"발언권: revoke {a}")]
