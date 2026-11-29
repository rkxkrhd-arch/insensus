# test_offline_capture.py: 외부 접속 캡처 도구 시험 (S15P31E111-65)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests -q
#
# tcpdump·ip·ss 는 fake_system.py 가 흉내 낸다. 진짜 tcpdump 와 필터는 컨테이너에서 따로 돌렸다(infra/offline-lockdown.md §7).

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "offline_capture.sh"
UNIT = "etc/systemd/system/e111-offline-capture.service"


def as_root(device, **fields):
    device.update(uid=0, **fields)


def only_dir(parent):
    dirs = [p for p in parent.iterdir() if p.is_dir()]
    assert len(dirs) == 1, dirs
    return dirs[0]


def meta(folder):
    return dict(line.split("=", 1) for line in (folder / "meta.env").read_text(encoding="utf-8").splitlines() if "=" in line)


def test_filter_keeps_dns_and_drops_local_destinations(device):
    r = device.run(SCRIPT, "filter")
    assert r.returncode == 0, r.stderr
    text = r.stdout.strip()
    assert "port 53" in text
    for net in ("127.0.0.0/8", "10.42.0.0/24", "169.254.0.0/16", "224.0.0.0/4", "fe80::/10", "ff00::/8"):
        assert net in text


def test_not_root_stops(device):
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 1
    assert "sudo" in r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("tcpdump", path="/usr/sbin:/usr/bin:/sbin:/bin") is not None, reason="진짜 tcpdump 가 있으면 가릴 수 없다")
def test_missing_tcpdump_stops_with_install_hint(device):
    as_root(device)
    (device.bin / "tcpdump").unlink()
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 1, r.stdout
    assert "apt-get install" in r.stdout + r.stderr


def test_run_without_default_route_adds_probe_and_removes_it(device):
    as_root(device)
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    folder = only_dir(device.home)
    m = meta(folder)
    assert m["route"] == "probe"
    assert m["canary_sent"] == "2"
    assert m["canary_ip"] == "192.0.2.1"
    assert device.load()["probe"] is False
    calls = "\n".join(device.calls())
    assert "ip link add e111probe type dummy" in calls
    assert "ip link del e111probe" in calls


def test_run_with_default_route_needs_no_probe(device):
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0")
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    assert meta(only_dir(device.home))["route"] == "default"
    assert not any("link add" in c for c in device.calls())


def test_clean_run_produces_files_and_passes_judge(device):
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0", journal="-- No entries --")
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    folder = only_dir(device.home)
    for name in ("meta.env", "tcpdump.txt", "tcpdump.err", "ss.txt", "journal.txt", "state.txt", "verdict.md"):
        assert (folder / name).is_file(), name
    assert "통과" in (folder / "verdict.md").read_text(encoding="utf-8")
    assert "# " in (folder / "ss.txt").read_text(encoding="utf-8")


def test_external_packet_makes_run_exit_1(device):
    line = "2026-11-06 12:00:00.000000 wlan0 Out IP 10.42.0.5.40000 > 142.250.1.1.443: Flags [S], seq 1, win 64240, length 0"
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0", tcpdump_lines=[line])
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 1
    assert "142.250.1.1:443" in r.stdout


def test_invisible_canary_makes_run_exit_2(device):
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0", canary_invisible=True)
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert r.returncode == 2
    assert "판정 불가" in r.stdout


def test_dummy_failure_is_recorded_and_judged_unverifiable(device):
    as_root(device, dummy_fails=True)
    r = device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    assert meta(only_dir(device.home))["route"] == "none"
    assert r.returncode == 2
    assert "판정 불가" in r.stdout


def test_sigterm_removes_probe_and_still_judges(device):
    as_root(device)
    env = device.env()
    p = subprocess.Popen(["bash", str(SCRIPT), "run", "--seconds", "50", "--out", str(device.home)],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    deadline = time.time() + 15
    while time.time() < deadline and not any("ping" in c for c in device.calls()):
        time.sleep(0.05)
    assert any("ping" in c for c in device.calls())
    time.sleep(0.3)
    os.kill(p.pid, signal.SIGTERM)
    out, _ = p.communicate(timeout=20)
    assert device.load()["probe"] is False, out
    assert (only_dir(device.home) / "verdict.md").is_file(), out


def test_arm_writes_boot_unit_and_is_idempotent(device):
    as_root(device, user="ssafy-02")
    r = device.run(SCRIPT, "arm", "30", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    unit = device.root / UNIT
    first = unit.read_text(encoding="utf-8")
    assert "Before=network-pre.target NetworkManager.service" in first
    assert "run-boot" in first
    assert "--seconds 1800" in first
    assert device.unit("system", "e111-offline-capture.service")["enabled"] == "enabled"
    assert device.run(SCRIPT, "arm", "30", "--out", device.home).returncode == 0
    assert unit.read_text(encoding="utf-8") == first


@pytest.mark.skipif(shutil.which("tcpdump", path="/usr/sbin:/usr/bin:/sbin:/bin") is not None, reason="진짜 tcpdump 가 있으면 가릴 수 없다")
def test_arm_without_tcpdump_is_refused_before_writing_unit(device):
    # arm 이 받아 주면 run-boot 가 부팅마다 tcpdump 없음으로 죽고 disarm 까지 못 간다
    as_root(device)
    (device.bin / "tcpdump").unlink()
    r = device.run(SCRIPT, "arm", "30", "--out", device.home)
    assert r.returncode == 1, r.stdout
    assert "apt-get install" in r.stdout + r.stderr
    assert not (device.root / UNIT).exists()
    assert not any(c.startswith("systemctl enable") for c in device.calls())


def test_arm_quotes_paths_in_exec_start(device, tmp_path):
    # 공백은 인자를 가르고, % 는 systemd 지정자, $ 는 환경 변수로 읽힌다
    folder = tmp_path / "e111 50%"
    folder.mkdir()
    script = folder / SCRIPT.name
    shutil.copy(SCRIPT, script)
    out = device.home / "capture $HOME"
    as_root(device)
    r = device.run(script, "arm", "30", "--out", out, env={"SUDO_USER": "ssafy 02"})
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [x for x in (device.root / UNIT).read_text(encoding="utf-8").splitlines() if x.startswith("ExecStart=")]
    want_script = str(script).replace("%", "%%")
    want_out = str(out).replace("$", "$$")
    assert lines == [f'ExecStart=/bin/bash "{want_script}" run-boot --seconds 1800 --out "{want_out}" --owner "ssafy 02"']


def test_disarm_removes_unit(device):
    as_root(device)
    device.run(SCRIPT, "arm", "30", "--out", device.home)
    r = device.run(SCRIPT, "disarm")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (device.root / UNIT).exists()
    assert device.unit("system", "e111-offline-capture.service")["enabled"] == "disabled"
    assert device.run(SCRIPT, "disarm").returncode == 0


def test_boot_run_disarms_itself(device):
    as_root(device)
    device.run(SCRIPT, "arm", "1", "--out", device.home)
    r = device.run(SCRIPT, "run-boot", "--seconds", "1", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (device.root / UNIT).exists()


def test_run_reads_journal_only_after_its_own_start(device):
    # 재부팅 없이 잠그고 run 하면 잠그기 전 줄이 같은 부팅에 있다. 그 줄로 실패하면 안 된다
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0")
    device.run(SCRIPT, "run", "--seconds", "1", "--out", device.home)
    calls = [c for c in device.calls() if c.startswith("journalctl")]
    assert any("--after-cursor=s=fake" in c for c in calls), calls
    assert not any(" -b" in c for c in calls), calls


def test_boot_run_reads_the_whole_boot(device):
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0")
    device.run(SCRIPT, "run-boot", "--seconds", "1", "--out", device.home)
    calls = [c for c in device.calls() if c.startswith("journalctl")]
    assert any(" -b" in c for c in calls), calls


def test_boot_run_exits_zero_even_when_it_finds_something(device):
    # 자기 유닛을 지운 뒤 실패로 끝나면 시스템이 degraded 로 남는다. 판정은 verdict.md 에 있다
    line = "2026-11-06 12:00:00.000000 wlan0 Out IP 10.42.0.5.40000 > 142.250.1.1.443: Flags [S], seq 1, win 64240, length 0"
    as_root(device, default_v4="default via 10.42.0.1 dev wlan0", tcpdump_lines=[line])
    r = device.run(SCRIPT, "run-boot", "--seconds", "1", "--out", device.home)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "실패" in (only_dir(device.home) / "verdict.md").read_text(encoding="utf-8")
