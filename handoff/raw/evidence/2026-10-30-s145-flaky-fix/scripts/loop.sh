#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# loop.sh <판 수> <출력 폴더> <작업 폴더> -- <pytest 인자...>
# 한 판 = 새 pytest 프로세스 하나. 판마다 마지막 줄을 summary.txt 에 남기고, 깨지거나 경고가 있으면 로그를 남긴다
n=$1; out=$2; cwd=$3; shift 4
PY=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-145-flaky-fakeb-presence/.venv/bin/python
mkdir -p "$out"; : > "$out/summary.txt"
for i in $(seq 1 "$n"); do
  (cd "$cwd" && "$PY" -m pytest -q -p no:cacheprovider -W error::pytest.PytestUnhandledThreadExceptionWarning "$@") > "$out/run.log" 2>&1
  rc=$?; last=$(tail -1 "$out/run.log")
  echo "$i rc=$rc $last" >> "$out/summary.txt"
  if [ $rc -ne 0 ] || grep -q warning <<<"$last"; then cp "$out/run.log" "$out/run-$i.log"; fi
done
rm -f "$out/run.log"
echo "done $(grep -c 'rc=0' "$out/summary.txt")/$n rc=0, $(grep -c warning "$out/summary.txt") with warning"
