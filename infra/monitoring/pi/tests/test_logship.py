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
import os
import subprocess
import time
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


# ---------- 망 주소 (S15P31E111-183) ----------
# iw 출력은 11/09 ssafy-01 에서 뽑은 것 그대로다 (/usr/sbin/iw dev wlan0 info·link, 증거 2026-11-09-pi-spec).
# AP 모드와 끊긴 모양은 iw 의 info·link 출력 형식대로 만든 것이다. 단말에서 뽑지 않았다.

IW_INFO_MANAGED = """Interface wlan0
\tifindex 3
\twdev 0x1
\taddr 98:fe:54:22:fa:e4
\tssid SSAFY_202
\ttype managed
\twiphy 0
\tchannel 36 (5180 MHz), width: 40 MHz, center1: 5190 MHz
\ttxpower 31.00 dBm
"""
IW_LINK_MANAGED = """Connected to a8:ca:b9:0f:05:80 (on wlan0)
\tSSID: SSAFY_202
\tfreq: 5180.0
\tRX: 315392 bytes (979 packets)
\tTX: 877482 bytes (1029 packets)
\tsignal: -47 dBm
\trx bitrate: 200.0 MBit/s
\ttx bitrate: 200.0 MBit/s
\tbss flags: short-slot-time
\tdtim period: 1
\tbeacon int: 100
"""
IW_INFO_AP = """Interface wlan0
\tifindex 3
\twdev 0x1
\taddr 98:fe:54:22:fa:e4
\tssid E111-TEST
\ttype AP
\twiphy 0
\tchannel 6 (2437 MHz), width: 20 MHz, center1: 2437 MHz
\ttxpower 31.00 dBm
"""
IW_INFO_DOWN = """Interface wlan0
\tifindex 3
\twdev 0x1
\taddr 98:fe:54:22:fa:e4
\ttype managed
\twiphy 0
\ttxpower 31.00 dBm
"""


def ip_link(name, *addrs):
    """ip -j -4 addr 의 인터페이스 한 개 모양 (iproute2 6.1 에서 본 필드)."""
    return {"ifindex": 3, "ifname": name, "flags": ["BROADCAST", "MULTICAST", "UP", "LOWER_UP"], "mtu": 1500,
            "operstate": "UP", "addr_info": [{"family": "inet", "local": a, "prefixlen": 24, "scope": "global",
                                              "dynamic": True, "label": name} for a in addrs]}


LO = ip_link("lo", "127.0.0.1")
ROUTE_WLAN = [{"dst": "default", "gateway": "192.168.30.1", "dev": "wlan0", "protocol": "dhcp",
               "prefsrc": "192.168.30.58", "metric": 600, "flags": []}]


def fake_net(tmp_path, addr="[]", route="[]", info="", link="", body=None):
    """가짜 /sys/class/net (wlan0 은 무선, eth0 은 유선) 과 가짜 ip·iw. 부른 인자는 calls 파일에 남는다.
    ip 는 이 프로그램이 쓰는 인자일 때만 답한다. 인자가 바뀌면 칸이 빠져 시험이 실패한다."""
    root = tmp_path / "root"
    for name, mac in (("wlan0", "98:fe:54:22:fa:e4"), ("eth0", "2c:cf:67:00:00:01")):
        d = root / "sys/class/net" / name
        d.mkdir(parents=True)
        (d / "address").write_text(mac + "\n")
    (root / "sys/class/net/wlan0/phy80211").mkdir()
    calls = tmp_path / "calls"
    cmds = {}
    for name, script in {
        "ip": body or f"""case "$*" in
  "-j -4 addr show") cat <<'EOF'
{addr}
EOF
  ;;
  "-j -4 route show default") cat <<'EOF'
{route}
EOF
  ;;
  *) exit 1 ;;
esac
""",
        "iw": body or f"""case "$1 $2 $3" in
  "dev wlan0 info") cat <<'EOF'
{info}EOF
  ;;
  "dev wlan0 link") cat <<'EOF'
{link}EOF
  ;;
  *) exit 1 ;;
esac
""",
    }.items():
        p = tmp_path / "bin" / name
        p.parent.mkdir(exist_ok=True)
        p.write_text(f'#!/bin/sh\necho "{name} $*" >> "{calls}"\n{script}')
        p.chmod(0o755)
        cmds[name] = str(p)
    return root, cmds["ip"], cmds["iw"], calls


def called(calls):
    return calls.read_text().splitlines() if calls.exists() else []


def test_net_managed_wifi(tmp_path):
    """정상: SSAFY_202 에 붙은 손님. eth0 은 선이 없어 MAC 만."""
    root, ip, iw, calls = fake_net(tmp_path, addr=json.dumps([LO, ip_link("wlan0", "192.168.30.58")]),
                                   route=json.dumps(ROUTE_WLAN), info=IW_INFO_MANAGED, link=IW_LINK_MANAGED)
    assert ls.net_info(root, ip=ip, iw=iw) == {
        "wlan0_ip": "192.168.30.58", "wlan0_mac": "98:fe:54:22:fa:e4", "wlan0_mode": "managed",
        "wlan0_ssid": "SSAFY_202", "wlan0_freq_mhz": 5180, "wlan0_signal_dbm": -47,
        "eth0_mac": "2c:cf:67:00:00:01", "gateway": "192.168.30.1", "gateway_dev": "wlan0"}
    assert "iw dev eth0 info" not in " ".join(called(calls))  # 유선에는 iw 를 부르지 않는다


def test_net_wired_and_lowest_metric_gateway(tmp_path):
    """선을 꽂으면 eth0_ip 가 생기고, 기본 경로가 둘이면 metric 이 작은 쪽(유선)."""
    route = [ROUTE_WLAN[0], {"dst": "default", "gateway": "192.168.0.1", "dev": "eth0", "metric": 100}]
    root, ip, iw, _ = fake_net(tmp_path, addr=json.dumps([LO, ip_link("eth0", "192.168.0.7"),
                                                          ip_link("wlan0", "192.168.30.58")]),
                               route=json.dumps(route), info=IW_INFO_MANAGED, link=IW_LINK_MANAGED)
    got = ls.net_info(root, ip=ip, iw=iw)
    assert got["eth0_ip"] == "192.168.0.7" and got["wlan0_ip"] == "192.168.30.58"
    assert (got["gateway"], got["gateway_dev"]) == ("192.168.0.1", "eth0")


def test_net_ap_mode(tmp_path):
    """AP 모드(진행자 핫스팟): SSID·주파수는 info 에서. 신호·게이트웨이는 없다. link 는 부르지 않는다."""
    root, ip, iw, calls = fake_net(tmp_path, addr=json.dumps([LO, ip_link("wlan0", "10.42.0.1")]),
                                   info=IW_INFO_AP, link="Not connected.\n")
    assert ls.net_info(root, ip=ip, iw=iw) == {
        "wlan0_ip": "10.42.0.1", "wlan0_mac": "98:fe:54:22:fa:e4", "wlan0_mode": "AP",
        "wlan0_ssid": "E111-TEST", "wlan0_freq_mhz": 2437, "eth0_mac": "2c:cf:67:00:00:01"}
    assert "iw dev wlan0 link" not in called(calls)


def test_net_wifi_disconnected(tmp_path):
    """Wi-Fi 끊김: IPv4 가 없어 ip 가 wlan0 을 빼거나(6.1) 빈 {} 를 준다. 모드·MAC 만 남는다."""
    root, ip, iw, _ = fake_net(tmp_path, addr=json.dumps([LO, {}]), info=IW_INFO_DOWN, link="Not connected.\n")
    assert ls.net_info(root, ip=ip, iw=iw) == {
        "wlan0_mac": "98:fe:54:22:fa:e4", "wlan0_mode": "managed", "eth0_mac": "2c:cf:67:00:00:01"}


def test_net_without_commands(tmp_path):
    """ip·iw 가 없다: MAC(/sys) 만 남고 상태 줄은 그대로 나온다."""
    root, _, _, _ = fake_net(tmp_path)
    assert ls.net_info(root, ip="없는-명령", iw="없는-명령") == {
        "wlan0_mac": "98:fe:54:22:fa:e4", "eth0_mac": "2c:cf:67:00:00:01"}


def test_net_broken_output(tmp_path):
    """ip 가 JSON 이 아닌 것을, iw 가 엉뚱한 줄을 내도 그 칸만 빠진다."""
    root, ip, iw, _ = fake_net(tmp_path, body="echo 'Error: 깨진 출력 {'\n")
    assert ls.net_info(root, ip=ip, iw=iw) == {
        "wlan0_mac": "98:fe:54:22:fa:e4", "eth0_mac": "2c:cf:67:00:00:01"}


def test_net_command_timeout(tmp_path, monkeypatch):
    """명령이 멈추면 시한에서 끊고 그 칸만 뺀다. iw info 가 늦으면 link 는 부르지 않는다."""
    monkeypatch.setattr(ls, "CMD_TIMEOUT", 0.3)
    root, ip, iw, calls = fake_net(tmp_path, body="exec sleep 5\n")
    t0 = time.monotonic()
    got = ls.net_info(root, ip=ip, iw=iw)
    assert time.monotonic() - t0 < 3  # ip addr · iw info · ip route 세 번 × 0.3초
    assert got == {"wlan0_mac": "98:fe:54:22:fa:e4", "eth0_mac": "2c:cf:67:00:00:01"}
    assert called(calls) == ["ip -j -4 addr show", "iw dev wlan0 info", "ip -j -4 route show default"]


def test_status_line_carries_net_and_survives_net_failure(tmp_path, monkeypatch):
    """상태 줄 한 줄에 망 칸이 붙는다. 망 읽기가 예외를 내도 나머지 칸은 남는다."""
    root, ip, iw, _ = fake_net(tmp_path, addr=json.dumps([LO, ip_link("wlan0", "192.168.30.58")]),
                               route=json.dumps(ROUTE_WLAN), info=IW_INFO_MANAGED, link=IW_LINK_MANAGED)
    (root / "proc").mkdir()
    (root / "proc/loadavg").write_text("0.52 0.40 0.30 1/200 999\n")
    status = lambda host, state: ls.read_status(host, state, root=root, vcgencmd="없는-명령", ip=ip, iw=iw)
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=status, today=datetime.date(2026, 11, 9))
    [line] = lines(tmp_path / "out" / "ssafy-01-2026-11-09.jsonl")
    assert line["kind"] == "status" and line["load1"] == 0.52
    assert (line["wlan0_ip"], line["wlan0_signal_dbm"], line["gateway"]) == ("192.168.30.58", -47, "192.168.30.1")

    def boom(ip):
        raise TypeError("예상 못 한 모양")

    monkeypatch.setattr(ls, "ipv4_addrs", boom)
    got = ls.read_status("ssafy-01", tmp_path / "state", root=root, vcgencmd="없는-명령", ip=ip, iw=iw)
    assert got["load1"] == 0.52 and not any(k.startswith(("wlan0_", "eth0_", "gateway")) for k in got)


# ---------- 전원·열·저장·오디오·백엔드 (S15P31E111-207) ----------
# vcgencmd version·bootloader_version·pmic_read_adc, /proc/asound/cards 는 11/09 ssafy-01 에서 뽑은 그대로다
# (증거 2026-11-09-pi-spec/ssafy-01-A.txt). bootloader_config 출력은 KEY=VALUE 형식대로 만든 것이다. 단말에서 뽑지 않았다.
# systemctl show 칸과 'Main process exited' 줄의 필드는 11/10 노트북 systemd 255 에서 os.abort() 유닛으로 뽑았다.

PMIC_OUT = """ 3V7_WL_SW_A current(0)=0.15517290A
   3V3_SYS_A current(1)=0.05660394A
   1V8_SYS_A current(2)=0.16493220A
  DDR_VDD2_A current(3)=0.00487965A
  DDR_VDDQ_A current(4)=0.00000000A
   1V1_SYS_A current(5)=0.18445080A
    0V8_SW_A current(6)=0.27423630A
  VDD_CORE_A current(7)=0.69653990A
   3V3_DAC_A current(17)=0.00006105A
   3V3_ADC_A current(18)=0.00018315A
   0V8_AON_A current(16)=0.00299145A
      HDMI_A current(22)=0.03064710A
 3V7_WL_SW_V volt(8)=3.69884800V
   3V3_SYS_V volt(9)=3.30632200V
   1V8_SYS_V volt(10)=1.79389300V
  DDR_VDD2_V volt(11)=1.10219700V
  DDR_VDDQ_V volt(12)=0.60109830V
   1V1_SYS_V volt(13)=1.10402800V
    0V8_SW_V volt(14)=0.80256330V
  VDD_CORE_V volt(15)=0.90471220V
   3V3_DAC_V volt(20)=3.30219400V
   3V3_ADC_V volt(21)=3.30402600V
   0V8_AON_V volt(19)=0.79941320V
      HDMI_V volt(23)=5.18982000V
     EXT5V_V volt(24)=5.19250000V
      BATT_V volt(25)=0.00085470V
"""
VC_VERSION = """2026/05/11 12:20:02
Copyright (c) 2012 Broadcom
version 66f33f7e (release) (embedded)
"""
VC_BOOTLOADER = """2026/05/11 12:20:02
version 66f33f7e651cf482a26fb2c931a7587bb14e71db (release)
timestamp 1778498402
update-time 0
capabilities 0x0000007f
"""
VC_BOOTCONF = """[all]
BOOT_UART=1
BOOT_ORDER=0xf461
NET_INSTALL_AT_POWER_ON=1
"""
ASOUND_CARDS = """ 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0
                      vc4-hdmi-0
 1 [vc4hdmi1       ]: vc4-hdmi - vc4-hdmi-1
                      vc4-hdmi-1
 2 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""
ASOUND_NO_USB = ASOUND_CARDS.split(" 2 [")[0]


def fake_cmd(tmp_path, name, cases, calls=None):
    """첫 인자로 갈라 미리 정한 출력을 내는 가짜 명령. 모르는 인자면 rc=1."""
    body = "".join(f"  {arg}) cat <<'EOF'\n{out}EOF\n  ;;\n" for arg, out in cases.items())
    log = f'echo "{name} $* XDG=${{XDG_RUNTIME_DIR:-}}" >> "{calls}"\n' if calls else ""
    p = tmp_path / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text(f'#!/bin/sh\n{log}case "$1" in\n{body}  *) exit 1 ;;\nesac\n')
    p.chmod(0o755)
    return str(p)


def put_files(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text)
    return root


def test_pmic_from_real_output(tmp_path):
    vc = fake_cmd(tmp_path, "vcgencmd", {"pmic_read_adc": PMIC_OUT})
    got = ls.pmic(vc)
    assert got["pmic_ext5v_v"] == pytest.approx(5.1925, abs=0.001)
    assert got["pmic_core_v"] == pytest.approx(0.905, abs=0.001) and got["pmic_core_a"] == pytest.approx(0.697, abs=0.001)
    assert got["pmic_core_w"] == pytest.approx(0.90471220 * 0.69653990, abs=0.001)  # 0.63 W
    # 전압·전류가 둘 다 있는 12 레일의 곱 합. EXT5V·BATT 는 전류가 없어 빠진다
    rails = {"3V7_WL_SW": (3.698848, 0.1551729), "3V3_SYS": (3.306322, 0.05660394), "1V8_SYS": (1.793893, 0.1649322),
             "DDR_VDD2": (1.102197, 0.00487965), "DDR_VDDQ": (0.6010983, 0.0), "1V1_SYS": (1.104028, 0.1844508),
             "0V8_SW": (0.8025633, 0.2742363), "VDD_CORE": (0.9047122, 0.6965399), "3V3_DAC": (3.302194, 0.00006105),
             "3V3_ADC": (3.304026, 0.00018315), "0V8_AON": (0.7994132, 0.00299145), "HDMI": (5.18982, 0.0306471)}
    assert got["pmic_total_w"] == pytest.approx(sum(v * a for v, a in rails.values()), abs=0.001)  # 약 2.08 W


def test_pmic_absent_or_unknown_output(tmp_path):
    assert ls.pmic("없는-명령") == {}
    vc = fake_cmd(tmp_path, "vcgencmd", {"pmic_read_adc": 'error=2 error_msg="Invalid arguments"\n'})  # Pi 5 가 아닌 보드 모양
    assert ls.pmic(vc) == {}


def test_fan_prefers_pwmfan_and_none_without_fan(tmp_path):
    """번호가 아니라 이름으로 고른다 (11/09: 01·02·03 은 hwmon2, 04 는 hwmon1)."""
    root = put_files(tmp_path / "root", {
        "sys/class/hwmon/hwmon0/name": "cpu_thermal\n",
        "sys/class/hwmon/hwmon1/name": "other\n", "sys/class/hwmon/hwmon1/fan1_input": "999\n",
        "sys/class/hwmon/hwmon2/name": "pwmfan\n", "sys/class/hwmon/hwmon2/fan1_input": "3120\n",
    })
    assert ls.fan_rpm(root) == 3120
    like_04 = put_files(tmp_path / "root04", {"sys/class/hwmon/hwmon1/name": "pwmfan\n",
                                               "sys/class/hwmon/hwmon1/fan1_input": "0\n"})
    assert ls.fan_rpm(like_04) == 0
    assert ls.fan_rpm(tmp_path / "빈") is None


def proc_stat(*cores):
    """코어마다 (user, idle) → /proc/stat. 첫 줄은 합."""
    line = lambda name, u, i: f"{name} {u} 0 0 {i} 0 0 0 0 0 0"
    total = line("cpu ", sum(u for u, _ in cores), sum(i for _, i in cores))
    return "\n".join([total] + [line(f"cpu{n}", u, i) for n, (u, i) in enumerate(cores)]) + "\nintr 1 2 3\n"


def test_cpu_core_max_sees_one_busy_core(tmp_path):
    """한 코어만 꽉 차면 전체 cpu_pct 는 25% 언저리지만 cpu_core_max_pct 는 100 이다."""
    state = tmp_path / "state"
    assert ls.cpu_core_max_pct(proc_stat((100, 900), (100, 900), (100, 900), (100, 900)), state) is None  # 첫 표본
    later = proc_stat((200, 1800), (1100, 900), (200, 1800), (200, 1800))  # cpu1 만 1000 틱 내내 일했다
    assert ls.cpu_core_max_pct(later, state) == 100.0
    assert ls.cpu_pct(later, state) is None  # cpu.prev 는 따로라 아직 첫 표본


def test_cpu_core_count_change_resets(tmp_path):
    state = tmp_path / "state"
    ls.cpu_core_max_pct(proc_stat((1, 1), (1, 1)), state)
    assert ls.cpu_core_max_pct(proc_stat((5, 5), (5, 5), (5, 5)), state) is None


def test_swap_used():
    assert ls.swap_used_mb("SwapTotal:  2097136 kB\nSwapFree:   1048560 kB\n") == 1024  # 1048576 kB
    assert ls.swap_used_mb("SwapTotal:  0 kB\nSwapFree:   0 kB\n") == 0
    assert ls.swap_used_mb("MemTotal:  1 kB\n") is None


DISKSTATS = """ 179       0 mmcblk0 11014 5585 1171748 25479 1745 938 {w} 53377 0 10432 78856 0 0 0 0 0 0
 179       1 mmcblk0p1 300 0 9000 100 2 0 {w} 10 0 50 110 0 0 0 0 0 0
 179       2 mmcblk0p2 10000 5585 1100000 25000 1700 938 {w} 53000 0 10000 78000 0 0 0 0 0 0
 254       0 zram0 69 0 552 0 9999 0 999999 0 0 0 0 0 0 0 0 0 0
   7       0 loop0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
"""


def test_disk_write_rate_counts_whole_disk_only(tmp_path):
    """mmcblk0 만 센다 (파티션·zram·loop 는 뺀다). 60초에 2048 섹터 = 1 MiB → 분당 1.0."""
    state = tmp_path / "state"
    root = put_files(tmp_path / "root", {"proc/diskstats": DISKSTATS.format(w=91761)})
    assert ls.disk_write_mb_min(root, state, 1000.0) is None  # 첫 표본
    put_files(root, {"proc/diskstats": DISKSTATS.format(w=91761 + 2048)})
    assert ls.disk_write_mb_min(root, state, 1060.0) == 1.0
    put_files(root, {"proc/diskstats": DISKSTATS.format(w=500)})
    assert ls.disk_write_mb_min(root, state, 30.0) is None  # 재부팅: 가동 시간·카운터가 줄었다
    assert ls.disk_write_mb_min(tmp_path / "빈", state, 90.0) is None


def test_usb_audio(tmp_path):
    root = put_files(tmp_path / "root", {"proc/asound/cards": ASOUND_CARDS})
    assert ls.usb_audio(root) == 1
    put_files(root, {"proc/asound/cards": ASOUND_NO_USB})
    assert ls.usb_audio(root) == 0
    put_files(root, {"proc/asound/cards": "--- no soundcards ---\n"})
    assert ls.usb_audio(root) == 0
    assert ls.usb_audio(tmp_path / "빈") is None


SHOW_RUNNING = """LoadState=loaded
ActiveState=active
SubState=running
NRestarts=66
ExecMainStartTimestampMonotonic=94339332197
MainPID=1234
"""


def test_backend_unit_state_and_cron_env(tmp_path, monkeypatch):
    """cron 처럼 XDG_RUNTIME_DIR 이 없어도 /run/user/<uid> 를 채워 부른다. 가동 시간은 systemd 와 같은 단조 시계로."""
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    calls = tmp_path / "calls"
    sc = fake_cmd(tmp_path, "systemctl", {"--user": SHOW_RUNNING}, calls=calls)
    got = ls.backend(tmp_path / "state", systemctl=sc, mono_now=94339.332197 + 312.4)
    assert got == {"backend_state": "active/running", "backend_restarts": 66, "backend_up_s": 312, "backend_pid": 1234}
    [call] = called(calls)
    assert call.startswith("systemctl --user show e111-backend.service -p LoadState")
    assert call.endswith(f"XDG=/run/user/{os.getuid()}")


def test_backend_waiting_to_restart_has_no_uptime(tmp_path):
    show = SHOW_RUNNING.replace("active\n", "activating\n").replace("running", "auto-restart").replace("MainPID=1234", "MainPID=0")
    sc = fake_cmd(tmp_path, "systemctl", {"--user": show})
    got = ls.backend(tmp_path / "state", systemctl=sc, mono_now=99999.0)
    assert got == {"backend_state": "activating/auto-restart", "backend_restarts": 66}  # 다시 뜨기 전이라 pid 도 없다


def test_backend_unit_missing(tmp_path):
    """유닛이 없으면 (노트북, 손으로 띄운 회차) systemctl 은 rc=0 으로 not-found 를 준다. 칸을 빼야 한다."""
    show = "LoadState=not-found\nActiveState=inactive\nSubState=dead\nNRestarts=0\nExecMainStartTimestampMonotonic=0\n"
    sc = fake_cmd(tmp_path, "systemctl", {"--user": show})
    assert ls.backend(tmp_path / "state", systemctl=sc) == {}
    assert ls.backend(tmp_path / "state", systemctl="없는-명령") == {}


def exited(code, status, cursor, us=US, unit="e111-backend.service"):
    """사용자 관리자가 내는 'Main process exited' 항목 (11/10 노트북 systemd 255 의 필드)."""
    return entry(f"{unit}: Main process exited, code={code}, status={status}/ABRT", cursor=cursor, us=us, prio="4",
                 _SYSTEMD_UNIT="user@1000.service", _SYSTEMD_USER_UNIT="init.scope", USER_UNIT=unit,
                 EXIT_CODE=code, EXIT_STATUS=str(status), MESSAGE_ID="98e322203f7a4ed290d09fe03c09fe15")


def test_last_exit_comes_from_journal_and_sticks(tmp_path):
    """종료 사유는 저널 줄에서 잡아 남긴다. 다음 분에 저널 줄이 없어도, 유닛이 다시 떠도 상태 줄에 남는다."""
    root = put_files(tmp_path / "root", {"proc/loadavg": "0.5 0.4 0.3 1/200 999\n"})
    status = lambda host, state: ls.read_status(host, state, root=root, vcgencmd="없는-명령", systemctl="없는-명령")
    batch = [user_unit("접속: Success", cursor="c1"), exited("dumped", 6, "c2", us=US + 1),
             exited("exited", 3, "c3", us=US + 2, unit="e111-kiosk.service")]  # 다른 유닛은 안 본다
    day = datetime.date(2026, 11, 10)
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: batch, status=status, today=day)
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=status, today=day)
    got = lines(tmp_path / "out" / "ssafy-01-2026-11-10.jsonl")
    statuses = [g for g in got if g["kind"] == "status"]
    assert [s["backend_last_exit"] for s in statuses] == ["SIGABRT", "SIGABRT"]
    assert statuses[1]["backend_last_exit_ts"] == ls.iso_from_us(US + 1)
    exits = [g["msg"] for g in got if g["kind"] == "log" and "Main process exited" in g["msg"]]
    assert len(exits) == 2  # 관리자 줄은 로그 줄로도 그대로 올라간다 (대시보드 「백엔드 종료 기록」)

    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [exited("exited", 3, "c4", us=US + 9)], status=status, today=day)
    assert lines(tmp_path / "out" / "ssafy-01-2026-11-10.jsonl")[-1]["backend_last_exit"] == "exit 3"


def test_exit_label():
    assert ls.exit_label("dumped", "6") == "SIGABRT"
    assert ls.exit_label("killed", "9") == "SIGKILL"
    assert ls.exit_label("exited", "1") == "exit 1"
    assert ls.exit_label("killed", "200") == "signal 200"


# ---------- 커널 USB 사건·백엔드 스레드 CPU (S15P31E111-220) ----------

# 11/10 자체망 1회차 ssafy-01 커널 줄 (evidence raw/journal/ssafy-01-kernel.log 17:15:53~17:17:13 에서 골랐다)
KERNEL_1110 = [
    "usb usb3-port1: disabled by hub (EMI?), re-enabling...",
    "usb 3-1: USB disconnect, device number 5",
    "usb 3-1.3: USB disconnect, device number 6",
    "usb 3-1.4: USB disconnect, device number 7",
    "usb 3-1: new full-speed USB device number 8 using xhci-hcd",
    "hub 3-1:1.0: USB hub found",
    "usb 3-1.3: Product: USB Audio Device",
    "hdmi-audio-codec hdmi-audio-codec.4.auto: HDMI: Unknown ELD version 0",
]


def fake_journalctl(tmp_path, messages, calls=None):
    """journalctl -o json _TRANSPORT=kernel 흉내. --after-cursor 가 있으면 messages 를 k1, k2 … 커서로, 없으면(-n 1) 한 줄 k0."""
    after = "".join(json.dumps({"__CURSOR": f"k{n}", "_TRANSPORT": "kernel", "MESSAGE": m}, ensure_ascii=False) + "\n"
                    for n, m in enumerate(messages, 1))
    first = json.dumps({"__CURSOR": "k0", "_TRANSPORT": "kernel", "MESSAGE": "Booting Linux"}) + "\n"
    log = f'echo "$*" >> "{calls}"\n' if calls else ""
    p = tmp_path / "bin" / "journalctl"
    p.parent.mkdir(exist_ok=True)
    p.write_text(f"#!/bin/sh\n{log}case \"$*\" in\n  *--after-cursor=bad*) exit 1 ;;\n"
                 f"  *--after-cursor=*) cat <<'EOF'\n{after}EOF\n  ;;\n  *) cat <<'EOF'\n{first}EOF\n  ;;\nesac\n")
    p.chmod(0o755)
    return str(p)


def test_usb_events_count_disconnects_and_hub_resets_after_the_first_run(tmp_path):
    state, calls = tmp_path / "state", tmp_path / "calls"
    jc = fake_journalctl(tmp_path, KERNEL_1110 + ["usb 3-1.3: reset full-speed USB device number 9 using xhci-hcd"], calls)
    assert ls.usb_events(state, jc) == {}  # 처음: 커서만 잡는다
    assert (state / "kernel.cursor").read_text().strip() == "k0"
    assert ls.usb_events(state, jc) == {"usb_disconnect": 3, "usb_hub_reset": 2}  # EMI 1 + 장치 다시 초기화 1. new … 는 안 센다
    assert (state / "kernel.cursor").read_text().strip() == "k9"
    first, second = called(calls)
    assert "_TRANSPORT=kernel" in first and "-n 1" in first and "--after-cursor=k0" in second


def test_usb_events_quiet_minute_unreadable_journal_and_broken_cursor(tmp_path):
    state = tmp_path / "state"
    quiet = fake_journalctl(tmp_path, [])
    ls.usb_events(state, quiet)
    assert ls.usb_events(state, quiet) == {"usb_disconnect": 0, "usb_hub_reset": 0}
    (state / "kernel.cursor").write_text("bad\n")
    assert ls.usb_events(state, quiet) == {} and not (state / "kernel.cursor").exists()  # 다음 번에 처음부터
    assert ls.usb_events(state, "없는-명령") == {}
    empty = tmp_path / "empty"  # adm 그룹이 아니면 journalctl -q 는 rc=0 으로 아무것도 안 준다
    empty.write_text("#!/bin/sh\nexit 0\n")
    empty.chmod(0o755)
    assert [ls.usb_events(tmp_path / "s2", str(empty)) for _ in range(2)] == [{}, {}]


def test_status_line_carries_usb_counts(tmp_path):
    root = fake_root(tmp_path, "cpu  100 0 100 700 100 0 0 0 0 0")
    jc = fake_journalctl(tmp_path, KERNEL_1110)
    state = tmp_path / "state"
    assert "usb_disconnect" not in ls.read_status("ssafy-01", state, root=root, vcgencmd="없는-명령", journalctl=jc)
    got = ls.read_status("ssafy-01", state, root=root, vcgencmd="없는-명령", journalctl=jc)
    assert (got["usb_disconnect"], got["usb_hub_reset"]) == (3, 1)


def task_files(pid, threads, name="python"):
    """{tid: (utime+stime 틱, 시작 틱)} → 가짜 /proc/<pid>/task/<tid>/stat. 마지막 코어는 tid % 4."""
    files = {}
    for tid, (ticks, start) in threads.items():
        # ')' 뒤 칸: 0=state … 11=utime 12=stime 19=starttime 36=processor, 모두 50칸 (커널 6.x 의 52칸 stat)
        rest = ["S"] + ["0"] * 10 + [str(ticks), "0"] + ["0"] * 6 + [str(start)] + ["0"] * 16 + [str(tid % 4)] + ["0"] * 13
        files[f"proc/{pid}/task/{tid}/stat"] = f"{tid} ({name}) {' '.join(rest)}\n"
    return files


def test_task_stat_reads_ticks_start_and_core_even_with_odd_names():
    text = task_files(9, {77: (123, 4567)}, name="a) b (c")["proc/9/task/77/stat"]
    assert ls.task_stat(text) == ("a) b (c", 123, 4567, 1)


def test_threads_line_only_when_a_core_is_over_90(tmp_path):
    """1분(6000 틱)에 1240 이 6000 틱 → 100%. 상위 5개만, 높은 순. 넘지 않은 분에도 표본은 남긴다."""
    state, root = tmp_path / "state", tmp_path / "root"
    put_files(root, {"proc/uptime": "1000.0 1.0\n",
                     **task_files(1234, {1234: (500, 100), 1240: (100, 200), **{t: (10, 300) for t in range(1250, 1256)}})})
    assert ls.read_threads("ssafy-01", state, {"backend_pid": 1234, "cpu_core_max_pct": 100.0}, root=root, hz=100) is None
    put_files(root, {"proc/uptime": "1060.0 1.0\n",
                     **task_files(1234, {1234: (560, 100), 1240: (6100, 200), 1250: (40, 300), 1251: (25, 300),
                                         **{t: (10, 300) for t in range(1252, 1256)}})})
    assert ls.read_threads("ssafy-01", state, {"backend_pid": 1234, "cpu_core_max_pct": 88.0}, root=root, hz=100) is None
    put_files(root, {"proc/uptime": "1120.0 1.0\n",
                     **task_files(1234, {1234: (620, 100), 1240: (12100, 200), 1250: (70, 300), 1251: (40, 300),
                                         **{t: (10, 300) for t in range(1252, 1256)}})})
    got = ls.read_threads("ssafy-01", state, {"backend_pid": 1234, "cpu_core_max_pct": 100.0}, root=root, hz=100,
                          now=NOW)
    assert got == {"ts": "2026-10-28T12:35:40.000000+09:00", "host": "ssafy-01", "kind": "threads",
                   "cpu_core_max_pct": 100.0, "backend_pid": 1234, "backend_cpu_pct": 101.8, "span_s": 60.0,
                   "threads": 8, "top": "1240 python 100% 코어0; 1234 python 1% 코어2; 1250 python 0% 코어2; "
                                        "1251 python 0% 코어3; 1255 python 0% 코어3"}


def test_threads_after_restart_and_without_backend(tmp_path):
    """백엔드가 다시 떴으면 지난 표본 뒤에 생긴 스레드는 틱 전부를 쓴다. 지난 표본 전부터 있던 모르는 스레드는 뺀다."""
    state, root = tmp_path / "state", tmp_path / "root"
    put_files(root, {"proc/uptime": "1000.0 1.0\n", **task_files(1234, {1234: (500, 100)})})
    ls.read_threads("ssafy-01", state, {"backend_pid": 1234}, root=root, hz=100)
    put_files(root, {"proc/uptime": "1060.0 1.0\n", **task_files(2000, {2000: (3000, 103000), 2001: (50, 90000)})})
    got = ls.read_threads("ssafy-01", state, {"backend_pid": 2000, "cpu_core_max_pct": 95.0}, root=root, hz=100)
    assert got["top"] == "2000 python 50% 코어0" and got["threads"] == 2  # 2001 은 1000초 전에 생겼는데 표본에 없다
    assert ls.read_threads("ssafy-01", state, {"cpu_core_max_pct": 100.0}, root=root) is None  # 유닛 없음·멈춤
    assert not (state / "threads.prev").exists()


def test_threads_on_real_proc_finds_the_busy_thread(tmp_path):
    """진짜 /proc 로: 한 스레드만 바쁘게 도는 python 의 tid 가 맨 앞에 온다 (11/11 노트북 WSL 에서 task 파일 모양 확인)."""
    code = ("import threading,sys\n"
            "def spin():\n    while True: pass\n"
            "t=threading.Thread(target=spin,daemon=True); t.start()\n"
            "print(t.native_id, flush=True); sys.stdin.read()\n")
    proc = subprocess.Popen(["python3", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        busy = int(proc.stdout.readline())
        state = tmp_path / "state"
        ls.read_threads("ssafy-01", state, {"backend_pid": proc.pid})
        time.sleep(0.5)
        got = ls.read_threads("ssafy-01", state, {"backend_pid": proc.pid, "cpu_core_max_pct": 100.0})
    finally:
        proc.kill()
        proc.wait()
    assert got["top"].split()[0] == str(busy) and got["threads"] == 2


def test_collect_adds_the_threads_line_after_status_and_survives_its_failure(tmp_path, capsys):
    day = datetime.date(2026, 10, 28)
    line = {"ts": "t", "host": "ssafy-01", "kind": "threads", "top": "1 python 99% 코어0"}
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=fake_status, today=day,
               threads=lambda h, state, status: line if status["kind"] == "status" else None)
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=fake_status, today=day, threads=lambda h, s, st: None)
    ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=fake_status, today=day,
               threads=lambda h, s, st: 1 / 0)
    got = lines(tmp_path / "out" / "ssafy-01-2026-10-28.jsonl")
    assert [g["kind"] for g in got] == ["status", "threads", "status", "status"]
    assert "백엔드 스레드 CPU 를 못 읽었다" in capsys.readouterr().err


def test_status_without_any_207_source_keeps_old_fields(tmp_path):
    """새 칸의 출처(vcgencmd·hwmon·diskstats·asound·systemctl)가 하나도 없으면 새 칸은 모두 빠지고 옛 칸은 그대로다."""
    root = fake_root(tmp_path, "cpu  100 0 100 700 100 0 0 0 0 0")
    got = ls.read_status("ssafy-02", tmp_path / "state", root=root, vcgencmd="없는-명령", systemctl="없는-명령")
    new = {"pmic_ext5v_v", "pmic_core_v", "pmic_core_a", "pmic_core_w", "pmic_total_w", "fan_rpm", "cpu_core_max_pct",
           "swap_used_mb", "disk_write_mb_min", "usb_audio", "backend_state", "backend_restarts", "backend_up_s",
           "backend_last_exit", "backend_last_exit_ts"}
    assert not new & got.keys()
    assert {"temp_c", "load1", "mem_avail_mb", "arm_mhz", "uptime_s"} <= got.keys()


def test_status_line_carries_207_fields(tmp_path):
    """가짜 vcgencmd·/proc·/sys·systemctl 로 상태 줄을 두 번 낸다. 두 번째에 차분 칸까지 다 있다."""
    vc = fake_cmd(tmp_path, "vcgencmd", {"pmic_read_adc": PMIC_OUT, "get_throttled": "throttled=0x0\n"})
    sc = fake_cmd(tmp_path, "systemctl", {"--user": SHOW_RUNNING})
    root = fake_root(tmp_path, "cpu  100 0 100 700 100 0 0 0 0 0")
    put_files(root, {
        "proc/stat": proc_stat((100, 900), (100, 900)),
        "proc/meminfo": "MemTotal: 8000000 kB\nMemAvailable: 6144000 kB\nSwapTotal: 2097136 kB\nSwapFree: 2097136 kB\n",
        "sys/class/hwmon/hwmon2/name": "pwmfan\n", "sys/class/hwmon/hwmon2/fan1_input": "0\n",
        "proc/asound/cards": ASOUND_CARDS, "proc/diskstats": DISKSTATS.format(w=1000)})
    state = tmp_path / "state"
    ls.read_status("ssafy-01", state, root=root, vcgencmd=vc, systemctl=sc, mono_now=94400.0)
    put_files(root, {"proc/stat": proc_stat((700, 1300), (200, 1800)),  # cpu0 60%, cpu1 10% → 전체 35%
                     "proc/diskstats": DISKSTATS.format(w=1000 + 1024), "proc/uptime": "3660.55 1.0\n"})
    got = ls.read_status("ssafy-01", state, root=root, vcgencmd=vc, systemctl=sc, mono_now=94400.0)
    assert got["pmic_ext5v_v"] == pytest.approx(5.193, abs=0.001) and "pmic_total_w" in got
    assert (got["fan_rpm"], got["swap_used_mb"], got["usb_audio"]) == (0, 0, 1)
    assert (got["cpu_pct"], got["cpu_core_max_pct"]) == (35.0, 60.0)
    assert got["disk_write_mb_min"] == 0.5
    assert got["backend_restarts"] == 66 and got["backend_up_s"] == 60
    assert got["throttled"] == "0x0"


# ---------- 고정 제원 kind=spec (S15P31E111-207) ----------


def fake_pi(tmp_path, boot="17aa881b-d464-4f6a-b2a1-1e2f3a4b5c6d", git="d936e3f develop"):
    """11/09 ssafy-01 모양의 가짜 /proc·/sys·/boot 와 홈. 일련번호·MAC 칸을 일부러 넣어 둔다 (spec 에 안 실리는지 보려고)."""
    root = put_files(tmp_path / "root", {
        "proc/device-tree/model": b"Raspberry Pi 5 Model B Rev 1.1\x00",
        "proc/device-tree/serial-number": b"afe38ad335706e9a\x00",
        "proc/device-tree/chosen/power/max_current": (3000).to_bytes(4, "big"),
        "proc/device-tree/chosen/power/usb_max_current_enable": (0).to_bytes(4, "big"),
        "proc/device-tree/chosen/power/usb_over_current_detected": (0).to_bytes(4, "big"),
        "proc/cpuinfo": "processor\t: 0\nRevision\t: d04171\nSerial\t\t: afe38ad335706e9a\nModel\t\t: Raspberry Pi 5\n",
        "proc/meminfo": "MemTotal:        8251728 kB\nSwapTotal:       2097136 kB\n",
        "proc/sys/kernel/osrelease": "6.18.50+rpt-rpi-2712\n",
        "proc/sys/kernel/random/boot_id": boot + "\n",
        "proc/asound/cards": ASOUND_CARDS,
        "etc/os-release": 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nNAME="Debian GNU/Linux"\n',
        "etc/debian_version": "13.7\n",
        "boot/firmware/issue.txt": "Raspberry Pi reference 2026-10-06\nGenerated using pi-gen, …\n",
        "sys/devices/system/cpu/cpu0/cpufreq/scaling_governor": "ondemand\n",
        "sys/class/drm/card1-HDMI-A-1/status": "connected\n", "sys/class/drm/card1-HDMI-A-1/modes": "800x480\n640x480\n",
        "sys/class/drm/card1-HDMI-A-2/status": "disconnected\n", "sys/class/drm/card1-HDMI-A-2/modes": "",
        "sys/bus/usb/devices/usb3/idVendor": "1d6b\n",
        "sys/bus/usb/devices/3-1/idVendor": "1b3f\n", "sys/bus/usb/devices/3-1/idProduct": "2008\n",
        "sys/bus/usb/devices/3-1/product": "USB Audio Device\n", "sys/bus/usb/devices/3-1/bMaxPower": "100mA\n",
        "sys/bus/usb/devices/3-1/serial": "SECRET-SERIAL\n",
        "sys/bus/usb/devices/3-1:1.0/bInterfaceClass": "01\n",
        "sys/block/mmcblk0/size": "120797184\n", "sys/block/mmcblk0/device/name": "SE064\n",
        "sys/block/mmcblk0/device/date": "07/2024\n", "sys/block/zram0/size": "4194304\n",
        "sys/class/net/wlan0/address": "98:fe:54:22:fa:e4\n",
    })
    home = put_files(tmp_path / "home", {
        "e111/DEPLOYED": f"deployed_at=2026-11-04T16:56:20+0900\nfrom=ssafy@DESKTOP-SECRET\nsrc=/home/ssafy/orca/S15P31E111\n"
                         f"paths=infra eval backend ai\ngit={git}\ndirty=0\n",
        ".config/labwc/rc.xml": '<touch deviceName="ADS7846 Touchscreen" mapToOutput="HDMI-A-2" mouseEmulation="yes"/>\n',
        "e111/venv-backend/pyvenv.cfg": "home = /usr/bin\nversion = 3.13.5\n",
    })
    vc = fake_cmd(tmp_path, "vcgencmd", {"version": VC_VERSION, "bootloader_version": VC_BOOTLOADER,
                                          "bootloader_config": VC_BOOTCONF})
    return root, home, vc


def test_spec_line_fields(tmp_path):
    root, home, vc = fake_pi(tmp_path)
    got = ls.read_spec("ssafy-01", root=root, home=home, vcgencmd=vc, note="27W 어댑터")
    assert got["kind"] == "spec" and got["host"] == "ssafy-01" and got["boot"] == "17aa881b"
    assert got["model"] == "Raspberry Pi 5 Model B Rev 1.1" and got["revision"] == "d04171"
    assert (got["ram_mb"], got["swap_total_mb"]) == (8058, 2047)
    assert (got["os"], got["os_version"], got["image"]) == (
        "Debian GNU/Linux 13 (trixie)", "13.7", "Raspberry Pi reference 2026-10-06")
    assert got["kernel"] == "6.18.50+rpt-rpi-2712" and got["governor"] == "ondemand"
    assert got["firmware"] == "2026/05/11 12:20:02 66f33f7e"
    assert got["bootloader"] == "2026/05/11 12:20:02 66f33f7e"
    assert (got["eeprom_psu_max_current"], got["eeprom_boot_order"], got["eeprom_power_off_on_halt"]) == (
        "unset", "0xf461", "unset")
    assert (got["psu_max_current_ma"], got["usb_max_current_enable"], got["usb_over_current_detected"]) == (3000, 0, 0)
    assert got["storage"] == "mmcblk0 SE064 07/2024 57.6G"
    assert got["sound_usb"] == "GeneralPlus USB Audio Device"
    assert got["hdmi"] == "HDMI-A-1 800x480" and got["touch_output"] == "HDMI-A-2"
    assert got["usb_devices"] == "3-1 1b3f:2008 USB Audio Device 100mA"
    assert (got["battery"], got["power_note"]) == ("no_sensor", "27W 어댑터")
    assert (got["backend_git"], got["backend_dirty"], got["backend_deployed_at"]) == (
        "d936e3f develop", 0, "2026-11-04T16:56:20+0900")
    assert got["backend_python"] == "3.13.5" and got["python"].count(".") == 2


def test_spec_line_has_no_device_identifiers(tmp_path):
    """일련번호·MAC·배포한 노트북 이름은 싣지 않는다."""
    root, home, vc = fake_pi(tmp_path)
    text = json.dumps(ls.read_spec("ssafy-01", root=root, home=home, vcgencmd=vc), ensure_ascii=False)
    for secret in ("afe38ad335706e9a", "SECRET-SERIAL", "DESKTOP-SECRET", "98:fe:54", "/home/ssafy/orca"):
        assert secret not in text


def test_spec_line_on_bare_machine(tmp_path):
    """아무것도 없으면 이름·시각·배터리 칸만 남는다. 빈 문자열이나 0 을 지어내지 않는다."""
    got = ls.read_spec("ssafy-09", root=tmp_path / "빈", home=tmp_path / "빈집", vcgencmd="없는-명령")
    assert set(got) - {"backend_git"} == {"ts", "host", "kind", "battery", "python"}


def test_spec_once_per_boot_day_and_deploy(tmp_path):
    """부팅 뒤 첫 실행에 한 줄. 같은 날 같은 부팅이면 다시 안 낸다. 날짜·배포 판·부팅이 바뀌면 다시 낸다."""
    root, home, vc = fake_pi(tmp_path)
    base = tmp_path / "base"
    clock = {"now": datetime.datetime(2026, 11, 10, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))}
    spec = lambda host, state: ls.read_spec_if_due(host, state, root=root, home=home, vcgencmd=vc, now=clock["now"])

    def run():
        ls.collect(base, "ssafy-01", journal=lambda c: [], status=fake_status, spec=spec, today=clock["now"].date())
        return [g["kind"] for g in lines(ls.out_file(base, "ssafy-01", clock["now"].date()))]

    assert run() == ["status", "spec"]
    assert run() == ["status", "spec", "status"]  # 같은 부팅·같은 날
    put_files(home, {"e111/DEPLOYED": "git=5256bd8 develop\ndirty=0\n"})
    assert run()[-2:] == ["status", "spec"]  # 새로 배포했다
    clock["now"] += datetime.timedelta(days=1)
    assert run() == ["status", "spec"]  # 다음 날 (새 파일)
    put_files(root, {"proc/sys/kernel/random/boot_id": "99999999-0000-0000-0000-000000000000\n"})
    assert run()[-2:] == ["status", "spec"]  # 다시 켰다
    assert run()[-1] == "status"


def test_sample_fields_are_what_the_readers_emit(tmp_path):
    """대시보드 시험은 sample 의 칸 이름을 믿는다. 그 이름이 진짜 읽기 함수가 내는 이름과 같은지 여기서 본다."""
    ls.sample(tmp_path / "s", ["ssafy-91"], minutes=40)
    got = lines(next((tmp_path / "s").glob("*/*.jsonl")))
    sample_status = set().union(*(g.keys() for g in got if g["kind"] == "status"))
    [sample_spec] = [g for g in got if g["kind"] == "spec"]

    root, home, vc = fake_pi(tmp_path)
    assert set(sample_spec) == set(ls.read_spec("ssafy-91", root=root, home=home, vcgencmd=vc, note="메모"))

    vc = fake_cmd(tmp_path, "vcgencmd", {"pmic_read_adc": PMIC_OUT, "get_throttled": "throttled=0x0\n"})
    sc = fake_cmd(tmp_path, "systemctl", {"--user": SHOW_RUNNING})
    put_files(root, {"proc/stat": proc_stat((1, 9), (1, 9)), "proc/meminfo": "MemAvailable: 1 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n",
                     "proc/diskstats": DISKSTATS.format(w=1), "proc/uptime": "100.0 1.0\n",
                     "sys/class/hwmon/hwmon2/name": "pwmfan\n", "sys/class/hwmon/hwmon2/fan1_input": "0\n"})
    state = tmp_path / "state"
    jc = fake_journalctl(tmp_path, KERNEL_1110)
    ls.note_backend_exit([exited("dumped", 6, "c1")], state)
    ls.read_status("ssafy-91", state, root=root, vcgencmd=vc, systemctl=sc, mono_now=94400.0, journalctl=jc)
    put_files(root, {"proc/stat": proc_stat((5, 15), (2, 18)), "proc/diskstats": DISKSTATS.format(w=9),
                     "proc/uptime": "160.0 1.0\n"})
    real = ls.read_status("ssafy-91", state, root=root, vcgencmd=vc, systemctl=sc, mono_now=94400.0, journalctl=jc)
    new_in_sample = {k for k in sample_status if k.startswith(("pmic_", "fan_", "cpu_core", "swap_", "disk_write",
                                                                 "usb_", "backend_"))}
    assert len(new_in_sample) == 18 and new_in_sample <= set(real)
    # 스레드 줄·전송 줄도 진짜 함수가 내는 칸과 같다 (-220)
    [sample_threads] = {tuple(sorted(g)) for g in got if g["kind"] == "threads"}
    put_files(root, task_files(1234, {1234: (50, 10), 1240: (100, 10)}))
    ls.read_threads("ssafy-91", state, {"backend_pid": 1234}, root=root, hz=100)
    put_files(root, {"proc/uptime": "220.0 1.0\n", **task_files(1234, {1234: (60, 10), 1240: (6100, 10)})})
    assert set(sample_threads) == set(ls.read_threads("ssafy-91", state, {"backend_pid": 1234, "cpu_core_max_pct": 100.0},
                                                      root=root, hz=100))
    [sample_ship] = {tuple(sorted(g)) for g in got if g["kind"] == "ship"}
    put(tmp_path / "base", "ssafy-91-2026-10-28.jsonl")
    ok = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
    for _ in range(2):
        ls.sync(CONF, tmp_path / "base", "ssafy-91", run=ok, now=NOW)
    assert set(sample_ship) == set(lines(tmp_path / "base/out/ssafy-91-2026-10-28.jsonl")[-1])


def test_spec_failure_keeps_status_and_retries_a_day_later_warning_once(tmp_path, capsys):
    """제원 읽기가 계속 실패해도 상태 줄은 남는다. 경고는 실패가 시작될 때 한 번, 다시 해 보는 것은 하루 뒤 (S15P31E111-207 리뷰)."""
    calls = []
    result = {"broken": True}

    def spec(host, state):
        calls.append(1)
        if result["broken"]:
            raise OSError("읽다 죽음")
        return "k1", {"ts": "2026-11-10T09:00:00.000000+09:00", "host": host, "kind": "spec"}

    t0 = datetime.datetime(2026, 11, 10, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    fail_file = tmp_path / "state" / "spec.fail"

    def run(minutes):
        now = t0 + datetime.timedelta(minutes=minutes)
        ls.collect(tmp_path, "ssafy-01", journal=lambda c: [], status=fake_status, spec=spec, today=now.date(), now=now)
        return [g["kind"] for g in lines(ls.out_file(tmp_path, "ssafy-01", now.date()))], capsys.readouterr().err

    kinds, err = run(0)
    assert kinds == ["status"] and "고정 제원을 못 읽었다" in err and len(calls) == 1
    assert not (tmp_path / "state" / "spec.key").exists() and fail_file.exists()

    for m in (1, 2, 60, 24 * 60 - 1):  # 하루 안에는 읽지도 경고하지도 않는다
        kinds, err = run(m)
        assert kinds[-1] == "status" and err == "" and len(calls) == 1, m

    kinds, err = run(24 * 60)  # 하루 뒤 다시 해 본다. 또 실패해도 경고는 다시 남기지 않는다
    assert len(calls) == 2 and err == "" and kinds[-1] == "status"

    result["broken"] = False
    kinds, err = run(48 * 60)  # 또 하루 뒤 성공하면 제원 줄을 내고 실패 기록을 지운다
    assert len(calls) == 3 and kinds == ["status", "spec"] and not fail_file.exists()

    result["broken"] = True
    kinds, err = run(48 * 60 + 1)  # 새로 실패가 시작되면 다시 한 번 경고한다
    assert len(calls) == 4 and "고정 제원을 못 읽었다" in err


def test_spec_retry_due_ignores_a_broken_or_future_record(tmp_path):
    now = datetime.datetime(2026, 11, 10, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    assert ls.spec_retry_due(tmp_path, now)  # 기록 없음
    # 깨진 글, 시간대 없는 시각, 지금보다 뒤 시각(시계가 뒤로 돌아감)
    for text in ("엉망\n", "2026-11-10T09:00:00\n", "2027-11-10T09:00:00+09:00\n"):
        (tmp_path / "spec.fail").write_text(text)
        assert ls.spec_retry_due(tmp_path, now), text
    (tmp_path / "spec.fail").write_text("2026-11-10T08:00:00+09:00\n")
    assert not ls.spec_retry_due(tmp_path, now)  # 한 시간 전 실패는 기다린다


# ---------- 올리기·정리 ----------


CONF = {"EC2_HOST": "203.0.113.10", "EC2_USER": "e111", "EC2_KEY": "~/.ssh/e111_logship", "EC2_SSH_PORT": "",
        "EC2_LOG_DIR": ""}
NOW = datetime.datetime(2026, 10, 28, 12, 35, 40, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))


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
    assert ls.sync(CONF, tmp_path, "ssafy-02", run=ok, now=NOW) is True
    assert json.loads((tmp_path / "state" / "synced.json").read_text()) == {"ssafy-02-2026-10-28.jsonl": 6}


def test_sync_success_leaves_a_ship_line_with_size_and_gap(tmp_path):
    """올리기에 성공할 때마다 전송 줄 하나 (-220). 보낸 크기는 지난 성공 뒤 늘어난 바이트, gap_s 는 지난 성공 뒤 초."""
    out = put(tmp_path, "ssafy-02-2026-10-28.jsonl", "{}\n{}\n")
    ok = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
    ls.sync(CONF, tmp_path, "ssafy-02", run=ok, now=NOW)
    first = lines(out)[-1]
    assert first == {"ts": "2026-10-28T12:35:40.000000+09:00", "host": "ssafy-02", "kind": "ship", "sent_bytes": 6}
    size_after_first = out.stat().st_size  # 전송 줄까지 붙은 크기
    synced = tmp_path / "state" / "synced.json"
    os.utime(synced, (NOW.timestamp() - 1260, NOW.timestamp() - 1260))  # 지난 성공이 21분 전 (11/10 02 처럼 끊겼다 돌아옴)
    fail = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 255, "", "Network is unreachable")
    assert ls.sync(CONF, tmp_path, "ssafy-02", run=fail, now=NOW) is False
    assert lines(out)[-1] == first  # 실패하면 줄을 안 남긴다
    with open(out, "a") as f:
        f.write('{"n":1}\n')
    ls.sync(CONF, tmp_path, "ssafy-02", run=ok, now=NOW)
    second = lines(out)[-1]
    assert second["sent_bytes"] == size_after_first - 6 + len('{"n":1}\n') and second["gap_s"] == 1260.0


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
    assert kinds == {"log", "status", "spec", "threads", "ship"}
    assert all(g["host"] == "ssafy-91" for g in got)
    assert any(g.get("msg", "").startswith("보냄 #") for g in got)
    assert all("wlan0_mac" in g for g in got if g["kind"] == "status")  # 「단말 주소」 표 확인용 (-183)
    # -207: 표본도 새 칸을 싣는다. 대시보드 쿼리가 읽는 칸 이름과 같은지는 test_dashboard.py 가 본다
    assert all({"pmic_ext5v_v", "cpu_core_max_pct", "usb_audio", "backend_restarts"} <= g.keys()
               for g in got if g["kind"] == "status")
    assert [g["kind"] for g in got].count("spec") == 1 and got[0]["kind"] == "spec"


def test_sample_has_trace_lines_in_the_same_shape_as_the_backend(tmp_path):
    """대시보드 "발화 추적" 패널을 표본으로 본다 (S15P31E111-183). msg 가 계측 JSON 한 줄 그대로다."""
    ls.sample(tmp_path, ["ssafy-91"], minutes=4)
    records = [json.loads(x) for f in tmp_path.rglob("*.jsonl") for x in f.read_text(encoding="utf-8").splitlines()]
    traced = [json.loads(r["msg"]) for r in records if r["kind"] == "log" and r["msg"].startswith("{")]
    assert {x["stage"] for x in traced} >= {"asr_done", "play_start", "screen_cmd"}
    assert all(set(x) == {"v", "device", "stage", "mono_ns", "wall_ms", "session", "turn", "utt", "local_id", "extra"} for x in traced)
