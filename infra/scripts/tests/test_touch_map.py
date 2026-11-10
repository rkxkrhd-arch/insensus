# test_touch_map.py: 터치 매핑 자동 맞춤(touch_map.sh)과 kiosk.sh·e111 touch 연결 시험 (S15P31E111-69)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts -q
#
# Pi·labwc 없이 돈다. 가짜 /sys/class/drm 트리와 가짜 rc.xml 을 임시 폴더에 만들고 스크립트를 bash 로 실제로 돌린다.
# labwc 는 이름이 labwc 인 작은 sh 스크립트로 흉내 낸다(/proc/PID/comm = labwc, SIGHUP 을 받으면 파일에 한 줄).
# rc.xml 은 지시서의 <touch deviceName="ADS7846 Touchscreen" mapToOutput=…/> 줄을 바탕으로 만든 것이고 단말 원본 사본이 아니다.

import fcntl
import os
import socket
import subprocess
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
TOUCH_MAP = SCRIPTS / "touch_map.sh"
KIOSK = SCRIPTS / "kiosk.sh"
E111 = SCRIPTS / "e111"

RC = """<?xml version="1.0" encoding="UTF-8"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
  <keyboard>
    <keybind key="W-Return"><action name="Execute" command="lxterminal"/></keybind>
  </keyboard>
  <touch deviceName="ADS7846 Touchscreen" mapToOutput="{out}" mouseEmulation="yes"/>
  <libinput>
    <device category="touch"><calibrationMatrix>1 0 0 0 1 0</calibrationMatrix></device>
  </libinput>
</openbox_config>
"""
NO_TOUCH = RC.replace('  <touch deviceName="ADS7846 Touchscreen" mapToOutput="{out}" mouseEmulation="yes"/>\n', "")
NO_MAP = RC.replace(' mapToOutput="{out}"', "")


def _pgrep_labwc():
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "labwc"], capture_output=True).returncode == 0


# pgrep 경로는 이 uid 의 labwc 를 이름으로 찾는다. 같은 PC 에서 세션 둘이 이 시험을 같이 돌리면 서로의 가짜 labwc 에
# SIGHUP 을 보내 fail 한다(11/10 두 사본 동시 10회: 20번 중 9번). 그래서 이 파일의 시험은 PC 전체에서 하나씩 돈다
LOCK = Path(f"/tmp/e111-test-touch-map-{os.getuid()}.lock")


@pytest.fixture(autouse=True)
def one_run_at_a_time():
    with open(LOCK, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


# 개발 PC 에 진짜 labwc 가 돌면 pgrep 으로 찾는 시험이 그 labwc 에도 SIGHUP 을 보낸다 → 그 시험만 건너뛴다.
# 잠금을 잡은 뒤에 본다. 그 전에 보면 다른 세션의 가짜 labwc 를 진짜로 알고 건너뛴다
@pytest.fixture
def no_real_labwc(one_run_at_a_time):
    if _pgrep_labwc():
        pytest.skip("이 PC 에 진짜 labwc 가 돈다 (pgrep 경로가 그것도 건드림)")


def wait_for(cond, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return cond()


class FakeLabwc:
    """comm 이 labwc 인 프로세스. SIGHUP 을 받을 때마다 hup 파일에 한 줄 적는다."""

    def __init__(self, tmp):
        exe = tmp / "bin" / "labwc"
        exe.parent.mkdir(exist_ok=True)
        exe.write_text("#!/bin/sh\ntrap 'echo hup >>\"$1\"' HUP\n: >\"$1.ready\"\nwhile :; do sleep 0.05; done\n")
        exe.chmod(0o755)
        self.file = tmp / "hup"
        self.proc = subprocess.Popen([str(exe), str(self.file)])
        self.pid = self.proc.pid
        assert wait_for(lambda: Path(f"{self.file}.ready").exists())  # trap 을 건 뒤에 보내야 죽지 않는다
        assert Path(f"/proc/{self.pid}/comm").read_text().strip() == "labwc"

    def hups(self, expect=1):
        wait_for(lambda: self.count() >= expect, timeout=2.0 if expect else 0.3)
        return self.count()

    def count(self):
        return len(self.file.read_text().splitlines()) if self.file.exists() else 0

    def stop(self):
        self.proc.kill()
        self.proc.wait()


class Rig:
    def __init__(self, tmp):
        self.tmp = tmp
        self.drm = tmp / "drm"
        self.drm.mkdir()
        # 실제 Pi 5 처럼 HDMI 가 아닌 항목도 둔다. 글롭이 HDMI-A 만 보는지
        (self.drm / "card0").mkdir()
        (self.drm / "card1-Writeback-1").mkdir()
        (self.drm / "card1-Writeback-1" / "status").write_text("unknown\n")
        self.home = tmp / "home"
        self.rc = self.home / ".config" / "labwc" / "rc.xml"
        self.rc.parent.mkdir(parents=True)
        self.bak = Path(f"{self.rc}.bak-touch")
        self.labwc = None
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "E111_DRM_DIR": str(self.drm)}

    def ports(self, states):
        for port, state in states.items():
            d = self.drm / f"card1-{port}"
            d.mkdir(exist_ok=True)
            (d / "status").write_text(state + "\n")

    def write_rc(self, text):
        self.rc.write_text(text)
        self.rc.chmod(0o644)

    def start_labwc(self, set_pid=True):
        self.labwc = FakeLabwc(self.tmp)
        if set_pid:
            self.env["LABWC_PID"] = str(self.labwc.pid)
        return self.labwc

    def run(self, *args, script=TOUCH_MAP, env=None):
        return subprocess.run(["bash", str(script), *args], env={**self.env, **(env or {})},
                              capture_output=True, text=True, timeout=30)


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path)
    yield r
    if r.labwc:
        r.labwc.stop()


# ---------- 연결 하나 → 바꾼다 ----------


@pytest.mark.parametrize("screen, old", [("HDMI-A-1", "HDMI-A-2"), ("HDMI-A-2", "HDMI-A-1")])
def test_one_connected_rewrites_touch_line_backs_up_and_reloads(rig, screen, old):
    rig.ports({screen: "connected", old: "disconnected"})
    rig.write_rc(RC.format(out=old))
    labwc = rig.start_labwc()
    r = rig.run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert rig.rc.read_text() == RC.format(out=screen)  # <touch 줄의 값만 바뀌고 나머지는 글자 그대로
    assert rig.bak.read_text() == RC.format(out=old)
    assert (rig.rc.stat().st_mode & 0o777) == 0o644  # mktemp 의 0600 이 남지 않는다
    assert labwc.hups() == 1
    assert r.stdout.splitlines() == [
        f"touch_map: mapToOutput {old} → {screen} (백업 {rig.bak}), labwc 다시 읽음(SIGHUP pid {labwc.pid})"]
    assert set(rig.rc.parent.iterdir()) == {rig.rc, rig.bak}  # 임시 파일(rc.xml.XXXXXX) 안 남음


def test_backup_is_taken_only_once(rig):
    rig.ports({"HDMI-A-1": "connected", "HDMI-A-2": "disconnected"})
    rig.write_rc(RC.format(out="HDMI-A-2"))
    rig.start_labwc()
    assert rig.run().returncode == 0
    # 첫 SIGHUP 을 받은 뒤에 다음 것을 보낸다. 가짜 labwc(sh)가 trap 을 돌리기 전에 둘째가 오면 신호가 하나로 합쳐진다
    assert rig.labwc.hups(1) == 1
    rig.ports({"HDMI-A-1": "disconnected", "HDMI-A-2": "connected"})  # 케이블을 옮겨 꽂고 다시
    assert rig.run().returncode == 0
    assert rig.rc.read_text() == RC.format(out="HDMI-A-2")
    assert rig.bak.read_text() == RC.format(out="HDMI-A-2")  # 두 번째 실행 전 내용(A-1)으로 덮지 않았다
    assert rig.labwc.hups(2) == 2


# ---------- 바꾸지 않는 경우: 파일·백업·SIGHUP 모두 없음, 한 줄만 ----------


def assert_untouched(rig, r, before, code, words):
    assert r.returncode == code, r.stdout + r.stderr
    assert rig.rc.read_text() == before
    assert not rig.bak.exists()
    assert rig.labwc.hups(0) == 0
    lines = r.stdout.splitlines()
    assert len(lines) == 1 and words in lines[0], r.stdout
    assert r.stderr == ""


def test_both_connected_leaves_rc_alone(rig):
    rig.ports({"HDMI-A-1": "connected", "HDMI-A-2": "connected"})
    before = RC.format(out="HDMI-A-2")
    rig.write_rc(before)
    rig.start_labwc()
    assert_untouched(rig, rig.run(), before, 1, "2개 연결(HDMI-A-1 HDMI-A-2)")


@pytest.mark.parametrize("states", [{}, {"HDMI-A-1": "disconnected", "HDMI-A-2": "disconnected"},
                                    {"HDMI-A-1": "unknown", "HDMI-A-2": "disconnected"}])
def test_none_connected_leaves_rc_alone(rig, states):
    rig.ports(states)
    before = RC.format(out="HDMI-A-1")
    rig.write_rc(before)
    rig.start_labwc()
    assert_untouched(rig, rig.run(), before, 1, "연결된 HDMI 없음")


def test_already_same_does_nothing(rig):
    rig.ports({"HDMI-A-1": "disconnected", "HDMI-A-2": "connected"})
    before = RC.format(out="HDMI-A-2")
    rig.write_rc(before)
    mtime = rig.rc.stat().st_mtime_ns
    rig.start_labwc()
    assert_untouched(rig, rig.run(), before, 0, "이미 맞음: mapToOutput=HDMI-A-2")
    assert rig.rc.stat().st_mtime_ns == mtime


def test_no_touch_line_is_not_created(rig):
    rig.ports({"HDMI-A-1": "connected"})
    rig.write_rc(NO_TOUCH)
    rig.start_labwc()
    assert_untouched(rig, rig.run(), NO_TOUCH, 1, "<touch 줄 없음")
    assert "<touch" not in rig.rc.read_text()


def test_touch_without_map_to_output_gets_no_new_attribute(rig):
    rig.ports({"HDMI-A-1": "connected"})
    before = NO_MAP.format()
    rig.write_rc(before)
    rig.start_labwc()
    assert_untouched(rig, rig.run(), before, 1, "mapToOutput 없음")


def test_missing_rc_xml_is_not_created(rig):
    rig.ports({"HDMI-A-1": "connected"})
    rig.start_labwc()
    r = rig.run()
    assert r.returncode == 1 and "rc.xml 없음" in r.stdout
    assert not rig.rc.exists() and not rig.bak.exists()


def test_check_only_reads(rig):
    rig.ports({"HDMI-A-1": "connected", "HDMI-A-2": "disconnected"})
    before = RC.format(out="HDMI-A-2")
    rig.write_rc(before)
    rig.start_labwc()
    assert_untouched(rig, rig.run("--check"), before, 0, "바꿀 것: mapToOutput HDMI-A-2 → HDMI-A-1 (--check, 안 씀)")


# ---------- labwc 를 다시 읽게 하는 길 ----------


@pytest.mark.usefixtures("no_real_labwc")
def test_without_labwc_pid_finds_my_labwc_by_name(rig):
    """SSH(e111 touch)에서는 LABWC_PID 가 없다 → 내 uid 의 labwc 를 이름으로 찾는다"""
    rig.ports({"HDMI-A-1": "connected"})
    rig.write_rc(RC.format(out="HDMI-A-2"))
    labwc = rig.start_labwc(set_pid=False)
    r = rig.run()
    assert r.returncode == 0
    assert labwc.hups() == 1
    assert f"SIGHUP pid {labwc.pid}" in r.stdout


@pytest.mark.usefixtures("no_real_labwc")
def test_stale_labwc_pid_of_other_process_gets_no_sighup(rig):
    """LABWC_PID 가 낡아 다른 프로세스 번호가 되었으면 그 프로세스에 SIGHUP 을 보내지 않는다(받으면 죽는다)"""
    rig.ports({"HDMI-A-1": "connected"})
    rig.write_rc(RC.format(out="HDMI-A-2"))
    labwc = rig.start_labwc(set_pid=False)
    other = subprocess.Popen(["sleep", "30"])
    try:
        r = rig.run(env={"LABWC_PID": str(other.pid)})
        assert r.returncode == 0
        assert labwc.hups() == 1
        time.sleep(0.2)
        assert other.poll() is None  # 아직 살아 있다
    finally:
        other.kill()
        other.wait()


@pytest.mark.usefixtures("no_real_labwc")
def test_no_labwc_running_still_writes(rig):
    rig.ports({"HDMI-A-1": "connected"})
    rig.write_rc(RC.format(out="HDMI-A-2"))
    r = rig.run()
    assert r.returncode == 0
    assert rig.rc.read_text() == RC.format(out="HDMI-A-1")
    assert r.stdout.strip().endswith("labwc 프로세스 없음 → 다음 labwc 시작 때 읽힘")


# ---------- kiosk.sh 가 부르고, 실패해도 Chromium 은 뜬다 ----------


def kiosk_env(tmp_path):
    """가짜 chromium 과 빈 XDG_RUNTIME_DIR. 돌려준 run 폴더에 wayland-0 소켓을 만들면 kiosk.sh 가 지나간다"""
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "chromium").write_text(f"#!/bin/sh\necho \"$@\" >'{tmp_path}/chromium.args'\n")
    (stub / "chromium").chmod(0o755)
    return run, {"PATH": f"{stub}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(run), "WAYLAND_DISPLAY": "wayland-0",
                 "E111_COMMON": str(tmp_path / "none.json"), "E111_KIOSK_WAIT_S": "0"}


def wayland_socket(run):
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(str(run / "wayland-0"))  # kiosk.sh 는 [ -S 소켓 ] 만 본다
    return sock


@pytest.mark.parametrize("states, start, end, words", [
    ({"HDMI-A-1": "connected", "HDMI-A-2": "disconnected"}, "HDMI-A-2", "HDMI-A-1", "mapToOutput HDMI-A-2 → HDMI-A-1"),
    ({"HDMI-A-1": "connected", "HDMI-A-2": "connected"}, "HDMI-A-2", "HDMI-A-2", "그대로 둠"),
])
def test_kiosk_runs_touch_map_then_chromium(rig, tmp_path, states, start, end, words):
    rig.ports(states)
    rig.write_rc(RC.format(out=start))
    rig.start_labwc()
    run, env = kiosk_env(tmp_path)
    sock = wayland_socket(run)
    try:
        r = rig.run(script=KIOSK, env=env)
    finally:
        sock.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert rig.rc.read_text() == RC.format(out=end)
    out = r.stdout.splitlines()
    i = next(n for n, line in enumerate(out) if line.startswith("touch_map:"))
    assert words in out[i]
    assert any("화면:" in line for line in out[i + 1:])  # 터치 맞춤 → 화면 로그 순서
    assert "--kiosk" in (tmp_path / "chromium.args").read_text()


def test_kiosk_runs_touch_map_only_after_the_wayland_socket(rig, tmp_path):
    """labwc 는 SIGHUP 처리기를 건 뒤에 소켓을 만든다. 그 전에 SIGHUP 을 받으면 labwc 가 죽는다 → 소켓을 본 뒤에만 부른다"""
    rig.ports({"HDMI-A-1": "connected", "HDMI-A-2": "disconnected"})
    rig.write_rc(RC.format(out="HDMI-A-2"))
    labwc = rig.start_labwc()
    run, env = kiosk_env(tmp_path)
    p = subprocess.Popen(["bash", str(KIOSK)], env={**rig.env, **env}, stdout=subprocess.PIPE, text=True)
    sock = None
    try:
        time.sleep(1.5)  # kiosk.sh 는 1초마다 소켓을 본다
        assert labwc.hups(0) == 0 and rig.rc.read_text() == RC.format(out="HDMI-A-2"), "소켓이 생기기 전에 터치 맞춤이 돌았다"
        sock = wayland_socket(run)
        out, _ = p.communicate(timeout=20)
    finally:
        p.kill()
        p.wait()
        if sock:
            sock.close()
    assert p.returncode == 0, out
    assert labwc.hups() == 1
    assert rig.rc.read_text() == RC.format(out="HDMI-A-1")


# ---------- e111 touch N ----------


def e111_env(tmp_path, refuse=""):
    """hosts.json 에 단말 둘, 가짜 ssh. 명령줄을 ssh.log 에 남기고, 대상에 refuse 가 들어 있으면 exit 1(touch_map 의 「그대로 둠」)"""
    hosts = tmp_path / "hosts.json"
    hosts.write_text('[\n  {"label": "1호기", "host": "10.0.0.1", "user": "ssafy-01"},\n'
                     '  {"label": "2호기", "host": "10.0.0.2", "user": "ssafy-02"}\n]\n')
    stub = tmp_path / "stub"
    stub.mkdir()
    log = tmp_path / "ssh.log"
    # 진짜 ssh 처럼 -n 이 없으면 표준 입력을 다 먹는다 → -n 을 빼면 반복문이 첫 단말에서 끝난다
    refuse_line = f"case \"$*\" in *'{refuse}'*) exit 1;; esac\n" if refuse else ""
    (stub / "ssh").write_text(f"#!/bin/sh\n[ \"$1\" = -n ] || cat >/dev/null\necho \"$*\" >>'{log}'\n{refuse_line}")
    (stub / "ssh").chmod(0o755)
    return log, {"PATH": f"{stub}:{os.environ['PATH']}", "HOME": str(tmp_path), "E111_HOSTS": str(hosts)}


def test_e111_touch_all_goes_on_after_a_device_leaves_it_alone(tmp_path):
    """touch_map.sh 의 exit 1(둘 다 연결·<touch 줄 없음)은 흔하다. 한 단말이 1 을 돌려줘도 다음 단말로 간다"""
    log, env = e111_env(tmp_path, refuse="10.0.0.1")
    r = subprocess.run(["bash", str(E111), "touch", "all", "--check"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    targets = [next(w for w in c.split() if "@" in w) for c in log.read_text().splitlines()]
    assert targets == ["ssafy-01@10.0.0.1", "ssafy-02@10.0.0.2"]


def test_e111_touch_sends_script_over_ssh(tmp_path):
    log, env = e111_env(tmp_path)

    r = subprocess.run(["bash", str(E111), "touch", "all", "--check"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    calls = log.read_text().splitlines()
    assert len(calls) == 2  # ssh -n 이라 첫 단말에서 반복이 끊기지 않는다
    for call, target in zip(calls, ["ssafy-01@10.0.0.1", "ssafy-02@10.0.0.2"]):
        assert call.startswith("-n ") and target in call
        assert call.endswith("bash ~/e111/infra/scripts/touch_map.sh --check")

    log.unlink()
    r = subprocess.run(["bash", str(E111), "touch", "2"], env=env, capture_output=True, text=True)
    assert r.returncode == 0
    assert log.read_text().splitlines() == [
        f"-n -o ConnectTimeout=8 -o ServerAliveInterval=15 -o StrictHostKeyChecking=accept-new ssafy-02@10.0.0.2 "
        f"bash ~/e111/infra/scripts/touch_map.sh "]
