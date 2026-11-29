#!/usr/bin/env bash
# offline_lockdown.sh — 운용 이미지에서 외부로 나가는 것들을 끈다 (N-01-R1·R4, N-01-AC1, F-14-R12, S15P31E111-65)
# 왜 끄는지, 시계 영향, 0건 측정은 infra/offline-lockdown.md 에 있다. 측정 도구는 offline_capture.sh · offline_judge.py 다.
#
# 단말에서 일반 사용자(ssafy-NN)로. sudo 는 안에서 필요한 곳만 부른다. 원격이면 ssh -t.
#   bash offline_lockdown.sh                   미리보기(plan). 아무것도 바꾸지 않는다
#   bash offline_lockdown.sh apply             끈다. 두 번 돌려도 같다. SSAFY_202 접속은 그대로 둔다
#   bash offline_lockdown.sh status            지금 상태를 확인한다. 다 꺼져 있으면 종료 코드 0, 아니면 1
#   bash offline_lockdown.sh revert            apply 전 상태로 되돌린다. 두 번 돌려도 같다. 못 되돌린 것이 있으면 종료 코드 1, 기록을 남긴다
#   ... --profiles                             plan·apply·status 에 개발망 프로필(D-73)까지 포함한다
#     ⚠️ apply --profiles 뒤 재부팅하면 SSAFY_202·휴대폰 핫스팟에 스스로 붙지 않아 그 망 경유 SSH 가 끊긴다.
#        골든 이미지 직전에만 쓴다. 손으로는 붙을 수 있다: sudo nmcli con up SSAFY_202
#
# 끄는 것: 시간 동기, apt 타이머, 패널 업데이트 알림(PackageKit), Pi Connect, VNC, NM 연결성 검사, Chromium 백그라운드 요청, 로그 운반기
# 끄는 방법은 mask 다. 패키지를 지우지 않으므로 인터넷 없이 되돌릴 수 있고, 아직 깔리지 않은 패키지도 나중에 켜지지 않는다.
# 전 상태는 /var/lib/e111/offline-lockdown.state 에 적는다. 비밀번호·PSK 는 읽지도 적지도 않는다.
set -u
PATH="$PATH:/usr/sbin:/sbin"   # Debian 은 일반 사용자 PATH 에 sbin 이 없다
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${E111_ROOT:-}"          # 시험용. 단말에서는 비어 있다
STATE="$ROOT/var/lib/e111/offline-lockdown.state"
NM_CONF="$ROOT/etc/NetworkManager/conf.d/e111-no-connectivity.conf"
COMMON="${E111_COMMON:-$ROOT/etc/e111/common.json}"
LOGSHIP_ENV="$HOME/.config/e111/logship.env"
KIOSK="$HERE/kiosk.sh"
STA_PRIORITY=100               # D-73: 우리 SSID 를 최상위로

# 범위 유닛 왜. global 은 사용자 유닛을 모든 사용자에게 막는다(이미지에 사용자 이름을 넣지 않으려고)
UNITS=(
  "system systemd-timesyncd.service 시간 동기(NTP)"
  "system apt-daily.timer apt 타이머"
  "system apt-daily-upgrade.timer apt 타이머"
  "system apt-daily.service apt 타이머"
  "system apt-daily-upgrade.service apt 타이머"
  "system packagekit.service 패널 업데이트 알림(wfplug-updater 가 PackageKit 을 부른다)"
  "system wayvnc.service 개발용 VNC"
  "system wayvnc-control.service 개발용 VNC"
  "global rpi-connect.service Pi Connect"
  "global rpi-connect-wayvnc.service Pi Connect"
  "global rpi-connect-signin.service Pi Connect"
  "global rpi-connect-signin.path Pi Connect"
)
RPI_CONNECT_USER_UNITS=(rpi-connect.service rpi-connect-wayvnc.service)
NM_WANT="# E111 — NetworkManager 연결성 검사 끔 (N-01-R1, S15P31E111-65). 되돌리기: offline_lockdown.sh revert
[connectivity]
enabled=false
"
# Chromium 은 kiosk.sh 가 켤 때 끈다. 여기서는 플래그가 있는지만 본다. 왜 이 규칙인지는 infra/offline-lockdown.md §3
KIOSK_FLAGS=(--host-resolver-rules --disable-background-networking --disable-component-update --disable-extensions)

CHANGES=0; FAILED=0; MODE=plan; WITH_PROFILES=0
ok()   { printf '  [된 것] %s\n' "$*"; }
todo() { CHANGES=$((CHANGES+1)); if [ "$MODE" = apply ]; then printf '  [바꿈] %s\n' "$*"; else printf '  [바꿀 것] %s\n' "$*"; fi; }
bad()  { FAILED=1; printf '  [안 됨] %s\n' "$*"; }
warn() { printf '  [주의] %s\n' "$*"; }

sc() {  # sc <범위> <systemctl 인자...>
  local scope="$1"; shift
  case "$scope" in
    system) sudo systemctl "$@" ;;
    global) sudo systemctl --global "$@" ;;
    user) systemctl --user "$@" ;;
  esac
}
enabled_state() {  # 읽기라 sudo 가 필요 없다. 없는 유닛은 systemd 판에 따라 빈 출력이다
  local scope="$1" unit="$2" v flag=()
  [ "$scope" = system ] || flag=("--$scope")
  v="$(systemctl "${flag[@]}" is-enabled "$unit" 2>/dev/null)"
  printf '%s' "${v:-not-found}"
}
active_state() {
  local scope="$1" unit="$2" flag=()
  [ "$scope" = global ] && { printf 'inactive'; return; }
  [ "$scope" = system ] || flag=("--$scope")
  systemctl "${flag[@]}" is-active "$unit" 2>/dev/null | head -1
}
state_has() { [ -f "$STATE" ] && grep -q "^$1 " "$STATE"; }
state_add() {
  sudo mkdir -p "$(dirname "$STATE")"
  printf '%s\n' "$*" | sudo tee -a "$STATE" >/dev/null
}
write_if_diff() {  # write_if_diff <대상> <내용> → 다를 때만 쓰고 0, 같으면 1
  local f="$1" want="$2"
  if [ -f "$f" ] && [ "$(cat "$f")" = "$(printf '%s' "$want")" ]; then return 1; fi
  sudo mkdir -p "$(dirname "$f")"
  printf '%s' "$want" | sudo tee "$f" >/dev/null
}
file_same() { [ -f "$1" ] && [ "$(cat "$1")" = "$(printf '%s' "$2")" ]; }

our_ssid() {  # common.json network.ssid. 없으면 device-config.md §4 의 기본값
  python3 - "$COMMON" <<'PY' 2>/dev/null || printf 'E111'
import json, sys
print(json.load(open(sys.argv[1]))["network"]["ssid"], end="")
PY
}
is_ours() {  # is_ours <프로필 이름> <SSID> <우리 SSID>
  [ "$2" = "$3" ] && return 0
  case "$1" in e111-*) return 0 ;; esac
  return 1
}
prof() { nmcli -g "$1" con show "$2" 2>/dev/null; }
wifi_uuids() { nmcli -t -f UUID,TYPE con show 2>/dev/null | sed -n 's/:802-11-wireless$//p'; }

# ---------- 끄기 ----------
lock_unit() {
  local scope="$1" unit="$2" why="$3" now active
  now="$(enabled_state "$scope" "$unit")"
  active="$(active_state "$scope" "$unit")"
  if [ "$now" = masked ] && [ "$active" != active ]; then ok "$why: $unit"; return; fi
  todo "$why: $unit ($now → masked)"
  [ "$MODE" = apply ] || return 0
  state_has "unit $scope $unit" || state_add "unit $scope $unit $now"
  [ "$active" = active ] && sc "$scope" stop "$unit" >/dev/null 2>&1
  [ "$now" = masked ] && return 0
  sc "$scope" disable "$unit" >/dev/null 2>&1   # 없는 유닛이면 실패한다. mask 는 그래도 된다
  sc "$scope" mask "$unit" >/dev/null 2>&1 || bad "mask 실패: $unit"
}

stop_user_connect() {  # 지금 로그인한 사용자의 것만 멈춘다. 다음 부팅부터는 global mask 가 막는다
  local unit
  for unit in "${RPI_CONNECT_USER_UNITS[@]}"; do
    [ "$(active_state user "$unit")" = active ] || continue
    todo "Pi Connect 멈춤: $unit (이 사용자)"
    [ "$MODE" = apply ] || continue
    sc user stop "$unit" >/dev/null 2>&1 || warn "멈추지 못함: $unit. 재부팅하면 안 뜬다"
  done
}

lock_nm() {
  if file_same "$NM_CONF" "$NM_WANT"; then ok "NM 연결성 검사: $NM_CONF"; return; fi
  todo "NM 연결성 검사 끔: $NM_CONF"
  [ "$MODE" = apply ] || return 0
  write_if_diff "$NM_CONF" "$NM_WANT"
  sudo nmcli general reload conf >/dev/null 2>&1 || warn "nmcli general reload conf 실패. 재부팅하면 반영된다"
}

lock_logship() {
  local now active
  now="$(enabled_state user e111-logship.timer)"
  active="$(active_state user e111-logship.timer)"
  if [ "$now" = enabled ] || [ "$active" = active ]; then
    todo "로그 운반기 타이머: e111-logship.timer ($now → disabled)"
    if [ "$MODE" = apply ]; then
      state_has "unit user e111-logship.timer" || state_add "unit user e111-logship.timer $now"
      sc user stop e111-logship.timer >/dev/null 2>&1
      sc user disable e111-logship.timer >/dev/null 2>&1 || warn "타이머를 끄지 못함. 설정 파일을 치웠으므로 아무것도 올리지 않는다"
    fi
  else
    ok "로그 운반기 타이머: e111-logship.timer"
  fi
  # 타이머도 cron 도 이 파일이 없으면 아무것도 하지 않는다 (infra/monitoring/README.md "끄는 법")
  if [ -e "$LOGSHIP_ENV" ]; then
    todo "로그 운반기 설정 치움: $LOGSHIP_ENV → .off"
    if [ "$MODE" = apply ]; then
      mv "$LOGSHIP_ENV" "$LOGSHIP_ENV.off" && { state_has "logship-env" || state_add "logship-env moved"; }
    fi
  else
    ok "로그 운반기 설정: 없음"
  fi
}

lock_profiles() {
  local ssid uuid name pssid mode ac pri
  ssid="$(our_ssid)"
  while read -r uuid; do
    [ -n "$uuid" ] || continue
    name="$(prof connection.id "$uuid")"; pssid="$(prof 802-11-wireless.ssid "$uuid")"; mode="$(prof 802-11-wireless.mode "$uuid")"
    ac="$(prof connection.autoconnect "$uuid")"; pri="$(prof connection.autoconnect-priority "$uuid")"
    if is_ours "$name" "$pssid" "$ssid"; then
      if [ "$mode" = ap ] || [ "$pri" = "$STA_PRIORITY" ]; then ok "우리 프로필: $name"; continue; fi
      todo "우리 SSID 최상위: $name (autoconnect-priority $pri → $STA_PRIORITY)"
      [ "$MODE" = apply ] || continue
      state_has "profile $uuid" || state_add "profile $uuid $ac $pri $name"
      sudo nmcli con modify "$uuid" connection.autoconnect-priority "$STA_PRIORITY" >/dev/null 2>&1 || bad "nmcli 실패: $name"
    elif [ "$ac" = no ]; then
      ok "개발망 프로필 자동 접속 꺼짐: $name"
    else
      todo "개발망 프로필 자동 접속 끔: $name (다음 부팅부터 이 망 경유 SSH 가 끊긴다. 손으로는 sudo nmcli con up \"$name\")"
      [ "$MODE" = apply ] || continue
      state_has "profile $uuid" || state_add "profile $uuid $ac $pri $name"
      sudo nmcli con modify "$uuid" connection.autoconnect no >/dev/null 2>&1 || bad "nmcli 실패: $name"
    fi
  done < <(wifi_uuids)
}

do_lock() {
  local row scope unit why
  echo "== 끄는 항목 (${MODE})"
  for row in "${UNITS[@]}"; do
    read -r scope unit why <<<"$row"
    lock_unit "$scope" "$unit" "$why"
  done
  stop_user_connect
  lock_nm
  lock_logship
  if [ "$WITH_PROFILES" -eq 1 ]; then
    echo "== 개발망 프로필 D-73 (${MODE})"
    lock_profiles
  else
    echo "== 개발망 프로필은 건드리지 않음 (골든 이미지 직전에 --profiles)"
  fi
  echo
  if [ "$CHANGES" -eq 0 ]; then echo "바뀐 것 없음"
  elif [ "$MODE" = apply ]; then echo "바꾼 것 ${CHANGES}개. 확인: bash $0 status · 측정: infra/offline-lockdown.md §4 · 되돌리기: bash $0 revert"
  else echo "바꿀 것 ${CHANGES}개. 실행: bash $0 apply$([ "$WITH_PROFILES" -eq 1 ] && echo ' --profiles')"
  fi
}

# ---------- 확인 ----------
do_status() {
  local row scope unit why now active flag ssid uuid name pssid mode ac pri
  echo "== 끄는 항목"
  for row in "${UNITS[@]}"; do
    read -r scope unit why <<<"$row"
    now="$(enabled_state "$scope" "$unit")"; active="$(active_state "$scope" "$unit")"
    if [ "$now" = masked ] && [ "$active" != active ]; then ok "$why: $unit"
    else bad "$why: $unit ($now, $active)"; fi
  done
  if file_same "$NM_CONF" "$NM_WANT"; then ok "NM 연결성 검사 끔: $NM_CONF"; else bad "NM 연결성 검사 설정 없음: $NM_CONF"; fi
  for flag in "${KIOSK_FLAGS[@]}"; do
    if grep -q -- "$flag" "$KIOSK" 2>/dev/null; then ok "kiosk.sh 플래그: $flag"; else bad "kiosk.sh 에 플래그 없음: $flag"; fi
  done
  now="$(enabled_state user e111-logship.timer)"; active="$(active_state user e111-logship.timer)"
  if [ "$now" = enabled ] || [ "$active" = active ]; then bad "로그 운반기 타이머: $now, $active"; else ok "로그 운반기 타이머: $now"; fi
  if [ -e "$LOGSHIP_ENV" ]; then bad "로그 운반기 설정이 있음: $LOGSHIP_ENV"; else ok "로그 운반기 설정: 없음"; fi

  echo "== 개발망 프로필 D-73 ($([ "$WITH_PROFILES" -eq 1 ] && echo '판정에 넣음' || echo '보기만 함. 판정에 넣으려면 --profiles'))"
  ssid="$(our_ssid)"
  while read -r uuid; do
    [ -n "$uuid" ] || continue
    name="$(prof connection.id "$uuid")"; pssid="$(prof 802-11-wireless.ssid "$uuid")"; mode="$(prof 802-11-wireless.mode "$uuid")"
    ac="$(prof connection.autoconnect "$uuid")"; pri="$(prof connection.autoconnect-priority "$uuid")"
    if is_ours "$name" "$pssid" "$ssid"; then
      if [ "$mode" = ap ] || [ "$pri" = "$STA_PRIORITY" ]; then ok "우리 프로필: $name"
      elif [ "$WITH_PROFILES" -eq 1 ]; then bad "우리 프로필 우선순위가 최상위가 아님: $name ($pri)"
      else warn "우리 프로필 우선순위가 최상위가 아님: $name ($pri)"; fi
    elif [ "$ac" = no ]; then ok "자동 접속 꺼짐: $name"
    elif [ "$WITH_PROFILES" -eq 1 ]; then bad "자동 접속 켜짐: $name"
    else warn "자동 접속 켜짐: $name"; fi
  done < <(wifi_uuids)
  printf '  [참고] nmcli networking connectivity = %s\n' "$(nmcli networking connectivity 2>/dev/null)"
  printf '  [참고] 기본 경로 = %s\n' "$(ip route show default 2>/dev/null | head -1)"
  echo
  if [ "$FAILED" -eq 0 ]; then echo "모두 꺼져 있다. 이것은 설정 확인이다. 외부 접속 0건은 offline_capture.sh 로 잰다"
  else echo "아직 켜져 있는 것이 있다"; fi
  return "$FAILED"
}

# ---------- 되돌리기 ----------
do_revert() {
  local kind a b c rest changed=0
  if [ -f "$STATE" ]; then
    # unmask 를 먼저 끝낸다. 타이머는 깨울 서비스가, rpi-connect.service 는 Also= 유닛이 풀려 있어야 켜진다 (진짜 systemd 에서 확인)
    while read -r kind a b c rest; do
      [ "$kind" = unit ] && [ "$c" != masked ] && { sc "$a" unmask "$b" >/dev/null 2>&1 || bad "mask 를 풀지 못함: $b"; }
    done <"$STATE"
    while read -r kind a b c rest; do
      case "$kind" in
        unit)   # unit 범위 유닛 전상태
          [ "$c" = masked ] && continue
          changed=1
          if [ "$c" = enabled ]; then
            if [ "$a" = global ]; then sc global enable "$b" >/dev/null 2>&1 || bad "다시 켜지 못함: $b"
            else sc "$a" enable --now "$b" >/dev/null 2>&1 || bad "다시 켜지 못함: $b"; fi
          fi
          printf '  [되돌림] %s ← %s\n' "$b" "$c"
          ;;
        profile)   # profile uuid autoconnect priority 이름
          changed=1
          if sudo nmcli con modify "$a" connection.autoconnect "$b" connection.autoconnect-priority "$c" >/dev/null 2>&1; then
            printf '  [되돌림] 프로필 %s\n' "$rest"
          else
            warn "프로필을 되돌리지 못함: $a $rest (지워졌으면 그대로 둬도 된다)"
          fi
          ;;
        logship-env)
          changed=1
          if [ -e "$LOGSHIP_ENV.off" ] && [ ! -e "$LOGSHIP_ENV" ]; then mv "$LOGSHIP_ENV.off" "$LOGSHIP_ENV"; printf '  [되돌림] %s\n' "$LOGSHIP_ENV"; fi
          ;;
      esac
    done <"$STATE"
  fi
  if [ -e "$NM_CONF" ]; then
    changed=1; sudo rm -f "$NM_CONF"
    sudo nmcli general reload conf >/dev/null 2>&1 || warn "nmcli general reload conf 실패. 재부팅하면 반영된다"
    printf '  [되돌림] 지움 %s\n' "$NM_CONF"
  fi
  # 하나라도 못 되돌렸으면 전 상태 기록을 남긴다. 지우면 다시 revert 할 근거가 없다
  if [ "$FAILED" -eq 0 ]; then [ -f "$STATE" ] && sudo rm -f "$STATE"; fi
  if [ "$changed" -eq 0 ]; then echo "되돌릴 것 없음"
  elif [ "$FAILED" -ne 0 ]; then echo "다 되돌리지 못했다. 전 상태 기록 $STATE 는 남겼다. [안 됨] 을 고친 뒤 revert 를 다시 돌린다"
  else echo "되돌렸다. Pi Connect 는 다음 로그인부터, 시계는 망에 붙은 뒤 맞는다"; fi
  return "$FAILED"
}

usage() { sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

CMD=plan
case "${1:-}" in
  plan|apply|status|revert) CMD="$1"; shift ;;
  --profiles|"") ;;
  *) usage ;;
esac
while [ $# -gt 0 ]; do
  case "$1" in
    --profiles) WITH_PROFILES=1; shift ;;
    *) usage ;;
  esac
done
if [ "$(id -u)" -eq 0 ]; then printf '일반 사용자로 실행한다 (sudo 는 안에서 부른다). $HOME 과 사용자 유닛을 봐야 해서다\n'; exit 1; fi

case "$CMD" in
  plan) MODE=plan; do_lock ;;
  apply) MODE=apply; sudo -v || exit 1; do_lock; exit "$FAILED" ;;
  status) do_status ;;
  revert) sudo -v || exit 1; do_revert ;;
esac
