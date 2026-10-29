# settings.py: 단말 설정 파일에서 단말 번호·역할·언어를 읽는다 (S15P31E111-99)
# 형식·경로: infra/device-config.md §3 (D-33). 읽기만 한다. 쓰기와 설정 화면은 B(B-9) 몫이다.
# 명령 인자가 파일보다 먼저다. 노트북에서는 설정 파일 하나로 단말 여러 개를 띄운다.
# ❓ 합의 필요: 설정은 B 가 읽어 사건으로 넘기기로 했다(계약 "뺀 셋"). 그 사건이 오면 여기를 그것으로 바꾼다

import json
import os
from pathlib import Path

from control.floor_link import MODERATOR, PARTICIPANT
from control.receive_filter import LANGS

SCHEMA = 1
DEFAULTS = {"role": PARTICIPANT, "lang": "ko"}
FIELDS = {"device_id": ("name", None), "role": ("role", (MODERATOR, PARTICIPANT)), "lang": ("lang", LANGS)}  # 파일 키 → (인자, 허용값)


def config_path(env=os.environ):
    """§3 규칙 2: $XDG_CONFIG_HOME/e111/device.json, 없으면 ~/.config/e111/device.json."""
    return Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "e111" / "device.json"


def read_config(path):
    """({인자 이름: 값}, None) 이나 ({}, 이유). 파일이 없으면 ({}, None)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return {}, f"읽을 수 없음 ({type(e).__name__})"
    if not isinstance(data, dict):
        return {}, "dict 아님"
    if data.get("schema") != SCHEMA:
        return {}, "schema 가 1이 아님"
    got = {}
    for key, (arg, allowed) in FIELDS.items():
        value = data.get(key)
        if value is None:
            continue  # role·lang 이 없으면 첫 부팅이다 (§3 규칙 4)
        if not isinstance(value, str) or (allowed and value not in allowed):
            return {}, f"{key} 값이 틀림"
        got[arg] = value
    return got, None


def apply_config(args, warn):
    """인자에 없는 name·role·lang 을 args.config 에서 채운다. 거기도 없으면 기본값. 단말 번호가 없으면 끝낸다.

    깨진 파일은 알리고 무시한다. §3 규칙 4 의 "설정 오류" 화면은 B 몫이다 (contract DeviceStatus, 안건 14)
    """
    got, problem = read_config(args.config)
    if problem:
        warn(f"설정 파일 무시: {args.config} {problem}")
    for arg, _ in FIELDS.values():
        if getattr(args, arg) is None:
            setattr(args, arg, got.get(arg, DEFAULTS.get(arg)))
    if args.name is None:
        raise SystemExit(f"단말 번호 없음: --name 이나 {args.config} 의 device_id")
    return args
