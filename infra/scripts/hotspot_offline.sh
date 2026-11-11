#!/usr/bin/env bash
# hotspot_offline.sh — 자체망 전환: 진행자 핫스팟 · 참여자 붙기 · 시나리오 · SSAFY_202 복귀 (Jira S15P31E111-155, -215)
#
# Pi 마다 사람이 명령 하나를 치면(sudo, PSK 두 번) 그 Pi 가 스스로 자체망(E111-TEST)으로 옮겨 가고, 끝나면 SSAFY_202 로 돌아온다.
# 단계는 시각이 아니라 상태 확인으로 넘어간다(-215). 11/10 1회차는 고정 T+1·T+4 대기로 시작까지 11분 48초가 걸렸다.
#
#   진행자 ssafy-01:     sudo bash …/hotspot_offline.sh host [--at HH:MM] [--for 30] [-- 시나리오 명령 …]
#   참여자 ssafy-02·03:  sudo bash …/hotspot_offline.sh join [--at HH:MM] [--for 30] [-- 시나리오 명령 …]
#   --at 이 없으면 지금 시작한다. 있으면 그 시각까지 기다렸다 시작한다(세 대를 한 시각에 띄울 때. 시계는 NTP 를 믿는다).
#   선택: --home-ssid SSAFY_202  --home-broker <진행자 Pi 의 SSAFY_202 주소>(join, 기본 /etc/e111/common.json mqtt.host, 127.*·10.42.* 이면 건너뜀)
#         --no-reboot (복귀 보증의 마지막 단계인 재부팅을 끔)
#
# 흐름 (S = 시작, F = --for 분, 기본 30. F 는 망이 선 뒤부터 센다)
#   host  핫스팟 켬 → AP activated · 10.42.0.1:1883(mosquitto) 에 TCP 로 붙어짐 확인 → 시나리오 시작 → 10초마다 핫스팟이 내려갔으면 다시 켬
#   join  E111-TEST 가 보일 때까지 스캔(S+5분까지, 기다리는 동안 SSAFY_202) → 붙음 → 10.42.0.1 ping · 1883 확인 → 시나리오 시작
#         → ping 100번·MQTT 왕복 → 10초마다 연결·신호(link.csv), 떨어졌으면 다시 붙음
#   끝    망이 선 뒤 F분 · 사람의 off(selfnet.sh off 가 로그 폴더에 stop 을 만든다) · 신호 · (join) E111-TEST 가 30초 넘게 사라짐
#         join  SSAFY_202 로 → 게이트웨이 ping 확인 → 시나리오 끝냄(SIGTERM, 10초 뒤 SIGKILL). 백엔드는 망이 돌아온 뒤 되돌린다
#         host  붙은 참여자가 0대가 될 때까지 최대 2분 기다림 → 핫스팟 끔 → SSAFY_202 확인 → 시나리오 끝냄
#               참여자 = iw station dump 의 기기 중 DHCP 이름이 ssafy-* 이거나 이름을 모르는 것. 관제 노트북·휴대폰은 기다리지 않는다
#   S+F+10  복귀 보증: systemd 타이머라 본 실행이 죽거나 멈춰도 돈다. SSAFY_202 가 아니면 본 실행을 끝내고 다시 붙인다.
#           5번 실패하면 무선을 껐다 켜고, 그래도 안 되면 재부팅한다. 핫스팟 프로필은 autoconnect no 라 재부팅하면 SSAFY_202 로 붙는다
#
# 시나리오 명령이 받는 것: 환경 변수 E111_BROKER=10.42.0.1, E111_HOTSPOT_OUT=<로그 폴더>/payload (쓰기 가능),
#   E111_HOTSPOT_GUARD_AT=<복귀 보증 시각, epoch 초>. PSK 는 없다. 끝에 SIGTERM 을 받으면 10초 안에 정리하고 끝나야 한다.
# PSK 는 프롬프트로만 받는다. 파일·명령줄에 쓰지 않는다: 본 실행에는 파이프(표준 입력)로 넘기고, 본 실행은 셸 변수로만 든다.
#   NM 프로필은 psk-flags 2(저장 안 함)로 만들어 켤 때마다 passwd-file 로 파이프를 넘긴다(printf 는 셸 내장이라 ps 에 안 보임).
#   예외 하나: hotspot_test.sh start 는 PSK 를 환경 변수 HOTSPOT_PSK 로 받는다. 그 프로세스(몇 초)의 환경은 root 만 읽는다
# 로그: /var/log/e111-hotspot/<일시>-<역할>/ (root 소유). 끝나면 사용자 권한으로 ~/e111-hotspot/ 에 복사한다
#       run.log(전체) summary.md baseline-before/ hotspot/ baseline-after/(ping.txt, mqtt_rtt.*) link.csv(join)
#       monitor/ monitor.log(host) payload/ payload.log guard.log stop(off 표시)
#   root 는 사용자가 고칠 수 있는 경로에 쓰지도, 거기서 읽지도 않는다(그 일은 runuser 로 사용자 권한에서). sudo 비밀번호 없이(-215,
#   install_selfnet_sudo.sh) 부를 수 있어서다: ~/e111-hotspot 을 /etc 로 가는 링크로 바꿔 두면 root 의 chown·쓰기가 그쪽을 건드린다
# 도중에 끝내기: sudo …/selfnet.sh off (로그 폴더에 stop 을 만든다). 본 실행은 1초마다 본다. 신호(sudo kill <pid>)도 받지만 표시만 한다:
#   bash 5.2 는 $(...) 를 펼치는 도중에 온 신호의 trap 을 잃는다(!129, 노트북 5.2.21 에서 2,301번 중 6번). 그래서 off 는 신호를 안 쓴다
# HOTSPOT_MINUTE: 1분 = 몇 초(기본 60). 대기 시한도 같이 줄어든다. HOTSPOT_TICK·_GW·_MQTT_PORT·_LOG_ROOT·_LEASES·E111_COMMON 은 시험만 바꾼다
set -u
PATH="$PATH:/usr/sbin:/sbin"
SELF="$(readlink -f "${BASH_SOURCE[0]}")"; HERE="$(dirname "$SELF")"
HS="$HERE/hotspot_test.sh"
SSID="${HOTSPOT_SSID:-E111-TEST}"; IFACE="${HOTSPOT_IFACE:-wlan0}"; AP_CON="${HOTSPOT_CON:-e111-hotspot}"
JOIN_CON="${HOTSPOT_JOIN_CON:-e111-join}"; GW="${HOTSPOT_GW:-10.42.0.1}"; MQTT_PORT="${HOTSPOT_MQTT_PORT:-1883}"
MINUTE="${HOTSPOT_MINUTE:-60}"; STEP=$(( MINUTE / 6 )); [ "$STEP" -ge 1 ] || STEP=1   # 감시 간격 (기본 10초)
TICK="${HOTSPOT_TICK:-1}"   # 끝낼 때인지 보는 간격(초)
SCAN_MIN=5                  # join: 시작 뒤 이만큼(분) E111-TEST 를 찾는다
LEAVE=$(( MINUTE * 2 ))     # host: 끝에 참여자가 떠나길 기다리는 시한(초)
GONE=$(( MINUTE / 2 ));   [ "$GONE" -ge 1 ] || GONE=1           # join: E111-TEST 가 이만큼(초) 넘게 사라지면 끝낸다
CONFIRM=$(( MINUTE / 2 )); [ "$CONFIRM" -ge 2 ] || CONFIRM=2    # AP·1883·ping 확인 시한(초)
GRACE=$(( MINUTE / 20 ))    # --at 없을 때 PSK 를 친 뒤 시작까지(초): 이 창에 「떨어져 나가 돈다」를 보여 줄 틈
LOGROOT="${HOTSPOT_LOG_ROOT:-/var/log/e111-hotspot}"
LEASES="${HOTSPOT_LEASES:-/var/lib/NetworkManager/dnsmasq-$IFACE.leases}"
COMMON="${E111_COMMON:-/etc/e111/common.json}"
set_user() { U="$1"; UH="$(getent passwd "$U" | cut -d: -f6)"; UH="${UH:-$HOME}"; }
set_user "${SUDO_USER:-$(id -un)}"
# root 소유 복사본(/usr/local/lib/e111-selfnet)에서 돌 때는 저장소 옆 backend/ 가 없다 → 배포 자리
BACKEND="$(cd "$HERE/../../backend" 2>/dev/null && pwd)"; [ -n "$BACKEND" ] || [ ! -d "$UH/e111/backend" ] || BACKEND="$UH/e111/backend"
PY="${HOTSPOT_PY:-$UH/e111/venv-backend/bin/python}"
LOGF=""; PAY=""; MON=""; STOP=""; END=""; SUM=()

log() { local l; l="$(date +%H:%M:%S) $*"; printf '%s\n' "$l"; [ -z "$LOGF" ] || printf '%s\n' "$l" >>"$LOGF"; }
die() { log "오류: $*"; exit 1; }
note() { SUM+=("- $*"); log "$*"; }                 # summary.md 에도 남길 줄
sum() { SUM+=("- $*"); }                            # summary.md 에만 (같은 뜻의 줄이 run.log 에 이미 있을 때)
nap() { sleep "$1" & wait $!; }                     # trap 이 sleep 끝을 기다리지 않게
tt() { echo $(( T0 + $1 * MINUTE )); }              # 시작 + n분 → epoch 초
hm() { date -d "@$1" +%H:%M:%S; }
alive() { local s; s="$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -c1)"; [ -n "$s" ] && [ "$s" != Z ]; }
pipe_psk() { printf '802-11-wireless-security.psk:%s\n' "$PSK"; }

stopping() {   # 끝낼 때면 0. 까닭을 STOP 에 남긴다: 시간(망이 선 뒤 F분) · off(로그 폴더의 stop) · 신호 · 흐름이 정한 것
  [ -z "$STOP" ] || return 0
  if [ -e "$RUN/stop" ]; then STOP=off
  elif [ -n "$END" ] && [ "$(date +%s)" -ge "$END" ]; then STOP="시간"
  else return 1; fi
}
wait_until() { while [ "$(date +%s)" -lt "$1" ] && ! stopping; do nap "$TICK"; done; }
bg_run() {   # bg_run <명령…>: 끝날 때까지 기다린다. 기다리는 동안 새로 끝낼 때가 되면 그 명령을 내린다
  "$@" & local p=$! s="$STOP"
  while alive "$p"; do if [ -z "$s" ] && stopping; then kill "$p" 2>/dev/null; break; fi; nap "$TICK"; done
  wait "$p" 2>/dev/null
}

# ---------- 망 ----------
active_uuid() { nmcli -t -f UUID,DEVICE con show --active 2>/dev/null | awk -F: -v d="$IFACE" '$2==d{print $1; exit}'; }
gateway() { ip -4 route show default dev "$IFACE" 2>/dev/null | awk '{print $3; exit}'; }
at_home() { local g; [ "$(active_uuid)" = "$HOME_UUID" ] && g="$(gateway)" && [ -n "$g" ] && ping -c 1 -W 2 -q "$g" >/dev/null 2>&1; }
dev_state() { nmcli -g GENERAL.STATE,GENERAL.CONNECTION dev show "$IFACE" 2>/dev/null | tr '\n' ' '; }
port_open() { timeout 3 bash -c 'exec 3<>"/dev/tcp/$0/$1"' "$1" "$2" 2>/dev/null; }   # TCP 로 붙어 보기만 한다

go_home() {   # SSAFY_202 프로필을 켠다(같은 wlan0 의 핫스팟·E111-TEST 는 NM 이 내린다). 게이트웨이까지 ping 되면 0
  local i out t
  if at_home; then note "이미 SSAFY_202 $(date +%T)"; return 0; fi
  for i in 1 2 3 4 5; do
    out="$(nmcli --wait 30 con up uuid "$HOME_UUID" 2>&1)"
    t=$(( $(date +%s) + 10 ))   # DHCP 뒤 게이트웨이가 답할 때까지. 고정 대기 없이 TICK 마다 본다
    while :; do
      if at_home; then note "SSAFY_202 복귀 확인 $(date +%T) (게이트웨이 $(gateway) ping 됨, ${i}번째 시도)"; return 0; fi
      [ "$(date +%s)" -lt "$t" ] || break
      nap "$TICK"
    done
    log "SSAFY_202 복귀 실패 ${i}/5: ${out:-응답 없음} / 상태 $(dev_state)"
    nap "$STEP"
  done
  return 1
}

# ---------- 측정 ----------
ping_line() { awk 'match($0,/[0-9.]+% packet loss/){l=substr($0,RSTART,RLENGTH)} /^(rtt|round-trip)/{split($4,r,"/"); t="ms min/avg/max " r[1] "/" r[2] "/" r[3]} END{print (l?l:"ping 결과 없음") (t?", " t:"")}' "$1"; }

measure() {   # measure <폴더 이름> <대상 IP>: ping 100번(0.2초 간격) + MQTT 왕복
  local dir="$RUN/$1" l; mkdir -p "$dir"
  bg_run ping -c 100 -i 0.2 -W 2 "$2" >"$dir/ping.txt" 2>&1
  note "$1 ping → $2: $(ping_line "$dir/ping.txt")"
  if [ -x "$PY" ] && [ -n "$BACKEND" ]; then
    # 사용자 프로세스에는 쓸 파일 하나만 넘긴다. 폴더는 root 것이라 그 안의 이름을 바꿔치기할 수 없다
    : >"$dir/mqtt_rtt.json"; chown "$U": "$dir/mqtt_rtt.json"
    bg_run runuser -u "$U" -- env -C "$BACKEND" "$PY" -m tools.mqtt_rtt --host "$2" --port "$MQTT_PORT" --name "$(hostname)" \
      --out "$dir/mqtt_rtt.json" >"$dir/mqtt_rtt.txt" 2>&1
    while IFS= read -r l; do note "$1 MQTT $l"; done <"$dir/mqtt_rtt.txt"
  else
    note "$1 MQTT 왕복 건너뜀: $PY 또는 backend/ 가 없다"
  fi
}

# ---------- 시나리오 ----------
payload_start() {
  [ "$#" -gt 0 ] || { note "시나리오 명령 없음 → 건너뜀"; return 0; }
  mkdir -p "$RUN/payload" && chown "$U": "$RUN/payload"   # 시나리오(사용자)가 쓰는 곳. root 는 이 안에 쓰지 않는다
  note "시나리오 시작 $(date +%T): $*"
  # setsid: 시나리오를 프로세스 그룹 하나로 묶어 끝낼 때 자식까지 한 번에 내린다
  (cd "${BACKEND:-$UH}" && exec setsid runuser -u "$U" -- env HOME="$UH" XDG_RUNTIME_DIR="/run/user/$(id -u "$U")" \
     E111_BROKER="$GW" E111_HOTSPOT_OUT="$RUN/payload" E111_HOTSPOT_GUARD_AT="$GUARD_AT" "$@") >"$RUN/payload.log" 2>&1 </dev/null &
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

ap_ready() {   # 핫스팟이 켜졌고 10.42.0.1:1883(mosquitto)에 붙어지면 0. CONFIRM 초까지 다시 본다
  local t=$(( $(date +%s) + CONFIRM ))
  while :; do
    ap_on && port_open "$GW" "$MQTT_PORT" && return 0
    [ "$(date +%s)" -lt "$t" ] && ! stopping || return 1
    nap "$TICK"
  done
}

peers() {   # 핫스팟에 붙은 참여자 수. DHCP 이름이 단말(ssafy-*)이 아닌 기기(관제 노트북·휴대폰)는 뺀다. 이름을 모르면 센다
  local mac name n=0
  for mac in $(iw dev "$IFACE" station dump 2>/dev/null | awk '/^Station/{print $2}'); do
    name="$(awk -v m="$mac" 'tolower($2) == tolower(m) {n = $4} END {print n}' "$LEASES" 2>/dev/null)"
    case "$name" in ''|'*'|ssafy-*) n=$((n + 1)) ;; esac
  done
  echo "$n"
}

monitor_line() {   # monitor 를 중간에 끄므로 요약은 stations.csv 에서 낸다. 끊김 = 직전 샘플의 MAC 이 사라진 횟수 (hotspot_test.sh 와 같은 셈)
  awk -F, 'NR > 1 && $2 != "-" {
    n = split($7, a, " "); for (k in cur) delete cur[k]; for (i = 1; i <= n; i++) cur[a[i]] = 1
    for (k in prev) if (!(k in cur)) d++
    for (k in prev) delete prev[k]; for (k in cur) prev[k] = 1
    if ($2 + 0 > mx) mx = $2 + 0; s++
  } END { printf "동시 접속 최대 %d대, 끊김(직전 샘플의 MAC 이 사라진 횟수) %d회 (샘플 %d개)", mx, d, s }' "$RUN/monitor/stations.csv"
}

host_watch() {   # 끝낼 때까지: STEP 초마다 핫스팟이 켜져 있는지 보고, 내려갔으면 다시 켠다
  local next=0
  until stopping; do
    if [ "$(date +%s)" -ge "$next" ]; then
      next=$(( $(date +%s) + STEP ))
      if ! ap_on; then AP_DOWN=$((AP_DOWN + 1)); note "핫스팟이 내려가 있다 $(date +%T) (${AP_DOWN}번째) → 다시 켬"; ap_up || log "다시 켜기 실패"; fi
      payload_check
    fi
    nap "$TICK"
  done
}

host_end() {   # 참여자가 다 떠나면(최대 LEAVE 초) 핫스팟을 끄고, SSAFY_202 를 확인한 뒤 시나리오(백엔드 되돌림)를 끝낸다
  local n t=$(( $(date +%s) + LEAVE ))
  note "끝냄 $(date +%T) ($STOP) → 붙은 참여자 0대를 기다림 (최대 $(hm "$t"))"
  while n="$(peers)"; [ "$n" -gt 0 ] && [ "$(date +%s)" -lt "$t" ]; do payload_check; nap "$TICK"; done
  if [ "$n" -eq 0 ]; then note "참여자 0대 $(date +%T)"; else note "참여자 기다림 시한 지남 $(date +%T) (남은 ${n}대) → 그대로 끔"; fi
  if [ -n "$MON" ]; then kill "$MON" 2>/dev/null; wait "$MON" 2>/dev/null; MON=""; fi
  [ ! -s "$RUN/monitor/stations.csv" ] || note "monitor: $(monitor_line)"
  bash "$HS" stop; note "핫스팟 끔 $(date +%T)"
  go_home || note "SSAFY_202 복귀 실패 → 복귀 보증($GUARD, $(hm "$GUARD_AT"))에 맡긴다"
  payload_stop
}

host_main() {
  local on
  AP_DOWN=0
  wait_until "$T0"
  if stopping; then note "시작 전에 끝냄 $(date +%T) ($STOP)"; return 0; fi
  if ! ap_up; then
    note "핫스팟을 못 켰다 $(date +%T) → 바로 SSAFY_202 로 (위 hotspot_test.sh 오류 참고)"
    bash "$HS" stop; go_home || note "SSAFY_202 복귀 실패 → 복귀 보증($GUARD, $(hm "$GUARD_AT"))에 맡긴다"
    return 0
  fi
  on="$(date +%s)"
  note "핫스팟 켬 $(date +%T): $SSID, mosquitto $(systemctl is-active mosquitto 2>/dev/null)"
  # monitor 는 끝에 끈다. F+3분은 끝(망이 선 뒤 F분 + 참여자 기다림 2분)보다 늦게 끝나도록 잡은 넉넉한 값이다
  HOTSPOT_OUT="$RUN/monitor" SUDO_USER='' bash "$HS" monitor $(( FOR + 3 )) >"$RUN/monitor.log" 2>&1 & MON=$!
  if ap_ready; then
    END=$(( $(date +%s) + FOR * MINUTE ))
    note "AP·브로커 확인 $(date +%T): $GW:$MQTT_PORT 열림 (켠 뒤 $(( $(date +%s) - on ))초) · 끝 $(hm "$END")"
    payload_start "${PAYLOAD[@]}"
  else
    [ -n "$STOP" ] || STOP="확인 실패"
    note "AP·브로커 확인 실패 $(date +%T): ${CONFIRM}초 안에 $GW:$MQTT_PORT 에 못 붙음 (mosquitto $(systemctl is-active mosquitto 2>/dev/null)) → 시나리오 없이 끝낸다"
  fi
  host_watch
  host_end
}

# ---------- 참여자 ----------
ssid_seen() { { nmcli -t -f SSID dev wifi list ifname "$IFACE" --rescan yes 2>/dev/null || nmcli -t -f SSID dev wifi list ifname "$IFACE"; } | grep -qxF "$SSID"; }

link_ok() {   # 10.42.0.1 ping 과 1883 열림. CONFIRM 초까지 다시 본다
  local t=$(( $(date +%s) + CONFIRM ))
  while :; do
    ping -c 1 -W 1 -q "$GW" >/dev/null 2>&1 && port_open "$GW" "$MQTT_PORT" && return 0
    [ "$(date +%s)" -lt "$t" ] && ! stopping || return 1
    nap "$TICK"
  done
}

join_once() {   # E111-TEST 에 붙고 10.42.0.1 ping·1883 이 되면 0 (보이는지는 부르는 쪽이 본다)
  local out
  out="$(nmcli --wait 30 con up uuid "$JOIN_UUID" passwd-file <(pipe_psk) 2>&1)" || { log "붙기 실패: $out"; return 1; }
  log "$SSID 에 붙음 $(date +%T): $(ip -4 -o addr show "$IFACE" | awk '{print $4}')"
  sum "$SSID 에 붙음 $(date +%T)"
  link_ok || { log "$SSID 에 붙었는데 ${CONFIRM}초 안에 $GW ping·$MQTT_PORT 가 안 된다 / 상태 $(dev_state)"; return 1; }
  note "$GW ping·$MQTT_PORT 확인 $(date +%T)"
}

join_watch() {   # 끝낼 때까지: STEP 초마다 연결·신호를 link.csv 에 적고, 떨어졌으면 다시 붙는다. GONE 초 넘게 못 붙으면 끝낸다
  local next=0 cur sig rate lost=""
  until stopping; do
    if [ "$(date +%s)" -ge "$next" ]; then
      next=$(( $(date +%s) + STEP ))
      cur="$(active_uuid)"
      sig="$(iw dev "$IFACE" link 2>/dev/null | awk '/signal:/{print $2}')"; rate="$(iw dev "$IFACE" link 2>/dev/null | awk '/tx bitrate:/{print $3}')"
      echo "$(date '+%Y-%m-%dT%H:%M:%S'),$([ "$cur" = "$JOIN_UUID" ] && echo join || echo "other:${cur:-none}"),${sig:--},${rate:--}" >>"$RUN/link.csv"
      if [ "$cur" = "$JOIN_UUID" ]; then lost=""
      else
        if [ -z "$lost" ]; then lost="$(date +%s)"; DROPS=$((DROPS + 1)); note "E111-TEST 에서 떨어짐 $(date +%T) (${DROPS}번째, 상태 $(dev_state)) → 다시 붙음"; fi
        if ssid_seen && join_once; then REJOINS=$((REJOINS + 1)); lost=""
        elif [ $(( $(date +%s) - lost )) -ge "$GONE" ]; then STOP="E111-TEST ${GONE}초 넘게 없음"; fi
      fi
      payload_check
    fi
    nap "$TICK"
  done
}

join_end() {   # SSAFY_202 에 붙고 확인한 뒤 시나리오(백엔드 되돌림)를 끝낸다. 백엔드를 먼저 되돌리면 망이 오기 전까지 원래 브로커에 못 붙는다(11/10 2분 13초)
  local t
  note "끝냄 $(date +%T) ($STOP) → SSAFY_202 로"
  go_home || note "SSAFY_202 복귀 실패 → 복귀 보증($GUARD, $(hm "$GUARD_AT"))에 맡긴다"
  payload_stop
  [ "$JOINED" = 0 ] || note "E111-TEST 에서 떨어진 횟수 ${DROPS}, 다시 붙은 횟수 ${REJOINS} (link.csv)"
  if [ "$HOME_BROKER" != - ] && at_home; then
    t=$(( $(date +%s) + 2 * MINUTE ))   # 진행자가 SSAFY_202 로 돌아올 때까지
    until ping -c 1 -W 1 -q "$HOME_BROKER" >/dev/null 2>&1 || [ "$(date +%s)" -ge "$t" ]; do nap "$TICK"; done
    measure baseline-after "$HOME_BROKER"
  fi
}

join_main() {
  local limit seen=""
  DROPS=0; REJOINS=0; JOINED=0
  if [ "$HOME_BROKER" = - ]; then note "SSAFY_202 기준값 건너뜀: 진행자 Pi 주소를 모른다(--home-broker)"
  elif [ "$(date +%s)" -lt "$(tt -1)" ]; then wait_until "$(tt -2)"; measure baseline-before "$HOME_BROKER"
  else note "시작까지 1분이 안 남아 SSAFY_202 기준값(전)을 건너뜀"; fi
  wait_until "$T0"
  limit="$(tt "$SCAN_MIN")"
  if ! stopping; then
    log "$SSID 찾는 중 (시한 $(hm "$limit"), 기다리는 동안 SSAFY_202)"
    until stopping || [ "$(date +%s)" -ge "$limit" ]; do
      if ssid_seen; then
        [ -n "$seen" ] || { seen=1; note "$SSID 보임 $(date +%T) (찾기 시작 뒤 $(( $(date +%s) - T0 ))초)"; }
        if join_once; then JOINED=1; break; fi
      fi
      # 실패한 시도가 wlan0 을 비워 둘 수 있다. 기다리는 동안은 SSAFY_202 에 있어야 밖에서 들어와 볼 수 있다
      [ "$(active_uuid)" = "$HOME_UUID" ] || nmcli --wait 20 con up uuid "$HOME_UUID" >/dev/null 2>&1
      nap "$TICK"
    done
  fi
  if [ "$JOINED" = 1 ]; then
    END=$(( $(date +%s) + FOR * MINUTE )); log "끝 $(hm "$END") (붙은 뒤 ${FOR}분)"
    payload_start "${PAYLOAD[@]}"
    echo "ts,connection,signal_dbm,tx_bitrate_mbps" >"$RUN/link.csv"
    measure hotspot "$GW"
    join_watch
  elif [ -z "$STOP" ]; then
    STOP="못 붙음"; note "$SSID 에 못 붙었다 ($(hm "$limit") 까지) → 시나리오 없이 돌아온다"
  fi
  join_end
}

# ---------- 끝 ----------
user_copy() {   # 로그를 사용자 권한으로 ~/e111-hotspot/<이름> 에 복사한다. 사용자 홈은 root 가 아니라 사용자가 만진다
  local dst="$UH/e111-hotspot/${RUN##*/}"
  if runuser -u "$U" -- bash -c 'mkdir -p "$1" && rm -rf "$2" && cp -r "$3" "$2"' _ "$UH/e111-hotspot" "$dst" "$RUN" >/dev/null 2>&1
  then log "사본 → $dst"; else log "사본을 못 만들었다 → 로그는 $RUN 에 있다"; fi
}

finish() {
  payload_stop
  if at_home; then
    systemctl stop "$GUARD.timer" >/dev/null 2>&1 && log "복귀 보증 타이머 $GUARD 취소"
  else
    note "아직 SSAFY_202 가 아니다 → 복귀 보증 타이머 $GUARD 가 $(hm "$GUARD_AT") 에 다시 붙인다"
  fi
  { echo "# 핫스팟 오프라인 실행 요약 ($(hostname), $ROLE, $(date +%F))"; echo
    echo "- 시간표: T=$(hm "$T0"), F=${FOR}분, SSID $SSID, 로그 $RUN"; printf '%s\n' "${SUM[@]}"; } >"$RUN/summary.md"
  log "끝 → $RUN/summary.md"
  user_copy
}

# ---------- 복귀 보증 (systemd 타이머가 부른다) ----------
guard_main() {   # guard <로그 폴더> <역할> <SSAFY_202 uuid> <재부팅 1|0> [사용자]
  RUN="$1"; ROLE="$2"; HOME_UUID="$3"; REBOOT="$4"; set_user "${5:-$(stat -c %U "$RUN")}"   # 다섯째 칸이 없으면 -215 전 판(폴더가 사용자 것)
  exec >>"$RUN/guard.log" 2>&1
  trap user_copy EXIT
  log "복귀 보증 시작"
  if at_home; then log "이미 SSAFY_202 → 할 일 없음"; exit 0; fi
  local pid; pid="$(cat "$RUN/main.pid" 2>/dev/null)"
  if [ -n "$pid" ] && alive "$pid"; then
    log "본 실행(pid $pid)이 아직 돈다 → 끝내라는 표시(stop), 90초 기다림 (본 실행이 SSAFY_202 로 돌려놓는다)"; : >"$RUN/stop"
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
  [ -n "${SUDO_USER:-}" ] && [ "$U" != root ] || die "root 셸 말고 단말 사용자로 sudo … 로 실행 (시나리오를 그 사용자로 돌린다)"
  case "$FOR" in ''|*[!0-9]*) die "--for 는 분(정수)" ;; esac
  [ "$FOR" -ge 5 ] || die "--for 는 5분 이상"
  if [ -n "$AT" ]; then T0="$(date -d "$AT" +%s 2>/dev/null)" || die "--at 을 읽지 못함: $AT"; fi
  # 로그는 root 소유 자리에 둔다(머리말). 사용자 홈의 ~/e111-hotspot 에는 끝난 뒤 사용자 권한으로 복사한다
  mkdir -p "$LOGROOT" && chmod 0755 "$LOGROOT" || die "$LOGROOT 를 못 만들었다"
  RUN="$LOGROOT/$(date +%Y%m%d-%H%M%S)-$ROLE"; mkdir -m 0755 "$RUN" || die "$RUN 을 못 만들었다"; LOGF="$RUN/run.log"
  now="$(date +%s)"
  [ -z "$AT" ] || [ "$T0" -gt $(( now + 30 )) ] || die "--at $AT 이 30초 안이거나 지났다 (지금 $(date +%T)). 바로 시작하려면 --at 을 뺀다"
  sync="$(timedatectl show -p NTPSynchronized --value 2>/dev/null)"
  log "이 Pi: $(hostname), 시계 $(date '+%F %T'), NTP 동기화 ${sync:-?}"
  [ -z "$AT" ] || [ "$sync" = yes ] || log "주의: NTP 동기화가 yes 가 아니다. --at 은 세 대의 시계가 같아야 맞는다. 다르면 Ctrl-C 뒤 다시"
  for c in nmcli ping ip iw systemd-run runuser setsid timeout; do command -v "$c" >/dev/null || die "$c 이 없다"; done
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
      HOME_BROKER="$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["mqtt"]["host"])' "$COMMON" 2>/dev/null)"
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
  [ -n "$AT" ] || T0=$(( $(date +%s) + GRACE ))
  GUARD="e111-hotspot-guard-$(date +%H%M%S)"; GUARD_AT="$(tt $(( FOR + 10 )))"
  systemd-run --quiet --unit "$GUARD" --on-active="$(( GUARD_AT - $(date +%s) ))s" --timer-property=AccuracySec=1s \
    /bin/bash "$SELF" guard "$RUN" "$ROLE" "$HOME_UUID" "$REBOOT" "$U" || die "복귀 보증 타이머를 못 걸었다"
  log "복귀 보증 타이머 $GUARD: $(hm "$GUARD_AT") (systemctl list-timers 'e111-hotspot-guard-*')"
}

print_plan() {
  log "흐름 ($ROLE, F=${FOR}분은 망이 선 뒤부터)"
  if [ -n "$AT" ]; then log "  $(hm "$T0") 시작 (--at)"; else log "  $(hm "$T0") 시작 (바로)"; fi
  if [ "$ROLE" = host ]; then
    log "  핫스팟 켬 → 이 SSH 는 그때 끊긴다 → AP·$GW:$MQTT_PORT 확인 → 시나리오 시작"
    log "  끝(F분 또는 off): 참여자 0대 기다림(최대 ${LEAVE}초) → 핫스팟 끔 → SSAFY_202 확인 → 시나리오 끝냄"
  else
    log "  $SSID 찾기($(hm "$(tt "$SCAN_MIN")") 까지) → 붙음(이 SSH 는 그때 끊긴다) → $GW ping·$MQTT_PORT 확인 → 시나리오 시작"
    log "  끝(F분 또는 off, $SSID ${GONE}초 넘게 없음): SSAFY_202 확인 → 시나리오 끝냄"
  fi
  log "  $(hm "$GUARD_AT") 아직 안 돌아왔으면 복귀 보증이 다시 붙인다(마지막엔 재부팅$([ "$REBOOT" = 1 ] || echo ', 꺼짐'))"
  log "  로그 $RUN (끝나면 $UH/e111-hotspot/ 에 사본)"
}

# ---------- 진입 ----------
case "${1:-}" in
guard) shift; guard_main "$@" ;;
_bg)   # 본 실행 (setsid 로 SSH 와 떨어져 있다). PSK 는 표준 입력 첫 줄로 온다. 표준 출력은 이미 run.log 다
  shift; ROLE="$1" T0="$2" FOR="$3" HOME_UUID="$4" JOIN_UUID="$5" HOME_BROKER="$6" RUN="$7" GUARD="$8"; shift 8
  PAYLOAD=("$@"); IFS= read -r PSK; exec </dev/null
  GUARD_AT="$(tt $(( FOR + 10 )))"
  echo $$ >"$RUN/main.pid"
  log "본 실행 pid $$ ($ROLE)"
  trap 'STOP="${STOP:-신호}"' TERM INT   # 표시만 한다. 끝내는 일은 off·시간과 같은 길(host_end·join_end)이 한다
  if [ "$ROLE" = host ]; then host_main; else join_main; fi
  finish ;;
host|join)
  ROLE="$1"; shift
  AT=""; T0=""; FOR=30; HOME_SSID=SSAFY_202; HOME_BROKER=""; REBOOT=1; PAYLOAD=()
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
  if alive "$BG"; then log "본 실행이 떨어져 나가 돈다 (pid $BG). 이 창은 닫아도 된다. 진행: tail -f $RUN/run.log"
  elif [ -s "$RUN/summary.md" ]; then log "본 실행이 벌써 끝났다 → $RUN/summary.md"
  else tail -n 20 "$RUN/run.log"; die "본 실행이 바로 끝났다. 위 로그를 보고 다시"; fi
  ;;
*) sed -n '2,36p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac; exit $?   # 같은 줄에서 끝낸다: 도는 동안 배포로 이 파일이 바뀌어도 bash 가 뒷부분을 다시 읽지 않게
