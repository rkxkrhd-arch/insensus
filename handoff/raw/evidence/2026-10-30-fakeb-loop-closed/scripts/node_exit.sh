#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 사용: node_exit.sh <before|after> <판 수>
# node.py 를 표준 입력이 계속 들어오는 채로 띄우고 SIGTERM 으로 끝낸다. 끝날 때 _read 역추적이 찍히는지 센다.
# 브로커는 안 쓴다(127.0.0.1:9 는 닫힌 포트라 node 는 접속을 계속 다시 시도한다).
PY=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-140-load-sim/.venv/bin/python
W=/tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/fakeb-loop
t=$1; n=$2; gap=${3:-0.001}; out=$W/runs/node-exit-$t-$gap; mkdir -p "$out" "$out/xdg"; : > "$out/summary.txt"
for i in $(seq 1 "$n"); do
  err=$out/err-$i.txt
  (cd "$W/$t/backend" && XDG_CONFIG_HOME=$out/xdg exec "$PY" -m control.node --name ssafy-zz --host 127.0.0.1 --port 9 \
      < <(while :; do echo x || exit; sleep "$gap"; done) > /dev/null 2> "$err") &
  pid=$!
  sleep 1.5
  kill -TERM "$pid"  # exec 로 띄워 $! 가 곧 python 이다
  wait "$pid"; rc=$?
  tb=$(grep -c 'Exception in thread' "$err"); rt=$(grep -c 'RuntimeError: Event loop is closed' "$err")
  echo "$t gap=$gap $i rc=$rc 'Exception in thread'=$tb 'Event loop is closed'=$rt last=[$(grep -v '못 보냄' "$err" | tail -1)]" >> "$out/summary.txt"
done
cat "$out/summary.txt"
