#!/usr/bin/env bash
# hotspot_offline.sh — 핫스팟 오프라인 3대 무인 실행 (Jira S15P31E111-155)
#
# 노트북은 E111-TEST 에 붙을 수 없다. 그래서 Pi 3대가 정해진 시각에 스스로 핫스팟으로 옮겨 가 시험하고,
# 정해진 시각에 SSAFY_202 로 돌아온다. 사람은 시작 전에 Pi 마다 명령 하나만 친다 (sudo 비밀번호, PSK 두 번).
#
#   진행자 ssafy-01:     sudo bash ~/e111/infra/scripts/hotspot_offline.sh host --at 12:10 [--for 30] [-- 시나리오 명령 …]
#   참여자 ssafy-02·03:  sudo bash ~/e111/infra/scripts/hotspot_offline.sh join --at 12:10 [--for 30] [-- 시나리오 명령 …]
#   세 대에 같은 --at·--for 를 준다. 시계는 SSAFY_202 에서 NTP 로 맞춘 것을 믿는다(시작 전에 화면에 찍는다).
#   선택: --home-ssid SSAFY_202  --home-broker <진행자 Pi 의 SSAFY_202 주소>(join, 기본 /etc/e111/common.json mqtt.host, 127.*·10.42.* 이면 건너뜀)
#         --no-reboot (복귀 보증의 마지막 단계인 재부팅을 끔)
#
# 시간표 (T = --at, F = --for 분, 기본 30)
#   T-2     join  SSAFY_202 기준값: 진행자 Pi 로 ping 100번, MQTT 왕복(tools/mqtt_rtt.py, QoS 0·1 각 200개)
#   T       host  hotspot_test.sh start(핫스팟 + mosquitto), monitor F+1분. 10초마다 핫스팟이 내려갔는지 보고 다시 켠다
#   T+1     join  E111-TEST 로 옮김. 안 보이면 T+6 까지 다시 시도하고, 그래도 안 되면 바로 돌아온다. 붙으면 ping·MQTT 왕복
#   T+4     셋 다 시나리오 명령 시작(사용자 권한, cwd ~/e111/backend). 명령이 없으면 건너뛴다
#   T+F+1   시나리오가 아직 돌면 끝냄 (SIGTERM, 10초 뒤 SIGKILL)
#   T+F+2   join  SSAFY_202 로 돌아옴
#   T+F+3   host  hotspot_test.sh stop, SSAFY_202 로 돌아옴
#   T+F+5   join  SSAFY_202 기준값 한 번 더 (진행자가 돌아온 뒤)
#   T+F+10  복귀 보증: systemd 타이머라 본 실행이 죽거나 멈춰도 돈다. SSAFY_202 가 아니면 본 실행을 끝내고 다시 붙인다.
#           5번 실패하면 무선을 껐다 켜고, 그래도 안 되면 재부팅한다. 핫스팟 프로필은 autoconnect no 라 재부팅하면 SSAFY_202 로 붙는다
#
# 시나리오 명령이 받는 것: 환경 변수 E111_BROKER=10.42.0.1, E111_HOTSPOT_OUT=<로그 폴더>/payload (쓰기 가능), PSK 는 없다.
#   T+F+1 에 SIGTERM 을 받으면 10초 안에 정리하고 끝나야 한다(멈춘 백엔드 유닛 되살리기 등은 시나리오 몫).
# PSK 는 프롬프트로만 받는다. 파일·명령줄에 쓰지 않는다: 본 실행에는 파이프(표준 입력)로 넘기고, 본 실행은 셸 변수로만 든다.
#   NM 프로필은 psk-flags 2(저장 안 함)로 만들어 켤 때마다 passwd-file 로 파이프를 넘긴다(printf 는 셸 내장이라 ps 에 안 보임).
#   예외 하나: hotspot_test.sh start 는 PSK 를 환경 변수 HOTSPOT_PSK 로 받는다. 그 프로세스(몇 초)의 환경은 root 만 읽는다
# 로그: ~/e111-hotspot/<일시>-<역할>/  run.log(전체) summary.md  baseline-before/ hotspot/ baseline-after/(ping.txt, mqtt_rtt.*)
#       link.csv(join: 10초마다 연결·신호)  monitor/ monitor.log(host: hotspot_test.sh)  payload.log  guard.log
# 도중에 끝내기: Pi 에서 sudo kill <run.log 의 "본 실행 pid"> → trap 이 시나리오를 끝내고 SSAFY_202 로 돌아간다
# HOTSPOT_MINUTE: 시간표의 1분 = 몇 초(기본 60). 노트북에서 가짜 nmcli 로 흐름을 볼 때만 줄인다
set -u
PATH="$PATH:/usr/sbin:/sbin"
SELF="$(readlink -f "${BASH_SOURCE[0]}")"; HERE="$(dirname "$SELF")"
HS="$HERE/hotspot_test.sh"
SSID="${HOTSPOT_SSID:-E111-TEST}"; IFACE="${HOTSPOT_IFACE:-wlan0}"; AP_CON="${HOTSPOT_CON:-e111-hotspot}"
JOIN_CON="${HOTSPOT_JOIN_CON:-e111-join}"; GW=10.42.0.1
MINUTE="${HOTSPOT_MINUTE:-60}"; STEP=$(( MINUTE / 6 )); [ "$STEP" -ge 1 ] || STEP=1   # 감시 간격 (기본 10초)
U="${SUDO_USER:-$(id -un)}"; UH="$(getent passwd "$U" | cut -d: -f6)"; UH="${UH:-$HOME}"
BACKEND="$(cd "$HERE/../../backend" 2>/dev/null && pwd)"
PY="${HOTSPOT_PY:-$UH/e111/venv-backend/bin/python}"
LOGF=""; PAY=""; MON=""; TERMED=""; SUM=()

log() { local l; l="$(date +%H:%M:%S) $*"; printf '%s\n' "$l"; [ -z "$LOGF" ] || printf '%s\n' "$l" >>"$LOGF"; }
die() { log "오류: $*"; exit 1; }
note() { SUM+=("- $*"); log "$*"; }                 # summary.md 에도 남길 줄
sum() { SUM+=("- $*"); }                            # summary.md 에만 (같은 뜻의 줄이 run.log 에 이미 있을 때)
nap() { sleep "$1" & wait $!; }                     # trap 이 sleep 끝을 기다리지 않게
tt() { echo $(( T0 + $1 * MINUTE )); }              # 시간표 T+n분 → epoch 초
hm() { date -d "@$1" +%H:%M:%S; }
until_ts() { local d=$(( $1 - $(date +%s) )); [ "$d" -le 0 ] || nap "$d"; }
mkd() { mkdir -p "$1" && chown "$U": "$1"; }
alive() { local s; s="$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -c1)"; [ -n "$s" ] && [ "$s" != Z ]; }
pipe_psk() { printf '802-11-wireless-security.psk:%s\n' "$PSK"; }

# ---------- 망 ----------
active_uuid() { nmcli -t -f UUID,DEVICE con show --active 2>/dev/null | awk -F: -v d="$IFACE" '$2==d{print $1; exit}'; }
gateway() { ip -4 route show default dev "$IFACE" 2>/dev/null | awk '{print $3; exit}'; }
at_home() { local g; [ "$(active_uuid)" = "$HOME_UUID" ] && g="$(gateway)" && [ -n "$g" ] && ping -c 2 -W 2 -q "$g" >/dev/null 2>&1; }
dev_state() { nmcli -g GENERAL.STATE,GENERAL.CONNECTION dev show "$IFACE" 2>/dev/null | tr '\n' ' '; }

go_home() {   # SSAFY_202 프로필을 켠다(같은 wlan0 의 핫스팟·E111-TEST 는 NM 이 내린다). 게이트웨이까지 ping 되면 0
  local i out
  if at_home; then note "이미 SSAFY_202 $(date +%T)"; return 0; fi
  for i in 1 2 3 4 5; do
    out="$(nmcli --wait 30 con up uuid "$HOME_UUID" 2>&1)"
    nap 3
    if at_home; then note "SSAFY_202 복귀 확인 $(date +%T) (게이트웨이 $(gateway) ping 됨, ${i}번째 시도)"; return 0; fi
    log "SSAFY_202 복귀 실패 ${i}/5: ${out:-응답 없음} / 상태 $(dev_state)"
    nap "$STEP"
  done
  return 1
}

# ---------- 측정 ----------
ping_line() { awk 'match($0,/[0-9.]+% packet loss/){l=substr($0,RSTART,RLENGTH)} /^(rtt|round-trip)/{split($4,r,"/"); t="ms min/avg/max " r[1] "/" r[2] "/" r[3]} END{print (l?l:"ping 결과 없음") (t?", " t:"")}' "$1"; }

measure() {   # measure <폴더 이름> <대상 IP>: ping 100번(0.2초 간격) + MQTT 왕복
  local dir="$RUN/$1"; mkd "$dir"
  ping -c 100 -i 0.2 -W 2 "$2" >"$dir/ping.txt" 2>&1
  note "$1 ping → $2: $(ping_line "$dir/ping.txt")"
  if [ -x "$PY" ] && [ -n "$BACKEND" ]; then
    (cd "$BACKEND" && runuser -u "$U" -- "$PY" -m tools.mqtt_rtt --host "$2" --name "$(hostname)" --out "$dir/mqtt_rtt.json") >"$dir/mqtt_rtt.txt" 2>&1
    while IFS= read -r l; do note "$1 MQTT $l"; done <"$dir/mqtt_rtt.txt"
  else
    note "$1 MQTT 왕복 건너뜀: $PY 또는 backend/ 가 없다"
  fi
}

# ---------- 시나리오 ----------
payload_start() {
  [ "$#" -gt 0 ] || { note "시나리오 명령 없음 → 건너뜀"; return 0; }
  mkd "$RUN/payload"
  note "시나리오 시작 $(date +%T): $*"
  # setsid: 시나리오를 프로세스 그룹 하나로 묶어 끝낼 때 자식까지 한 번에 내린다
  (cd "${BACKEND:-$UH}" && exec setsid runuser -u "$U" -- env HOME="$UH" XDG_RUNTIME_DIR="/run/user/$(id -u "$U")" \
     E111_BROKER="$GW" E111_HOTSPOT_OUT="$RUN/payload" "$@") >"$RUN/payload.log" 2>&1 </dev/null &
  PAY=$!; echo "$PAY" >"$RUN/payload.pid"   # 복귀 보증이 본 실행을 SIGKILL 했을 때 시나리오도 내리게
}

payload_check() {   # 시나리오가 스스로 끝났으면 종료 코드를 한 번 적는다
  [ -n "$PAY" ] && ! alive "$PAY" || return 0
  local rc; wait "$PAY" 2>/dev/null; rc=$?   # $(date) 가 $? 를 덮기 전에 받아 둔다
  note "시나리오 스스로 끝남 $(date +%T) (종료 코드 $rc) → payload.log"; PAY=""; rm -f "$RUN/payload.pid"
}

payload_stop() {
  payload_check; [ -n "$PAY" ] || return 0
  log "시나리오가 아직 돈다 → SIGTERM"; kill -TERM -- -"$PAY" 2>/dev/null
  for _ in 1 2 3 4 5 6 7 8 9 10; do alive "$PAY" || break; nap 1; done
  if alive "$PAY"; then log "10초 안에 안 끝남 → SIGKILL"; kill -KILL -- -"$PAY" 2>/dev/null; fi
  local rc; wait "$PAY" 2>/dev/null; rc=$?
  note "시나리오 끝냄 $(date +%T) (종료 코드 $rc, 143 = SIGTERM, 137 = SIGKILL) → payload.log"; PAY=""; rm -f "$RUN/payload.pid"
}

# ---------- 진행자 ----------
ap_on() { [ "$(nmcli -g GENERAL.STATE con show "$AP_CON" 2>/dev/null)" = activated ]; }
ap_up() { printf '%s\n' "$PSK" | bash -c 'IFS= read -r HOTSPOT_PSK; export HOTSPOT_PSK; exec bash "$0" start </dev/null' "$HS"; }

host_watch() {   # host_watch <끝 epoch>: STEP 초마다 핫스팟이 켜져 있는지 보고, 내려갔으면 다시 켠다
  while [ "$(date +%s)" -lt "$1" ]; do
    if ! ap_on; then AP_DOWN=$((AP_DOWN + 1)); note "핫스팟이 내려가 있다 $(date +%T) (${AP_DOWN}번째) → 다시 켬"; ap_up || log "다시 켜기 실패"; fi
    payload_check; nap "$STEP"
  done
}

host_main() {
  AP_DOWN=0
  until_ts "$T0"
  if ap_up; then
    note "핫스팟 켬 $(date +%T): $SSID, mosquitto $(systemctl is-active mosquitto 2>/dev/null)"
    HOTSPOT_OUT="$RUN/monitor" bash "$HS" monitor $(( FOR + 1 )) >"$RUN/monitor.log" 2>&1 & MON=$!
    host_watch "$(tt 4)"; payload_start "${PAYLOAD[@]}"
    host_watch "$(tt $(( FOR + 1 )))"; payload_stop
    host_watch "$(tt $(( FOR + 3 )))"
    if alive "$MON"; then log "monitor 가 아직 돈다 → 끝냄 (HOTSPOT_MINUTE 로 시간표를 줄였을 때)"; kill "$MON" 2>/dev/null; fi
    wait "$MON" 2>/dev/null; MON=""
    [ -f "$RUN/monitor/summary.md" ] && note "monitor: $(grep -m1 '동시 접속 최대' "$RUN/monitor/summary.md" | sed 's/^- //; s/\*//g')"
  else
    note "핫스팟을 못 켰다 $(date +%T) → 바로 SSAFY_202 로 (위 hotspot_test.sh 오류 참고)"
  fi
  bash "$HS" stop
  go_home || note "SSAFY_202 복귀 실패 → 복귀 보증($GUARD, $(hm "$(tt $(( FOR + 10 )))"))에 맡긴다"
}

# ---------- 참여자 ----------
join_once() {   # E111-TEST 가 보이면 붙는다. 붙고 10.42.0.1 이 ping 되면 0
  local out
  if ! { nmcli -t -f SSID dev wifi list ifname "$IFACE" --rescan yes 2>/dev/null || nmcli -t -f SSID dev wifi list ifname "$IFACE"; } | grep -qxF "$SSID"; then
    log "$SSID 가 안 보인다"; return 1
  fi
  out="$(nmcli --wait 30 con up uuid "$JOIN_UUID" passwd-file <(pipe_psk) 2>&1)" || { log "붙기 실패: $out"; return 1; }
  nap 2
  ping -c 2 -W 2 -q "$GW" >/dev/null 2>&1 || { log "$SSID 에 붙었는데 $GW ping 이 안 된다 / 상태 $(dev_state)"; return 1; }
  log "$SSID 에 붙음 $(date +%T): $(ip -4 -o addr show "$IFACE" | awk '{print $4}')"
}

join_watch() {   # join_watch <끝 epoch>: STEP 초마다 연결·신호를 link.csv 에 적고, E111-TEST 에서 떨어졌으면 다시 붙는다
  local cur sig rate
  while [ "$(date +%s)" -lt "$1" ]; do
    cur="$(active_uuid)"
    sig="$(iw dev "$IFACE" link 2>/dev/null | awk '/signal:/{print $2}')"; rate="$(iw dev "$IFACE" link 2>/dev/null | awk '/tx bitrate:/{print $3}')"
    echo "$(date '+%Y-%m-%dT%H:%M:%S'),$([ "$cur" = "$JOIN_UUID" ] && echo join || echo "other:${cur:-none}"),${sig:--},${rate:--}" >>"$RUN/link.csv"
    if [ "$cur" != "$JOIN_UUID" ]; then
      DROPS=$((DROPS + 1)); note "E111-TEST 에서 떨어짐 $(date +%T) (${DROPS}번째, 상태 $(dev_state)) → 다시 붙음"
      join_once && REJOINS=$((REJOINS + 1))
    fi
    payload_check; nap "$STEP"
  done
}

join_main() {
  DROPS=0; REJOINS=0
  if [ "$HOME_BROKER" = - ]; then note "SSAFY_202 기준값 건너뜀: 진행자 Pi 주소를 모른다(--home-broker)"
  elif [ "$(date +%s)" -lt "$(tt -1)" ]; then until_ts "$(tt -2)"; measure baseline-before "$HOME_BROKER"
  else note "T-1 이 지나서 SSAFY_202 기준값(전)을 건너뜀"; fi

  until_ts "$(tt 1)"
  log "E111-TEST 로 옮김 (안 되면 $(hm "$(tt 6)") 까지 다시 시도)"
  local joined=0
  while [ "$(date +%s)" -lt "$(tt 6)" ]; do
    if join_once; then joined=1; break; fi
    # 실패한 시도가 wlan0 을 비워 둘 수 있다. 기다리는 동안은 SSAFY_202 에 있어야 밖에서 들어와 볼 수 있다
    [ "$(active_uuid)" = "$HOME_UUID" ] || nmcli --wait 20 con up uuid "$HOME_UUID" >/dev/null 2>&1
    nap "$STEP"
  done
  if [ "$joined" -eq 1 ]; then
    sum "E111-TEST 에 붙음 $(date +%T)"
    echo "ts,connection,signal_dbm,tx_bitrate_mbps" >"$RUN/link.csv"
    measure hotspot "$GW"
    join_watch "$(tt 4)"; payload_start "${PAYLOAD[@]}"
    join_watch "$(tt $(( FOR + 1 )))"; payload_stop
    join_watch "$(tt $(( FOR + 2 )))"
    note "E111-TEST 에서 떨어진 횟수 ${DROPS}, 다시 붙은 횟수 ${REJOINS} (link.csv)"
  else
    note "E111-TEST 에 못 붙었다 ($(hm "$(tt 6)") 까지) → 시나리오 없이 돌아온다"
  fi
  nmcli con down uuid "$JOIN_UUID" >/dev/null 2>&1
  go_home || note "SSAFY_202 복귀 실패 → 복귀 보증($GUARD, $(hm "$(tt $(( FOR + 10 )))"))에 맡긴다"
  if [ "$HOME_BROKER" != - ] && at_home; then until_ts "$(tt $(( FOR + 5 )))"; measure baseline-after "$HOME_BROKER"; fi
}

# ---------- 끝 ----------
finish() {
  payload_stop
  if at_home; then
    systemctl stop "$GUARD.timer" >/dev/null 2>&1 && log "복귀 보증 타이머 $GUARD 취소"
  else
    note "아직 SSAFY_202 가 아니다 → 복귀 보증 타이머 $GUARD 가 $(hm "$(tt $(( FOR + 10 )))") 에 다시 붙인다"
  fi
  { echo "# 핫스팟 오프라인 실행 요약 ($(hostname), $ROLE, $(date +%F))"; echo
    echo "- 시간표: T=$(hm "$T0"), F=${FOR}분, SSID $SSID, 로그 $RUN"; printf '%s\n' "${SUM[@]}"; } >"$RUN/summary.md"
  chown -R "$U": "$RUN" 2>/dev/null
  log "끝 → $RUN/summary.md"
}

on_term() {
  [ -z "$TERMED" ] || return 0; TERMED=1
  note "중단 신호 $(date +%T) → 시나리오를 끝내고 SSAFY_202 로"
  payload_stop
  if [ "$ROLE" = host ]; then [ -z "$MON" ] || kill "$MON" 2>/dev/null; bash "$HS" stop; else nmcli con down uuid "$JOIN_UUID" >/dev/null 2>&1; fi
  go_home || note "SSAFY_202 복귀 실패 → 복귀 보증에 맡긴다"
  finish; exit 130
}

# ---------- 복귀 보증 (systemd 타이머가 부른다) ----------
guard_main() {   # guard <로그 폴더> <역할> <SSAFY_202 uuid> <재부팅 1|0>
  RUN="$1"; ROLE="$2"; HOME_UUID="$3"; REBOOT="$4"; U="$(stat -c %U "$RUN")"
  exec >>"$RUN/guard.log" 2>&1
  log "복귀 보증 시작"
  if at_home; then log "이미 SSAFY_202 → 할 일 없음"; exit 0; fi
  local pid; pid="$(cat "$RUN/main.pid" 2>/dev/null)"
  if [ -n "$pid" ] && alive "$pid"; then
    log "본 실행(pid $pid)이 아직 돈다 → SIGTERM, 90초 기다림 (trap 이 SSAFY_202 로 돌려놓는다)"; kill -TERM "$pid"
    for _ in $(seq 90); do alive "$pid" || break; sleep 1; done
    if alive "$pid"; then log "안 끝남 → 그룹째 SIGKILL"; kill -KILL -- -"$pid" 2>/dev/null; fi
    if at_home; then log "본 실행이 SSAFY_202 로 돌려놓음"; exit 0; fi
  fi
  pid="$(cat "$RUN/payload.pid" 2>/dev/null)"   # 시나리오는 setsid 로 따로 묶여 있어 위 SIGKILL 에 안 걸린다
  if [ -n "$pid" ] && alive "$pid"; then log "시나리오(pid $pid)가 아직 돈다 → 그룹째 SIGKILL"; kill -KILL -- -"$pid" 2>/dev/null; fi
  if [ "$ROLE" = host ]; then bash "$HS" stop; else nmcli con down id "$JOIN_CON" >/dev/null 2>&1; fi
  go_home && exit 0
  log "무선을 껐다 켬"; nmcli radio wifi off; sleep 3; nmcli radio wifi on; sleep 45
  if at_home; then log "SSAFY_202 복귀 확인 (무선 껐다 켠 뒤 autoconnect)"; exit 0; fi
  go_home && exit 0
  if [ "$REBOOT" = 1 ]; then log "그래도 안 됨 → 재부팅 (핫스팟 프로필은 autoconnect no)"; sync; systemctl reboot
  else log "그래도 안 됨. --no-reboot 라 재부팅하지 않는다 → 사람이 Pi 에서 직접 확인해야 한다"; exit 1; fi
}

# ---------- 시작 전 확인 (사람이 보는 터미널) ----------
read_psk_twice() {
  local a b
  { exec 3</dev/tty; } 2>/dev/null || exec 3<&0   # 터미널이 없으면(시험) 표준 입력
  read -rsp "핫스팟 PSK (8~63자, 입력 안 보임): " -u 3 a; echo
  read -rsp "한 번 더: " -u 3 b; echo
  exec 3<&-
  [ "$a" = "$b" ] || die "두 번 친 PSK 가 다르다. 다시"
  [ "${#a}" -ge 8 ] && [ "${#a}" -le 63 ] || die "PSK 는 8~63자"
  PSK="$a"
}

preflight() {
  local now ac sync home_ssid
  [ "$(id -u)" -eq 0 ] || die "sudo 로 실행"
  [ -n "${SUDO_USER:-}" ] && [ "$U" != root ] || die "root 셸 말고 단말 사용자로 sudo bash … 로 실행 (시나리오를 그 사용자로 돌린다)"
  [ -n "$AT" ] || die "--at HH:MM 이 필요하다 (세 대 같은 값)"
  T0="$(date -d "$AT" +%s 2>/dev/null)" || die "--at 을 읽지 못함: $AT"
  case "$FOR" in ''|*[!0-9]*) die "--for 는 분(정수)" ;; esac
  [ "$FOR" -ge 5 ] || die "--for 는 5분 이상 (T+4 에 시나리오를 시작하고 T+F+1 에 끝낸다)"
  RUN="$UH/e111-hotspot/$(date +%Y%m%d-%H%M%S)-$ROLE"; mkd "$UH/e111-hotspot"; mkd "$RUN"; LOGF="$RUN/run.log"
  now="$(date +%s)"
  [ "$T0" -gt $(( now + 30 )) ] || die "--at $AT 이 30초 안이거나 지났다 (지금 $(date +%T))"
  sync="$(timedatectl show -p NTPSynchronized --value 2>/dev/null)"
  log "이 Pi: $(hostname), 시계 $(date '+%F %T'), NTP 동기화 ${sync:-?} ← 세 대의 시계가 같아야 시간표가 맞는다"
  [ "$sync" = yes ] || log "주의: NTP 동기화가 yes 가 아니다. 세 대의 시각을 눈으로 맞춰 보고 다르면 Ctrl-C 뒤 다시"
  for c in nmcli ping ip iw systemd-run runuser setsid; do command -v "$c" >/dev/null || die "$c 이 없다"; done
  [ -f "$HS" ] || die "$HS 이 없다"
  HOME_UUID="$(active_uuid)"
  [ -n "$HOME_UUID" ] || die "$IFACE 에 켜진 연결이 없다. $HOME_SSID 에 붙은 상태에서 다시"
  home_ssid="$(nmcli -g 802-11-wireless.ssid con show uuid "$HOME_UUID" 2>/dev/null)"
  [ "$home_ssid" = "$HOME_SSID" ] || die "$IFACE 가 $HOME_SSID 가 아니라 '${home_ssid:-?}' 에 붙어 있다 (이름이 다르면 --home-ssid)"
  ac="$(nmcli -g connection.autoconnect con show uuid "$HOME_UUID" 2>/dev/null)"
  log "돌아올 연결: $HOME_SSID (uuid $HOME_UUID, autoconnect ${ac:-?})"
  [ "$ac" = yes ] || log "주의: autoconnect 가 yes 가 아니면 재부팅해도 $HOME_SSID 로 안 붙는다"
  if [ "$ROLE" = host ]; then
    command -v mosquitto >/dev/null || die "mosquitto 가 없다"
    JOIN_UUID=-
  else
    if [ -z "$HOME_BROKER" ]; then
      HOME_BROKER="$(python3 -c 'import json;print(json.load(open("/etc/e111/common.json"))["mqtt"]["host"])' 2>/dev/null)"
      case "$HOME_BROKER" in ""|localhost|127.*|10.42.*) HOME_BROKER="" ;; esac   # 10.42.* 는 자체망(핫스팟) 주소라 SSAFY_202 에서 안 닿는다
    fi
    log "SSAFY_202 기준값 대상(진행자 Pi): ${HOME_BROKER:-없음 → 기준값 건너뜀 (--home-broker 로 줄 수 있다)}"
    HOME_BROKER="${HOME_BROKER:--}"
    if nmcli -t -f NAME con show | grep -qxF "$JOIN_CON"; then nmcli con delete id "$JOIN_CON" >/dev/null || die "예전 $JOIN_CON 프로필을 못 지웠다"; fi
    nmcli con add type wifi ifname "$IFACE" con-name "$JOIN_CON" autoconnect no ssid "$SSID" \
      wifi-sec.key-mgmt wpa-psk wifi-sec.psk-flags 2 ipv4.method auto ipv6.method disabled >/dev/null || die "$JOIN_CON 프로필을 못 만들었다"
    JOIN_UUID="$(nmcli -g connection.uuid con show id "$JOIN_CON")"
    log "$SSID 용 프로필 $JOIN_CON 만듦 (autoconnect no, PSK 저장 안 함)"
  fi
  [ "${#PAYLOAD[@]}" -eq 0 ] || command -v "${PAYLOAD[0]}" >/dev/null || [ -x "${PAYLOAD[0]}" ] \
    || log "주의: 시나리오 명령 '${PAYLOAD[0]}' 을 찾지 못했다(사용자 PATH 에는 있을 수 있다)"
  [ -x "$PY" ] || log "주의: $PY 가 없다 → MQTT 왕복은 건너뛴다(ping 만)"
  read_psk_twice
  GUARD="e111-hotspot-guard-$(date +%H%M%S)"
  systemd-run --quiet --unit "$GUARD" --on-active="$(( $(tt $(( FOR + 10 ))) - $(date +%s) ))s" --timer-property=AccuracySec=1s \
    /bin/bash "$SELF" guard "$RUN" "$ROLE" "$HOME_UUID" "$REBOOT" || die "복귀 보증 타이머를 못 걸었다"
  log "복귀 보증 타이머 $GUARD: $(hm "$(tt $(( FOR + 10 )))") (systemctl list-timers 'e111-hotspot-guard-*')"
}

print_plan() {
  log "시간표 ($ROLE, F=${FOR}분)"
  if [ "$ROLE" = host ]; then
    log "  $(hm "$T0") 핫스팟 켬 → 이 SSH 는 그때 끊긴다 · monitor $(( FOR + 1 ))분"
  else
    log "  $(hm "$(tt -2)") SSAFY_202 기준값 · $(hm "$(tt 1)") E111-TEST 로 옮김 → 이 SSH 는 그때 끊긴다"
  fi
  log "  $(hm "$(tt 4)") 시나리오 시작 · $(hm "$(tt $(( FOR + 1 )))") 시나리오 끝냄"
  if [ "$ROLE" = host ]; then log "  $(hm "$(tt $(( FOR + 3 )))") 핫스팟 내리고 SSAFY_202 로"
  else log "  $(hm "$(tt $(( FOR + 2 )))") SSAFY_202 로 · $(hm "$(tt $(( FOR + 5 )))") 기준값 한 번 더"; fi
  log "  $(hm "$(tt $(( FOR + 10 )))") 아직 안 돌아왔으면 복귀 보증이 다시 붙인다(마지막엔 재부팅$([ "$REBOOT" = 1 ] || echo ', 꺼짐'))"
  log "  로그 $RUN"
}

# ---------- 진입 ----------
case "${1:-}" in
guard) shift; guard_main "$@" ;;
_bg)   # 본 실행 (setsid 로 SSH 와 떨어져 있다). PSK 는 표준 입력 첫 줄로 온다
  shift; ROLE="$1" T0="$2" FOR="$3" HOME_UUID="$4" JOIN_UUID="$5" HOME_BROKER="$6" RUN="$7" GUARD="$8"; shift 8
  PAYLOAD=("$@"); IFS= read -r PSK; exec </dev/null
  echo $$ >"$RUN/main.pid"
  log "본 실행 pid $$ ($ROLE)"
  trap on_term TERM INT
  if [ "$ROLE" = host ]; then host_main; else join_main; fi
  finish ;;
host|join)
  ROLE="$1"; shift
  AT=""; FOR=30; HOME_SSID=SSAFY_202; HOME_BROKER=""; REBOOT=1; PAYLOAD=()
  while [ $# -gt 0 ]; do
    case "$1" in
      --at) AT="${2:-}"; shift ;;
      --for) FOR="${2:-}"; shift ;;
      --home-ssid) HOME_SSID="${2:-}"; shift ;;
      --home-broker) HOME_BROKER="${2:-}"; shift ;;
      --no-reboot) REBOOT=0 ;;
      --) shift; PAYLOAD=("$@"); break ;;
      *) die "모르는 인자: $1 (도움말: bash $0)" ;;
    esac; shift
  done
  preflight
  print_plan
  # 복귀 보증의 재부팅 여부는 guard 인자로 이미 넘겼다. 본 실행에는 PSK 를 표준 입력으로만 넘긴다
  pipe_psk_line() { printf '%s\n' "$PSK"; }
  pipe_psk_line | setsid nohup bash "$SELF" _bg "$ROLE" "$T0" "$FOR" "$HOME_UUID" "$JOIN_UUID" "$HOME_BROKER" "$RUN" "$GUARD" \
    "${PAYLOAD[@]}" >>"$RUN/run.log" 2>&1 &
  BG=$!; unset PSK
  sleep 2
  alive "$BG" || { tail -n 20 "$RUN/run.log"; die "본 실행이 바로 끝났다. 위 로그를 보고 다시"; }
  log "본 실행이 떨어져 나가 돈다 (pid $BG). 이 창은 닫아도 된다. 진행: tail -f $RUN/run.log"
  ;;
*) sed -n '2,33p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac; exit $?   # 같은 줄에서 끝낸다: 도는 동안 배포로 이 파일이 바뀌어도 bash 가 뒷부분을 다시 읽지 않게
