# test_offline_judge.py: 외부 접속 0건 판정(T-OPS-02) 시험 (S15P31E111-65)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests -q
#
# 표본의 tcpdump·ss 줄 모양은 노트북 컨테이너(Debian trixie, tcpdump 4.99)에서 실제로 뽑은 것과 같다.
# 판정이 지키는 세 가지:
#   1. 외부로 나간 흔적이 하나라도 있으면 실패다.
#   2. 캡처가 살아 있었다는 증거가 없으면 0건이어도 통과가 아니다(판정 불가).
#   3. 단말 안·무선망 안 통신은 세지 않는다.

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "offline_judge.py"
spec = importlib.util.spec_from_file_location("offline_judge", SCRIPT)
judge_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(judge_mod)

TS = "2026-11-06 12:00:00.000000"
CANARY = f"{TS} e111probe Out IP 192.0.2.2.40000 > 192.0.2.1.9: UDP, length 12"
STATS = "2 packets captured\n2 packets received by filter\n0 packets dropped by kernel\n"
LOCAL_SS = (
    "# 2026-11-06T12:00:00+09:00\n"
    'tcp ESTAB 0 0 10.42.0.5:43210 10.42.0.1:1883 users:(("python",pid=10,fd=5))\n'
    'tcp LISTEN 0 100 0.0.0.0:1883 0.0.0.0:* users:(("mosquitto",pid=11,fd=4))\n'
    'udp UNCONN 0 0 [::]:5353 [::]:* users:(("avahi-daemon",pid=12,fd=13))\n'
)


def capture(tmp_path, tcpdump=(), ss=LOCAL_SS, journal="", err=STATS, meta=None, canaries=2):
    """깨끗한 캡처 폴더 하나를 만든다. 시험은 한 군데만 바꾼다."""
    fields = {"host": "ssafy-02", "route": "probe", "canary_ip": "192.0.2.1", "canary_sent": "2"}
    fields.update(meta or {})
    d = tmp_path / "cap"
    d.mkdir()
    (d / "meta.env").write_text("".join(f"{k}={v}\n" for k, v in fields.items()), encoding="utf-8")
    (d / "tcpdump.txt").write_text("".join(line + "\n" for line in [CANARY] * canaries + list(tcpdump)), encoding="utf-8")
    (d / "tcpdump.err").write_text(err, encoding="utf-8")
    (d / "ss.txt").write_text(ss, encoding="utf-8")
    (d / "journal.txt").write_text(journal, encoding="utf-8")
    return d


def test_clean_capture_passes(tmp_path):
    r = judge_mod.judge(capture(tmp_path))
    assert r.verdict == judge_mod.PASS
    assert r.exit_code == 0
    assert r.canary_seen == 2


@pytest.mark.parametrize(
    "line,name",
    [
        # 참여자: 진행자 단말의 dnsmasq 로 묻는다. 목적지는 무선망 안이지만 이름은 외부다
        (f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 4660+ A? clients2.google.com. (37)", "clients2.google.com"),
        # 진행자: resolv.conf 가 비면 glibc 가 lo 로 묻는다
        (f"{TS} lo In IP 127.0.0.1.53000 > 127.0.0.53.53: 4660+ [1au] AAAA? pool.ntp.org. (41)", "pool.ntp.org"),
        (f"{TS} wlan0 Out IP6 fd00::5.53000 > fd00::1.53: 4660+ HTTPS? huggingface.co. (32)", "huggingface.co"),
        # 공인 주소를 거꾸로 묻는 것도 외부 조회다
        (f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 4660+ PTR? 8.8.8.8.in-addr.arpa. (38)", "8.8.8.8.in-addr.arpa"),
    ],
)
def test_external_name_query_fails_even_to_a_local_server(tmp_path, line, name):
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line]))
    assert r.verdict == judge_mod.FAIL
    assert r.exit_code == 1
    assert r.dns_external == {name: 1}


@pytest.mark.parametrize(
    "line",
    [
        f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 1+ A? ssafy-02.local. (32)",
        f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 1+ A? localhost. (27)",
        f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 1+ A? ssafy-02. (26)",
        f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 1+ PTR? 1.0.42.10.in-addr.arpa. (40)",
        # 답은 세지 않는다
        f"{TS} wlan0 In IP 10.42.0.1.53 > 10.42.0.5.53000: 1 NXDomain 0/0/0 (32)",
        # TCP DNS 연결 맺기에는 이름이 없다. 목적지가 안이면 세지 않는다
        f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: Flags [S], seq 1, win 64240, length 0",
    ],
)
def test_local_names_do_not_count(tmp_path, line):
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line]))
    assert r.verdict == judge_mod.PASS, r.lines()


@pytest.mark.parametrize(
    "line,key",
    [
        (f"{TS} wlan0 Out IP 10.42.0.5.40000 > 142.250.1.1.443: Flags [S], seq 1, win 64240, length 0", "142.250.1.1:443"),
        (f"{TS} e111probe Out IP 192.168.30.58.40000 > 8.8.8.8.123: NTPv4, Client, length 48", "8.8.8.8:123"),
        (f"{TS} wlan0 Out IP 10.42.0.5 > 1.1.1.1: ICMP echo request, id 1, seq 1, length 64", "1.1.1.1"),
        (f"{TS} wlan0 Out IP6 2001:db8::5.40000 > 2a00:1450::1.443: Flags [S], seq 1, win 64800, length 0", "2a00:1450::1:443"),
        # 진행자 무선망으로 들어와 밖으로 가려는 참여자 패킷
        (f"{TS} wlan0 In IP 10.42.0.7.40000 > 1.0.0.1.80: Flags [S], seq 1, win 64240, length 0", "1.0.0.1:80"),
        # 인터페이스 칸이 없는 옛 tcpdump 모양
        (f"{TS} IP 10.42.0.5.40000 > 142.250.1.2.443: Flags [S], seq 1, win 64240, length 0", "142.250.1.2:443"),
        # 외부 서버로 묻는 DNS 는 이름이 안쪽이어도 외부 접속이다
        (f"{TS} wlan0 Out IP 10.42.0.5.53000 > 8.8.4.4.53: 1+ A? ssafy-02.local. (32)", "8.8.4.4:53"),
    ],
)
def test_external_packet_fails(tmp_path, line, key):
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line]))
    assert r.verdict == judge_mod.FAIL
    assert r.packets_external == {key: 1}


@pytest.mark.parametrize(
    "line",
    [
        f"{TS} wlan0 Out IP 0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request, length 300",
        f"{TS} wlan0 Out IP 10.42.0.5.5353 > 224.0.0.251.5353: 0 [1au] PTR (QM)? _ipp._tcp.local. (40)",
        f"{TS} wlan0 Out IP6 fe80::5.5353 > ff02::fb.5353: 0 [1au] PTR (QM)? _ipp._tcp.local. (40)",
        f"{TS} wlan0 Out IP 10.42.0.5.40000 > 10.42.0.1.1883: Flags [P.], seq 1:3, ack 1, win 501, length 2",
        f"{TS} wlan0 Out IP6 fe80::5 > ff02::16: HBH ICMP6, multicast listener report v2, length 28",
    ],
)
def test_local_network_traffic_does_not_count(tmp_path, line):
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line]))
    assert r.verdict == judge_mod.PASS, r.lines()


def test_canary_is_not_counted_as_external(tmp_path):
    r = judge_mod.judge(capture(tmp_path))
    assert r.packets_external == {}


@pytest.mark.parametrize("canaries", [0, 1])
def test_missing_canary_is_unverifiable_not_pass(tmp_path, canaries):
    r = judge_mod.judge(capture(tmp_path, canaries=canaries))
    assert r.verdict == judge_mod.UNVERIFIABLE
    assert r.exit_code == 2


@pytest.mark.parametrize(
    "err",
    [
        "2 packets captured\n2 packets received by filter\n3 packets dropped by kernel\n",
        "",  # tcpdump 가 정상 종료하지 않아 통계가 없다
    ],
)
def test_bad_capture_stats_are_unverifiable(tmp_path, err):
    assert judge_mod.judge(capture(tmp_path, err=err)).verdict == judge_mod.UNVERIFIABLE


def test_unknown_line_is_unverifiable(tmp_path):
    r = judge_mod.judge(capture(tmp_path, tcpdump=[f"{TS} wlan0 Out ARP, Request who-has 10.42.0.1 tell 10.42.0.5"]))
    assert r.verdict == judge_mod.UNVERIFIABLE
    assert r.unparsed == 1


def test_no_ss_sample_is_unverifiable(tmp_path):
    assert judge_mod.judge(capture(tmp_path, ss="")).verdict == judge_mod.UNVERIFIABLE


@pytest.mark.parametrize("route", ["none", ""])
def test_no_route_is_unverifiable_because_attempts_die_in_the_socket(tmp_path, route):
    assert judge_mod.judge(capture(tmp_path, meta={"route": route})).verdict == judge_mod.UNVERIFIABLE


def test_default_route_is_enough(tmp_path):
    assert judge_mod.judge(capture(tmp_path, meta={"route": "default"})).verdict == judge_mod.PASS


@pytest.mark.parametrize("name", ["meta.env", "tcpdump.txt", "tcpdump.err", "ss.txt", "journal.txt"])
def test_missing_file_is_unverifiable(tmp_path, name):
    d = capture(tmp_path)
    (d / name).unlink()
    assert judge_mod.judge(d).verdict == judge_mod.UNVERIFIABLE


def test_ss_external_peer_fails_and_names_the_process(tmp_path):
    ss = LOCAL_SS + 'tcp SYN-SENT 0 1 10.42.0.5:40000 142.250.1.1:443 users:(("chromium",pid=99,fd=30))\n'
    r = judge_mod.judge(capture(tmp_path, ss=ss))
    assert r.verdict == judge_mod.FAIL
    assert r.ss_external == {"142.250.1.1:443 chromium": 1}


@pytest.mark.parametrize(
    "row",
    [
        'tcp ESTAB 0 0 [::ffff:10.42.0.1]:1883 [::ffff:10.42.0.5]:43210 users:(("mosquitto",pid=11,fd=9))',
        'udp ESTAB 0 0 10.42.0.5%wlan0:68 10.42.0.1:67 users:(("NetworkManager",pid=8,fd=20))',
        'udp UNCONN 0 0 [fe80::1]%wlan0:546 [::]:* users:(("NetworkManager",pid=8,fd=21))',
        "tcp ESTAB 0 0 127.0.0.1:8000 127.0.0.1:50000",
    ],
)
def test_ss_local_peers_do_not_count(tmp_path, row):
    r = judge_mod.judge(capture(tmp_path, ss=LOCAL_SS + row + "\n"))
    assert r.verdict == judge_mod.PASS, r.lines()


def test_ss_garbage_is_unverifiable(tmp_path):
    assert judge_mod.judge(capture(tmp_path, ss=LOCAL_SS + "이상한 줄\n")).verdict == judge_mod.UNVERIFIABLE


@pytest.mark.parametrize(
    "row",
    [
        "2026-11-06T12:00:01+0900 ssafy-02 systemd-timesyncd[300]: Timed out waiting for reply from 162.159.200.1:123",
        "2026-11-06T12:00:01+0900 ssafy-02 systemd[1]: Starting apt-daily.service - Daily apt download activities...",
        "2026-11-06T12:00:01+0900 ssafy-02 PackageKit[500]: refresh-cache transaction finished",
        "2026-11-06T12:00:01+0900 ssafy-02 rpi-connectd[501]: connecting",
        "2026-11-06T12:00:01+0900 ssafy-02 e111-backend[700]: Could not resolve host: huggingface.co",
        "2026-11-06T12:00:01+0900 ssafy-02 python3[701]: socket.gaierror: Temporary failure in name resolution",
    ],
)
def test_journal_trace_of_outside_access_fails(tmp_path, row):
    r = judge_mod.judge(capture(tmp_path, journal=row + "\n"))
    assert r.verdict == judge_mod.FAIL
    assert len(r.journal_hits) == 1


@pytest.mark.parametrize(
    "row",
    [
        # 브로커(무선망 안)에 아직 못 붙은 줄. 외부 접속이 아니다
        "2026-11-06T12:00:01+0900 ssafy-02 e111-backend[700]: 접속 실패: [Errno 101] Network is unreachable",
        # 잠금 명령 자체가 남긴 줄
        "2026-11-06T12:00:01+0900 ssafy-02 sudo[800]: ssafy-02 : COMMAND=/usr/bin/systemctl mask rpi-connect.service",
    ],
)
def test_journal_noise_does_not_count(tmp_path, row):
    r = judge_mod.judge(capture(tmp_path, journal=row + "\n"))
    assert r.verdict == judge_mod.PASS, r.lines()


def test_failure_beats_unverifiable(tmp_path):
    line = f"{TS} wlan0 Out IP 10.42.0.5.40000 > 142.250.1.1.443: Flags [S], seq 1, win 64240, length 0"
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line], canaries=0))
    assert r.verdict == judge_mod.FAIL


def test_widened_local_net_is_marked_as_not_formal(tmp_path):
    line = f"{TS} wlan0 Out IP 192.168.30.58.40000 > 192.168.30.1.80: Flags [S], seq 1, win 64240, length 0"
    r = judge_mod.judge(capture(tmp_path, tcpdump=[line]), extra_nets=["192.168.30.0/24"])
    assert r.verdict == judge_mod.PASS
    assert r.formal is False
    assert any("정식" in x for x in r.lines())


def test_formal_when_nothing_is_widened(tmp_path):
    assert judge_mod.judge(capture(tmp_path)).formal is True


def test_cli_exit_codes_and_json(tmp_path, capsys):
    d = capture(tmp_path, tcpdump=[f"{TS} wlan0 Out IP 10.42.0.5.53000 > 10.42.0.1.53: 1+ A? example.com. (29)"])
    out = tmp_path / "v.json"
    assert judge_mod.main([str(d), "--json", str(out)]) == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["verdict"] == judge_mod.FAIL
    assert data["dns_external"] == {"example.com": 1}
    assert "example.com" in capsys.readouterr().out


def test_cli_local_net_option_widens(tmp_path):
    line = f"{TS} wlan0 Out IP 192.168.30.58.40000 > 192.168.30.1.80: Flags [S], seq 1, win 64240, length 0"
    d = capture(tmp_path, tcpdump=[line])
    assert judge_mod.main([str(d)]) == 1
    assert judge_mod.main([str(d), "--local-net", "192.168.30.0/24"]) == 0
