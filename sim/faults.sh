#!/usr/bin/env bash
# faults.sh — 가상 단말 환경 장애 주입 (디버깅·두절 감지·진행자 교체 재현)
#   bash sim/faults.sh list                  단말 컨테이너 목록
#   bash sim/faults.sh pause N [초]          N번 가상 단말을 멈춤(네트워크 끊김 흉내, keepalive 10 → 브로커가 LWT 발행). 초 주면 자동 복구
#   bash sim/faults.sh unpause N
#   bash sim/faults.sh kill N                단말 프로세스 강제 종료 → 재시작 정책 확인 (compose 가 다시 띄움)
#   bash sim/faults.sh broker-restart        브로커 재시작 → 전 단말 재접속·retained 상태 확인 (persistence false 라 presence 사라짐)
#   bash sim/faults.sh flap N 회수           N번 단말을 회수만큼 5초 간격으로 끊었다 붙임
#   bash sim/faults.sh storm 초              모든 단말이 1초마다 발화 (큐 적체·중복 처리 시험)
set -euo pipefail
cd "$(dirname "$0")"
dev() { docker compose ps --format '{{.Name}}' device 2>/dev/null | sort -V | sed -n "${1}p"; }
need_dev() { local n; n="$(dev "$1")"; [ -n "$n" ] || { echo "가상 단말 $1 없음 (list 로 확인)"; exit 1; }; echo "$n"; }
case "${1:-}" in
  list) docker compose ps ;;
  pause) n="$(need_dev "$2")"; docker pause "$n"; echo "pause $n"; if [ -n "${3:-}" ]; then sleep "$3"; docker unpause "$n"; echo "unpause $n"; fi ;;
  unpause) n="$(need_dev "$2")"; docker unpause "$n"; echo "unpause $n" ;;
  kill) n="$(need_dev "$2")"; docker kill -s KILL "$n"; echo "killed $n → compose restart 정책 확인: docker compose ps" ;;
  broker-restart) docker compose restart mosquitto; echo "broker restarted" ;;
  flap) n="$(need_dev "$2")"; for i in $(seq 1 "${3:-3}"); do docker pause "$n"; sleep 5; docker unpause "$n"; sleep 5; echo "flap $i"; done ;;
  storm) secs="${2:-30}"; for n in $(docker compose ps --format '{{.Name}}' device); do
           ( end=$(( $(date +%s) + secs )); while [ "$(date +%s)" -lt "$end" ]; do echo "say 폭주 테스트 $(date +%T)"; sleep 1; done | docker attach "$n" >/dev/null 2>&1 ) & done; wait; echo "storm 끝" ;;
  *) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
