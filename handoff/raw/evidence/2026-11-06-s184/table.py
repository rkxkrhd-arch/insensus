#!/usr/bin/env python3
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
"""rig.py 의 jsonl 을 장면별 표로 묶는다. 쓰는 법: python table.py <이름=파일> ... 값이 3회 같으면 하나만 적는다."""

import json
import re
import sys
from pathlib import Path


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def plain(value):
    text = json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else str(value)
    return re.sub(r"ssafy-[mab][0-9a-f]{6}", lambda m: m.group(0)[6].upper(), text)


def merged(group, key):
    seen = []
    for row in group:
        v = plain(row.get(key, "-"))
        if v not in seen:
            seen.append(v)
    return " / ".join(seen)


COLUMNS = {
    "participant": ["복귀(초)", "진행자 offline 수신(초)", "진행자 변화", "진행자 발언자", "A 마지막 상태", "돌아온 뒤 마이크 열림 횟수",
                    "끊긴 동안 문장 마이크 닫힘", "돌아온 뒤 보냄/2", "돌아온 뒤 마이크 닫힘/2", "돌아온 뒤 B 재생", "보내고 못 들은 발화", "B 버림",
                    "B 가 본 끝난 사유", "끊기는 순간 문장 B 재생", "끊기는 순간 문장 지연(초)", "끊기는 순간 문장 버림", "다시 말하기 B 재생", "A 번호"],
    "moderator": ["복귀(초)", "진행자 변화", "진행자 발언자", "진행자 세션", "M 마지막 상태", "A 마지막 상태", "B 가 본 변화",
                  "돌아온 뒤 보냄/1", "돌아온 뒤 마이크 닫힘/1", "돌아온 뒤 B 재생", "돌아온 뒤 번호"],
}

for arg in sys.argv[1:]:
    label, path = arg.split("=", 1)
    print(f"=== {label}")
    scenes = {}
    for row in rows(path):
        scenes.setdefault(row["scene"], []).append(row)
    for scene, group in scenes.items():
        fails = [r for r in group if "실패" in r]
        print(f"--- {scene} ({len(group)}회, 실패 {len(fails)})")
        for r in fails:
            print("    실패:", plain(r["실패"])[:300])
        ok = [r for r in group if "실패" not in r]
        kind = "moderator" if scene.startswith("mod") else "participant"
        for key in COLUMNS[kind]:
            if any(key in r for r in ok):
                print(f"    {key}: {merged(ok, key)}")
