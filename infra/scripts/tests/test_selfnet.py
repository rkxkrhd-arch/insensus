# test_selfnet.py: selfnet.sh 시험 (S15P31E111-63, -215)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests/test_selfnet.py -q
#
# Wi-Fi·sudo·systemd 없이 돈다. PATH 맨 앞에 가짜 nmcli·systemctl·ip 를 두고, 단말 사용자 홈은 임시 폴더다.
# 망을 실제로 바꾸는 hotspot_offline.sh(-155)는 가짜로 바꿔 「무엇을 넘겼나」만 본다. 그 스크립트 자체는 -155 시험 몫이다.
# conftest.py 를 두지 않는다: 같은 폴더에 -62·-65 가 각자 시험을 더한다.

import json
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "selfnet.sh"

FAKE = {
    "nmcli": r"""#!/bin/sh
echo "nmcli $*" >>"$FAKE_DIR/calls.log"
case "$*" in
  *"GENERAL.CONNECTION device show wlan0"*) echo "${FAKE_ACTIVE:-SSAFY_202}" ;;
  *"wifi list"*) printf '%s\n' SSAFY_202 ${FAKE_SSIDS:-} ;;
esac
""",
    "systemctl": r"""#!/bin/sh
echo "systemctl $*" >>"$FAKE_DIR/calls.log"
[ -z "${FAKE_SLOW:-}" ] || case "$*" in *"$FAKE_SLOW"*) sleep 1 ;; esac
case "$*" in
  *"is-active e111-backend.service"*) echo "${FAKE_BACKEND:-active}"; [ "${FAKE_BACKEND:-active}" = active ] ;;
  *list-timers*) printf '%s\n' "${FAKE_TIMERS:-}" ;;
  *) exit "${FAKE_SYSTEMCTL_RC:-0}" ;;
esac
""",
    "systemd-run": r"""#!/bin/sh
echo "systemd-run $*" >>"$FAKE_DIR/calls.log"
exit "${FAKE_RUN_RC:-0}"
""",
    "ip": r"""#!/bin/sh
echo "ip $*" >>"$FAKE_DIR/calls.log"
printf '%s\n' "${FAKE_ADDR:-}"
""",
    # hotspot_offline.sh 대신. selfnet.sh 가 진짜처럼 bash 로 부른다. 받은 인자를 한 줄 JSON 으로 남긴다
    "hotspot_offline.sh": r"""#!/usr/bin/env bash
python3 -I -c 'import json, sys; print(json.dumps(sys.argv[1:]))' "$@" >>"$FAKE_DIR/offline.args"
""",
}


class Lab:
    def __init__(self, tmp_path):
        self.home = tmp_path / "home"
        self.conf = self.home / ".config/e111"
        self.conf.mkdir(parents=True)
        self.fake = tmp_path / "fake"
        self.fake.mkdir()
        for name, body in FAKE.items():
            path = self.fake / name
            path.write_text(body, encoding="utf-8")
            path.chmod(0o755)
        self.benv = self.conf / "backend.env"
        self.orig = self.conf / "backend.env.selfnet-orig"
        self.absent = self.conf / "backend.env.selfnet-absent"
        self.common = tmp_path / "common.json"   # 없으면 백엔드는 localhost
        self.sum = self.conf / "backend.env.selfnet-sum"
        self.pidf = self.conf / "selfnet.payload"
        self.unit_dir = tmp_path / "units"
        self.unit = self.unit_dir / "e111-selfnet-restore.service"
        self.logroot = tmp_path / "log"   # hotspot_offline.sh 의 root 소유 로그 자리 (/var/log/e111-hotspot)
        self.lib = tmp_path / "lib"       # install_selfnet_sudo.sh 의 설치본 자리 (/usr/local/lib/e111-selfnet)
        self.role("participant")

    def role(self, role):
        data = {"schema": 1, "device_id": "ssafy-02"}
        if role:
            data["role"] = role
        (self.conf / "device.json").write_text(json.dumps(data), encoding="utf-8")

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if k != "SUDO_USER"}
        env.update({
            "PATH": f"{self.fake}:{os.environ['PATH']}",
            "FAKE_DIR": str(self.fake),
            "E111_SELFNET_HOME": str(self.home),
            "E111_SELFNET_TEST": "1",
            "E111_COMMON": str(self.common),
            "E111_HOTSPOT_OFFLINE": str(self.fake / "hotspot_offline.sh"),
            "E111_SELFNET_UNIT_DIR": str(self.unit_dir),
            "HOTSPOT_LOG_ROOT": str(self.logroot),
            "E111_SELFNET_LIB": str(self.lib),
        })
        env.update(extra)
        return env

    def run(self, *args, **env):
        return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=30, env=self.env(**env))

    def calls(self):
        path = self.fake / "calls.log"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def offline_args(self):
        path = self.fake / "offline.args"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def start_payload(self, *args, **env):
        # 새 세션: hotspot_offline.sh 처럼 그룹째 신호를 보내 볼 수 있게 (setsid)
        return subprocess.Popen(["bash", str(SCRIPT), "payload", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, env=self.env(E111_BROKER="10.42.0.1", **env), start_new_session=True)

    def wait_for(self, word, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if any(word in c for c in self.calls()):
                return
            time.sleep(0.05)
        raise AssertionError(f"{word!r} 호출이 없다: {self.calls()}")

    def run_dir(self, name, pid):
        run = self.logroot / name
        run.mkdir(parents=True)
        (run / "main.pid").write_text(f"{pid}\n")
        (run / "run.log").write_text("10:00:00 본 실행 pid\n")
        return run


@pytest.fixture
def lab(tmp_path):
    return Lab(tmp_path)


def stop(proc, sig=signal.SIGTERM):
    # 신호는 본 셸에만 보낸다 (do_off 처럼). 본 셸이 끝나도 루프의 `sleep 5` 가 stdout 파이프를 쥐고 남아
    # communicate 가 그 sleep 이 끝날 때까지(최대 5초) 기다린다. 본 셸이 끝난 뒤 남은 것을 그룹째 정리한다 (-214)
    proc.send_signal(sig)
    rc = proc.wait(timeout=15)   # 출력이 몇 줄이라 파이프가 차지 않는다
    try:
        os.killpg(proc.pid, signal.SIGKILL)   # start_payload 가 새 세션으로 띄워 pgid = pid
    except ProcessLookupError:
        pass
    out, _ = proc.communicate(timeout=15)
    return rc, out


# ---------- on: 역할 → hotspot_offline.sh ----------

@pytest.mark.parametrize("role, mode", [("participant", "join"), ("moderator", "host")])
def test_on_passes_role_time_and_payload(lab, role, mode):
    lab.role(role)
    r = lab.run("on", "--at", "14:30", "--for", "40")
    assert r.returncode == 0, r.stderr
    assert lab.offline_args() == [[mode, "--at", "14:30", "--for", "40", "--", "bash", str(SCRIPT), "payload", "--for", "40"]]


@pytest.mark.parametrize("role, mode", [("participant", "join"), ("moderator", "host")])
def test_on_starts_now_without_at(lab, role, mode):
    # -215: 시각을 안 주면 --at 을 넘기지 않는다 → hotspot_offline.sh 가 바로 시작해 상태 확인으로 넘어간다 (11/10 의 「2분 뒤 정각」 없음)
    lab.role(role)
    r = lab.run("on")
    assert r.returncode == 0, r.stderr
    assert lab.offline_args() == [[mode, "--for", "30", "--", "bash", str(SCRIPT), "payload", "--for", "30"]]
    assert "--at" not in r.stdout


def test_on_ignores_python_modules_in_current_dir(lab, tmp_path):
    # on 은 root 로 돈다(sudo 는 현재 폴더를 그대로 둔다). 거기 둔 json.py 를 root 가 import 하면 비밀번호 없는 권한 상승이다
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (cwd / "json.py").write_text(f"open({str(tmp_path / 'planted')!r}, 'w').write('ran')\n")
    r = subprocess.run(["bash", str(SCRIPT), "on", "--for", "30"], capture_output=True, text=True, timeout=30, env=lab.env(), cwd=cwd)
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / "planted").exists()
    assert lab.offline_args()[0][0] == "join"   # device.json 의 role 을 진짜 json 으로 읽었다


def test_on_no_reboot_passed_through(lab):
    r = lab.run("on", "--at", "14:30", "--no-reboot")
    assert r.returncode == 0, r.stderr
    assert "--no-reboot" in lab.offline_args()[0][:7]


@pytest.mark.parametrize("role, seen, warned", [
    ("moderator", "E111-TEST", True),
    ("moderator", "E111-TEST-2", False),
    ("participant", "E111-TEST", False),   # 참여자는 오히려 보여야 한다
])
def test_same_ssid_warning_for_moderator(lab, role, seen, warned):
    lab.role(role)
    for cmd in ("plan", "on"):
        r = lab.run(cmd, "--at", "14:30", FAKE_SSIDS=seen)
        assert r.returncode == 0, r.stderr
        assert ("이미 보인다" in r.stdout) is warned
    assert len(lab.offline_args()) == 1   # 경고만 하고 그대로 간다


@pytest.mark.parametrize("role", [None, "guest"])
def test_on_refuses_without_valid_role(lab, role):
    lab.role(role)
    r = lab.run("on", "--at", "14:30")
    assert r.returncode == 1
    assert "e111 role" in r.stderr
    assert lab.offline_args() == []


def test_on_refuses_when_offline_script_missing(lab):
    r = lab.run("on", "--at", "14:30", E111_HOTSPOT_OFFLINE=str(lab.fake / "none.sh"))
    assert r.returncode == 1
    assert "-155" in r.stderr


def test_on_refuses_while_last_backup_left(lab):
    lab.orig.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    r = lab.run("on", "--at", "14:30")
    assert r.returncode == 1
    assert "restore" in r.stderr
    assert lab.offline_args() == []


def test_on_refuses_while_a_run_is_alive(lab):
    # !114 리뷰 막지 않는 것 1: 전환 전에 on 을 한 번 더 치면 실행 둘·복귀 타이머 둘이 같이 돈다
    live = subprocess.Popen(["sleep", "60"])
    try:
        lab.run_dir("20261110-100000-join", live.pid)
        r = lab.run("on", "--at", "14:30")
        assert r.returncode == 1
        assert "도는 실행이 있다" in r.stderr and str(live.pid) in r.stderr
        assert lab.offline_args() == []
    finally:
        live.kill()
        live.wait()


def test_on_ignores_finished_run(lab):
    dead = subprocess.Popen(["true"])
    dead.wait()
    lab.run_dir("20261110-100000-join", dead.pid)
    r = lab.run("on", "--at", "14:30")
    assert r.returncode == 0, r.stderr
    assert len(lab.offline_args()) == 1


@pytest.mark.parametrize("bad", [["--for", "3"], ["--for", "x"], ["--what"]])
def test_on_refuses_bad_options(lab, bad):
    r = lab.run("on", *bad)
    assert r.returncode == 1
    assert lab.offline_args() == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root 에서는 sudo 검사가 통과한다")
@pytest.mark.parametrize("cmd", ["on", "off"])
def test_on_off_need_root(lab, cmd):
    r = lab.run(cmd, E111_SELFNET_TEST="")
    assert r.returncode == 1
    assert "sudo" in r.stderr
    assert lab.offline_args() == []


# ---------- payload: 백엔드 브로커 바꾸고 되돌리기 ----------

def test_payload_replaces_host_and_restores_on_sigterm(lab):
    original = '# 02 손으로\nE111_BACKEND_ARGS="--host 192.168.30.58 --mic --play"\nOTHER=1\n'
    lab.benv.write_text(original)
    lab.benv.chmod(0o640)
    proc = lab.start_payload()
    lab.wait_for("--user restart e111-backend.service")
    assert lab.benv.read_text() == '# 02 손으로\nE111_BACKEND_ARGS="--mic --play --host 10.42.0.1"\nOTHER=1\n'
    assert lab.benv.stat().st_mode & 0o777 == 0o640
    assert lab.orig.read_text() == original
    rc, out = stop(proc)
    assert rc == 0, out
    assert lab.benv.read_text() == original
    assert not lab.orig.exists()
    restarts = [c for c in lab.calls() if "--user restart e111-backend.service" in c]
    assert len(restarts) == 2, lab.calls()


def test_payload_early_sigterm_leaves_original(lab):
    # 바꾸는 도중(백엔드 상태를 보는 순간)에 신호가 와도 끝 상태는 원래 파일이다. trap 을 늦게 걸면 여기서 바뀐 채 죽는다
    original = 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'
    lab.benv.write_text(original)
    proc = lab.start_payload()
    lab.wait_for("--user is-active e111-backend.service")
    rc, out = stop(proc)
    assert rc == 0, out
    assert lab.benv.read_text() == original
    assert not lab.orig.exists()


def test_payload_group_sigterm_during_setup_restores(lab):
    # 현장: hotspot_offline.sh 는 시나리오를 그룹째 끝낸다(kill -TERM -- -PAY). 바꾸는 도중(백엔드 재시작)에 오면
    # 바꾸던 자식 셸도 같이 죽는다. 본 셸의 trap 이 그 끝을 기다린 뒤 되돌려야 한다
    original = 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'
    lab.benv.write_text(original)
    proc = lab.start_payload(FAKE_SLOW="--user restart e111-backend.service")
    lab.wait_for("--user restart e111-backend.service")
    os.killpg(proc.pid, signal.SIGTERM)
    out, _ = proc.communicate(timeout=15)
    assert proc.returncode == 0, out
    assert lab.benv.read_text() == original
    assert not lab.orig.exists() and not lab.pidf.exists()


def test_payload_creates_env_when_missing_and_removes_it(lab):
    proc = lab.start_payload()
    lab.wait_for("--user restart e111-backend.service")
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 10.42.0.1"\n'
    assert lab.absent.exists()
    rc, out = stop(proc)
    assert rc == 0, out
    assert not lab.benv.exists() and not lab.absent.exists()


def test_payload_adds_line_when_file_has_no_args(lab):
    lab.benv.write_text("FOO=bar\n")
    proc = lab.start_payload()
    lab.wait_for("--user restart e111-backend.service")
    assert lab.benv.read_text() == 'FOO=bar\nE111_BACKEND_ARGS="--host 10.42.0.1"\n'
    stop(proc)
    assert lab.benv.read_text() == "FOO=bar\n"


@pytest.mark.parametrize("line, want", [
    ("E111_BACKEND_ARGS=--host=192.168.30.58", "E111_BACKEND_ARGS=\"--host 10.42.0.1\""),
    ("E111_BACKEND_ARGS='--log --host 1.2.3.4'", "E111_BACKEND_ARGS='--log --host 10.42.0.1'"),
    ('E111_BACKEND_ARGS="--hostname-like --log"', 'E111_BACKEND_ARGS="--hostname-like --log --host 10.42.0.1"'),
])
def test_payload_host_forms(lab, line, want):
    lab.benv.write_text(line + "\n")
    proc = lab.start_payload()
    lab.wait_for("--user restart e111-backend.service")
    assert lab.benv.read_text() == want + "\n"
    stop(proc)
    assert lab.benv.read_text() == line + "\n"


def test_payload_stops_backend_at_end_if_it_was_not_running(lab):
    proc = lab.start_payload(FAKE_BACKEND="inactive")
    lab.wait_for("--user restart e111-backend.service")
    stop(proc)
    assert lab.calls()[-1].endswith("--user stop e111-backend.service")


def test_payload_keeps_older_backup(lab):
    # 지난 실행이 SIGKILL 로 죽어 백업이 남았다. 지금 backend.env 는 이미 바뀐 값이다 → 백업을 덮으면 원래 값을 잃는다
    lab.orig.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.1"\n')
    proc = lab.start_payload()
    lab.wait_for("--user restart e111-backend.service")
    stop(proc)
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'


def test_payload_survives_restart_failure(lab):
    # 유닛이 없는 단말(노트북 등). 되돌리기는 그대로 해야 한다
    lab.benv.write_text("E111_BACKEND_ARGS=\"--log\"\n")
    proc = lab.start_payload(FAKE_SYSTEMCTL_RC="5")
    lab.wait_for("--user restart e111-backend.service")
    rc, out = stop(proc)
    assert rc == 0
    assert "실패" in out
    assert lab.benv.read_text() == "E111_BACKEND_ARGS=\"--log\"\n"


# ---------- 복원 유닛: 시나리오가 SIGKILL 로 죽었을 때 (!114 리뷰 조건 2) ----------

def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def test_payload_arms_timer_and_boot_unit(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    proc = lab.start_payload("--for", "30")
    lab.wait_for("systemd-run")
    unit = lab.unit.read_text()
    assert f"ExecStart=/bin/bash {SCRIPT} restore --auto" in unit
    assert "Before=e111-backend.service" in unit and "WantedBy=default.target" in unit
    calls = lab.calls()
    assert "systemctl --user enable e111-selfnet-restore.service" in calls
    # 복귀 보증 시각을 모르면(손으로 부른 시나리오) 지금부터 F+12분 = (30+12)분
    assert "systemd-run --user --unit=e111-selfnet-restore.service --on-active=2520s --timer-property=AccuracySec=1s" in calls
    assert lab.pidf.read_text().split() == [str(proc.pid), boot_id(), "active"]   # 셋째 칸: 끝날 때 다시 띄울지
    stop(proc)
    after = lab.calls()[len(calls):]
    assert "systemctl --user stop e111-selfnet-restore.timer" in after
    assert "systemctl --user disable e111-selfnet-restore.service" in after
    assert not lab.pidf.exists() and not lab.sum.exists()


def test_payload_timer_uses_hotspot_minute(lab):
    proc = lab.start_payload("--for", "5", HOTSPOT_MINUTE="6")
    lab.wait_for("systemd-run")
    assert any("--on-active=102s" in c for c in lab.calls())   # (5+12) x 6초
    stop(proc)


def test_payload_timer_follows_guard_time(lab):
    # -215: hotspot_offline.sh 가 복귀 보증 시각(E111_HOTSPOT_GUARD_AT)을 넘긴다. 시나리오 시작이 언제든 그 2분 뒤에 복원한다
    guard = int(time.time()) + 600
    proc = lab.start_payload("--for", "30", E111_HOTSPOT_GUARD_AT=str(guard))
    lab.wait_for("systemd-run")
    run = [c for c in lab.calls() if c.startswith("systemd-run")][0]
    secs = int(run.split("--on-active=")[1].split("s")[0])
    assert 718 <= secs <= 720, run
    stop(proc)


def test_payload_goes_on_when_timer_fails(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--log"\n')
    proc = lab.start_payload(FAKE_RUN_RC="1")
    lab.wait_for("systemd-run")
    rc, out = stop(proc)
    assert rc == 0
    assert "복원 타이머 못 걸었다" in out
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--log"\n'


def test_auto_restore_after_sigkill(lab):
    original = 'E111_BACKEND_ARGS="--host 192.168.30.58 --mic"\n'
    lab.benv.write_text(original)
    proc = lab.start_payload()
    lab.wait_for("systemd-run")
    rc, _ = stop(proc, signal.SIGKILL)   # trap 이 못 돈다
    assert rc == -signal.SIGKILL
    assert "10.42.0.1" in lab.benv.read_text() and lab.orig.exists()
    r = lab.run("restore", "--auto")   # 타이머가 부르는 것과 같다
    assert r.returncode == 0, r.stdout + r.stderr
    assert lab.benv.read_text() == original
    assert not lab.orig.exists() and not lab.sum.exists() and not lab.pidf.exists()
    calls = lab.calls()
    assert calls[-1] == "systemctl --user --no-block try-restart e111-backend.service"
    assert "systemctl --user disable e111-selfnet-restore.service" in calls


def test_auto_restore_skips_while_payload_alive(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    proc = lab.start_payload()
    lab.wait_for("systemd-run")
    try:
        r = lab.run("restore", "--auto")
        assert r.returncode == 0
        assert "아직 돈다" in r.stdout
        assert "10.42.0.1" in lab.benv.read_text() and lab.orig.exists()
    finally:
        stop(proc)
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'


def test_auto_restore_on_next_boot_ignores_reused_pid(lab):
    # 다음 부팅: pid 파일은 지난 부팅 것이다. 그 번호를 지금 다른 프로세스가 쓰고 있어도(여기서는 이 시험 자신) 되돌린다
    lab.orig.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.1"\n')
    lab.pidf.write_text(f"{os.getpid()} 00000000-0000-0000-0000-000000000000\n")
    r = lab.run("restore", "--auto")
    assert r.returncode == 0, r.stdout
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'
    assert not lab.pidf.exists()


def test_auto_restore_with_nothing_disarms(lab):
    r = lab.run("restore", "--auto")
    assert r.returncode == 0
    assert "백업 없음" in r.stdout
    assert "systemctl --user disable e111-selfnet-restore.service" in lab.calls()
    assert not any("try-restart" in c or "restart e111" in c for c in lab.calls())


# ---------- 전환 뒤 누가 고친 backend.env 는 덮지 않음 (!114 리뷰 막지 않는 것 3) ----------

@pytest.mark.parametrize("cmd", [["restore"], ["restore", "--auto"], ["off"]])
def test_restore_keeps_file_edited_after_switch(lab, cmd):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    proc = lab.start_payload()
    lab.wait_for("systemd-run")
    stop(proc, signal.SIGKILL)
    edited = 'E111_BACKEND_ARGS="--host 10.42.0.1 --log"\n'   # 시험 중에 누가 --log 를 더했다
    lab.benv.write_text(edited)
    before = len(lab.calls())
    r = lab.run(*cmd)
    assert "덮지 않는다" in r.stdout
    assert str(lab.orig) in r.stdout
    assert lab.benv.read_text() == edited
    assert lab.orig.exists() and lab.sum.exists()
    assert not any("restart e111-backend" in c for c in lab.calls()[before:])


def test_payload_end_keeps_file_edited_during_test(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    proc = lab.start_payload()
    lab.wait_for("systemd-run")
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.99"\n')
    rc, out = stop(proc)
    assert rc == 0
    assert "덮지 않는다" in out
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 10.42.0.99"\n'
    assert lab.calls()[-1] == "systemctl --user restart e111-backend.service"   # 고친 값으로 다시 띄운다


def test_restore_keeps_created_file_edited_after_switch(lab):
    # 전환 전에 backend.env 가 없었다. 우리가 만든 파일을 누가 고쳤으면 지우지 않는다
    proc = lab.start_payload()
    lab.wait_for("systemd-run")
    stop(proc, signal.SIGKILL)
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.1 --log"\n')
    r = lab.run("restore")
    assert "전환 전에는 backend.env 가 없었다" in r.stdout
    assert lab.benv.exists() and lab.absent.exists()


def test_restore_without_sum_still_restores(lab):
    # 합 파일이 없으면(전환 직후 죽음, 옛 판의 백업) 비교할 것이 없으니 되돌린다
    lab.orig.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.1"\n')
    r = lab.run("restore")
    assert r.returncode == 0
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'


# ---------- off: 지금 끝내기 ----------

def test_off_marks_latest_running_run_without_signal(lab):
    # -215: off 는 신호 대신 root 소유 로그 폴더에 stop 을 만든다. 본 실행이 1초마다 보고 끝낸다
    # (bash 5.2 는 $(...) 를 펼치는 도중 온 신호의 trap 을 잃는다, !129)
    old = subprocess.Popen(["sleep", "60"])
    new = subprocess.Popen(["sleep", "60"])
    try:
        old_run = lab.run_dir("20261110-090000-host", old.pid)
        new_run = lab.run_dir("20261110-100000-join", new.pid)
        r = lab.run("off")
        assert r.returncode == 0, r.stderr
        assert (new_run / "stop").exists() and not (old_run / "stop").exists()
        time.sleep(0.2)
        assert new.poll() is None and old.poll() is None
        assert "20261110-100000-join" in r.stdout
    finally:
        for p in (old, new):
            p.kill()
            p.wait()


def test_off_without_running_run_restores_backup(lab):
    dead = subprocess.Popen(["true"])
    dead.wait()
    lab.run_dir("20261110-100000-join", dead.pid)
    lab.orig.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    lab.benv.write_text('E111_BACKEND_ARGS="--host 10.42.0.1"\n')
    r = lab.run("off")
    assert r.returncode == 0, r.stderr
    assert "도는 실행이 없다" in r.stdout
    assert lab.benv.read_text() == 'E111_BACKEND_ARGS="--host 192.168.30.58"\n'
    assert any("--user restart e111-backend.service" in c for c in lab.calls())


def test_off_with_nothing_is_harmless(lab):
    r = lab.run("off")
    assert r.returncode == 0, r.stderr
    assert not any("restart" in c for c in lab.calls())


# ---------- restore · status · plan ----------

def test_restore_without_backup_changes_nothing(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    r = lab.run("restore")
    assert r.returncode == 0
    assert "백업 없음" in r.stdout and "192.168.30.58" in r.stdout
    assert lab.calls() == []


def test_status_shows_broker_source_and_leftover(lab):
    lab.common.write_text(json.dumps({"schema": 1, "mqtt": {"host": "10.42.0.1"}}))
    lab.orig.write_text("x\n")
    r = lab.run("status", FAKE_ACTIVE="e111-join", FAKE_ADDR="3: wlan0 inet 10.42.0.23/24")
    assert r.returncode == 0, r.stderr
    assert "역할 participant" in r.stdout
    assert "e111-join 10.42.0.23/24" in r.stdout
    assert "10.42.0.1 (/etc/e111/common.json)" in r.stdout
    assert "restore" in r.stdout


def test_status_default_broker_is_localhost(lab):
    r = lab.run("status")
    assert "localhost (기본값)" in r.stdout


def test_plan_changes_nothing_and_prints_command(lab):
    lab.benv.write_text('E111_BACKEND_ARGS="--host 192.168.30.58"\n')
    r = lab.run("plan", "--at", "14:30", "--for", "20")
    assert r.returncode == 0, r.stderr
    assert "hotspot_offline.sh join" in r.stdout
    assert "192.168.30.58 (backend.env --host)" in r.stdout
    assert "on --at 14:30 --for 20" in r.stdout
    assert "흐름 (14:30 에 시작," in r.stdout
    assert "+30분" in r.stdout   # 복귀 보증 시작+F+10
    assert "sudo bash" in r.stdout and "install_selfnet_sudo.sh install" in r.stdout   # 설치본이 없다
    assert lab.offline_args() == []
    assert not lab.orig.exists()
    assert not any("restart" in c or "nmcli connection" in c for c in lab.calls())


def test_unknown_command_prints_usage(lab):
    r = lab.run("what")
    assert r.returncode == 2
    assert "selfnet.sh" in r.stdout


@pytest.mark.parametrize("same, want", [(True, "비밀번호 없음"), (False, "설치본이 이 판과 다르다")])
def test_plan_points_to_installed_copy(lab, same, want):
    # 설치본이 이 판과 같으면 비밀번호 없는 경로를 알려 준다. 배포 뒤 설치를 안 했으면(다르면) 알린다
    lab.lib.mkdir()
    for name in ("selfnet.sh", "hotspot_offline.sh", "hotspot_test.sh"):
        (lab.lib / name).write_bytes((SCRIPT.parent / name).read_bytes())
    if not same:
        (lab.lib / "hotspot_offline.sh").write_text("# 옛 판\n")
    r = lab.run("plan", "--for", "20")
    assert r.returncode == 0, r.stderr
    assert want in r.stdout
    if same:
        assert f"sudo {lab.lib}/selfnet.sh on --for 20" in r.stdout
    assert "바로" in r.stdout
