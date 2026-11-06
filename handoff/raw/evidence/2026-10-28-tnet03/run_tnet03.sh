#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -100 끊김 감지 실측 (T-NET-03). 2호기에서 돌린다. 브로커는 1호기.
#   bash run_tnet03.sh 192.168.30.58           # 평소
#   bash run_tnet03.sh 192.168.30.58 load      # AI 부하 흉내: stress-ng 로 CPU 4코어를 채운 채
# 결과: result-<조건>-ka<값>-<mode>.txt (한 줄 = 한 회 + 마지막 요약)
# 시간: 평소 한 바퀴 약 40분 (3 값 × 2 방식 × 20회)
set -euo pipefail
HOST=${1:?브로커 주소}
COND=${2:-idle}
PY=${PY:-$HOME/e111/venv-backend/bin/python}
HERE=$(cd "$(dirname "$0")" && pwd)

echo "시작 $(date '+%F %T') · $(hostname) → $HOST · 조건 $COND · $(vcgencmd measure_temp 2>/dev/null || true)"
if [[ $COND == load ]]; then
  command -v stress-ng >/dev/null || { echo "stress-ng 가 없다"; exit 1; }
  stress-ng --cpu 4 --timeout 3h >/dev/null 2>&1 &
  LOAD=$!
  trap 'kill $LOAD 2>/dev/null || true' EXIT
  sleep 5
fi

for ka in 6 7 8; do
  for mode in crash hang; do
    out="$HERE/result-$COND-ka$ka-$mode.txt"
    echo "== Keep Alive $ka · $mode → $out"
    "$PY" "$HERE/mqtt_bench.py" detect --host "$HOST" --mode "$mode" --repeat 20 --keepalive "$ka" | tee "$out"
  done
done
echo "끝 $(date '+%F %T') · $(vcgencmd measure_temp 2>/dev/null || true) · $(vcgencmd get_throttled 2>/dev/null || true)"
