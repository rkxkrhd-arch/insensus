#!/usr/bin/env bash
# install_units.sh — 단말 사용자 systemd 유닛 설치·상태·제거 (S15P31E111-64, WP-111). sudo 없음. idempotent.
#
# 단말에서 (보통 ~/e111 에 배포된 뒤. 노트북에서는  e111 units N [...]):
#   bash install_units.sh             # infra/systemd/*.service → ~/.config/systemd/user/, enable, 지금 시작, linger
#   bash install_units.sh --no-kiosk  # 백엔드만 (화면 없는 단말·개발 중)
#   bash install_units.sh --status    # 유닛 상태·linger·화면 꺼짐·squeekboard 한눈에
#   bash install_units.sh --remove    # disable --now + 유닛 파일 삭제 (운용 이미지에서 빼는 게 아니라 되돌리기)
#
# 부팅 순서(목표): mosquitto(시스템, 진행자만 enable — e111 role) → e111-backend(사용자, default.target)
#                 → labwc(LightDM 자동 로그인) → e111-kiosk(사용자, wayland 소켓 기다렸다가 Chromium)
# linger: 그래픽 자동 로그인 단말에서는 어차피 사용자 매니저가 부팅 때 뜨지만, 화면 없는 단말·로그인 전에도 뜨게 켜 둔다.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="${E111_UNITS_SRC:-$HERE/../systemd}"
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNITS=(e111-backend.service e111-kiosk.service)
MODE=install; KIOSK=1
for a in "$@"; do case "$a" in --status) MODE=status ;; --remove) MODE=remove ;; --no-kiosk) KIOSK=0 ;; -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; *) echo "unknown: $a"; exit 2 ;; esac; done
[ $KIOSK -eq 1 ] || UNITS=(e111-backend.service)

ok()      { printf '  \033[32m✔\033[0m %s\n' "$*"; }
changed() { printf '  \033[33m↻\033[0m %s\n' "$*"; CHANGED=$((CHANGED+1)); }
warn()    { printf '  \033[31m!\033[0m %s\n' "$*"; }
CHANGED=0
sc() { systemctl --user "$@"; }

status() {
  echo "== 유닛 (사용자)"
  for u in e111-backend.service e111-kiosk.service; do
    if [ -f "$DEST/$u" ]; then
      printf '  %-22s enabled=%-8s active=%-10s %s\n' "$u" "$(sc is-enabled "$u" 2>/dev/null)" "$(sc is-active "$u" 2>/dev/null)" "$(sc show "$u" -p NRestarts --value 2>/dev/null | sed 's/^/재시작 /')"
    else printf '  %-22s (미설치)\n' "$u"; fi
  done
  echo "== 브로커 (시스템, 진행자만 enable)"
  printf '  mosquitto.service      enabled=%-8s active=%s\n' "$(systemctl is-enabled mosquitto 2>/dev/null)" "$(systemctl is-active mosquitto 2>/dev/null)"
  echo "== 세션·화면"
  printf '  linger=%s  세션=%s  wayland=%s\n' "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null)" "${DESKTOP_SESSION:-$(sc show-environment 2>/dev/null | sed -n 's/^DESKTOP_SESSION=//p')}" \
    "$([ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/wayland-0" ] && echo 소켓있음 || echo 소켓없음)"
  if command -v raspi-config >/dev/null; then
    b="$(raspi-config nonint get_blanking 2>/dev/null)"; s="$(raspi-config nonint get_squeekboard 2>/dev/null)"
    printf '  화면 자동 꺼짐: %s   squeekboard: %s   (setup_base.sh 5/6 이 맞춘다, T-UI-09)\n' "$([ "$b" = 1 ] && echo "끔(1)" || echo "켜짐?($b) → sudo raspi-config nonint do_blanking 1")" "$([ "$s" = 2 ] && echo "끔(2)" || echo "켜짐?($s) → sudo raspi-config nonint do_squeekboard S3")"
  fi
  printf '  squeekboard 프로세스: %s   chromium: %s\n' "$(pgrep -x squeekboard >/dev/null && echo 떠있음 || echo 없음)" "$(pgrep -f 'chromium.*--kiosk' >/dev/null && echo 키오스크실행중 || echo 없음)"
  echo "== 설정 파일"
  for f in "$HOME/.config/e111/device.json" /etc/e111/common.json "$HOME/.config/e111/backend.env" "$HOME/.config/e111/kiosk.env" "$HOME/.config/e111/kiosk.off"; do
    [ -e "$f" ] && echo "  있음 $f" || echo "  없음 $f"
  done
  echo "  로그: journalctl --user -u e111-backend -f  /  -u e111-kiosk"
}

case $MODE in
status) status; exit 0 ;;
remove)
  for u in e111-backend.service e111-kiosk.service; do
    if [ -f "$DEST/$u" ]; then sc disable --now "$u" >/dev/null 2>&1; rm -f "$DEST/$u"; changed "제거 $u"; else ok "$u 없음"; fi
  done
  sc daemon-reload; echo "linger 는 그대로 둠 (끄려면 loginctl disable-linger $USER)"; exit 0 ;;
esac

# ---- install ----
echo "== 유닛 파일 → $DEST"
[ -d "$SRC" ] || { warn "유닛 원본 폴더 없음: $SRC"; exit 1; }
mkdir -p "$DEST"
for u in "${UNITS[@]}"; do
  [ -f "$SRC/$u" ] || { warn "없음: $SRC/$u"; exit 1; }
  if [ -f "$DEST/$u" ] && cmp -s "$SRC/$u" "$DEST/$u"; then ok "$u 동일"; else cp "$SRC/$u" "$DEST/$u"; changed "$u 복사"; fi
done
[ -x "$HERE/kiosk.sh" ] || { chmod +x "$HERE/kiosk.sh" && changed "실행 권한 kiosk.sh"; }
sc daemon-reload || { warn "systemctl --user 가 안 됨 (SSH 로 들어왔으면 XDG_RUNTIME_DIR=/run/user/$(id -u) 확인, 또는 linger)"; exit 1; }

echo "== enable"
for u in "${UNITS[@]}"; do
  if [ "$(sc is-enabled "$u" 2>/dev/null)" = enabled ]; then ok "$u enabled"; else sc enable "$u" >/dev/null 2>&1 && changed "$u enable" || warn "$u enable 실패"; fi
done
if [ $KIOSK -eq 0 ] && [ -f "$DEST/e111-kiosk.service" ]; then sc disable --now e111-kiosk.service >/dev/null 2>&1; changed "e111-kiosk disable (--no-kiosk)"; fi

echo "== linger"
if [ "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null)" = yes ]; then ok "linger 켜짐"
elif loginctl enable-linger "$USER" 2>/dev/null; then changed "linger 켬 (로그인 없이도 사용자 유닛이 뜬다)"
else warn "linger 못 켬 (polkit) → sudo loginctl enable-linger $USER"; fi

echo "== 백엔드 전제"
PY="$HOME/e111/venv-backend/bin/python"
if [ ! -x "$PY" ]; then warn "venv 없음: $PY → python3 -m venv ~/e111/venv-backend && ~/e111/venv-backend/bin/pip install --require-hashes -r ~/e111/backend/requirements.lock.txt"
elif [ ! -d "$HOME/e111/backend" ]; then warn "$HOME/e111/backend 없음 → 노트북에서 e111 deploy N"
elif ! (cd "$HOME/e111/backend" && "$PY" -c "import paho.mqtt, sounddevice, gpiozero" 2>/dev/null); then
  warn "venv 에 backend 의존성 부족 → PIP_CONFIG_FILE=/dev/null $PY -m pip install --require-hashes -r ~/e111/backend/requirements.lock.txt  (libportaudio2 는 apt, setup_base.sh)"
else ok "venv-backend: paho·sounddevice·gpiozero 있음"; fi

echo "== 시작"
if [ -f "$HOME/.config/e111/device.json" ]; then
  if [ "$(sc is-active e111-backend.service 2>/dev/null)" = active ]; then ok "e111-backend 이미 실행 중 (코드가 바뀌었으면 deploy.sh 가 재시작한다)"
  else sc start e111-backend.service && changed "e111-backend 시작" || warn "e111-backend 시작 실패 → journalctl --user -u e111-backend -n 30"; fi
else
  warn "$HOME/.config/e111/device.json 없음 → 백엔드는 '단말 번호 없음' 으로 못 뜬다. 먼저  e111 role N moderator|participant  (노트북) 또는 첫 부팅 oneshot(-68). enable 은 해 둠"
fi
if [ $KIOSK -eq 1 ]; then
  if [ -e "$HOME/.config/e111/kiosk.off" ]; then ok "kiosk.off 있음 → 키오스크는 안 띄움 (지우고 systemctl --user start e111-kiosk)"
  elif [ "$(sc is-active e111-kiosk.service 2>/dev/null)" = active ]; then ok "e111-kiosk 이미 실행 중"
  else sc start e111-kiosk.service && changed "e111-kiosk 시작 (wayland 소켓을 최대 60초 기다린다)" || warn "e111-kiosk 시작 실패 → journalctl --user -u e111-kiosk -n 30"; fi
fi
echo; status
echo; echo "바뀐 것 ${CHANGED}건. 재부팅 시험: sudo reboot → 사람 손 없이 백엔드·화면 앱이 뜨는지 (infra/systemd/README.md 검증 절차)"
