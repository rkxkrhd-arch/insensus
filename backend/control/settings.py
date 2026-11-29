# settings.py: 단말 설정 파일에서 단말 번호·역할·언어를, 공통 설정에서 브로커 주소·끊김 값·HTTP 포트를 읽는다
# (S15P31E111-99, -139, -158)
# 형식·경로: infra/device-config.md §3·§4 (D-33·D-83). 읽기만 한다. 쓰기와 설정 화면은 B(B-9) 몫이다.
# 명령 인자가 파일보다 먼저다. 노트북에서는 설정 파일 하나로 단말 여러 개를 띄운다.
# 파일이 없으면 아래 기본값으로 돈다(노트북). 깨졌으면 한 줄 알리고 그 파일을 통째로 무시한다.
# 공통 설정은 값이 틀린 키만 기본값을 쓰고 키마다 한 줄 알린다. 하나 때문에 브로커 주소까지 버리면 단말끼리 못 만난다 (-168)
# ❓ 합의 필요: 설정은 B 가 읽어 사건으로 넘기기로 했다(계약 "남은 둘"). 그 사건이 오면 여기를 그것으로 바꾼다

import json
import os
from pathlib import Path

from control.floor_link import MODERATOR, PARTICIPANT
from control.presence import SESSION_EXPIRY, WILL_DELAY
from control.receive_filter import LANGS

SCHEMA = 1
COMMON_PATH = Path("/etc/e111/common.json")  # 이미지에 굽는 읽기 전용 파일 (§4)

PORT = 1883
KEEPALIVE = 7  # 10 이하여야 Pi 브로커(max_keepalive 10)에서 안 막힌다. -100 실측(T-NET-03): 멈춤 10.7~16.7초
# F-12-R9. paho 기본 상한(120초)이면 브로커가 다시 떠도 2분 가까이 늦게 붙는다
RECONNECT_MIN = 1
RECONNECT_MAX = 8

DEFAULTS = {"role": PARTICIPANT, "lang": "ko"}
VOICES = ("female", "male")  # 합성 목소리. 번호로 바꾸는 표는 device/device_b.py VOICE_SID (여성 F3 · 남성 M4)
# 설정 파일에 voice 가 없을 때의 목소리 (S15P31E111-237). 화면 앱의 처음 표시(여성)와 같아야 한다 — 화면은 목소리를 **눌러서 바꿀 때만**
# 저장하므로, 빈 값으로 두면 「여성」 이 보이는 단말의 문장에 목소리가 안 실려 듣는 단말이 제 설정으로 낸다 (11/12 3호기 → 1호기 남성)
DEFAULT_VOICE = "female"
FIELDS = {"device_id": ("name", None), "role": ("role", (MODERATOR, PARTICIPANT)), "lang": ("lang", LANGS),
          "voice": ("voice", VOICES)}  # 파일 키 → (인자, 허용값). voice 는 없어도 된다 (DEFAULT_VOICE)

# 공통 설정 (묶음, 키) → (인자, 기본값, 최솟값). 끊김 값은 코드에 박지 않는다 (F-12-R13). 최솟값이 None 이면 빈 글자만 막는다
COMMON = {
    ("mqtt", "host"): ("host", "localhost", None),
    ("mqtt", "port"): ("port", PORT, 1),
    ("mqtt", "keepalive_s"): ("keepalive", KEEPALIVE, 1),
    ("link", "will_delay_s"): ("will_delay", WILL_DELAY, 0),
    ("link", "session_expiry_s"): ("session_expiry", SESSION_EXPIRY, 0),
    ("link", "reconnect_min_s"): ("reconnect_min", RECONNECT_MIN, 1),
    ("link", "reconnect_max_s"): ("reconnect_max", RECONNECT_MAX, 1),
    # 화면 앱·healthz 를 내주는 HTTP 서버 (backend/httpd.py, S15P31E111-158). 기본값은 §4 예시와 같다
    ("backend", "port"): ("http_port", 8000, 1),
    ("backend", "healthz"): ("healthz", "/healthz", None),
}


def config_path(env=os.environ):
    """§3 규칙 2: $XDG_CONFIG_HOME/e111/device.json, 없으면 ~/.config/e111/device.json."""
    return Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "e111" / "device.json"


def _load(path):
    """(dict, None) 이나 (None, 이유). 파일이 없으면 ({}, None)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return None, f"읽을 수 없음 ({type(e).__name__})"
    if not isinstance(data, dict):
        return None, "dict 아님"
    if data.get("schema") != SCHEMA:
        return None, "schema 가 1이 아님"
    return data, None


def read_config(path):
    """({인자 이름: 값}, None) 이나 ({}, 이유). 파일이 없으면 ({}, None)."""
    data, problem = _load(path)
    if problem:
        return {}, problem
    got = {}
    for key, (arg, allowed) in FIELDS.items():
        value = data.get(key)
        if value is None:
            continue  # role·lang 이 없으면 첫 부팅이다 (§3 규칙 4)
        if not isinstance(value, str) or (allowed and value not in allowed):
            return {}, f"{key} 값이 틀림"
        got[arg] = value
    return got, None


def read_common(path):
    """공통 설정. ({인자 이름: 값}, [알릴 이유]). 파일이 없으면 ({}, []). 없는 키와 값이 틀린 키는 기본값을 쓴다."""
    data, problem = _load(path)
    if problem:
        return {}, [problem]
    got, problems = {}, []
    for (group, key), (arg, default, least) in COMMON.items():
        section = data.get(group, {})
        if not isinstance(section, dict):
            problem = f"{group} 가 dict 아님, 기본값을 쓴다"
            if problem not in problems:  # 묶음 안의 키마다 같은 줄을 남기지 않는다
                problems.append(problem)
            continue
        value = section.get(key)
        if value is None:
            continue
        if isinstance(default, str):
            ok = isinstance(value, str) and value != ""
        else:
            # 파이썬에서 bool은 int의 자식이라 isinstance(True, int)가 True다. true/false를 먼저 거른다
            ok = isinstance(value, int) and not isinstance(value, bool) and value >= least
        if not ok:
            problems.append(f"{group}.{key} 값이 틀림, 기본값을 쓴다")
            continue
        got[arg] = value
    return got, problems


def apply_config(args, warn):
    """인자에 없는 값을 args.config(단말)·args.common(공통) 에서 채운다. 거기도 없으면 기본값. 단말 번호가 없으면 끝낸다.

    깨진 파일은 알리고 무시한다. §3 규칙 4 의 "설정 오류" 화면은 B 몫이다 (contract DeviceStatus, 안건 14)
    공통 설정이 없으면 기본값으로 돈다. 노트북에는 그 파일이 없다
    """
    got, problem = read_config(args.config)
    if problem:
        warn(f"설정 파일 무시: {args.config} {problem}")
    common, problems = read_common(args.common)
    for problem in problems:
        warn(f"공통 설정 무시: {args.common} {problem}")
    got.update(common)  # 두 파일의 인자 이름은 겹치지 않는다

    defaults = {"name": None, **DEFAULTS, **{arg: default for arg, default, _ in COMMON.values()}}
    for arg, default in defaults.items():
        if getattr(args, arg, None) is None:  # 끊김 값은 명령 인자가 없다. 파일 아니면 기본값
            setattr(args, arg, got.get(arg, default))
    if args.name is None:
        raise SystemExit(f"단말 번호 없음: --name 이나 {args.config} 의 device_id")
    return args
