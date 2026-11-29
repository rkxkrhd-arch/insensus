#!/usr/bin/env bash
# setup_base.sh — E111 단말 베이스 환경 셋업 (Raspberry Pi 5 / Pi OS trixie 64bit)
# 기준: infra-spec.md (2026-10-20) §5.1 mosquitto, §5.2 무선망(NM 핫스팟), §5.4 systemd, §5.5 이미지 제작 3·4단계, N-07-R6, N-08
#
# 실행: 각 단말에서 일반 사용자(ssafy-0N)로   bash setup_base.sh
#       sudo는 내부에서 필요한 곳만 호출(비밀번호를 물음). 원격이면 ssh -t 로.
# 미리보기: bash setup_base.sh --check   OS 판정과 apt 후보만 출력. 쓰기·sudo·네트워크 없음.
#           종료 코드 0 기준 OS / 2 경고하고 진행 / 1 설치 안 함. 표와 되돌리기는 infra/portability.md
# idempotent: 여러 번 실행해도 안전. 이미 된 단계는 건너뛴다.
# 기준 OS(Pi OS trixie, Pi 5)에서는 패키지·lock 실패에서 멈춘다. 다른 OS 에서는 경고하고 다음 단계로 간다(요약에 빠진 것을 적는다).
#
# 하는 일 (모든 단말 동일 — N-05-R1):
#   1 apt 패키지(버전 고정표 기준, 추가 설치만. full-upgrade 안 함 — N-08-R3)
#   2 mosquitto 설치 + /etc/mosquitto/conf.d/e111.conf (값은 상해 몫, §5.1) — 설치만 하고 켜지 않음(진행자만 켬, ADR-0005)
#   3 persistent journal + 용량 상한 (N-07-R6, WP-102)
#   4 venv --system-site-packages + 해시 고정 lock 설치 (N-08-R4·R6). lock 없으면 pip 설치 안 함
#   5 Wi-Fi 국가 KR, Wi-Fi 절전 끔, 화면 꺼짐 끔, squeekboard 끔 (D-60)
#   6 (선택) hostname = 단말 번호 (D-11)
# 안 하는 일: Node.js(Pi에서 빌드 안 함, N-08-R12) · hostapd/dnsmasq(D-16 NM 핫스팟) · AP/STA 프로필(WP-107, 비밀번호 주입 필요)
#            · 모델 다운로드(install_model.sh) · systemd 앱 유닛(WP-111) · 외부 접속 차단(WP-129) · 삭제
#
# 환경변수:
#   E111_VENV=~/e111/gemma-translator/venv   venv 경로 (1·2호기 현재 상태와 같음)
#   E111_LOCK=...  해시 고정 lock. 미지정이면 infra/gemma-translator → bench → venv 옆 → backend/requirements.lock.txt 순으로 첫 파일. 없으면 pip 건너뜀
#                  ⚠️ ai lock 과 backend lock 을 한 venv 에 같이 넣을지는 팀 결정(D-xx). 지금은 하나만 설치
#   E111_WHEELS=                             미리 받은 aarch64 wheel 디렉터리(오프라인 설치, N-08-R6). 비우면 PyPI
#   E111_ROLE=participant|moderator          moderator 면 mosquitto 를 켜고 자가진단(역할 적용 유닛 생기기 전 임시)
#   E111_HOSTNAME=                           ssafy-02 처럼 주면 hostname 변경
#   WIFI_COUNTRY=KR
#   SKIP_APT_UPDATE=1                        apt-get update 생략
#   E111_ALLOW_UNSUPPORTED=1                 aarch64 가 아니어도 진행. 컨테이너 시험 전용(portability_test.sh). 노트북에서 켜면 노트북 설정이 바뀐다
#   E111_ROOT=                               시험 전용. OS 판정이 읽는 파일의 루트(가짜 /etc/os-release 등)
set -euo pipefail

E111_VENV="${E111_VENV:-$HOME/e111/gemma-translator/venv}"
E111_LOCK="${E111_LOCK:-}"
if [ -z "$E111_LOCK" ]; then for f in "$HOME/e111/infra/gemma-translator/requirements.lock.txt" "$HOME/e111/bench/requirements.lock.txt" "$(dirname "$E111_VENV")/requirements.lock.txt" "$HOME/e111/backend/requirements.lock.txt"; do [ -f "$f" ] && E111_LOCK="$f" && break; done; fi; E111_LOCK="${E111_LOCK:-$HOME/e111/infra/gemma-translator/requirements.lock.txt}"
E111_WHEELS="${E111_WHEELS:-}"
E111_ROLE="${E111_ROLE:-participant}"
E111_HOSTNAME="${E111_HOSTNAME:-}"
WIFI_COUNTRY="${WIFI_COUNTRY:-KR}"
E111_ALLOW_UNSUPPORTED="${E111_ALLOW_UNSUPPORTED:-}"
E111_ROOT="${E111_ROOT:-}"
MQTT_PORT=1883
CHANGES=()
SKIPPED=()

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
ok()   { printf '    \033[32m✔\033[0m %s\n' "$*"; }
warn() { printf '    \033[33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }
changed() { CHANGES+=("$*"); ok "$*"; }
# write_if_diff <대상(루트)> <내용>  → 내용이 다를 때만 쓰고 0 반환, 같으면 1
write_if_diff() {
  local f="$1" want="$2"
  if [ -f "$f" ] && [ "$(sudo cat "$f")" = "$(printf '%s' "$want")" ]; then return 1; fi
  sudo mkdir -p "$(dirname "$f")"
  printf '%s' "$want" | sudo tee "$f" >/dev/null
  return 0
}

APT_PKGS=(
  mosquitto mosquitto-clients      # 브로커 (전 단말 설치, 진행자만 켬)
  libportaudio2 alsa-utils         # sounddevice 런타임, aplay/arecord
  stress-ng                        # N-07 전원·발열 시험
  python3-venv python3-pip
  python3-gpiozero python3-lgpio python3-rpi-lgpio   # GPIO (venv --system-site-packages 로 사용)
  iw rfkill git
)
has_candidate() { local c; c="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/{print $2; exit}')"; [ -n "$c" ] && [ "$c" != "(none)" ]; }

# ---------- OS 판정 (아무것도 바꾸지 않는다. 차이점의 실측은 infra/portability.md) ----------
OS_CLASS=base   # base 기준 OS / warn 경고하고 진행 / block 설치 안 함
OS_NOTES=()
os_warn()  { [ "$OS_CLASS" = block ] || OS_CLASS=warn; OS_NOTES+=("$*"); }
os_block() { OS_CLASS=block; OS_NOTES+=("$*"); }
os_detect() {
  if [ -r "$E111_ROOT/etc/os-release" ]; then . "$E111_ROOT/etc/os-release"; fi
  OS_NAME="${PRETTY_NAME:-?}"
  OS_ARCH="$(uname -m)"
  OS_BOARD='-'
  if [ -r "$E111_ROOT/proc/device-tree/model" ]; then OS_BOARD="$(tr -d '\0' <"$E111_ROOT/proc/device-tree/model")"; fi
  OS_PY="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo -)"
  # Pi OS 도 os-release 는 Debian 이다 (version-pin.md §2). 구분은 이미지 표식으로 한다 (version-pin.md §1)
  OS_PIOS=no
  if grep -qs '^Raspberry Pi reference' "$E111_ROOT/boot/firmware/issue.txt"; then OS_PIOS=yes; fi
  OS_SYSTEMD=no
  if [ -d "$E111_ROOT/run/systemd/system" ]; then OS_SYSTEMD=yes; fi

  if [ "$OS_ARCH" != aarch64 ]; then
    if [ -n "$E111_ALLOW_UNSUPPORTED" ]; then os_warn "aarch64 가 아니다: $OS_ARCH (E111_ALLOW_UNSUPPORTED, 컨테이너 시험 전용)"
    else os_block "aarch64(64bit OS)가 아니다: $OS_ARCH. 단말이 아니다. 노트북 개발은 CLAUDE.md 4절의 .venv 를 쓴다"; fi
  else
    case "$OS_BOARD" in *"Raspberry Pi 5"*) ;; *) os_warn "보드가 Pi 5 가 아니다: $OS_BOARD. 단말은 Pi 5 8GB 다" ;; esac
  fi
  command -v apt-get >/dev/null || os_block "apt-get 이 없다. 이 스크립트는 Debian 계열만 지원한다"
  [ "$OS_SYSTEMD" = yes ] || os_block "systemd 가 돌지 않는다. mosquitto·journald 단계를 못 한다"
  case "${ID:-?}:${VERSION_CODENAME:-?}" in
    debian:trixie) ;;
    debian:bookworm) os_warn "bookworm 이다. 버전 고정표는 trixie 이고 패키지 버전이 다르다" ;;
    ubuntu:noble) os_warn "Ubuntu 24.04 다. apt 에 chromium 이 없다(chromium-browser 는 snap 전환 패키지). 화면 앱 키오스크는 미확인" ;;
    *) os_warn "표에 없는 OS 다: $OS_NAME" ;;
  esac
  if [ "${ID:-}" = debian ] && [ "$OS_PIOS" = no ]; then
    os_warn "일반 Debian 이다. Pi OS 저장소가 없어 python3-lgpio·python3-rpi-lgpio·raspi-config 가 없다 → 버튼·LED·화면 설정이 빠진다"
  fi
  case "$OS_PY" in
    3.13|-) ;;
    *) os_warn "Python $OS_PY 이다. lock 은 Python 3.13 기준이다. 3.11·3.12 에서는 4단계가 실패했다 (backend: typing_extensions 없음, gemma: cp313 휠 해시만)" ;;
  esac
}
os_report() {
  printf '    os=%s  arch=%s  board=%s  PiOS=%s  python=%s  systemd=%s\n' "$OS_NAME" "$OS_ARCH" "$OS_BOARD" "$OS_PIOS" "$OS_PY" "$OS_SYSTEMD"
  case "$OS_CLASS" in
    base)  ok "판정: 기준 OS" ;;
    warn)  warn "판정: 기준 OS 가 아니다. 경고하고 진행한다 (infra/portability.md)" ;;
    block) warn "판정: 설치 안 함" ;;
  esac
  local n; for n in "${OS_NOTES[@]}"; do warn "$n"; done
}
# 기준 OS 는 멈추고, 다른 OS 는 경고하고 다음 단계로 간다
soft_fail() { if [ "$OS_CLASS" = base ]; then die "$*"; fi; warn "$*"; SKIPPED+=("$*"); }
os_check_only() {
  log "apt 후보 (update 안 함. 지금 받아 둔 목록만 읽는다)"
  if ! command -v apt-get >/dev/null; then warn "apt 없음"
  elif ! ls "$E111_ROOT"/var/lib/apt/lists/*Packages* >/dev/null 2>&1; then warn "apt 목록이 비어 있다 → 후보 미확인. apt-get update 뒤 다시 본다"
  else
    local p none=()
    for p in "${APT_PKGS[@]}"; do has_candidate "$p" || none+=("$p"); done
    if [ ${#none[@]} -gt 0 ]; then warn "저장소에 없다: ${none[*]}"; else ok "패키지 ${#APT_PKGS[@]}개 모두 후보 있음"; fi
  fi
  case "$OS_CLASS" in base) exit 0 ;; warn) exit 2 ;; *) exit 1 ;; esac
}

CHECK=0
case "${1:-}" in
  "") ;;
  --check) CHECK=1 ;;
  *) die "모르는 옵션: $1 (--check 만 있다)" ;;
esac

# ---------- 0. 사전 확인 ----------
log "0/6 사전 확인"
os_detect
os_report
[ "$CHECK" -eq 0 ] || os_check_only
[ "$(id -u)" -ne 0 ] || die "root가 아닌 일반 사용자로 실행 (sudo는 내부에서 씀)"
[ "$OS_CLASS" != block ] || die "이 OS 에는 설치하지 않는다. 위 판정을 본다"
sudo -v
ok "user=$(id -un) host=$(hostname)"

# ---------- 1. apt ----------
log "1/6 apt 패키지 (추가 설치만, upgrade 없음)"
export DEBIAN_FRONTEND=noninteractive
MISSING=()
for p in "${APT_PKGS[@]}"; do
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "install ok installed" || MISSING+=("$p")
done
if [ ${#MISSING[@]} -gt 0 ]; then
  [ -n "${SKIP_APT_UPDATE:-}" ] || sudo apt-get update -qq
  INSTALL=(); NO_CANDIDATE=()
  for p in "${MISSING[@]}"; do
    if has_candidate "$p"; then INSTALL+=("$p"); else NO_CANDIDATE+=("$p"); fi
  done
  [ ${#NO_CANDIDATE[@]} -eq 0 ] || soft_fail "저장소에 없는 패키지: ${NO_CANDIDATE[*]}"
  if [ ${#INSTALL[@]} -gt 0 ]; then
    sudo apt-get install -y -qq --no-install-recommends "${INSTALL[@]}"
    changed "apt 설치: ${INSTALL[*]}  ← 버전 고정표(version-pin.md)에 추가할 것"
  fi
else
  ok "apt 패키지 모두 설치됨"
fi
# 버전 기록용 출력
dpkg-query -W -f='    ${Package} ${Version}\n' "${APT_PKGS[@]}" 2>/dev/null | sed 's/^/ /' || true

# ---------- 2. mosquitto ----------
log "2/6 mosquitto (설치 + e111.conf, 진행자만 기동)"
MQ_CONF=/etc/mosquitto/conf.d/e111.conf
# 값은 infra-spec §5.1 (상해 결정). max_keepalive 10 → mosquitto_pub/sub 는 -V 5 필요
MQ_WANT="# E111 — 모든 이미지에 넣고 진행자 역할일 때만 mosquitto 를 켠다 (ADR-0005). 값: mqtt-protocol.md §7
listener ${MQTT_PORT} 0.0.0.0
allow_anonymous true
persistence false
max_keepalive 10
log_dest syslog
connection_messages true
"
if write_if_diff "$MQ_CONF" "$MQ_WANT"; then changed "기록: $MQ_CONF"; else ok "설정 동일: $MQ_CONF"; fi
if [ "$E111_ROLE" = "moderator" ]; then
  sudo systemctl enable mosquitto >/dev/null 2>&1
  sudo systemctl restart mosquitto
  ok "진행자 역할: mosquitto 기동 ($(systemctl is-active mosquitto))"
  selftest="$(mktemp)"
  mosquitto_sub -V 5 -h 127.0.0.1 -p "$MQTT_PORT" -t 'e111/selftest' -C 1 -W 3 >"$selftest" 2>/dev/null &
  sub_pid=$!; sleep 0.5
  mosquitto_pub -V 5 -h 127.0.0.1 -p "$MQTT_PORT" -t 'e111/selftest' -m ok 2>/dev/null || true
  if wait "$sub_pid" && grep -q '^ok$' "$selftest"; then ok "로컬 pub/sub(MQTTv5) 자가진단 통과"; else warn "자가진단 실패 — sudo journalctl -u mosquitto"; fi
  rm -f "$selftest"
else
  if systemctl is-enabled mosquitto 2>/dev/null | grep -qE 'enabled'; then
    sudo systemctl disable --now mosquitto >/dev/null 2>&1 && changed "참여자 역할: mosquitto 비활성화"
  else
    ok "참여자 역할: mosquitto 설치만, 비활성 ($(systemctl is-active mosquitto 2>/dev/null || true))"
  fi
fi

# ---------- 3. persistent journal ----------
log "3/6 persistent journal (N-07-R6)"
JD_CONF=/etc/systemd/journald.conf.d/e111.conf
JD_WANT="# E111 — 재부팅 원인 추적용 (N-07-R6, WP-102)
[Journal]
Storage=persistent
SystemMaxUse=200M
"
jd_changed=0
if write_if_diff "$JD_CONF" "$JD_WANT"; then jd_changed=1; fi
if [ ! -d /var/log/journal ]; then sudo mkdir -p /var/log/journal; jd_changed=1; fi
if [ $jd_changed -eq 1 ]; then
  sudo systemd-tmpfiles --create --prefix /var/log/journal >/dev/null 2>&1 || true
  sudo systemctl restart systemd-journald
  changed "persistent journal 켬 (이전 부팅 로그는 다음 재부팅부터 남음)"
else
  ok "이미 persistent ($(journalctl --disk-usage 2>/dev/null | sed 's/Archived and active journals take up //'))"
fi

# ---------- 4. venv + 해시 고정 lock ----------
log "4/6 venv ($E111_VENV)"
mkdir -p "$(dirname "$E111_VENV")"
if [ ! -f "$E111_VENV/bin/activate" ]; then
  python3 -m venv --system-site-packages "$E111_VENV"
  changed "venv 생성 (--system-site-packages)"
else
  ok "venv 존재"
fi
if [ -f "$E111_LOCK" ]; then
  # piwheels 끔(PIP_CONFIG_FILE=/dev/null), 해시 검증 필수. 오프라인이면 E111_WHEELS 로 --no-index
  PIP_ARGS=(--require-hashes -r "$E111_LOCK")
  [ -n "$E111_WHEELS" ] && PIP_ARGS=(--no-index --find-links "$E111_WHEELS" "${PIP_ARGS[@]}")
  if PIP_CONFIG_FILE=/dev/null "$E111_VENV/bin/pip" install -q "${PIP_ARGS[@]}"; then
    ok "lock 설치 완료: $E111_LOCK$( [ -n "$E111_WHEELS" ] && echo " (오프라인 wheel: $E111_WHEELS)")"
  else
    soft_fail "lock 설치 실패: $E111_LOCK (python $OS_PY, $OS_ARCH)"
  fi
else
  warn "lock 없음 → pip 설치 건너뜀 (버전 비고정 설치 금지, N-08-R4). 위치: $E111_LOCK"
fi
ok "litert-lm: $("$E111_VENV/bin/litert-lm" --version 2>/dev/null | awk '{print $NF}' || echo '미설치')"

# ---------- 5. 단말 공통 설정 ----------
log "5/6 Wi-Fi 국가 / 절전 / 화면 꺼짐 / 화면 키보드"
if command -v raspi-config >/dev/null 2>&1; then
  cur="$(sudo raspi-config nonint get_wifi_country 2>/dev/null || true)"
  if [ -n "$WIFI_COUNTRY" ] && [ "$cur" != "$WIFI_COUNTRY" ]; then
    sudo raspi-config nonint do_wifi_country "$WIFI_COUNTRY" && changed "Wi-Fi 국가 $cur → $WIFI_COUNTRY"
  else ok "Wi-Fi 국가 $cur"; fi
  if [ "$(sudo raspi-config nonint get_blanking 2>/dev/null || echo ?)" != "1" ]; then
    sudo raspi-config nonint do_blanking 1 && changed "화면 자동 꺼짐 끔 (do_blanking 1)"
  else ok "화면 자동 꺼짐 이미 끔"; fi
  # D-60 squeekboard 끔 — 옵션 이름은 infra-spec §5.10 기준(S3). 실측(10/22 2호기): S3 적용 뒤 get_squeekboard = 2
  if [ "$(sudo raspi-config nonint get_squeekboard 2>/dev/null)" = "2" ]; then ok "squeekboard 이미 끔"
  elif sudo raspi-config nonint do_squeekboard S3 >/dev/null 2>&1; then changed "squeekboard 끔 (S3)"; else warn "do_squeekboard S3 실패 — raspi-config 메뉴에서 확인 (D-60)"; fi
else
  warn "raspi-config 없음 — 국가/화면 설정 건너뜀"
fi
# Wi-Fi 절전 끔 (세 대 같게: 1·2호기 끔, 3호기 켜짐 상태였음). wifi.powersave=2 = disabled
PS_CONF=/etc/NetworkManager/conf.d/e111-wifi-powersave.conf
PS_WANT="[connection]
wifi.powersave = 2
"
if write_if_diff "$PS_CONF" "$PS_WANT"; then
  sudo nmcli general reload conf >/dev/null 2>&1 || true
  changed "Wi-Fi 절전 끔 ($PS_CONF, 재접속 후 반영)"
else ok "Wi-Fi 절전 설정 동일"; fi

# ---------- 6. hostname (선택) ----------
log "6/6 hostname (D-11: 단말 번호 = 호스트 이름 = 라벨)"
if [ -n "$E111_HOSTNAME" ] && [ "$(hostname)" != "$E111_HOSTNAME" ]; then
  sudo hostnamectl set-hostname "$E111_HOSTNAME"
  sudo sed -i "s/^127\.0\.1\.1.*/127.0.1.1\t$E111_HOSTNAME/" /etc/hosts
  changed "hostname → $E111_HOSTNAME (재부팅 후 완전 반영)"
else ok "유지: $(hostname)"; fi

# ---------- 요약 ----------
log "요약"
printf '    role=%s  mosquitto=%s/%s  journal=%s  venv=%s\n' "$E111_ROLE" \
  "$(systemctl is-enabled mosquitto 2>/dev/null)" "$(systemctl is-active mosquitto 2>/dev/null)" \
  "$(grep -qs 'Storage=persistent' /etc/systemd/journald.conf.d/e111.conf && echo persistent || echo volatile)" "$E111_VENV"
printf '    throttled=%s  temp=%s\n' "$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)" "$(vcgencmd measure_temp 2>/dev/null | cut -d= -f2)"
if [ ${#CHANGES[@]} -gt 0 ]; then
  printf '    이번 실행에서 바뀐 것 (버전 고정표/단말 대장에 기록):\n'; printf '      - %s\n' "${CHANGES[@]}"
else
  printf '    바뀐 것 없음 (이미 명세 상태)\n'
fi
if [ ${#SKIPPED[@]} -gt 0 ]; then
  printf '    기준 OS 와 다른 것 (빠진 채로 끝났다):\n'; printf '      - %s\n' "${SKIPPED[@]}"
fi
printf '    다음: bash install_model.sh (모델 import) · WP-107 무선망 프로필 · WP-111 systemd 유닛\n'
