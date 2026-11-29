# lines.py: 로그 파일에서 계측 줄을 꺼낸다.
#
# 읽는 모양 넷: --log 표준 출력 그대로 · journalctl -o cat · journalctl -o json · journalctl 기본 출력 ·
# 운반기 파일(e111-logship 의 {"msg": "…"}).
#
#   other  사람용 줄과 상태 줄. 세기만 하고 넘긴다
#   bad    계측 줄처럼 시작하는데 못 읽은 줄. 끊어진 줄이다. 잃은 줄의 원인이 될 수 있어 표에 적는다
#   duplicates  똑같은 줄. 운반기는 죽었다 살아나면 같은 줄을 또 붙일 수 있다 (e111-logship 머리)

import json
from dataclasses import dataclass, field
from pathlib import Path

MARK = '{"v":'
_BAD = object()


@dataclass
class Loaded:
    lines: list = field(default_factory=list)
    other: int = 0
    bad: int = 0
    duplicates: int = 0


def _is_line(obj):
    return isinstance(obj, dict) and all(k in obj for k in ("device", "stage", "mono_ns", "wall_ms"))


def _parse(raw):
    """줄 하나. 계측 줄이면 dict, 다른 줄이면 None, 못 읽으면 _BAD."""
    text = raw.strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            return _BAD if text.startswith(MARK) or '"stage"' in text else None
        if _is_line(obj):
            return obj
        inner = obj.get("msg") or obj.get("MESSAGE") if isinstance(obj, dict) else None
        return _parse(inner) if isinstance(inner, str) else None
    at = text.find(MARK)  # journalctl 기본 출력: "시각 단말 e111-backend[123]: {…"
    return _parse(text[at:]) if at > 0 else None


def load(paths):
    """파일들을 읽어 Loaded 를 돌려준다. 순서는 파일 순서다. 시각 순서는 쓰는 쪽이 mono_ns 로 본다."""
    out, seen = Loaded(), set()
    for path in paths:
        for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            if not raw.strip():
                continue
            line = _parse(raw)
            if line is _BAD:
                out.bad += 1
            elif line is None:
                out.other += 1
            else:
                # ⚠️ 줄 전체로 본다. 화면 앱 줄은 ms 로 찍혀 한 묶음에서 시각이 같을 수 있다
                key = json.dumps(line, sort_keys=True)
                if key in seen:
                    out.duplicates += 1
                else:
                    seen.add(key)
                    out.lines.append(line)
    return out
