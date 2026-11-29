# tools/mqtt_rtt.py 시험. 브로커가 있어야 하는 시험은 mosquitto 가 없으면 건너뛴다 (CI 이미지에는 없다)

import json
import shutil
import socket
import subprocess
import threading
import time
from types import SimpleNamespace

import pytest
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

from tools import mqtt_rtt
from tools.mqtt_rtt import Rtt, line, summarize

MOSQUITTO = shutil.which("mosquitto") or shutil.which("mosquitto", path="/usr/sbin")


def msg(run, seq):
    return SimpleNamespace(payload=json.dumps({"run": run, "seq": seq}).encode())


def test_summarize_counts_lost_and_percentiles():
    r = summarize(1, 5, [4.0, 2.0, 3.0, 1.0])
    assert (r["sent"], r["received"], r["lost"], r["dup"]) == (5, 4, 1, 0)
    assert (r["min"], r["max"]) == (1.0, 4.0)
    assert r["p50"] == 2.5


def test_summarize_one_and_none():
    assert summarize(0, 1, [7.0])["p95"] == 7.0
    r = summarize(0, 3, [])
    assert r["lost"] == 3 and "p50" not in r
    assert line("h", r) == "QoS 0 → h: 보냄 3 받음 0 잃음 3"


def test_unreachable_writes_error(tmp_path):
    with socket.socket() as s:  # 듣는 이가 없는 포트
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    out = tmp_path / "rtt.json"
    assert mqtt_rtt.main(["--host", "127.0.0.1", "--port", str(port), "--count", "1", "--out", str(out)]) == 1
    assert "error" in json.loads(out.read_text())


def test_refused_subscribe_is_not_ready():
    # 리뷰 !112 #1: 거절된 SUBACK 도 ready 로 가면, 메시지가 안 와서 전부 '잃음' 으로 찍힌다
    r = Rtt("h", 1, "t")
    r._on_subscribe(None, None, 1, [ReasonCode(PacketTypes.SUBACK, identifier=0x87)], None)
    assert r.answered.is_set() and "Not authorized" in r.refused
    ok = Rtt("h", 1, "t")
    ok._on_subscribe(None, None, 1, [ReasonCode(PacketTypes.SUBACK, identifier=1)], None)
    assert ok.answered.is_set() and ok.refused is None


def test_late_message_from_earlier_run_is_not_dup():
    # 리뷰 !112 #2: QoS 0 회차에 보낸 seq 3 이 QoS 1 회차 중에 늦게 와도 중복으로 세지 않는다
    r = Rtt("h", 1, "t")
    r.run_no, r.sent = 2, {3: time.perf_counter_ns()}
    r._on_message(None, None, msg(1, 3))
    assert (r.dup, r.rtts, list(r.sent)) == (0, [], [3])
    r._on_message(None, None, msg(2, 3))
    r._on_message(None, None, msg(2, 3))  # 같은 회차에서 또 오면 그것은 중복이다(QoS 1 재전송)
    assert (r.dup, len(r.rtts), r.sent) == (1, 1, {})


@pytest.fixture
def broker(tmp_path):
    if not MOSQUITTO:
        pytest.skip("mosquitto 없음")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    conf = tmp_path / "broker.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\nmax_keepalive 10\n")
    proc = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
            break
        except OSError:
            time.sleep(0.1)
    yield port
    proc.terminate()
    proc.wait(5)


def test_round_trip_on_local_broker(broker, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mqtt_rtt, "GRACE", 0.3)
    out = tmp_path / "rtt.json"
    code = mqtt_rtt.main(["--host", "127.0.0.1", "--port", str(broker), "--count", "20", "--interval", "0.005",
                          "--name", "t", "--out", str(out)])
    assert code == 0
    runs = json.loads(out.read_text())["runs"]
    assert [r["qos"] for r in runs] == [0, 1]
    assert all(r["received"] == 20 and r["lost"] == 0 and r["dup"] == 0 for r in runs)
    for r in runs:  # 리뷰 !112 #3: 받은 수만이 아니라 왕복 값도 본다
        assert 0 < r["min"] <= r["p50"] <= r["p95"] <= r["max"], r
    assert capsys.readouterr().out.count("받음 20 잃음 0") == 2


@pytest.fixture
def refusing_broker():
    """접속은 받고 구독은 SUBACK 0x87(Not authorized)로 거절하는 가짜 브로커 → 포트.
    mosquitto 2.0.18 은 ACL 로 막아도 SUBACK 은 허락으로 주고 배달만 거른다(11/10 확인). 그래서 거절은 가짜로 만든다."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        with conn, conn.makefile("rb") as f:
            while head := f.read(1):
                size, mul = 0, 1
                while True:  # 남은 길이 (가변 길이 정수)
                    b = f.read(1)[0]
                    size, mul = size + (b & 0x7F) * mul, mul * 128
                    if not b & 0x80:
                        break
                body = f.read(size)
                kind = head[0] >> 4
                if kind == 1:  # CONNECT → CONNACK 성공
                    conn.sendall(bytes([0x20, 3, 0, 0, 0]))
                elif kind == 8:  # SUBSCRIBE → SUBACK 같은 packet id, 이유 코드 0x87
                    conn.sendall(bytes([0x90, 4, body[0], body[1], 0, 0x87]))

    threading.Thread(target=serve, daemon=True).start()
    yield srv.getsockname()[1]
    srv.close()


def test_refused_subscribe_on_broker_is_error(refusing_broker, tmp_path):
    out = tmp_path / "rtt.json"
    t0 = time.monotonic()
    assert mqtt_rtt.main(["--host", "127.0.0.1", "--port", str(refusing_broker), "--count", "1", "--name", "t",
                          "--out", str(out)]) == 1
    assert time.monotonic() - t0 < mqtt_rtt.CONNECT_WAIT  # 시간 초과가 아니라 SUBACK 을 보고 끝났다
    error = json.loads(out.read_text())["error"]
    assert "구독 거절" in error and "Not authorized" in error
