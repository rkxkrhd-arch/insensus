#!/usr/bin/env bash
# litert-lm benchmark를 온도를 보며 돌린다. 쿨러가 없으니 매 회 시작 전에 COOL°C 아래로 식힌다.
#   bench_cool.sh <prefill 토큰> <decode 토큰> <횟수> [로그 파일]
#   COOL=55 STOP=85 (환경변수로 바꿀 수 있다)
# 기록의 throttled=[...]는 실행 중 1초마다 읽은 vcgencmd get_throttled 값의 모음이다.
# 0x...8(온도 상한 걸림)이나 0x...4(지금 스로틀)가 있으면 그 회는 스로틀이 섞인 값이다.
set -u
P=$1 D=$2 N=$3 LOG=${4:-/dev/null}
COOL=${COOL:-55} STOP=${STOP:-85}
cd ~/e111/gemma-translator || exit 1

temp() { vcgencmd measure_temp | grep -o '[0-9.]*'; }
thr_file=$(mktemp)

for i in $(seq 1 "$N"); do
  while [ "$(temp | cut -d. -f1)" -ge "$COOL" ]; do sleep 5; done
  t0=$(temp)
  ( while :; do vcgencmd get_throttled | cut -d= -f2; sleep 1; done ) > "$thr_file" &
  sampler=$!
  out=$(venv/bin/litert-lm benchmark gemma4-e2b --backend cpu \
          --prefill-tokens "$P" --decode-tokens "$D" 2>&1 \
        | grep -E 'speed|first token|Init time' | tr -s ' ' | tr '\n' ' ')
  kill "$sampler"
  thr=$(sort -u "$thr_file" | tr '\n' ',')
  echo "$(date +%T) p=$P d=$D run=$i start=${t0}C end=$(temp)C throttled=[${thr%,}] $out" | tee -a "$LOG"
  if [ "$(temp | cut -d. -f1)" -ge "$STOP" ]; then echo "TEMP-STOP $(temp)" | tee -a "$LOG"; break; fi
done
rm -f "$thr_file"
