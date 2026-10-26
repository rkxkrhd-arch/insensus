#!/usr/bin/env bash
# power_monitor.sh — Pi 5 전원·발열 1초 로거 (N-07, WP-100/WP-118). 읽기 전용.
# 사용: bash power_monitor.sh [출력.csv] [간격초]     Ctrl-C 로 종료
#       power_test.sh 가 백그라운드로 띄운다.
# 열: ts, uptime_s, throttled(hex), temp_c, arm_mhz, volt_core_v, vdd_core_a, ext5v_v, load1, mem_avail_mb, stage
#   throttled 비트: 0 저전압 지금 / 1 클럭 제한 지금 / 2 스로틀 지금 / 3 soft 온도 지금
#                  16 저전압 이력 / 17 클럭 제한 이력 / 18 스로틀 이력 / 19 soft 온도 이력
#   합격(N-07): 비트 0·16 한 번도 안 켜짐, 재부팅 0, 온도 < 85°C(목표 80)
set -u
OUT="${1:-power-$(date +%Y%m%d-%H%M%S).csv}"
INTERVAL="${2:-1}"
STAGE_FILE="${POWER_STAGE_FILE:-/tmp/e111-power-stage}"   # power_test.sh 가 현재 단계 이름을 써 둔다

if [ ! -s "$OUT" ]; then
  echo "ts,uptime_s,throttled,temp_c,arm_mhz,volt_core_v,vdd_core_a,ext5v_v,load1,mem_avail_mb,stage" >"$OUT"
fi
echo "로그: $OUT (간격 ${INTERVAL}s). Ctrl-C 종료" >&2

while :; do
  ts="$(date '+%Y-%m-%dT%H:%M:%S')"
  up="$(cut -d. -f1 /proc/uptime)"
  thr="$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)"
  tmp="$(vcgencmd measure_temp 2>/dev/null | sed "s/temp=//; s/'C//")"
  mhz="$(( $(vcgencmd measure_clock arm 2>/dev/null | cut -d= -f2 || echo 0) / 1000000 ))"
  vcore="$(vcgencmd measure_volts core 2>/dev/null | sed 's/volt=//; s/V//')"
  adc="$(vcgencmd pmic_read_adc 2>/dev/null)"
  vdd_a="$(echo "$adc" | awk '/VDD_CORE_A/{sub(/.*=/,""); sub(/A$/,""); print}')"
  ext5v="$(echo "$adc" | awk '/EXT5V_V/{sub(/.*=/,""); sub(/V$/,""); print}')"
  load1="$(cut -d' ' -f1 /proc/loadavg)"
  mem="$(awk '/MemAvailable/{printf "%d",$2/1024}' /proc/meminfo)"
  stage="$(cat "$STAGE_FILE" 2>/dev/null || echo '-')"
  echo "$ts,$up,$thr,$tmp,$mhz,$vcore,$vdd_a,$ext5v,$load1,$mem,$stage" >>"$OUT"
  sleep "$INTERVAL"
done
