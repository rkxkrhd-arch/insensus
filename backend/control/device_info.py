# device_info.py: 단말 정보 알림과 진행자 둘·단말 번호 겹침 경고 (S15P31E111-121, WP-26, mqtt-protocol §4.2)
#
# 같은 번호 둘은 서로 끊으며 약 1초마다 번갈아 붙어 run_id 가 A→B→A 로 되돌아온다. 끊김 사유로는 못 가른다(mosquitto 2.0.18 실측)

import json
import time
import uuid
from dataclasses import dataclass
from enum import Enum

from control.floor_link import COMMON, MODERATOR, PARTICIPANT
from control.presence import ONLINE

INFO_FMT = "e111/v1/device/{}/info"
INFO_ALL = INFO_FMT.format("+")

ROLES = (MODERATOR, PARTICIPANT)

APP_VERSION = "0.1.0"  # ❓ 버전을 어디서 매길지 정하지 않았다
CLASH_HOLD = 30.0  # 초. 번갈아 붙는 간격(약 1초)보다 넉넉히 길게 ⚠️ 우리가 정한 값

# §4.2. run_id 는 §4.2 에 없는 칸이라 없어도 받는다(스텁은 안 싣는다)
REQUIRED = {**COMMON, "role": str, "lang": str, "app_version": str}


@dataclass(frozen=True)
class DeviceInfo:
    role: str
    lang: str
    app_version: str
    run_id: str | None  # None 이면 그 단말은 겹침을 가리지 않는다


class WarningKind(str, Enum):
    TWO_MODERATORS = "two_moderators"
    SAME_NUMBER = "same_number"


# ❓ 합의 필요: contract FloorView 에 warnings: tuple[DeviceWarning, ...] 칸을 더하고 이 둘을 contract 로 옮긴다
@dataclass(frozen=True)
class DeviceWarning:
    kind: WarningKind
    devices: tuple[str, ...]  # 이름순


LABELS = {WarningKind.TWO_MODERATORS: "진행자 둘", WarningKind.SAME_NUMBER: "단말 번호 겹침"}


def new_run_id():
    return uuid.uuid4().hex


def info_message(name, role, lang, run_id, app_version=APP_VERSION):
    if role not in ROLES:
        raise ValueError(f"role 은 {'·'.join(ROLES)} 중 하나: {role!r}")
    return {
        "v": 1,
        "type": "device_info",
        "msg_id": uuid.uuid4().hex,
        "sender": name,
        "sent_at_ms": int(time.time() * 1000),
        "role": role,
        "lang": lang,
        "app_version": app_version,
        "run_id": run_id,
    }


def announce_info(client, name, role, lang, run_id):
    """on_connect 안에서 부른다(§4.2 CONNACK 직후마다). retained·QoS 1"""
    payload = json.dumps(info_message(name, role, lang, run_id), ensure_ascii=False)
    return client.publish(INFO_FMT.format(name), payload, qos=1, retain=True)


def parse_info(topic, payload):
    """((단말 번호, DeviceInfo), None) 이나 (None, 버릴 이유)."""
    head, tail = INFO_FMT.split("{}")
    device = topic.removeprefix(head).removesuffix(tail)
    if not device or "/" in device or topic != INFO_FMT.format(device):
        return None, "device_info 토픽 아님"

    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "JSON 아님"
    if not isinstance(data, dict):
        return None, "dict 아님"
    if data.get("type") != "device_info":
        return None, "device_info 아님"

    for key, typ in REQUIRED.items():
        if key not in data:
            return None, f"{key} 없음"
        if isinstance(data[key], bool) or not isinstance(data[key], typ):
            return None, f"{key} 타입 틀림"

    if data["v"] != 1:
        return None, "v가 1이 아님"
    if data["role"] not in ROLES:
        return None, f"모르는 role: {data['role'][:20]}"
    if not data["lang"]:
        return None, "lang 비었음"  # 언어 목록은 하드코딩하지 않는다(O-03)
    run_id = data.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not run_id):
        return None, "run_id 타입 틀림"
    if data["sender"] != device:
        return None, "토픽과 sender 다름"

    return (device, DeviceInfo(data["role"], data["lang"], data["app_version"], run_id)), None


def warning_line(warnings):
    if not warnings:
        return "경고 풀림"
    return "경고: " + " · ".join(f"{LABELS[w.kind]} {','.join(w.devices)}" for w in warnings)


class Roster:
    """진행자 단말의 단말 현황. 루프 스레드에서만 만진다. 경고가 바뀔 때만 report(한 줄)를 부른다.

    take·info·presence·recheck 는 recheck 를 다시 부를 때까지 기다릴 초를 돌려준다. 없으면 None.
    겹침 경고는 사건이 없어도 시간이 지나면 풀려야 해서 부르는 쪽 루프가 그때 recheck 를 부른다.
    """

    def __init__(self, me, report, hold=CLASH_HOLD):
        self.me = me
        self.report = report
        self.hold = hold
        self.shown = ()  # 마지막으로 알린 경고
        self._info = {}
        self._status = {}
        self._runs = {}  # 단말 → 본 run_id 모두
        self._clash_at = {}  # 단말 → 마지막으로 run_id 가 되돌아온 monotonic 초
        self._pending = False  # 돌려준 recheck 가 아직 안 불렸다. 번갈아 붙는 동안 타이머가 쌓이지 않게

    def take(self, topic, payload, now=None):
        got, problem = parse_info(topic, payload)
        if problem:
            self.report(f"버림: device_info {problem}")
            return None
        return self.info(*got, now=now)

    def info(self, device, info, now=None):
        now = time.monotonic() if now is None else now
        last = self._info.get(device)
        runs = self._runs.setdefault(device, set())
        if info.run_id is not None:
            if last is not None and last.run_id != info.run_id and info.run_id in runs:
                self._clash_at[device] = now
            runs.add(info.run_id)
        self._info[device] = info
        return self._check(now)

    def presence(self, device, status, now=None):
        self._status[device] = status
        return self._check(time.monotonic() if now is None else now)

    def recheck(self, now=None):
        self._pending = False
        return self._check(time.monotonic() if now is None else now)

    def online(self, device):
        return device == self.me or self._status.get(device) == ONLINE  # 내 presence 는 node.py 가 거른다

    def warnings(self, now):
        out = []
        # 꺼진 단말의 device_info 도 retained 로 남는다. 접속한 단말만 센다
        mods = {d for d, i in self._info.items() if i.role == MODERATOR and self.online(d)}
        moderators = sorted(mods | {self.me})  # Roster 는 진행자 단말만 쥔다. 내 device_info 가 돌아오기 전에도 센다
        if len(moderators) > 1:
            out.append(DeviceWarning(WarningKind.TWO_MODERATORS, tuple(moderators)))
        clashed = sorted(d for d, at in self._clash_at.items() if now - at < self.hold)
        if clashed:
            out.append(DeviceWarning(WarningKind.SAME_NUMBER, tuple(clashed)))
        return tuple(out)

    def _check(self, now):
        warnings = self.warnings(now)
        if warnings != self.shown:
            self.shown = warnings
            self.report(warning_line(warnings))
        live = [at for at in self._clash_at.values() if now - at < self.hold]
        if not live or self._pending:
            return None
        self._pending = True
        return min(live) + self.hold - now  # 타이머가 일찍 깨면 남은 만큼 다시 돌려준다
