# test_logship.py: e111-logship 줄 형식·커서·정리 시험 (S15P31E111-115)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/monitoring -q
#
# journald·vcgencmd·EC2 없이 돈다. journald 항목은 journalctl -o json 이 주는 모양을 그대로 흉내 낸다
# (10/28 노트북 systemd 255 에서 사용자 유닛 e111-probe-test2 로 뽑은 항목의 필드 이름).

import datetime
import importlib.machinery
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "e111-logship"


def load():
    loader = importlib.machinery.SourceFileLoader("e111_logship", str(SCRIPT))
    spec = importlib.util.spec_from_loader("e111_logship", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


ls = load()

US = 1793158440000000  # 2026-10-28 12:34:00 KST 무렵. 마이크로초


def entry(msg, cursor="c1", us=US, prio="6", **fields):
    e = {"__CURSOR": cursor, "__REALTIME_TIMESTAMP": str(us), "PRIORITY": prio, "MESSAGE": msg,
         "_BOOT_ID": "7a4c0f172ae945b8bbceb8469ad6a7f7"}
    e.update(fields)
    return e


def user_unit(msg, unit="e111-backend.service", **kw):
    return entry(msg, _SYSTEMD_UNIT="user@1000.service", _SYSTEMD_USER_UNIT=unit, **kw)


def lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def fake_status(host, state):
    return {"ts": "2026-10-28T12:35:00.000000+09:00", "host": host, "kind": "status", "temp_c": 50.0}


# ---------- journald → 한 줄 ----------


def test_user_unit_line_keeps_message_and_unit():
    r = ls.to_record(user_unit("접속: Success"), "ssafy-02")
    assert r["kind"] == "log" and r["host"] == "ssafy-02"
    assert r["unit"] == "e111-backend.service"
    assert r["msg"] == "접속: Success"
    assert r["level"] == "info"
    assert r["boot"] == "7a4c0f17"


def test_timestamp_keeps_microseconds_and_offset():
    r = ls.to_record(user_unit("x", us=US + 123456), "ssafy-02")
    t = datetime.datetime.fromisoformat(r["ts"])
    assert t.utcoffset() is not None
    assert int(t.timestamp()) * 1_000_000 + t.microsecond == US + 123456


def test_system_unit_and_priority():
    r = ls.to_record(entry("Client ssafy-02 disconnected.", prio="3", _SYSTEMD_UNIT="mosquitto.service"), "ssafy-01")
    assert r["unit"] == "mosquitto.service"
    assert r["level"] == "error"


def test_manager_line_about_unit_counts_for_that_unit():
    e = entry("Started e111-backend.service", USER_UNIT="e111-backend.service",
              _SYSTEMD_UNIT="user@1000.service", _SYSTEMD_USER_UNIT="init.scope")
    assert ls.to_record(e, "ssafy-02")["unit"] == "e111-backend.service"


def test_own_lines_are_dropped():
    assert ls.to_record(user_unit("3줄 남김", unit="e111-logship.service"), "ssafy-02") is None
    assert ls.to_record(entry("Finished", USER_UNIT="e111-logship.service"), "ssafy-02") is None


def test_binary_message_is_decoded():
    raw = list("버림: duplicate".encode()) + [0xFF]
    assert ls.to_record(user_unit(raw), "ssafy-02")["msg"].startswith("버림: duplicate")


def test_journal_cmd_first_run_and_after_cursor():
    first = ls.journal_cmd(None)
    assert "--since=-10min" in first and not any(a.startswith("--after-cursor") for a in first)
    later = ls.journal_cmd("s=abc;i=1")
    assert "--after-cursor=s=abc;i=1" in later and not any(a.startswith("--since") for a in later)
    pairs = set(zip(later, later[1:]))
    assert {("-u", "e111-*"), ("-u", "mosquitto.service"), ("--user-unit", "e111-*")} <= pairs


# ---------- 모으기 ----------


def test_collect_appends_logs_then_status_and_saves_last_cursor(tmp_path):
    seen = []

    def journal(cursor):
        seen.append(cursor)
        return [user_unit("접속: Success", cursor="c1"), user_unit("보냄 #1: 안녕", cursor="c2")]

    day = datetime.date(2026, 10, 28)
    n = ls.collect(tmp_path, "ssafy-02", journal=journal, status=fake_status, today=day)
    out = tmp_path / "out" / "ssafy-02-2026-10-28.jsonl"
    got = lines(out)
    assert n == 3
    assert [g["kind"] for g in got] == ["log", "log", "status"]
    assert (tmp_path / "state" / "cursor").read_text().strip() == "c2"
    assert seen == [None]

    ls.collect(tmp_path, "ssafy-02", journal=journal, status=fake_status, today=day)
    assert seen == [None, "c2"]  # 두 번째는 지난 커서 뒤부터
    assert len(lines(out)) == 6  # 끝에 붙인다


def test_collect_without_new_lines_keeps_cursor(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "cursor").write_text("c9\n")
    ls.collect(tmp_path, "ssafy-02", journal=lambda c: [], status=fake_status, today=datetime.date(2026, 10, 28))
    assert (tmp_path / "state" / "cursor").read_text().strip() == "c9"


def test_collect_writes_status_even_if_journal_fails(tmp_path):
    def broken(cursor):
        raise RuntimeError("journalctl 실패 rc=1")

    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "cursor").write_text("c9\n")
    ls.collect(tmp_path, "ssafy-02", journal=broken, status=fake_status, today=datetime.date(2026, 10, 28))
    got = lines(tmp_path / "out" / "ssafy-02-2026-10-28.jsonl")
    assert [g["kind"] for g in got] == ["status"]
    assert (tmp_path / "state" / "cursor").read_text().strip() == "c9"  # 다음 번에 이어 읽는다


def test_cut_off_line_is_not_glued_to_next(tmp_path):
    out = tmp_path / "out" / "ssafy-02-2026-10-28.jsonl"
    out.parent.mkdir()
    out.write_text('{"ts": "끊긴 줄')  # 지난번에 쓰다 전원이 나갔다
    ls.collect(tmp_path, "ssafy-02", journal=lambda c: [], status=fake_status, today=datetime.date(2026, 10, 28))
    tail = out.read_text(encoding="utf-8").splitlines()
    assert tail[0] == '{"ts": "끊긴 줄'
    assert json.loads(tail[1])["kind"] == "status"


# ---------- 상태 한 줄 ----------


def fake_root(tmp_path, stat_line):
    root = tmp_path / "root"
    for rel, text in {
        "proc/stat": stat_line + "\ncpu0 1 2 3 4\n",
        "proc/loadavg": "0.52 0.40 0.30 1/200 999\n",
        "proc/meminfo": "MemTotal:  8000000 kB\nMemAvailable:  6144000 kB\n",
        "proc/uptime": "3600.55 10000.00\n",
        "sys/class/thermal/thermal_zone0/temp": "51234\n",
        "sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq": "2400000\n",
    }.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def test_status_reads_proc_and_cpu_needs_two_samples(tmp_path):
    state = tmp_path / "state"
    root = fake_root(tmp_path, "cpu  100 0 100 700 100 0 0 0 0 0")
    first = ls.read_status("ssafy-02", state, root=root, vcgencmd="없는-명령")
    assert first["temp_c"] == 51.2 and first["load1"] == 0.52
    assert first["mem_avail_mb"] == 6000 and first["arm_mhz"] == 2400 and first["uptime_s"] == 3600
    assert "cpu_pct" not in first  # 첫 표본이라 비율을 못 낸다 → 칸을 뺀다
    assert "throttled" not in first  # vcgencmd 없음 → 칸을 뺀다

    # 그 사이 전체 1000 중 쉰 시간(idle+iowait) 250 → 75% 사용
    fake_root(tmp_path, "cpu  550 0 400 900 150 0 0 0 0 0")
    second = ls.read_status("ssafy-02", state, root=root, vcgencmd="없는-명령")
    assert second["cpu_pct"] == 75.0


def test_throttled_bits(tmp_path):
    fake = tmp_path / "vcgencmd"
    fake.write_text("#!/bin/sh\necho throttled=0x50005\n")
    fake.chmod(0o755)
    got = ls.throttled(str(fake))
    assert got["throttled"] == "0x50005"
    assert (got["uv_now"], got["cap_now"], got["thr_now"], got["soft_now"]) == (1, 0, 1, 0)
    assert (got["uv_seen"], got["cap_seen"], got["thr_seen"], got["soft_seen"]) == (1, 0, 1, 0)


# ---------- 올리기·정리 ----------


CONF = {"EC2_HOST": "203.0.113.10", "EC2_USER": "e111", "EC2_KEY": "~/.ssh/e111_logship", "EC2_SSH_PORT": "",
        "EC2_LOG_DIR": ""}


def put(base, name, text="{}\n"):
    p = base / "out" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def test_rsync_cmd_appends_to_device_folder(tmp_path):
    put(tmp_path, "ssafy-02-2026-10-28.jsonl")
    put(tmp_path, "ssafy-09-2026-10-28.jsonl")  # 다른 단말 이름 파일은 올리지 않는다
    cmd = ls.rsync_cmd(CONF, tmp_path, "ssafy-02")
    assert cmd[0] == "rsync" and "--append-verify" in cmd
    assert cmd[-1] == "e111@203.0.113.10:/srv/e111-logs/ssafy-02/"
    assert [Path(c).name for c in cmd if c.endswith(".jsonl")] == ["ssafy-02-2026-10-28.jsonl"]
    ssh = cmd[cmd.index("-e") + 1]
    assert "BatchMode=yes" in ssh and "-p 22" in ssh and str(Path.home()) in ssh


def test_sync_failure_keeps_record_and_is_not_an_error(tmp_path):
    put(tmp_path, "ssafy-02-2026-10-28.jsonl")
    fail = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 255, "", "ssh: connect to host: Network is unreachable")
    assert ls.sync(CONF, tmp_path, "ssafy-02", run=fail) is False
    assert not (tmp_path / "state" / "synced.json").exists()


def test_sync_success_records_sizes(tmp_path):
    put(tmp_path, "ssafy-02-2026-10-28.jsonl", "{}\n{}\n")
    ok = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
    assert ls.sync(CONF, tmp_path, "ssafy-02", run=ok) is True
    assert json.loads((tmp_path / "state" / "synced.json").read_text()) == {"ssafy-02-2026-10-28.jsonl": 6}


def test_sync_without_host_only_keeps_files(tmp_path):
    put(tmp_path, "ssafy-02-2026-10-28.jsonl")
    never = lambda cmd, **kw: pytest.fail("EC2_HOST 가 없는데 rsync 를 불렀다")
    assert ls.sync({"EC2_HOST": "", "EC2_USER": ""}, tmp_path, "ssafy-02", run=never) is False


def test_cleanup_removes_only_old_and_fully_synced(tmp_path):
    today = datetime.date(2026, 10, 28)
    old_done = put(tmp_path, "ssafy-02-2026-10-01.jsonl", "a\n")
    old_grown = put(tmp_path, "ssafy-02-2026-10-02.jsonl", "a\nb\n")  # 올린 뒤에 더 붙었다
    old_never = put(tmp_path, "ssafy-02-2026-10-03.jsonl", "a\n")  # 한 번도 못 올렸다
    recent = put(tmp_path, "ssafy-02-2026-10-27.jsonl", "a\n")
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "synced.json").write_text(json.dumps({
        old_done.name: 2, old_grown.name: 2, recent.name: 2}))
    removed = ls.cleanup(tmp_path, "ssafy-02", keep_days=7, today=today)
    assert removed == [old_done.name]
    assert not old_done.exists() and old_grown.exists() and old_never.exists() and recent.exists()


def test_rsync_append_sends_only_growth(tmp_path):
    """--append-verify 를 실제 rsync 로 (ssh 없이 로컬 폴더로). 받는 쪽 파일이 같은 파일로 늘어나는지."""
    src = put(tmp_path, "ssafy-02-2026-10-28.jsonl", '{"n":1}\n')
    dest = tmp_path / "ec2" / "ssafy-02"
    dest.mkdir(parents=True)
    # e111-logship 이 만드는 명령줄 그대로 (ssh 와 원격 주소만 뺀다). rsync_cmd 의 인자 오타·충돌이 여기서 잡힌다 (!59 리뷰)
    cmd = ls.rsync_cmd(CONF, tmp_path, "ssafy-02")
    i = cmd.index("-e")
    cmd = cmd[:i] + cmd[i + 2:-1] + [f"{dest}/"]
    subprocess.run(cmd, check=True)
    inode = (dest / src.name).stat().st_ino
    with open(src, "a") as f:
        f.write('{"n":2}\n')
    subprocess.run(cmd, check=True)
    assert (dest / src.name).read_text() == '{"n":1}\n{"n":2}\n'
    assert (dest / src.name).stat().st_ino == inode  # 제자리에 붙였다 → Alloy 가 같은 파일로 이어 읽는다


# ---------- 설정 ----------


def test_load_conf(tmp_path):
    p = tmp_path / "logship.env"
    p.write_text('# 주석\nEC2_HOST="203.0.113.10"\nEC2_USER=e111\n\nEC2_KEY=\'~/.ssh/k\'\nEC2_SSH_PORT=\n')
    assert ls.load_conf(p) == {"EC2_HOST": "203.0.113.10", "EC2_USER": "e111", "EC2_KEY": "~/.ssh/k", "EC2_SSH_PORT": ""}


def test_no_conf_does_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "CONF", tmp_path / "없음.env")
    monkeypatch.setattr(ls, "BASE", tmp_path / "base")
    assert ls.main([]) == 0
    assert not (tmp_path / "base").exists()


def test_sample_uses_same_format(tmp_path):
    ls.sample(tmp_path, ["ssafy-91"], minutes=30)
    files = list((tmp_path / "ssafy-91").glob("ssafy-91-*.jsonl"))
    got = lines(files[0])
    kinds = {g["kind"] for g in got}
    assert kinds == {"log", "status"}
    assert all(g["host"] == "ssafy-91" for g in got)
    assert any(g.get("msg", "").startswith("보냄 #") for g in got)
