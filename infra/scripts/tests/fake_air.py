#!/usr/bin/env python3
# fake_air.py: Pi 여러 대가 같은 무선을 쓰는 흉내 (S15P31E111-215). hotspot_offline.sh·hotspot_test.sh 시험용
#
# 시험이 PATH 앞에 이 파일을 여러 이름으로 둔다: nmcli ip ping iw systemctl systemd-run runuser id getent timedatectl
# mosquitto mosquitto_sub ss. 단말마다 FAKE_DEV(이름)가 다르고 상태 파일 FAKE_AIR 하나를 같이 쓴다:
# 진행자가 핫스팟을 켜면 참여자 스캔에 E111-TEST 가 보이고, 참여자가 붙으면 진행자 iw station dump 에 그 MAC 이 나온다.
# 부른 명령은 상태 폴더의 calls-<단말>.log 에 「epoch 초 이름 인자…」로 남는다.
# 진짜 NetworkManager 에서 본 모양(프로필 이름·필드)은 hotspot_offline.sh·hotspot_test.sh 가 부르는 것만 따른다.

import fcntl
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

AIR = Path(os.environ["FAKE_AIR"])
DEV = os.environ.get("FAKE_DEV", "dev")
NAME = os.environ["FAKE_NAME"]
SSID = "E111-TEST"
HOME_GW = "192.168.30.1"
HS_GW = os.environ.get("HOTSPOT_GW", "10.42.0.1")


@contextmanager
def air():
    """상태를 잠그고 읽어 넘긴다. 블록이 끝나면 쓴다 (진행자·참여자 프로세스가 같이 쓴다)."""
    with open(AIR.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        st = json.loads(AIR.read_text(encoding="utf-8"))
        yield st
        AIR.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def read_air():
    with open(AIR.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        return json.loads(AIR.read_text(encoding="utf-8"))


def log_call(args):
    with (AIR.parent / f"calls-{DEV}.log").open("a", encoding="utf-8") as f:
        f.write(f"{time.time():.3f} {NAME} {' '.join(args)}\n")


def fail(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def visible(st):
    """E111-TEST 가 보이나: 누가 핫스팟을 켰거나, 시험이 정한 시각(ssid_at ~ hide_at, 시작 뒤 초)이다."""
    if st.get("ap_on"):
        return True
    t = time.time() - st["t0"]
    at, hide = st.get("ssid_at"), st.get("hide_at")
    return at is not None and t >= at and (hide is None or t < hide)


def settle(st):
    """핫스팟이 사라졌는데 붙어 있다고 적힌 참여자는 끊는다 (진짜 NM 은 비컨을 잃으면 내린다)."""
    for d in st["devs"].values():
        prof = d["profiles"].get(d.get("active") or "", {})
        if prof.get("ssid") == SSID and prof.get("mode") != "ap" and not visible(st):
            d["active"] = None
            st["stations"].pop(d["mac"], None)


def me(st):
    return st["devs"][DEV]


def by_name(d, name):
    for uuid, p in d["profiles"].items():
        if p["id"] == name or uuid == name:
            return uuid
    return None


def ap_off(st):
    st["ap_on"] = False
    st["stations"] = {}
    settle(st)


# ---------- nmcli ----------
def nmcli(args):
    a = list(args)
    get = None
    while a and a[0].startswith("-"):
        o = a.pop(0)
        if o == "-g":
            get = a.pop(0)
        elif o in ("--wait", "-f"):
            a.pop(0)
    if a[:2] in (["con", "up"], ["connection", "up"]):
        return con_up(a[2:])
    with air() as st:
        settle(st)
        d = me(st)
        if get:
            return nm_get(st, d, get, a)
        if a[:2] == ["con", "show"] and "--active" in a:
            if d.get("active"):
                print(f"{d['active']}:wlan0")
            return
        if a == ["con", "show"]:   # -t -f NAME
            for p in d["profiles"].values():
                print(p["id"])
            return
        if a[:2] == ["con", "add"]:
            kv = dict(zip(a[2::2], a[3::2]))
            name = kv["con-name"]
            d["profiles"][f"{name}-uuid"] = {"id": name, "ssid": kv.get("ssid", ""), "autoconnect": kv.get("autoconnect", "yes"),
                                             "mode": kv.get("802-11-wireless.mode", "infrastructure"),
                                             "psk_flags": kv.get("wifi-sec.psk-flags", "0")}
            return
        if a[:2] == ["con", "delete"]:
            name = a[-1]
            uuid = by_name(d, name)
            if not uuid:
                fail(f"Error: unknown connection '{name}'.", 10)
            del d["profiles"][uuid]
            return
        if a[:2] == ["con", "down"]:
            uuid = by_name(d, a[-1])
            if uuid and d.get("active") == uuid:
                if d["profiles"][uuid].get("mode") == "ap":
                    ap_off(st)
                st["stations"].pop(d["mac"], None)
                d["active"] = None
                return
            fail(f"Error: '{a[-1]}' is not an active connection.", 10)
        if "wifi" in a and "list" in a:
            seen = ["SSAFY_202"] + ([SSID] if visible(st) else [])
            print("\n".join(seen))
            return
        if a[:2] == ["radio", "wifi"]:
            return
    fail(f"fake nmcli: 모르는 인자 {args}")


def nm_get(st, d, field, a):
    if a[:2] in (["dev", "show"], ["device", "show"]):
        prof = d["profiles"].get(d.get("active") or "")
        vals = {"GENERAL.STATE": "100 (connected)" if prof else "30 (disconnected)", "GENERAL.CONNECTION": prof["id"] if prof else ""}
        print("\n".join(vals[f] for f in field.split(",")))
        return
    uuid = by_name(d, a[-1])
    if not uuid:
        fail(f"Error: {a[-1]} - no such connection profile.", 10)
    p = d["profiles"][uuid]
    vals = {"802-11-wireless.ssid": p["ssid"], "connection.autoconnect": p["autoconnect"], "connection.uuid": uuid,
            "GENERAL.STATE": "activated" if d.get("active") == uuid else ""}
    print(vals[field])


def con_up(a):
    name = a[a.index("uuid") + 1] if "uuid" in a else a[0]
    psk = None
    if "passwd-file" in a:
        psk = Path(a[a.index("passwd-file") + 1]).read_text(encoding="utf-8").strip()
    time.sleep(read_air().get("up_delay", 0))   # NM 이 붙는 데 걸리는 시간. 잠그지 않고 쉰다
    with air() as st:
        settle(st)
        d = me(st)
        uuid = by_name(d, name)
        if not uuid:
            fail(f"Error: unknown connection '{name}'.", 10)
        p = d["profiles"][uuid]
        if p["ssid"] == SSID:
            if psk != f"802-11-wireless-security.psk:{st['psk']}":
                st["psk_bad"] = st.get("psk_bad", 0) + 1
                fail("Error: Connection activation failed: Secrets were required, but not provided.", 4)
            if p["mode"] == "ap":
                d["active"] = uuid
                st["ap_on"], st["ap_dev"] = True, DEV
                st["stations"].update(st.get("ghosts", {}))
            else:
                if not visible(st):
                    fail(f"Error: Connection activation failed: No network with SSID '{SSID}' found.", 4)
                d["active"] = uuid
                st["stations"][d["mac"]] = DEV
            return
        if st.get("ap_dev") == DEV and st.get("ap_on"):
            ap_off(st)
        st["stations"].pop(d["mac"], None)
        d["active"] = uuid


# ---------- ip · ping · iw ----------
def where(st, d):
    """이 단말이 지금 어디에 붙어 있나: home · join · ap · None."""
    p = d["profiles"].get(d.get("active") or "")
    if not p:
        return None
    if p["ssid"] == SSID:
        return "ap" if p["mode"] == "ap" else "join"
    return "home"


def ip(args):
    st = read_air()
    d = me(st)
    w = where(st, d)
    text = " ".join(args)
    if text.startswith("-4 route show default"):
        if w == "home":
            print(f"default via {HOME_GW} dev wlan0 proto dhcp src {d['ip']} metric 600")
        elif w == "join":
            print(f"default via {HS_GW} dev wlan0 proto dhcp src 10.42.0.33 metric 600")
        return
    if text.startswith("-4 -o addr show"):
        addr = {"home": d["ip"], "join": "10.42.0.33", "ap": "10.42.0.1"}.get(w)
        if addr:
            print(f"3: wlan0    inet {addr}/24 brd x scope global dynamic wlan0")
        return


def ping(args):
    st = read_air()
    settle(st)
    d = me(st)
    w = where(st, d)
    target = args[-1]
    count = int(args[args.index("-c") + 1]) if "-c" in args else 1
    ok = (target == HOME_GW and w == "home") or (target == HS_GW and (w == "ap" or (w == "join" and visible(st))))
    if ok:
        print(f"{count} packets transmitted, {count} received, 0% packet loss, time 1ms\nrtt min/avg/max/mdev = 1.000/2.000/3.000/0.500 ms")
        return
    print(f"{count} packets transmitted, 0 received, 100% packet loss, time 1ms")
    sys.exit(1)


def iw(args):
    st = read_air()
    settle(st)
    d = me(st)
    w = where(st, d)
    if args[-1] == "link":
        print("Connected to 02:00:00:00:00:01 (on wlan0)\n\tSSID: E111-TEST\n\tsignal: -38 dBm\n\ttx bitrate: 72.2 MBit/s"
              if w == "join" else "Not connected.")
    elif args[-1] == "dump" and w == "ap":
        for mac in st["stations"]:
            print(f"Station {mac} (on wlan0)\n\tsignal:  \t-40 [-40] dBm")


# ---------- 그 밖 ----------
def systemctl(args):
    words = [a for a in args if not a.startswith("-")]
    if words[:2] == ["is-active", "mosquitto"]:
        state = read_air().get("mosquitto", "active")
        if "--quiet" not in args:
            print(state)
        sys.exit(0 if state == "active" else 3)
    if words[:1] == ["is-active"]:   # --user is-active e111-backend.service
        print("active")


def main():
    args = sys.argv[1:]
    log_call(args)
    if NAME == "runuser":   # runuser -u <사용자> -- 명령…
        rest = args[args.index("--") + 1:]
        os.execvp(rest[0], rest)
    if NAME == "id":
        if args == ["-u"]:
            print(0)   # 시험은 root 인 척한다 (sudo 로 부른 것처럼)
        elif args[:1] == ["-u"]:
            print(os.getuid())
        else:
            print(os.environ.get("SUDO_USER", "ssafy"))
        return
    if NAME == "getent":
        print(f"{args[-1]}:x:{os.getuid()}:{os.getgid()}::{os.environ['FAKE_HOME']}:/bin/bash")
        return
    if NAME == "timedatectl":
        print("yes")
        return
    if NAME == "mosquitto_sub":
        sys.exit(1)
    if NAME == "ss":
        print('LISTEN 0 100 0.0.0.0:1883 0.0.0.0:* users:(("mosquitto",pid=11,fd=4))')
        return
    if NAME in ("mosquitto", "systemd-run"):
        return
    handler = {"nmcli": nmcli, "ip": ip, "ping": ping, "iw": iw, "systemctl": systemctl}.get(NAME)
    if handler is None:
        fail(f"fake_air: 모르는 이름 {NAME}")
    handler(args)


if __name__ == "__main__":
    main()
