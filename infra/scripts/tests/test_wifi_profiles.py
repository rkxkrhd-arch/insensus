# test_wifi_profiles.py: wifi_profiles.sh 시험 (S15P31E111-62)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests -q
#
# NetworkManager·sudo·Wi-Fi 없이 돈다. PATH 맨 앞에 가짜 명령을 두고, E111_WIFI_ROOT 아래 폴더를 / 로 쓴다.
# NM·systemd 를 바꾸는 호출은 E111_WIFI_FAKE_BIN 에 둔 가짜만 받는다. 시험 모드의 스크립트는 진짜를 부르지 않는다.
# 가짜 nmcli 는 진짜처럼 load·재시작 때 읽은 내용만 기억한다. 스크립트가 파일만 쓰고 NM 에 안 알리면 시험이 fail 한다.
# 진짜 NM 이 keyfile 을 어떻게 읽는지는 여기서 못 본다 (11/06 Debian trixie 컨테이너의 NM 1.52.1 로 따로 확인).

import configparser
import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "wifi_profiles.sh"
PSK = "test-only-not-a-real-psk"
NETWORK = {"ssid": "E111", "band": "bg", "channel": 6, "gateway": "10.42.0.1", "prefix": 24}

FAKE_NMCLI = r"""#!/usr/bin/env python3
import configparser, json, os, sys
from pathlib import Path

args = sys.argv[1:]
fake = Path(os.environ["FAKE_DIR"])
with open(fake / "calls.log", "a", encoding="utf-8") as f:
    f.write("nmcli " + " ".join(args) + "\n")
with open(fake / "env.log", "a", encoding="utf-8") as f:
    f.write(repr(dict(os.environ)) + "\n")

state_file = fake / "loaded.json"
loaded = json.loads(state_file.read_text()) if state_file.exists() else {}
conn_dir = Path(os.environ["E111_WIFI_ROOT"]) / "etc/NetworkManager/system-connections"

PROPS = {
    "connection.autoconnect": ("connection", "autoconnect", "bool", "yes"),
    "connection.autoconnect-priority": ("connection", "autoconnect-priority", "str", "0"),
    "connection.autoconnect-retries": ("connection", "autoconnect-retries", "str", "-1"),
    "connection.interface-name": ("connection", "interface-name", "str", ""),
    "802-11-wireless.mode": ("wifi", "mode", "str", ""),
    "802-11-wireless.ssid": ("wifi", "ssid", "str", ""),
    "802-11-wireless.band": ("wifi", "band", "str", ""),
    "802-11-wireless.channel": ("wifi", "channel", "str", "0"),
    "802-11-wireless-security.key-mgmt": ("wifi-security", "key-mgmt", "str", ""),
    "802-11-wireless-security.proto": ("wifi-security", "proto", "list", ""),
    "802-11-wireless-security.pairwise": ("wifi-security", "pairwise", "list", ""),
    "802-11-wireless-security.group": ("wifi-security", "group", "list", ""),
    "ipv4.method": ("ipv4", "method", "str", ""),
    "ipv4.addresses": ("ipv4", "address1", "str", ""),
    "ipv4.never-default": ("ipv4", "never-default", "bool", "no"),
    "ipv4.ignore-auto-dns": ("ipv4", "ignore-auto-dns", "bool", "no"),
    "ipv6.method": ("ipv6", "method", "str", ""),
}

def read(path):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    return {s: dict(parser[s]) for s in parser.sections()}

def save():
    state_file.write_text(json.dumps(loaded))

def show(conn, prop):
    if prop not in PROPS:
        sys.exit(f"가짜 nmcli: 모르는 속성 {prop}")
    section, key, kind, default = PROPS[prop]
    value = loaded[conn].get(section, {}).get(key)
    if value is None:
        return default
    if kind == "bool":
        return {"true": "yes", "false": "no"}[value]
    if kind == "list":
        return value.rstrip(";")
    return value

if args[:2] == ["connection", "load"]:
    path = Path(args[2])
    fail = os.environ.get("FAKE_LOAD_FAIL", "")   # "1" 이면 모든 파일, 파일 이름이면 그 파일만 거부
    if fail in ("1", path.name) or not path.exists() or path.stat().st_mode & 0o077:
        sys.exit("Could not load file")
    data = read(path)
    loaded[data["connection"]["id"]] = data
    save()
elif args[:2] == ["connection", "delete"]:
    loaded.pop(args[3], None)
    save()
    for path in conn_dir.glob("*.nmconnection"):
        if read(path)["connection"]["id"] == args[3]:
            path.unlink()
elif args[:3] == ["-t", "-f", "NAME"]:
    print("\n".join(loaded))
elif args[0] == "-g" and args[2:4] == ["connection", "show"]:
    override = json.loads(os.environ.get("FAKE_OVERRIDE", "{}")).get(f"{args[4]} {args[1]}")
    if override is not None:
        print(override)
    elif args[4] in loaded:
        print(show(args[4], args[1]))
    else:
        sys.exit(10)
elif args[0] == "-g" and args[2:4] == ["device", "show"]:
    print(os.environ.get("FAKE_ACTIVE", ""))
else:
    sys.exit("가짜 nmcli: 모르는 호출 " + " ".join(args))
"""

# 진짜 NM 처럼 재시작 때 폴더를 다시 읽는다
FAKE_SYSTEMCTL = r"""#!/usr/bin/env python3
import configparser, json, os, sys
from pathlib import Path

fake = Path(os.environ["FAKE_DIR"])
with open(fake / "calls.log", "a", encoding="utf-8") as f:
    f.write("systemctl " + " ".join(sys.argv[1:]) + "\n")
if sys.argv[1:] == ["restart", "NetworkManager"]:
    if os.environ.get("FAKE_RESTART_FAIL"):
        sys.exit(1)
    loaded = {}
    conn_dir = Path(os.environ["E111_WIFI_ROOT"]) / "etc/NetworkManager/system-connections"
    for path in conn_dir.glob("*.nmconnection"):
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(path, encoding="utf-8")
        data = {s: dict(parser[s]) for s in parser.sections()}
        loaded[data["connection"]["id"]] = data
    (fake / "loaded.json").write_text(json.dumps(loaded))
"""

FAKE_SHELL = {
    "ip": r"""#!/bin/sh
echo "ip $*" >>"$FAKE_DIR/calls.log"
case "$*" in
  *"route show default"*) printf '%s' "${FAKE_DEFAULT_ROUTE:-}" ;;
  *"route get"*) printf '%s\n' "${FAKE_ROUTE_GET:-}" ;;
  *"addr show"*) printf '%s\n' "${FAKE_ADDR:-}" ;;
esac
""",
    "nft": r"""#!/bin/sh
echo "nft $*" >>"$FAKE_DIR/calls.log"
printf '%s' "${FAKE_NFT:-}"
exit "${FAKE_NFT_RC:-0}"
""",
    "iptables": r"""#!/bin/sh
echo "iptables $*" >>"$FAKE_DIR/calls.log"
printf '%s' "${FAKE_IPT:-}"
""",
    "ping": r"""#!/bin/sh
echo "ping $*" >>"$FAKE_DIR/calls.log"
exit "${FAKE_PING_RC:-1}"
""",
    "mosquitto_pub": r"""#!/bin/sh
echo "mosquitto_pub $*" >>"$FAKE_DIR/calls.log"
exit "${FAKE_BROKER_RC:-0}"
""",
}


class Lab:
    """가짜 / 하나. common.json·secrets.env·ip_forward 를 갖춰 시작한다."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "root"
        self.fake = tmp_path / "fake"
        self.fake.mkdir()
        (self.root / "etc/e111").mkdir(parents=True)
        (self.root / "proc/sys/net/ipv4").mkdir(parents=True)
        self.forward = self.root / "proc/sys/net/ipv4/ip_forward"
        self.forward.write_text("0\n")
        self.conn_dir = self.root / "etc/NetworkManager/system-connections"
        self.nat_conf = self.root / "etc/NetworkManager/conf.d/e111-no-nat.conf"
        self.ap_file = self.conn_dir / "e111-ap.nmconnection"
        self.sta_file = self.conn_dir / "e111-sta.nmconnection"
        for name, body in [("nmcli", FAKE_NMCLI), ("systemctl", FAKE_SYSTEMCTL), *FAKE_SHELL.items()]:
            path = self.fake / name
            path.write_text(body, encoding="utf-8")
            path.chmod(0o755)
        self.write_common()
        self.write_secrets()

    def write_common(self, **network):
        self.common({"schema": 1, "network": {**NETWORK, **network}})

    def common(self, data):
        (self.root / "etc/e111/common.json").write_text(json.dumps(data), encoding="utf-8")

    def write_secrets(self, psk=PSK, mode=0o600, raw=None):
        path = self.root / "etc/e111/secrets.env"
        path.write_bytes(raw if raw is not None else f"E111_WIFI_PSK={psk}\n".encode())
        path.chmod(mode)

    def run(self, *args, env=None):
        full = {
            **os.environ,
            "PATH": f"{self.fake}:{os.environ['PATH']}",
            "E111_WIFI_ROOT": str(self.root),
            "E111_WIFI_FAKE_BIN": str(self.fake),
            "FAKE_DIR": str(self.fake),
            **(env or {}),
        }
        result = subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=full, cwd=self.fake, timeout=60)
        self.last_output = result.stdout + result.stderr
        return result

    def apply(self, env=None):
        result = self.run("apply", env=env)
        assert result.returncode == 0, result.stdout + result.stderr
        return result

    def calls(self):
        log = self.fake / "calls.log"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def clear_calls(self):
        (self.fake / "calls.log").unlink(missing_ok=True)

    def nm_loaded(self):
        """가짜 NM 이 지금 간직한 프로필. load·재시작 때만 바뀐다."""
        return json.loads((self.fake / "loaded.json").read_text(encoding="utf-8"))

    def changing_calls(self):
        """NM·시스템을 바꾸는 호출만."""
        return [c for c in self.calls() if c.startswith(("nmcli connection load", "nmcli connection delete", "systemctl"))]

    def snapshot(self):
        """etc 아래 파일마다 (경로, 모드, 내용, 수정 시각). 두 번 돌려 같은지 보는 데 쓴다."""
        out = {}
        for path in sorted((self.root / "etc").rglob("*")):
            if path.is_file():
                info = path.stat()
                out[str(path.relative_to(self.root))] = (stat.S_IMODE(info.st_mode), path.read_bytes(), info.st_mtime_ns)
        return out


@pytest.fixture
def lab(tmp_path):
    return Lab(tmp_path)


def keyfile(path):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    return parser


# ---------- AC: AP 프로필(autoconnect no)·STA 프로필 ----------

def test_AP_프로필은_자동으로_켜지지_않고_공통_설정의_값으로_열린다(lab):
    lab.apply()
    ap = keyfile(lab.ap_file)
    assert ap["connection"]["autoconnect"] == "false"
    assert ap["connection"]["interface-name"] == "wlan0"
    assert ap["wifi"]["mode"] == "ap"
    assert (ap["wifi"]["ssid"], ap["wifi"]["band"], ap["wifi"]["channel"]) == ("E111", "bg", "6")
    assert ap["ipv4"]["method"] == "shared"
    assert ap["ipv4"]["address1"] == "10.42.0.1/24"
    assert ap["ipv6"]["method"] == "disabled"


def test_AP_는_WPA2_만_연다(lab):
    lab.apply()
    security = keyfile(lab.ap_file)["wifi-security"]
    assert (security["key-mgmt"], security["proto"], security["pairwise"], security["group"]) == (
        "wpa-psk", "rsn;", "ccmp;", "ccmp;")


def test_STA_프로필은_자동으로_붙고_기본_경로와_DNS_를_받지_않는다(lab):
    lab.apply()
    sta = keyfile(lab.sta_file)
    assert sta["connection"]["autoconnect"] == "true"
    assert sta["connection"]["autoconnect-retries"] == "0"
    assert sta["wifi"]["mode"] == "infrastructure"
    assert sta["wifi"]["ssid"] == "E111"
    assert sta["ipv4"]["method"] == "auto"
    assert sta["ipv4"]["never-default"] == "true"
    assert sta["ipv4"]["ignore-auto-dns"] == "true"


def test_STA_는_대역과_채널을_잠그지_않아_진행자만_바꿔도_붙는다(lab):
    lab.apply()
    assert "band" not in keyfile(lab.sta_file)["wifi"]
    assert "channel" not in keyfile(lab.sta_file)["wifi"]


def test_프로필_파일은_root_만_읽는다(lab):
    lab.apply()
    assert stat.S_IMODE(lab.ap_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(lab.sta_file.stat().st_mode) == 0o600


def test_쓰고_나면_NM_이_읽은_값이_기대와_같다(lab):
    assert lab.apply().returncode == 0
    assert "nmcli -g connection.autoconnect connection show e111-ap" in lab.calls()


def test_NM_이_다르게_읽으면_apply_가_실패한다(lab):
    result = lab.run("apply", env={"FAKE_OVERRIDE": json.dumps({"e111-ap connection.autoconnect": "yes"})})
    assert result.returncode == 1
    assert "connection.autoconnect" in result.stdout


# ---------- AC: 2회 실행 동일 ----------

def test_두_번_돌려도_파일이_바이트와_수정_시각까지_같다(lab):
    lab.apply()
    before = lab.snapshot()
    lab.clear_calls()
    second = lab.apply()
    assert lab.snapshot() == before
    assert lab.changing_calls() == []
    assert "바뀐 것 없음" in second.stdout


def test_같은_입력이면_다른_단말에서도_같은_파일이_나온다(tmp_path):
    (tmp_path / "1").mkdir()
    (tmp_path / "2").mkdir()
    one = Lab(tmp_path / "1")
    two = Lab(tmp_path / "2")
    one.apply()
    two.apply()
    assert one.ap_file.read_bytes() == two.ap_file.read_bytes()
    assert one.sta_file.read_bytes() == two.sta_file.read_bytes()


def test_채널을_바꾸면_AP_만_다시_쓰고_NM_은_재시작하지_않는다(lab):
    lab.apply()
    sta_before = lab.sta_file.stat().st_mtime_ns
    lab.write_common(channel=11)
    lab.clear_calls()
    lab.apply()
    assert keyfile(lab.ap_file)["wifi"]["channel"] == "11"
    assert lab.sta_file.stat().st_mtime_ns == sta_before
    assert lab.changing_calls() == [f"nmcli connection load {lab.ap_file}"]


def test_비밀번호를_바꾸면_프로필_둘을_다시_쓴다(lab):
    lab.apply()
    lab.write_secrets("another-test-only-value")
    lab.clear_calls()
    lab.apply()
    assert keyfile(lab.ap_file)["wifi-security"]["psk"] == "another-test-only-value"
    assert keyfile(lab.sta_file)["wifi-security"]["psk"] == "another-test-only-value"
    assert len(lab.changing_calls()) == 2


def test_권한이_풀린_프로필은_다시_쓴다(lab):
    lab.apply()
    lab.ap_file.chmod(0o644)
    lab.apply()
    assert stat.S_IMODE(lab.ap_file.stat().st_mode) == 0o600


def test_쓰다_남은_임시_파일이_없다(lab):
    lab.apply()
    assert sorted(p.name for p in lab.conn_dir.iterdir()) == ["e111-ap.nmconnection", "e111-sta.nmconnection"]


# ---------- AC: SSID·PSK·대역·채널은 공통 설정·secrets 에서만 ----------

@pytest.mark.parametrize("missing", ["ssid", "band", "channel", "gateway", "prefix"])
def test_공통_설정에_값이_없으면_기본값으로_채우지_않고_멈춘다(lab, missing):
    lab.common({"schema": 1, "network": {k: v for k, v in NETWORK.items() if k != missing}})
    result = lab.run("apply")
    assert result.returncode == 1
    assert not lab.ap_file.exists()


def test_공통_설정_파일이_없으면_멈춘다(lab):
    (lab.root / "etc/e111/common.json").unlink()
    result = lab.run("apply")
    assert result.returncode == 1
    assert "common.json" in result.stderr


def test_공통_설정이_깨졌으면_멈춘다(lab):
    (lab.root / "etc/e111/common.json").write_text("{깨짐", encoding="utf-8")
    assert lab.run("apply").returncode == 1


def test_공통_설정의_값을_그대로_쓴다(lab):
    lab.write_common(ssid="OTHER-NET", band="a", channel=149, gateway="10.50.0.1", prefix=16)
    lab.apply()
    ap = keyfile(lab.ap_file)
    assert (ap["wifi"]["ssid"], ap["wifi"]["band"], ap["wifi"]["channel"]) == ("OTHER-NET", "a", "149")
    assert ap["ipv4"]["address1"] == "10.50.0.1/16"
    assert keyfile(lab.sta_file)["wifi"]["ssid"] == "OTHER-NET"


@pytest.mark.parametrize("ssid", ["", "한글", "has space", "semi;colon", "x" * 33, 7, None])
def test_SSID_는_영문_숫자만_받는다(lab, ssid):
    lab.write_common(ssid=ssid)
    assert lab.run("apply").returncode == 1


@pytest.mark.parametrize("gateway,prefix", [("10.42.0", 24), ("10.42.0.1", 33), ("10.42.0.1", "24"), ("10.42.0.1", True), (1, 24)])
def test_게이트웨이가_틀리면_멈춘다(lab, gateway, prefix):
    lab.write_common(gateway=gateway, prefix=prefix)
    assert lab.run("apply").returncode == 1


# ---------- AC 배경: 비DFS 채널 (F-14-R11) ----------

@pytest.mark.parametrize("band,channel", [("bg", 1), ("bg", 6), ("bg", 13), ("a", 36), ("a", 48), ("a", 149), ("a", 161)])
def test_비DFS_채널은_받는다(lab, band, channel):
    lab.write_common(band=band, channel=channel)
    lab.apply()
    assert keyfile(lab.ap_file)["wifi"]["channel"] == str(channel)


@pytest.mark.parametrize(
    "band,channel",
    [("a", 52), ("a", 64), ("a", 100), ("a", 144), ("a", 165), ("a", 6), ("bg", 0), ("bg", 14), ("bg", 36),
     ("bg", "6"), ("bg", True), ("6g", 1), ("BG", 6), (None, 6), (["bg"], 6)],
)
def test_DFS_이거나_없는_채널은_거부한다(lab, band, channel):
    lab.write_common(band=band, channel=channel)
    result = lab.run("apply")
    assert result.returncode == 1
    assert not lab.ap_file.exists()


# ---------- 비밀번호: 어디에도 새지 않는다 ----------

def test_비밀번호가_어떤_출력과_명령_인자에도_안_나온다(lab):
    outputs = []
    for args, env in [(["plan"], {}), (["apply"], {}), (["apply"], {}), (["plan"], {}),
                      (["check"], {"FAKE_ACTIVE": "e111-ap", "FAKE_ADDR": "3: wlan0 inet 10.42.0.1/24 brd x"}),
                      (["remove"], {}), (["remove", "--yes"], {})]:
        result = lab.run(*args, env=env)
        outputs += [result.stdout, result.stderr]
    assert PSK not in "\n".join(outputs)
    assert lab.calls()
    assert PSK not in "\n".join(lab.calls())


def test_비밀번호가_자식_프로세스_환경변수로_새지_않는다(lab):
    lab.apply()
    env_log = (lab.fake / "env.log").read_text(encoding="utf-8")
    assert "E111_WIFI_ROOT" in env_log
    assert PSK not in env_log


def test_비밀번호는_프로필에만_쓴다(lab):
    lab.apply()
    assert keyfile(lab.ap_file)["wifi-security"]["psk"] == PSK
    assert keyfile(lab.sta_file)["wifi-security"]["psk"] == PSK
    assert PSK.encode() not in lab.nat_conf.read_bytes()


def test_바뀐_비밀번호를_미리보기에_보여_주지_않는다(lab):
    lab.apply()
    lab.write_secrets("another-test-only-value")
    result = lab.run("plan")
    assert "another-test-only-value" not in result.stdout + result.stderr
    assert PSK not in result.stdout + result.stderr
    assert "비밀번호 또는 권한만 다름" in result.stdout


def test_비밀번호_파일이_없으면_멈춘다(lab):
    (lab.root / "etc/e111/secrets.env").unlink()
    result = lab.run("apply")
    assert result.returncode == 1
    assert "secrets.env" in result.stderr


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o400])
def test_비밀번호_파일_권한이_0600_이_아니면_멈춘다(lab, mode):
    lab.write_secrets(mode=mode)
    result = lab.run("apply")
    assert result.returncode == 1
    assert "0600" in result.stderr
    assert not lab.ap_file.exists()


@pytest.mark.parametrize(
    "raw",
    [b"E111_WIFI_PSK=\n", b"E111_WIFI_PSK=short12\n", b"E111_WIFI_PSK=" + b"x" * 64 + b"\n", b"OTHER=abcdefghij\n",
     b"E111_WIFI_PSK=abcdefghij\r\n", b"E111_WIFI_PSK= abcdefghij\n", b"E111_WIFI_PSK=abcdefghij \n",
     "E111_WIFI_PSK=비밀번호비밀번호\n".encode()],
)
def test_쓸_수_없는_비밀번호는_거부하고_값을_찍지_않는다(lab, raw):
    lab.write_secrets(raw=raw)
    result = lab.run("apply")
    assert result.returncode == 1
    assert not lab.ap_file.exists()
    assert "abcdefghij" not in result.stdout + result.stderr
    assert "short12" not in result.stdout + result.stderr


def test_비밀번호_파일을_실행하지_않는다(lab):
    lab.write_secrets("$(touch ran)")
    lab.apply()
    assert not (lab.fake / "ran").exists()
    assert keyfile(lab.ap_file)["wifi-security"]["psk"] == "$(touch ran)"


def test_비밀번호의_역슬래시를_keyfile_규칙대로_쓴다(lab):
    lab.write_secrets(r"back\slash#;'8")
    lab.apply()
    assert r"psk=back\\slash#;'8" in lab.ap_file.read_text(encoding="utf-8").splitlines()


def test_공백이_든_비밀번호도_한_줄로_쓴다(lab):
    lab.write_secrets("two words here")
    lab.apply()
    assert "psk=two words here" in lab.sta_file.read_text(encoding="utf-8").splitlines()


# ---------- AC: NAT·IP 포워딩 없음 (F-14-R7) ----------

def test_NAT_를_끄는_설정을_쓰고_NM_을_한_번만_다시_시작한다(lab):
    lab.apply()
    assert lab.nat_conf.read_text() == "[main]\nfirewall-backend=none\n"
    assert lab.calls().count("systemctl restart NetworkManager") == 1
    lab.clear_calls()
    lab.apply()
    assert "systemctl restart NetworkManager" not in lab.calls()


def test_NAT_설정이_지워졌으면_다시_쓰고_NM_을_다시_시작한다(lab):
    lab.apply()
    lab.nat_conf.unlink()
    lab.clear_calls()
    lab.apply()
    assert lab.nat_conf.exists()
    assert "systemctl restart NetworkManager" in lab.calls()


def test_NM_재시작이_실패하면_다음_apply_가_다시_시작한다(lab):
    assert lab.run("apply", env={"FAKE_RESTART_FAIL": "1"}).returncode == 1
    lab.clear_calls()
    lab.apply()
    assert "systemctl restart NetworkManager" in lab.calls()


def test_NM_이_프로필을_거부하면_다음_apply_가_다시_읽힌다(lab):
    assert lab.run("apply", env={"FAKE_LOAD_FAIL": "1"}).returncode == 1
    lab.clear_calls()
    lab.apply()
    assert f"nmcli connection load {lab.ap_file}" in lab.calls()


def test_처음_쓴_프로필을_NM_이_거부하면_파일을_남기지_않는다(lab):
    assert lab.run("apply", env={"FAKE_LOAD_FAIL": "1"}).returncode == 1
    assert list(lab.conn_dir.iterdir()) == []


def test_NM_이_바뀐_프로필을_거부하면_예전_파일을_그대로_되돌린다(lab):
    lab.apply()
    lab.write_common(channel=11)
    before = lab.snapshot()   # 숨은 파일까지 본다. 예전 파일 사본이 남아도 다르다
    result = lab.run("apply", env={"FAKE_LOAD_FAIL": "1"})
    assert result.returncode == 1
    assert "예전으로 되돌렸다" in result.stderr
    assert lab.snapshot() == before
    assert lab.nm_loaded()["e111-ap"]["wifi"]["channel"] == "6"
    lab.apply()
    assert keyfile(lab.ap_file)["wifi"]["channel"] == "11"


def test_두_번째_프로필을_NM_이_거부하면_먼저_읽힌_프로필도_되돌려_NM_에_다시_읽힌다(lab):
    lab.apply()
    lab.write_secrets("another-test-only-value")
    before = lab.snapshot()
    lab.clear_calls()
    result = lab.run("apply", env={"FAKE_LOAD_FAIL": "e111-sta.nmconnection"})
    assert result.returncode == 1
    assert lab.snapshot() == before
    assert lab.changing_calls() == [f"nmcli connection load {f}" for f in (lab.ap_file, lab.sta_file, lab.ap_file)]
    assert lab.nm_loaded()["e111-ap"]["wifi-security"]["psk"] == PSK
    assert lab.nm_loaded()["e111-sta"]["wifi-security"]["psk"] == PSK


def test_NM_재시작이_실패하면_예전_NAT_설정을_되돌린다(lab):
    lab.nat_conf.parent.mkdir(parents=True)
    lab.nat_conf.write_text("[main]\nfirewall-backend=nftables\n", encoding="utf-8")
    lab.nat_conf.chmod(0o644)
    before = lab.snapshot()
    assert lab.run("apply", env={"FAKE_RESTART_FAIL": "1"}).returncode == 1
    assert lab.snapshot() == before
    lab.clear_calls()
    lab.apply()
    assert "systemctl restart NetworkManager" in lab.calls()
    assert lab.nat_conf.read_text(encoding="utf-8") == "[main]\nfirewall-backend=none\n"


def test_이전_공유_모드가_남긴_ip_forward_를_끈다(lab):
    lab.forward.write_text("1\n")
    lab.apply()
    assert lab.forward.read_text().strip() == "0"


def test_ip_forward_가_0_이면_건드리지_않는다(lab):
    lab.apply()
    before = lab.forward.stat().st_mtime_ns
    lab.apply()
    assert lab.forward.stat().st_mtime_ns == before


# ---------- 미리보기 ----------

def test_미리보기는_아무것도_바꾸지_않는다(lab):
    lab.forward.write_text("1\n")
    before = lab.snapshot()
    result = lab.run("plan")
    assert result.returncode == 0
    assert lab.snapshot() == before
    assert lab.changing_calls() == []
    assert lab.forward.read_text().strip() == "1"
    assert "새로 만듦" in result.stdout
    assert "ip_forward" in result.stdout


def test_명령을_안_주면_미리보기다(lab):
    result = lab.run()
    assert result.returncode == 0
    assert not lab.ap_file.exists()
    assert "새로 만듦" in result.stdout


def test_적용_뒤_미리보기는_그대로라고_한다(lab):
    lab.apply()
    result = lab.run("plan")
    assert "새로 만듦" not in result.stdout
    assert "바뀜" not in result.stdout
    assert "바뀌는 것 없음" in result.stdout


def test_바뀌는_값을_미리보기로_보여_준다(lab):
    lab.apply()
    lab.write_common(channel=11)
    result = lab.run("plan")
    assert "channel=6" in result.stdout
    assert "channel=11" in result.stdout
    assert keyfile(lab.ap_file)["wifi"]["channel"] == "6"


def test_미리보기도_값이_틀리면_알려_준다(lab):
    lab.write_common(band="a", channel=100)
    result = lab.run("plan")
    assert result.returncode == 1
    assert "DFS" in result.stdout + result.stderr


# ---------- 확인 ----------

AP_UP = {"FAKE_ACTIVE": "e111-ap", "FAKE_ADDR": "3: wlan0    inet 10.42.0.1/24 brd 10.42.0.255 scope global"}
STA_UP = {"FAKE_ACTIVE": "e111-sta", "FAKE_ROUTE_GET": "10.42.0.1 dev wlan0 src 10.42.0.77 uid 0"}


def test_적용_전_확인은_실패한다(lab):
    result = lab.run("check")
    assert result.returncode == 1
    assert "[실패]" in result.stdout


def test_내려가_있으면_프로필과_NAT_만_본다(lab):
    lab.apply()
    lab.clear_calls()
    result = lab.run("check", env={"FAKE_ACTIVE": "SSAFY_202"})
    assert result.returncode == 0, result.stdout
    assert "[실패]" not in result.stdout
    assert not [c for c in lab.calls() if c.startswith(("mosquitto_pub", "ping"))]


def test_확인은_아무것도_바꾸지_않는다(lab):
    lab.apply()
    before = lab.snapshot()
    lab.clear_calls()
    lab.run("check", env=AP_UP)
    assert lab.snapshot() == before
    assert lab.changing_calls() == []


def test_진행자가_켜져_있으면_게이트웨이와_브로커를_본다(lab):
    lab.apply()
    result = lab.run("check", env=AP_UP)
    assert result.returncode == 0, result.stdout
    assert any(c.startswith("mosquitto_pub") and "-h 10.42.0.1" in c and "-q 1" in c for c in lab.calls())


def test_진행자의_게이트웨이_주소가_다르면_실패한다(lab):
    lab.apply()
    result = lab.run("check", env={**AP_UP, "FAKE_ADDR": "3: wlan0 inet 10.42.0.9/24 brd x"})
    assert result.returncode == 1


def test_참여자가_붙어_있으면_브로커와_바깥을_본다(lab):
    lab.apply()
    result = lab.run("check", env=STA_UP)
    assert result.returncode == 0, result.stdout
    assert any(c.startswith("ping") for c in lab.calls())
    assert any(c.startswith("mosquitto_pub") and "-h 10.42.0.1" in c for c in lab.calls())


def test_참여자가_밖으로_나가면_실패한다(lab):
    lab.apply()
    result = lab.run("check", env={**STA_UP, "FAKE_PING_RC": "0"})
    assert result.returncode == 1
    assert "밖으로" in result.stdout


def test_참여자가_다른_길로_게이트웨이에_가면_실패한다(lab):
    lab.apply()
    result = lab.run("check", env={**STA_UP, "FAKE_ROUTE_GET": "10.42.0.1 via 192.168.30.1 dev wlan0 src 192.168.30.58"})
    assert result.returncode == 1


@pytest.mark.parametrize("up", [AP_UP, STA_UP], ids=["진행자", "참여자"])
def test_기본_경로가_있으면_실패한다(lab, up):
    lab.apply()
    result = lab.run("check", env={**up, "FAKE_DEFAULT_ROUTE": "default via 10.42.0.1 dev wlan0\n"})
    assert result.returncode == 1
    assert "기본 경로" in result.stdout


@pytest.mark.parametrize("up", [AP_UP, STA_UP], ids=["진행자", "참여자"])
def test_브로커가_안_받으면_실패한다(lab, up):
    lab.apply()
    assert lab.run("check", env={**up, "FAKE_BROKER_RC": "1"}).returncode == 1


def test_NAT_규칙이_있으면_실패한다(lab):
    lab.apply()
    nft = "table ip nm-shared-wlan0 {\n ip saddr 10.42.0.0/24 ip daddr != 10.42.0.0/24 masquerade\n}\n"
    result = lab.run("check", env={"FAKE_NFT": nft})
    assert result.returncode == 1
    assert "NAT" in result.stdout


def test_iptables_NAT_규칙이_있으면_실패한다(lab):
    lab.apply()
    assert lab.run("check", env={"FAKE_IPT": "-A POSTROUTING -s 10.42.0.0/24 -j MASQUERADE\n"}).returncode == 1


def test_규칙을_못_읽으면_통과라고_하지_않는다(lab):
    lab.apply()
    result = lab.run("check", env={"FAKE_NFT_RC": "1"})
    assert "nft 규칙 못 읽음" in result.stdout
    assert "[통과] nft" not in result.stdout


def test_포워딩이_켜져_있으면_실패한다(lab):
    lab.apply()
    lab.forward.write_text("1\n")
    result = lab.run("check")
    assert result.returncode == 1
    assert "ip_forward" in result.stdout


def test_프로필을_손으로_고쳤으면_실패한다(lab):
    lab.apply()
    lab.ap_file.write_text(lab.ap_file.read_text(encoding="utf-8").replace("channel=6", "channel=1"), encoding="utf-8")
    assert lab.run("check").returncode == 1


def test_NM_이_읽은_값이_다르면_실패한다(lab):
    lab.apply()
    result = lab.run("check", env={"FAKE_OVERRIDE": json.dumps({"e111-sta ipv4.never-default": "no"})})
    assert result.returncode == 1
    assert "ipv4.never-default" in result.stdout


def test_브로커_주소가_게이트웨이와_다르면_알려_준다(lab):
    lab.common({"schema": 1, "network": NETWORK, "mqtt": {"host": "192.168.30.5"}})
    lab.apply()
    result = lab.run("check")
    assert "[참고]" in result.stdout
    assert "192.168.30.5" in result.stdout


# ---------- 되돌리기 ----------

def test_되돌리면_만든_것만_지운다(lab):
    other = lab.conn_dir
    other.mkdir(parents=True)
    keep = other / "SSAFY_202.nmconnection"
    keep.write_text("[connection]\nid=SSAFY_202\ntype=wifi\n", encoding="utf-8")
    keep.chmod(0o600)
    lab.apply()
    lab.clear_calls()
    result = lab.run("remove", "--yes")
    assert result.returncode == 0, result.stderr
    assert not lab.ap_file.exists()
    assert not lab.sta_file.exists()
    assert not lab.nat_conf.exists()
    assert keep.exists()
    assert lab.calls().count("systemctl restart NetworkManager") == 1


def test_되돌리기는_두_번_돌려도_된다(lab):
    lab.apply()
    lab.run("remove", "--yes")
    lab.clear_calls()
    result = lab.run("remove", "--yes")
    assert result.returncode == 0
    assert lab.changing_calls() == []
    assert "지울 것 없음" in result.stdout


def test_되돌리기는_공통_설정과_비밀번호가_없어도_된다(lab):
    lab.apply()
    (lab.root / "etc/e111/common.json").unlink()
    (lab.root / "etc/e111/secrets.env").unlink()
    assert lab.run("remove", "--yes").returncode == 0
    assert not lab.ap_file.exists()


def test_되돌린_뒤_다시_적용할_수_있다(lab):
    lab.apply()
    first = lab.ap_file.read_bytes()
    lab.run("remove", "--yes")
    lab.apply()
    assert lab.ap_file.read_bytes() == first


def test_되돌리기는_yes_가_없으면_지울_것만_보이고_멈춘다(lab):
    lab.apply()
    before = lab.snapshot()
    lab.clear_calls()
    result = lab.run("remove", env={"FAKE_ACTIVE": "e111-ap"})
    assert result.returncode == 0
    assert lab.snapshot() == before
    assert lab.changing_calls() == []
    for word in ["프로필 e111-ap", "프로필 e111-sta", str(lab.ap_file), str(lab.sta_file), str(lab.nat_conf),
                 "NetworkManager 를 다시 시작한다", "지금 켜진 e111-ap", "remove --yes"]:
        assert word in result.stdout


def test_되돌리기는_yes_말고_다른_인자를_받지_않는다(lab):
    lab.apply()
    lab.clear_calls()
    result = lab.run("remove", "-y")
    assert result.returncode == 1
    assert lab.changing_calls() == []
    assert lab.ap_file.exists()


# ---------- 입구 ----------

def test_모르는_명령은_사용법을_보여_준다(lab):
    result = lab.run("켜기")
    assert result.returncode == 2
    assert "apply" in result.stdout


@pytest.mark.skipif(os.geteuid() == 0, reason="root 로 돌면 이 검사를 볼 수 없다 (CI 컨테이너)")
def test_root_가_아니면_멈춘다(lab):
    result = lab.run("plan", env={"E111_WIFI_ROOT": ""})
    assert result.returncode == 1
    assert "sudo" in result.stderr


# PATH 의 가짜 nmcli·systemctl 이 단말의 진짜 명령 자리에 있다. E111_WIFI_FAKE_BIN 이 없으면 스크립트가 부르면 안 된다
def test_시험_모드에서_가짜가_없으면_apply_가_NM_과_systemd_를_바꾸지_않는다(lab):
    result = lab.run("apply", env={"E111_WIFI_FAKE_BIN": ""})
    assert result.returncode == 1   # NM 이 안 읽었으니 성공이라 하지 않는다
    assert lab.changing_calls() == []
    assert "진짜 명령을 부르지 않았다: systemctl restart NetworkManager" in result.stderr
    assert f"진짜 명령을 부르지 않았다: nmcli connection load {lab.ap_file}" in result.stderr


def test_시험_모드에서_가짜가_없으면_되돌리기가_NM_과_systemd_를_바꾸지_않는다(lab):
    lab.apply()
    lab.clear_calls()
    result = lab.run("remove", "--yes", env={"E111_WIFI_FAKE_BIN": ""})
    assert result.returncode == 0
    assert lab.changing_calls() == []
    assert "진짜 명령을 부르지 않았다: nmcli connection delete id e111-ap" in result.stderr
    assert "진짜 명령을 부르지 않았다: systemctl restart NetworkManager" in result.stderr


@pytest.mark.parametrize("root", ["/", "/.", "//", "/etc/.."])
def test_시험_폴더로_진짜_루트를_주면_멈춘다(lab, root):
    result = lab.run("plan", env={"E111_WIFI_ROOT": root})
    assert result.returncode == 1
    assert "시험 전용" in result.stderr
    assert lab.calls() == []


def test_스크립트에_SSID_채널_비밀번호_값이_박혀_있지_않다():
    text = SCRIPT.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "E111-TEST" not in code
    assert "ssid=E111" not in code
    assert "channel=6" not in code
    assert "10.42.0.1" not in code
    assert "psk=$" in code
