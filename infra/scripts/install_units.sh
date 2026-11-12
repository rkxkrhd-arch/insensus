#!/usr/bin/env bash
# install_units.sh — 단말 사용자 systemd 유닛 설치·상태·제거 (S15P31E111-64, WP-111). sudo 없음. idempotent.
#
# 단말에서 (보통 ~/e111 에 배포된 뒤. 노트북에서는  e111 units N [...]):
#   bash install_units.sh             # infra/systemd/*.service → ~/.config/systemd/user/, enable, 지금 시작, linger
#   bash install_units.sh --no-kiosk  # 백엔드만 (화면 없는 단말·개발 중)
#   bash install_units.sh --status    # 유닛 상태·linger·화면 꺼짐·squeekboard 한눈에
#   bash install_units.sh --remove    # disable --now + 유닛 파일 삭제 (운용 이미지에서 빼는 게 아니라 되돌리기)
#   bash install_units.sh --check     # 백엔드 전제만 본다 (venv·의존성·핀 공장 LGPIOFactory). 모자라면 exit 1. deploy.sh 검증이 부른다 (-233)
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
for a in "$@"; do case "$a" in --status) MODE=status ;; --remove) MODE=remove ;; --check) MODE=check ;; --no-kiosk) KIOSK=0 ;; -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; *) echo "unknown: $a"; exit 2 ;; esac; done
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

# 백엔드 전제. 모자라면 1 을 돌려준다 (설치는 경고만 하고 계속 간다, --check 와 deploy.sh 검증은 이 값으로 끝난다).
# 핀 공장까지 본다 (-233): gpiozero 는 lgpio 없이도 import 되고, 백엔드는 핀을 못 열어도 예외 없이 돈다.
# 그래서 import 만 보면 버튼·다이얼·LED 가 다 빠진 venv 도 통과한다 (11/11 ssafy-03, 10/30 1호기 !61).
# lgpio 는 PyPI 에 cp313 aarch64 휠이 없어 lock 에 못 넣는다. apt 의 python3-lgpio 를 venv 가 보게 한다(--system-site-packages,
# setup_base.sh 4/6 과 같다). 판은 infra/version-pins.txt 의 apt 고정이 묶는다.
# 핀 공장 고르기는 백엔드와 같다 — gpio_in·gpio_led 가 pin_factory=None 으로 gpiozero 기본 순서를 쓴다.
# 공장 생성자는 gpiochip_open 만 부르고, 핀은 LGPIOPin 을 만들 때 잡는다 (gpiozero 2.0.1.post3 pins/lgpio.py).
# 그래서 이 점검은 핀을 안 잡는다 — 유닛이 핀을 쥐고 도는 중에도 돌린다 (11/11 ssafy-03: 점검 전후 일곱 핀 consumer "lg" 그대로).
# ⚠️ 대신 lgpio 는 import 만 해도 알림 파이프 .lgd-nfy0 를 LG_WD(없으면 작업 폴더)에서 지우고 새로 만든다
#    (파이의 lgpio.py 562행 _callback_thread(), liblgpio "%s/.lgd-nfy%d"). 유닛의 작업 폴더 ~/e111/backend 에서 돌리면
#    도는 유닛의 파이프 이름이 지워진다 — 11/11 에 그렇게 짰다가 유닛의 fd 가 「.lgd-nfy0 (deleted)」를 가리켰다.
#    그래서 핀 공장은 빈 임시 폴더에서 LG_WD 도 그 폴더로 주고 보고, 끝나면 지운다
# ⚠️ venv 가 apt 패키지를 보게 되면서 생기는 것 셋 (-233 리뷰, 11/11 ssafy-03 실측)
#    · pip --require-hashes 는 apt 에 같은 판이 있으면 「이미 있다」로 넘어가고 해시를 안 본다 (colorzero 2.0 에 가짜 해시를 줘도
#      rc=0). 그래서 lock 설치에 --force-reinstall 을 붙여 lock 의 것을 전부 venv 안에, 해시를 보고 깐다. apt 쪽은 「outside
#      environment」라 안 지운다. --ignore-installed 는 venv 의 옛 판 위에 덮어 써서 dist-info 가 둘 남았다 (colorzero 1.1 → 2.0)
#    · venv 에 없는 것은 apt 판이 조용히 채운다 (apt gpiozero 는 2.0.1, lock 은 2.0.1.post3). 그래서 직접 의존성 넷이
#      venv 안에서 오는지까지 본다 — import 만 보면 lock 밖 판으로 도는 venv 도 통과한다. lock 전체를 대조하지는 않는다
#    · 사용자 site(~/.local/lib/python3.13/site-packages)도 켜지지만 순서가 venv 다음이라 venv 의 판을 못 가린다 (3.13 실측)
# 핀 공장 확인은 부른 셸에서 돈다 — 유닛 환경(backend.env · systemd 사용자 환경)을 그대로 만들지는 않는다. 맞추는 것은
# GPIOZERO_PIN_FACTORY 하나다: 부른 셸의 값은 빼고, 유닛이 받을 값(unit_pin_factory)이 있으면 그것으로 돌린다
VENV="${E111_BACKEND_VENV:-$HOME/e111/venv-backend}"   # 유닛 ExecStart(e111-backend.service)와 같은 자리. 바꾸는 것은 시험·기기 확인 전용, 절대 경로로 (cd 뒤에 쓴다)
PINCHECK_TIMEOUT="${E111_PINCHECK_TIMEOUT:-20}"         # 초. 공장 확인이 멈추면 deploy.sh 검증도 같이 멈춘다. 바꾸는 것은 시험 전용
LOCK_INSTALL="PIP_CONFIG_FILE=/dev/null $VENV/bin/python -m pip install --require-hashes --force-reinstall -r ~/e111/backend/requirements.lock.txt"
# 직접 의존성 넷(backend/requirements.txt). 없으면 import 오류의 마지막 줄이, venv 밖이면 그 이름이 stderr 로 나온다
FROM_VENV='import os, sys
import aiohttp, gpiozero, paho.mqtt, sounddevice
venv = os.path.realpath(sys.argv[1]) + os.sep
outside = [m.__name__ for m in (aiohttp, gpiozero, paho.mqtt, sounddevice) if not os.path.realpath(m.__file__).startswith(venv)]
if outside:
    sys.exit("venv 밖에서 온다: " + " ".join(outside))'
# 유닛이 받을 GPIOZERO_PIN_FACTORY. 유닛의 EnvironmentFile(backend.env)이 systemd 사용자 환경보다 앞선다. 따옴표 한 겹은 벗긴다
# ⚠️ 빈 값(GPIOZERO_PIN_FACTORY=)은 「없음」으로 본다. systemd 는 빈 문자열로 넣어 사용자 환경 값을 덮는데, 그렇게 쓰는 단말이 없어 맞추지 않았다
unit_pin_factory() {
  local v
  v="$(sed -n -E '/^[[:space:]]*(export[[:space:]]+)?GPIOZERO_PIN_FACTORY=/{s///;s/[[:space:]]+$//;p}' "$HOME/.config/e111/backend.env" 2>/dev/null | tail -1)"
  [ -n "$v" ] || v="$(systemctl --user show-environment 2>/dev/null | sed -n 's/^GPIOZERO_PIN_FACTORY=//p' | tail -1)"
  v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  printf '%s' "$v"
}
backend_check() {
  local py="$VENV/bin/python" deps_err pf out factory wd rc reason penv
  if [ ! -x "$py" ]; then warn "venv 없음: $py → python3 -m venv --system-site-packages $VENV && $LOCK_INSTALL"; return 1; fi
  if [ ! -d "$HOME/e111/backend" ]; then warn "$HOME/e111/backend 없음 → 노트북에서 e111 deploy N"; return 1; fi
  if ! deps_err="$(cd "$HOME/e111/backend" && "$py" -c "$FROM_VENV" "$VENV" 2>&1)"; then
    warn "venv 에 backend 의존성 부족 (aiohttp·gpiozero·paho·sounddevice 가 없거나 venv 밖 판이 보인다) → $LOCK_INSTALL  (libportaudio2 는 apt, setup_base.sh)"
    [ -n "$deps_err" ] && warn "  $(printf '%s\n' "$deps_err" | tail -1)"
    return 1
  fi
  pf="$(unit_pin_factory)"
  penv=(-u GPIOZERO_PIN_FACTORY); [ -n "$pf" ] && penv+=("GPIOZERO_PIN_FACTORY=$pf")
  wd="$(mktemp -d "${TMPDIR:-/tmp}/e111-pincheck.XXXXXX")" || { warn "임시 폴더를 못 만들어 핀 공장을 못 본다"; return 1; }
  out="$(cd "$wd" && LG_WD="$wd" timeout -k 5 "$PINCHECK_TIMEOUT" env "${penv[@]}" "$py" -c 'from gpiozero import Device; Device.ensure_pin_factory(); print(type(Device.pin_factory).__name__)' 2>"$wd/stderr")"; rc=$?
  factory="${out##*$'\n'}"   # 마지막 줄. import 중에 stdout 에 다른 것이 찍혀도 공장 이름만 본다
  reason="$(grep -o 'Falling back from lgpio: .*' "$wd/stderr" 2>/dev/null | tail -1)"
  rm -rf "$wd"
  if [ "$rc" -eq 124 ]; then warn "핀 공장 확인이 ${PINCHECK_TIMEOUT}초 안에 안 끝났다 → 백엔드도 핀을 못 열 수 있다. 빈 폴더에서 $py 로 Device.ensure_pin_factory() 를 직접 돌려 본다"; return 1; fi
  if [ "$factory" = LGPIOFactory ]; then ok "venv-backend: aiohttp·gpiozero·paho·sounddevice 있음, 핀 공장 LGPIOFactory${pf:+ (GPIOZERO_PIN_FACTORY=$pf)}"; return 0; fi
  # 그 밖의 0 아닌 끝 코드는 그대로 보인다 — 137 은 -k 의 KILL 일 수도, OOM 일 수도 있어 시간 초과로 단정하지 않는다
  warn "핀 공장이 LGPIOFactory 가 아니다 (${factory:-못 찾음}$([ "$rc" -ne 0 ] && printf ', 끝 코드 %s' "$rc")) → 백엔드가 버튼·다이얼·LED 없이 뜬다"
  [ -n "$reason" ] && warn "  $reason"
  if [ -n "$pf" ]; then
    warn "  유닛은 GPIOZERO_PIN_FACTORY=$pf 로 고른다 (~/.config/e111/backend.env 또는 systemctl --user show-environment) → 단말에서는 그 값을 지운다"
    return 1
  fi
  if grep -Eiq '^[[:space:]]*include-system-site-packages[[:space:]]*=[[:space:]]*true[[:space:]]*$' "$VENV/pyvenv.cfg" 2>/dev/null; then
    case "$reason" in
      ""|*"No module named 'lgpio'"*) warn "  venv 는 apt 패키지를 본다. apt 의 lgpio 가 없거나 파이 5 가 아니다 → sudo apt install python3-lgpio (setup_base.sh 1/6)" ;;
      *) warn "  lgpio 는 보이는데 공장을 못 만든다 — 위 줄이 이유다 (/dev/gpiochip* 권한 · gpio 그룹 등)" ;;
    esac
  else
    warn "  venv 가 apt 패키지(python3-lgpio)를 못 본다 (pyvenv.cfg 의 include-system-site-packages 가 true 가 아님). 둘 중 하나 뒤 systemctl --user restart e111-backend"
    warn "    플래그만  sed -i 's/^include-system-site-packages *=.*/include-system-site-packages = true/' $VENV/pyvenv.cfg && $LOCK_INSTALL"
    warn "    새로      mv $VENV $VENV.old && python3 -m venv --system-site-packages $VENV && $LOCK_INSTALL"
  fi
  return 1
}

case $MODE in
status) status; exit 0 ;;
check) echo "== 백엔드 전제"; backend_check; exit $? ;;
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
backend_check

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
