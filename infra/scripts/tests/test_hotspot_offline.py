# test_hotspot_offline.py: hotspot_offline.sh 상태 확인 흐름 시험 (S15P31E111-215)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests/test_hotspot_offline.py -q
#
# Wi-Fi·sudo·systemd 없이 돈다. fake_air.py 를 nmcli·ip·ping·iw 등의 이름으로 PATH 앞에 두고, 진행자·참여자가 상태 파일 하나(공기)를 같이 쓴다.
# 시간은 HOTSPOT_MINUTE 로 줄인다(1이면 1분 = 1초): F=5 는 망이 선 뒤 5초, 참여자 찾기 시한 5초, 진행자 기다림 2초.
# 1883 확인은 진짜 TCP 다: HOTSPOT_GW=127.0.0.1 로 두고 시험이 연 포트에 붙는다.
# 시각 비교는 가짜 명령 기록(calls-<단말>.log)과 가짜 시나리오 기록(payload-<단말>.log)의 epoch 초로 한다. run.log 는 초 단위라 순서만 본다.

import getpass
import json
import os
import re
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
HO = HERE.parent / "hotspot_offline.sh"
SELFNET = HERE.parent / "selfnet.sh"
NAMES = ("nmcli", "ip", "ping", "iw", "systemctl", "systemd-run", "runuser", "id", "getent", "timedatectl",
         "mosquitto", "mosquitto_sub", "ss")
PSK = "pskpskpsk"
USER = "nobody" if os.geteuid() == 0 else getpass.getuser()   # CI 는 root 로 돈다. 단말 사용자는 root 가 아니어야 한다
HOME_UUID = "home-uuid"
JOIN_UUID = "e111-join-uuid"

# 가짜 시나리오: 시작·끝 시각과 그때 이 단말의 연결을 남긴다. 끝 신호는 sleep 을 기다리는 동안 받는다
PAYLOAD = r"""#!/usr/bin/env bash
out="$(dirname "$FAKE_AIR")/payload-$FAKE_DEV.log"
net() { nmcli -t -f UUID,DEVICE con show --active | cut -d: -f1; }
echo "start $(date +%s.%N) $(net) $E111_BROKER $E111_HOTSPOT_GUARD_AT" >>"$out"
trap 'echo "stop $(date +%s.%N) $(net)" >>"$out"; exit 0' TERM
while :; do sleep 0.1 & wait $!; done
"""


class Air:
    """단말들이 같이 쓰는 무선. listen=False 면 1883 이 닫혀 있다(mosquitto 가 안 뜬 것)."""

    def __init__(self, tmp_path, listen=True):
        self.dir = tmp_path
        self.bin = tmp_path / "bin"
        self.bin.mkdir()
        for name in NAMES:
            path = self.bin / name
            path.write_text(f'#!/bin/sh\nFAKE_NAME={name} exec python3 -I -S "{HERE / "fake_air.py"}" "$@"\n', encoding="utf-8")
            path.chmod(0o755)
        self.state = tmp_path / "air.json"
        self.leases = tmp_path / "leases"
        self.leases.write_text("")
        self.payload = tmp_path / "payload.sh"
        self.payload.write_text(PAYLOAD)
        self.t0 = time.time()
        self.state.write_text(json.dumps({"t0": self.t0, "psk": PSK, "ap_on": False, "stations": {}, "devs": {},
                                          "up_delay": 0.2, "mosquitto": "active"}))
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.stop = threading.Event()
        if listen:
            self.sock.listen(64)
            self.sock.settimeout(0.2)
            threading.Thread(target=self._accept, daemon=True).start()
        else:
            self.sock.close()   # 아무도 안 듣는 포트 → 연결 거부

    def _accept(self):
        while not self.stop.is_set():
            try:
                conn, _ = self.sock.accept()
                conn.close()
            except OSError:
                pass

    def close(self):
        self.stop.set()
        self.sock.close()

    def update(self, **fields):
        st = json.loads(self.state.read_text())
        st.update(fields)
        self.state.write_text(json.dumps(st))

    def read(self):
        return json.loads(self.state.read_text())

    def device(self, name, mac, ip):
        return Dev(self, name, mac, ip)


class Dev:
    def __init__(self, air, name, mac, ip):
        self.air, self.name = air, name
        self.home = air.dir / name / "home"
        self.home.mkdir(parents=True)
        self.logroot = air.dir / name / "log"
        st = air.read()
        st["devs"][name] = {"mac": mac, "ip": ip, "active": HOME_UUID, "profiles": {
            HOME_UUID: {"id": "SSAFY_202", "ssid": "SSAFY_202", "autoconnect": "yes", "mode": "infrastructure", "psk_flags": "0"}}}
        air.state.write_text(json.dumps(st))

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("HOTSPOT_", "E111_", "SUDO_"))}
        env.update({
            "PATH": f"{self.air.bin}:{os.environ['PATH']}", "FAKE_AIR": str(self.air.state), "FAKE_DEV": self.name,
            "FAKE_HOME": str(self.home), "SUDO_USER": USER, "LANG": "C.UTF-8",
            "HOTSPOT_MINUTE": "1", "HOTSPOT_TICK": "0.2", "HOTSPOT_INTERVAL": "1",
            "HOTSPOT_GW": "127.0.0.1", "HOTSPOT_MQTT_PORT": str(self.air.port), "HOTSPOT_LOG_ROOT": str(self.logroot),
            "HOTSPOT_LEASES": str(self.air.leases), "HOTSPOT_PY": str(self.air.dir / "no-python"),
            "E111_COMMON": str(self.air.dir / "no-common.json"),
        })
        env.update(extra)
        return env

    def start(self, role, *args, payload=True, cwd=None, **env):
        cmd = ["bash", str(HO), role, *args, *(["--", "bash", str(self.air.payload)] if payload else [])]
        return self.popen(cmd, cwd=cwd, **env)

    def popen(self, cmd, cwd=None, **env):
        # 새 세션: 터미널이 없으니 hotspot_offline.sh 가 PSK 를 표준 입력에서 읽는다
        return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=self.env(**env), start_new_session=True, cwd=cwd)

    @staticmethod
    def started(proc):
        out, _ = proc.communicate(input=f"{PSK}\n{PSK}\n", timeout=30)
        assert proc.returncode == 0, out
        return out

    def run(self):
        runs = sorted(self.logroot.glob("*-*"))
        assert runs, f"{self.logroot} 에 실행 폴더가 없다"
        return runs[-1]

    def pid(self):
        return int((self.run() / "main.pid").read_text())

    def wait_for(self, phrase, timeout=20):   # 「HH:MM:SS <phrase>」 줄이 나올 때까지
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if any(re.match(r"\d\d:\d\d:\d\d " + re.escape(phrase), line) for line in self.lines()):
                return
            time.sleep(0.05)
        raise AssertionError(f"{self.name} run.log 에 {phrase!r} 로 시작하는 줄이 없다:\n{self.log()}")

    def wait_end(self, timeout=40):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if (self.run() / "summary.md").exists() and not alive(self.pid()) and "사본" in self.log():
                return
            time.sleep(0.1)
        raise AssertionError(f"{self.name} 본 실행이 안 끝났다:\n{self.log()}")

    def log(self):
        path = self.run() / "run.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def lines(self):
        return self.log().splitlines()

    def index(self, phrase):   # 「HH:MM:SS <phrase>…」 로 시작하는 첫 줄 (미리보기의 흐름 설명 줄은 들여 써서 안 걸린다)
        for i, line in enumerate(self.lines()):
            if re.match(r"\d\d:\d\d:\d\d " + re.escape(phrase), line):
                return i
        raise AssertionError(f"{self.name} run.log 에 {phrase!r} 로 시작하는 줄이 없다:\n{self.log()}")

    def second(self, phrase):   # run.log 줄의 HH:MM:SS → 하루 안의 초
        h, m, s = map(int, self.lines()[self.index(phrase)][:8].split(":"))
        return h * 3600 + m * 60 + s

    def calls(self):
        path = self.air.dir / f"calls-{self.name}.log"
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            t, rest = line.split(" ", 1)
            out.append((float(t), rest))
        return out

    def first_call(self, text, after=0.0):
        for t, c in self.calls():
            if t >= after and text in c:
                return t
        raise AssertionError(f"{self.name} 가 {text!r} 를 안 불렀다")

    def payload(self):   # [(start|stop, epoch, 연결 uuid)]
        path = self.air.dir / f"payload-{self.name}.log"
        if not path.exists():
            return []
        return [(w[0], float(w[1]), w[2] if len(w) > 2 else "") for w in (line.split() for line in path.read_text().splitlines())]

    def payload_at(self, kind, timeout=5):   # 시나리오가 「시나리오 시작」 줄보다 조금 늦게 적는다
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for k, t, net in self.payload():
                if k == kind:
                    return t, net
            time.sleep(0.05)
        raise AssertionError(f"{self.name} 시나리오 {kind} 기록이 없다: {self.payload()}")


def alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def in_order(dev, *phrases):
    idx = [dev.index(p) for p in phrases]
    assert idx == sorted(idx), f"{dev.name} 순서가 다르다 {list(zip(phrases, idx))}:\n{dev.log()}"


@pytest.fixture
def air(tmp_path):
    a = Air(tmp_path)
    yield a
    a.close()


# ---------- 바로 붙음 · 끝 끊김 10초 안 (진행자와 참여자를 같이 띄운다) ----------

def test_host_and_participant_start_on_state_and_end_within_10s(air):
    host = air.device("host", "02:00:00:00:00:01", "192.168.30.58")
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    air.leases.write_text("0 02:00:00:00:00:02 10.42.0.33 ssafy-02 *\n")
    t_start = time.time()
    procs = [join.start("join", "--for", "5", HOTSPOT_MINUTE="2"), host.start("host", "--for", "5", HOTSPOT_MINUTE="2")]
    outs = [Dev.started(p) for p in procs]
    assert "본 실행이 떨어져 나가 돈다" in outs[1]
    host.wait_end()
    join.wait_end()

    # 시작: 고정 대기 없이 상태 확인으로 넘어간다. 11/10 은 핫스팟 뒤 2분 54초를 그냥 기다렸다
    in_order(host, "핫스팟 켬", "AP·브로커 확인", "시나리오 시작", "끝냄", "참여자 0대", "핫스팟 끔", "SSAFY_202 복귀 확인", "시나리오 끝냄")
    in_order(join, "E111-TEST 찾는 중", "E111-TEST 보임", "E111-TEST 에 붙음", "127.0.0.1 ping·", "시나리오 시작",
             "끝냄", "SSAFY_202 복귀 확인", "시나리오 끝냄")
    host_go, _ = host.payload_at("start")
    join_go, join_net = join.payload_at("start")
    assert join_net == JOIN_UUID   # 브로커 전환은 붙고 확인한 뒤
    assert host_go - t_start < 6, "진행자: 띄운 뒤 백엔드 전환까지"
    assert join_go - host_go < 3, "참여자: 핫스팟이 선 뒤 백엔드 전환까지"
    assert join.first_call(f"con up uuid {JOIN_UUID}") >= host.first_call("con up e111-hotspot")   # 보이기 전에는 붙지 않는다

    # 끝: 참여자는 SSAFY_202 를 확인한 뒤 백엔드를 되돌린다. 진행자는 참여자가 떠난 뒤 핫스팟을 끈다
    leave = join.first_call(f"con up uuid {HOME_UUID}", after=join_go)
    join_stop, join_net = join.payload_at("stop")
    host_off = host.first_call("con down e111-hotspot", after=host_go)
    host_stop, host_net = host.payload_at("stop")
    assert join_net == HOME_UUID and host_net == HOME_UUID
    assert join_stop > leave and host_off >= leave - 0.5
    assert host_off - leave < 3, "참여자가 떠난 뒤 진행자가 핫스팟을 끄기까지"
    assert max(join_stop, host_stop) - leave < 10, "끝 끊김: 참여자가 떠난 때부터 두 백엔드가 SSAFY_202 쪽으로 다시 뜰 때까지"

    # PSK 는 명령줄에 안 나오고 passwd-file 로만 간다
    for dev in (host, join):
        assert all(PSK not in c for _, c in dev.calls())
    assert air.read().get("psk_bad", 0) == 0

    # 복귀 보증은 시작 기준 F+10분 (1분 = 2초 → 30초)
    run_arg = [c for _, c in join.calls() if c.startswith("systemd-run") and "guard" in c][0]
    assert "--on-active=30s" in run_arg or "--on-active=29s" in run_arg, run_arg
    # 로그는 root 소유 자리, 끝난 뒤 사용자 홈에 진짜 폴더로 사본
    for dev in (host, join):
        copy = dev.home / "e111-hotspot" / dev.run().name
        assert copy.is_dir() and not copy.is_symlink()
        assert (copy / "summary.md").read_text() == (dev.run() / "summary.md").read_text()
    summary = (join.run() / "summary.md").read_text()
    for phrase in ("E111-TEST 보임", "E111-TEST 에 붙음", "ping·", "시나리오 시작", "SSAFY_202 복귀 확인", "시나리오 끝냄"):
        assert phrase in summary, summary
    assert "monitor: 동시 접속 최대 1대" in (host.run() / "summary.md").read_text()


# ---------- SSID 늦게 보임 ----------

def test_participant_keeps_scanning_until_ssid_appears_then_off(air):
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    air.update(ssid_at=2.5)
    Dev.started(join.start("join", "--for", "20"))
    join.wait_for("시나리오 시작")
    seen = air.t0 + 2.5
    first_try = join.first_call(f"con up uuid {JOIN_UUID}")
    assert first_try >= seen - 0.05, "보이기 전에 붙으려 했다"
    assert first_try - seen < 1.5, "보인 뒤 붙기까지"
    scans = [t for t, c in join.calls() if "wifi list" in c and t < seen]
    assert len(scans) >= 3, "보일 때까지 다시 스캔해야 한다"
    go, _ = join.payload_at("start")
    assert go - seen < 2.5

    (join.run() / "stop").touch()   # selfnet.sh off 가 하는 일
    t_off = time.time()
    join.wait_end()
    assert "끝냄" in join.log() and "(off)" in join.log()
    stop, net = join.payload_at("stop")
    assert net == HOME_UUID and stop - t_off < 4


def test_participant_gives_up_when_ssid_never_seen(air):
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    # root 로 도는 시작 확인이 common.json 을 python 으로 읽는다. sudo 는 현재 폴더를 그대로 둔다 → 거기 둔 json.py 를 안 읽어야 한다
    cwd = air.dir / "cwd"
    cwd.mkdir()
    (cwd / "json.py").write_text(f"open({str(air.dir / 'planted')!r}, 'w').write('ran')\n")
    common = air.dir / "common.json"
    common.write_text(json.dumps({"mqtt": {"host": "10.42.0.1"}}))
    t = time.time()
    Dev.started(join.start("join", "--for", "20", cwd=cwd, E111_COMMON=str(common)))
    join.wait_end()
    assert time.time() - t < 15   # 찾기 시한 5분(=5초) 뒤 바로 끝난다. F(20)를 기다리지 않는다
    assert "E111-TEST 에 못 붙었다" in join.log()
    assert join.payload() == []
    assert not any(f"con up uuid {JOIN_UUID}" in c for _, c in join.calls())
    assert any(c.startswith("systemctl stop e111-hotspot-guard-") for _, c in join.calls())   # 집에 있으니 복귀 보증 취소
    assert not (air.dir / "planted").exists()


def test_participant_ends_when_hotspot_disappears(air):
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    air.update(ssid_at=0)
    Dev.started(join.start("join", "--for", "20"))
    join.wait_for("시나리오 시작")
    gone = time.time()
    air.update(hide_at=gone - air.t0)   # 진행자가 먼저 끝나 핫스팟이 사라졌다
    join.wait_end()
    assert "E111-TEST 에서 떨어짐" in join.log() and "넘게 없음" in join.log()
    stop, net = join.payload_at("stop")
    assert net == HOME_UUID and stop - gone < 6


def test_signal_ends_like_off(air):
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    air.update(ssid_at=0)
    Dev.started(join.start("join", "--for", "20"))
    join.wait_for("시나리오 시작")
    os.kill(join.pid(), signal.SIGTERM)
    join.wait_end()
    assert "(신호)" in join.log()
    in_order(join, "끝냄", "SSAFY_202 복귀 확인", "시나리오 끝냄")
    assert join.payload_at("stop")[1] == HOME_UUID


# ---------- 진행자 끝: 참여자 0대 또는 시한 ----------

@pytest.mark.parametrize("name, waits", [("ssafy-02", True), ("DESKTOP-E111", False)])
def test_host_waits_only_for_terminals(air, name, waits):
    host = air.device("host", "02:00:00:00:00:01", "192.168.30.58")
    air.update(ghosts={"02:00:00:00:00:09": "ghost"})   # 핫스팟에 붙어 끝까지 안 떠나는 기기
    air.leases.write_text(f"0 02:00:00:00:00:09 10.42.0.50 {name} *\n")
    Dev.started(host.start("host", "--for", "5"))
    host.wait_end()
    waited = host.second("핫스팟 끔") - host.second("끝냄")
    if waits:
        assert "참여자 기다림 시한 지남" in host.log() and "남은 1대" in host.log()
        assert waited >= 2   # 시한 2분(=2초)
    else:
        assert "참여자 0대" in host.log()   # 관제 노트북은 기다리지 않는다
        assert waited <= 1
    assert host.payload_at("stop")[1] == HOME_UUID


def test_host_without_broker_ends_without_payload(tmp_path):
    air = Air(tmp_path, listen=False)
    host = air.device("host", "02:00:00:00:00:01", "192.168.30.58")
    Dev.started(host.start("host", "--for", "5"))
    host.wait_end()
    assert "AP·브로커 확인 실패" in host.log()
    assert host.payload() == []
    in_order(host, "핫스팟 켬", "AP·브로커 확인 실패", "핫스팟 끔", "SSAFY_202 복귀 확인")


# ---------- selfnet.sh 와 같이: on → 백엔드 전환 → off → SSAFY_202 뒤 백엔드 되돌림 ----------

def test_selfnet_on_off_restores_backend_after_network(air):
    join = air.device("join", "02:00:00:00:00:02", "192.168.30.84")
    air.update(ssid_at=0)
    conf = join.home / ".config/e111"
    conf.mkdir(parents=True)
    (conf / "device.json").write_text(json.dumps({"schema": 1, "device_id": "ssafy-02", "role": "participant"}))
    original = 'E111_BACKEND_ARGS="--host 192.168.30.58 --mic"\n'
    (conf / "backend.env").write_text(original)
    env = {"E111_SELFNET_HOME": str(join.home), "E111_SELFNET_UNIT_DIR": str(air.dir / "units"),
           "E111_SELFNET_LIB": str(air.dir / "no-lib")}
    out = Dev.started(join.popen(["bash", str(SELFNET), "on", "--for", "20"], **env))
    assert "hotspot_offline.sh join --for 20" in out
    join.wait_for("시나리오 시작")
    end = time.monotonic() + 10
    while "127.0.0.1" not in (conf / "backend.env").read_text() and time.monotonic() < end:
        time.sleep(0.05)
    assert (conf / "backend.env").read_text() == 'E111_BACKEND_ARGS="--mic --host 127.0.0.1"\n'
    # 복원 타이머는 backend.env 를 바꾼 뒤 백엔드 재시작 다음에 건다(selfnet.sh payload_setup 순서). 바로 보면 그 사이에 걸린다.
    # 직렬에서는 틈이 짧아 지나가고 pytest -n 2(CI) 에서 fail 났다 (-214, 파이프라인 287794)
    end = time.monotonic() + 10
    while not (timer := [c for _, c in join.calls() if "systemd-run --user --unit=e111-selfnet-restore.service" in c]) \
            and time.monotonic() < end:
        time.sleep(0.05)
    assert timer, join.calls()
    secs = int(timer[0].split("--on-active=")[1].split("s")[0])
    assert 29 <= secs <= 33, timer   # 복귀 보증(시작+30) 2분(=2초) 뒤

    r = subprocess.run(["bash", str(SELFNET), "off"], capture_output=True, text=True, timeout=30, env=join.env(**env))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "끝내라고 표시함" in r.stdout
    join.wait_end()
    assert (conf / "backend.env").read_text() == original
    home = join.first_call(f"con up uuid {HOME_UUID}", after=join.first_call(f"con up uuid {JOIN_UUID}"))
    assert join.first_call("systemctl --user restart e111-backend.service", after=home) > home   # 망 먼저, 백엔드 나중
