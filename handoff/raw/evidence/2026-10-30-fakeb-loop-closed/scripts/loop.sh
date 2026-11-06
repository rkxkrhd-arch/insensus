#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 사용: loop.sh <이름> <판 수> <대상> [pytest 추가 인자...]
# before/after 사본을 번갈아 한 판씩 돌리고 runs/<이름>/summary.txt 에 한 줄씩 남긴다.
PY=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-140-load-sim/.venv/bin/python
W=/tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/fakeb-loop
name=$1; n=$2; target=$3; shift 3
copies=${COPIES:-"before after"}
out=$W/runs/$name; mkdir -p "$out"; sum=$out/summary.txt; : > "$sum"
echo "# $(date '+%F %T') n=$n target=$target extra=$* copies=$copies" >> "$sum"
for i in $(seq 1 "$n"); do
  for t in $copies; do
    log=$out/$t-$i.log
    (cd "$W/$t" && timeout 900 "$PY" -m pytest $target -q -p no:cacheprovider -rfE "$@" > "$log" 2>&1)
    rc=$?
    warn=$(grep -c 'PytestUnhandledThreadExceptionWarning: Exception in thread' "$log")
    where=$(grep -o 'fake_b.py", line [0-9]*' "$log" | sort | uniq -c | tr -s ' ' | tr '\n' ';')
    fails=$(grep -E '^(FAILED|ERROR) ' "$log" | sed 's/ - .*//' | tr '\n' ' ')
    echo "$t $i rc=$rc warn=$warn where=[$where] | $(tail -1 "$log") | $fails" >> "$sum"
  done
done
echo "DONE $(date '+%F %T')" >> "$sum"
