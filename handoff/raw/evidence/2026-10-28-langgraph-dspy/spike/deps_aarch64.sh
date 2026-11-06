#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# Pi(aarch64 · Python 3.13 · 휠만 · 해시 고정)에 LangGraph·DSPy 를 넣는다고 치고 의존성·크기·고정판 충돌을 본다 (S15P31E111-119).
#   bash spike/deps_aarch64.sh            결과는 spike/lock/, spike/out/deps.out
# 저장소 의존성 파일(backend/requirements*.txt, infra/gemma-translator/requirements.lock.txt)은 읽기만 한다.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
L=spike/lock; mkdir -p "$L" spike/out
TARGET=(--python-version 3.13 --python-platform aarch64-manylinux_2_40 --only-binary :all:)

# 기존 두 고정판의 == 핀만 뽑아 제약으로 쓴다
grep -hoE '^[A-Za-z0-9_.-]+==[^ ;\\]+' backend/requirements.lock.txt infra/gemma-translator/requirements.lock.txt | sort -u > "$L/pins.txt"

for n in langgraph dspy; do
  echo "$n" > "$L/$n.in"
  uv pip compile -q "$L/$n.in" "${TARGET[@]}" --generate-hashes -o "$L/$n.aarch64.lock.txt"
  uv pip compile -q "$L/$n.in" -c "$L/pins.txt" "${TARGET[@]}" --generate-hashes -o "$L/$n.withpins.txt"
  rm -rf "$L/t-$n"
  uv pip install -q "${TARGET[@]}" --target "$L/t-$n" -r "$L/$n.withpins.txt"
  echo "$n aarch64 설치 크기 $(du -sm "$L/t-$n" | cut -f1) MB · 큰 것: $(du -sm "$L/t-$n"/*/ | sort -rn | head -3 | awk '{sub(".*/t-[a-z]*/","",$2); printf "%s %sMB  ", $2, $1}')"
  rm -rf "$L/t-$n"
done

python3 - "$L" <<'EOF'
import re, sys, pathlib
d = pathlib.Path(sys.argv[1])
def names(p):
    return {re.sub(r"[-_.]+", "-", m.group(1).lower()): m.group(2)
            for m in re.finditer(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)", p.read_text(), re.M)}
backend = names(pathlib.Path("backend/requirements.lock.txt"))
gemma = names(pathlib.Path("infra/gemma-translator/requirements.lock.txt"))
pins = {**backend, **gemma}
print(f"기존 고정판: backend {len(backend)}개, gemma-translator {len(gemma)}개, 합 {len(pins)}개")
for n in ("langgraph", "dspy"):
    w, free = names(d / f"{n}.withpins.txt"), names(d / f"{n}.aarch64.lock.txt")
    new = sorted(set(w) - set(pins))
    diff = {k: (pins[k], free[k]) for k in set(free) & set(pins) if pins[k] != free[k]}
    print(f"{n} {free.get(n)}: 제약 없이 {len(free)}개 · 기존 핀과 함께 {len(w)}개 (새 {len(new)}개, 겹침 {len(set(w) & set(pins))}개)")
    print(f"   새 패키지: {' '.join(new)}")
    print(f"   제약 없이 풀면 판이 올라가는 겹침 {len(diff)}개: " + ", ".join(f"{k} {a}→{b}" for k, (a, b) in sorted(diff.items())))
EOF
