#!/usr/bin/env python3
# fake_system.py: 단말 명령 흉내 (S15P31E111-65). 시험이 PATH 앞에 이 파일을 여러 이름으로 둔다.
#
# 노트북 설정을 건드리지 않고 스크립트를 끝까지 돌리려는 것이다. 흉내 내는 명령: sudo systemctl nmcli id tcpdump ss ip ping journalctl
# 상태는 $FAKE_STATE/state.json, 부른 명령은 $FAKE_STATE/calls.log 에 남는다.
# 진짜 systemd·NetworkManager 에서 본 동작은 infra/offline-lockdown.md §7 에 있다. 이 파일은 그 모양을 따른다.

import json
import os
import signal
import sys
import time
from pathlib import Path

STATE_DIR = Path(os.environ["FAKE_STATE"])
STATE_FILE = STATE_DIR / "state.json"
ALSO = {"rpi-connect.service": ("rpi-connect-wayvnc.service", "rpi-connect-signin.path")}  # rpi-connect 2.14.0 유닛 파일의 Also=


def load():
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}


def save(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def log(name, args):
    with (STATE_DIR / "calls.log").open("a", encoding="utf-8") as f:
        f.write(" ".join([name, *args]) + "\n")


def fail(message, code=1):
    print(message, file=sys.stderr)
    sys.exit(code)


def systemctl(args):
    state = load()
    scope = "system"
    words = []
    now = False
    for a in args:
        if a == "--user":
            scope = "user"
        elif a == "--global":
            scope = "global"
        elif a == "--now":
            now = True
        elif a in ("-q", "--quiet", "--no-pager"):
            pass
        else:
            words.append(a)
    verb, units = words[0], words[1:]
    table = state.setdefault("units", {}).setdefault(scope, {})
    fail_verbs = state.get("mask_fails", [])

    def unit(u):
        info = table.setdefault(u, {"enabled": "not-found", "active": "inactive", "file": False})
        # 스크립트가 유닛 파일을 쓰면 진짜 systemd 처럼 찾을 수 있게 된다
        written = Path(os.environ.get("E111_ROOT", "")) / "etc/systemd/system" / u
        if info["enabled"] == "not-found" and written.exists():
            info["enabled"] = "disabled"
        return info

    if verb == "daemon-reload":
        return
    if verb == "is-enabled":
        value = unit(units[0])["enabled"]
        print(value)
        sys.exit(0 if value in ("enabled", "static", "alias") else 1)
    if verb == "is-active":
        value = unit(units[0])["active"]
        print(value)
        sys.exit(0 if value == "active" else 3)
    if scope == "user" and state.get("no_user_bus"):
        fail("Failed to connect to bus: No medium found")
    for u in units:
        info = unit(u)
        if verb == "disable":
            if info["enabled"] == "not-found":
                fail(f"Failed to disable unit: Unit {u} does not exist")
            if info["enabled"] != "masked":
                info["enabled"] = "disabled"
            for also in ALSO.get(u, ()):
                if unit(also)["enabled"] == "enabled":
                    unit(also)["enabled"] = "disabled"
        elif verb == "enable":
            if info["enabled"] == "masked":
                fail(f"Failed to enable unit: Unit {u} is masked")
            if info["enabled"] == "not-found":
                fail(f"Failed to enable unit: Unit {u} does not exist")
            info["enabled"] = "enabled"
            # 진짜 systemd: [Install] Also= 로 딸린 유닛도 켠다. mask 면 그 유닛은 켜지지 않는다 (rpi-connect, 컨테이너에서 확인)
            for also in ALSO.get(u, ()):
                if unit(also)["enabled"] != "masked":
                    unit(also)["enabled"] = "enabled"
        elif verb == "mask":
            if u in fail_verbs:
                fail(f"Failed to mask unit: File {u} already exists")
            info["enabled"] = "masked"
        elif verb == "unmask":
            if u in state.get("unmask_fails", []):
                fail("Failed to unmask unit: Read-only file system")
            if info["enabled"] == "masked":
                info["enabled"] = "disabled" if info["file"] else "not-found"
        elif verb == "stop":
            info["active"] = "inactive"
        elif verb == "start":
            info["active"] = "active"
        else:
            fail(f"fake systemctl: 모르는 동사 {verb}")
        if now:
            # 진짜 systemd: 타이머가 깨울 서비스가 mask 면 타이머 시작을 거부한다 (apt-daily, 컨테이너에서 확인)
            if verb == "enable" and u.endswith(".timer") and table.get(u[: -len(".timer")] + ".service", {}).get("enabled") == "masked":
                fail(f"Failed to start {u}: Refusing to start, unit to trigger is masked")
            info["active"] = "active" if verb == "enable" else "inactive"
    save(state)


def nmcli(args):
    state = load()
    profiles = state.setdefault("profiles", {})
    if args[:2] == ["general", "reload"] or args[:2] == ["general", "status"]:
        return
    if args[:2] == ["networking", "connectivity"]:
        print(state.get("connectivity", "unknown"))
        return
    if args[:1] == ["-t"] and args[1] == "-f" and args[2] == "UUID,TYPE":
        for uuid, p in profiles.items():
            print(f"{uuid}:{p['connection.type']}")
        return
    if args[:1] == ["-g"]:
        field, uuid = args[1], args[-1]
        if uuid not in profiles:
            fail(f"Error: {uuid} - no such connection profile.", 10)
        print(profiles[uuid].get(field, ""))
        return
    if args[:2] == ["con", "modify"]:
        uuid = args[2]
        if uuid not in profiles:
            fail(f"Error: unknown connection '{uuid}'.", 10)
        pairs = args[3:]
        for key, value in zip(pairs[::2], pairs[1::2]):
            profiles[uuid][key] = value
        save(state)
        return
    fail(f"fake nmcli: 모르는 인자 {args}")


def ip(args):
    state = load()
    text = " ".join(args)
    if text in ("route show default", "-6 route show default"):
        routes = state.get("default_v6" if args[0] == "-6" else "default_v4", "")
        if routes:
            print(routes)
        return
    if args[:2] == ["link", "add"] and state.get("dummy_fails"):
        fail("Error: Unknown device type.", 2)
    if args[:2] == ["link", "add"]:
        state["probe"] = True
    elif args[:2] == ["link", "del"]:
        state["probe"] = False
    save(state)


def tcpdump(args):
    if "-d" in args:
        return
    print("tcpdump: listening on any", file=sys.stderr, flush=True)
    state = load()
    stop = {"now": False}

    def on_int(*_):
        stop["now"] = True

    signal.signal(signal.SIGINT, on_int)
    signal.signal(signal.SIGTERM, on_int)
    seen = 0
    for line in state.get("tcpdump_lines", []):
        print(line, flush=True)
    deadline = time.time() + 60
    while True:
        # 신호를 받은 뒤에도 한 번 더 센다: 진짜 tcpdump 도 이미 잡은 패킷은 내놓고 끝난다.
        # 이것이 없으면 E111_CAPTURE_SETTLE 을 줄인 시험에서 마지막 카나리를 보기 전에 끝날 수 있다 (-214)
        last = stop["now"] or time.time() >= deadline
        count = (STATE_DIR / "calls.log").read_text(encoding="utf-8").count("ping ") if (STATE_DIR / "calls.log").exists() else 0
        while seen < count and not state.get("canary_invisible"):
            seen += 1
            print(f"2026-11-06 12:00:0{seen}.000000 e111probe Out IP 192.0.2.2 > 192.0.2.1: ICMP echo request, id 1, seq 1, length 64", flush=True)
        if last:
            break
        time.sleep(0.02)
    print(f"{seen} packets captured\n{seen} packets received by filter\n0 packets dropped by kernel", file=sys.stderr, flush=True)


def main():
    name = os.environ["FAKE_NAME"]
    args = sys.argv[1:]
    log(name, args)
    if name == "sudo":
        if args[:1] == ["-v"]:  # 비밀번호를 미리 묻는 동작. 흉내 낼 것이 없다
            return
        os.execvp(args[0], args)
    if name == "id":
        state = load()
        print(state.get("uid", 1000) if "-u" in args else state.get("user", "ssafy-02"))
        return
    if name == "ss":
        print('tcp LISTEN 0 100 0.0.0.0:1883 0.0.0.0:* users:(("mosquitto",pid=11,fd=4))')
        return
    if name == "journalctl":
        print(load().get("journal", ""))
        if "--show-cursor" in args:
            print("-- cursor: s=fake")
        return
    if name == "ping":
        return
    handler = {"systemctl": systemctl, "nmcli": nmcli, "ip": ip, "tcpdump": tcpdump}.get(name)
    if handler is None:
        fail(f"fake_system: 모르는 이름 {name}")
    handler(args)


if __name__ == "__main__":
    main()
