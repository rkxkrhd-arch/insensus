#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 사용: broker_loop.sh <이름> <판 수> <shared|private>
# develop 사본(before)에서 브로커 시험 두 파일을 N판 돌린다.
# shared: 이 노트북의 localhost:1883 (어제와 같은 조건). private: 빈 포트에 내 mosquitto 를 띄우고 log_type all 로 남긴다.
PY=/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-140-load-sim/.venv/bin/python
W=/tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/fakeb-loop
name=$1; n=$2; mode=$3
out=$W/runs/$name; mkdir -p "$out"; sum=$out/summary.txt; : > "$sum"
targets="backend/control/tests/test_presence_broker.py backend/control/tests/test_node_broker.py"
port=1883; bpid=
if [ "$mode" = private ]; then
  port=$("$PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
  conf=$out/broker.conf
  printf '%s\n' "listener $port 127.0.0.1" "allow_anonymous true" "persistence false" \
    "log_dest file $out/broker.log" "log_type all" "connection_messages true" \
    "log_timestamp true" "log_timestamp_format %H:%M:%S" > "$conf"
  /usr/sbin/mosquitto -c "$conf" & bpid=$!
  sleep 1
fi
echo "# $(date '+%F %T') n=$n mode=$mode port=$port bpid=$bpid" >> "$sum"
for i in $(seq 1 "$n"); do
  log=$out/run-$i.log
  start=$(date '+%T')
  (cd "$W/before" && E111_TEST_MQTT_PORT=$port timeout 900 "$PY" -m pytest $targets -q -p no:cacheprovider -rfE \
     --junitxml="$out/junit-$i.xml" > "$log" 2>&1)
  rc=$?
  fails=$(grep -E '^(FAILED|ERROR) ' "$log" | sed 's/ - .*//' | tr '\n' ' ')
  echo "$i $start-$(date '+%T') rc=$rc | $(tail -1 "$log") | $fails" >> "$sum"
done
[ -n "$bpid" ] && kill "$bpid"
echo "DONE $(date '+%F %T')" >> "$sum"
