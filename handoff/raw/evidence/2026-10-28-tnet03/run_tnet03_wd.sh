#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -100 2차: Will Delay를 늘린 조합. 1차(Will Delay 3)에서 멈춤 감지 최솟값이 10초보다 짧았다.
#   bash run_tnet03_wd.sh 192.168.30.58 7 5     # Keep Alive 7, Will Delay 5
set -euo pipefail
HOST=${1:?브로커 주소}; KA=${2:?Keep Alive}; WD=${3:?Will Delay}
PY=${PY:-$HOME/e111/venv-backend/bin/python}
HERE=$(cd "$(dirname "$0")" && pwd)
echo "시작 $(date '+%F %T') · $(hostname) → $HOST · KA $KA · WD $WD · $(vcgencmd measure_temp 2>/dev/null || true)"
for mode in crash hang; do
  out="$HERE/result-idle-ka$KA-wd$WD-$mode.txt"
  echo "== Keep Alive $KA · Will Delay $WD · $mode → $out"
  "$PY" "$HERE/mqtt_bench.py" detect --host "$HOST" --mode "$mode" --repeat 20 --keepalive "$KA" --will-delay "$WD" | tee "$out"
done
echo "끝 $(date '+%F %T') · $(vcgencmd measure_temp 2>/dev/null || true) · $(vcgencmd get_throttled 2>/dev/null || true)"
