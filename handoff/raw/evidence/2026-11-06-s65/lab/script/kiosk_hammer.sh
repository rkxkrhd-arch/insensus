#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# kiosk.sh — e111-kiosk.service 의 ExecStart (S15P31E111-64)
#   1) labwc 의 wayland 소켓을 기다린다 (최대 60초. 없으면 exit 1 → systemd 가 1초 뒤 다시 부른다)
#   2) 백엔드 /healthz 를 잠깐 기다린다 (기본 20초). 응답하면 화면 앱 URL, 아니면 대기 화면(waiting.html)으로 연다.
#      대기 화면은 스스로 healthz 를 폴링하다가 응답이 오면 화면 앱으로 넘어간다.
#   3) exec chromium --kiosk  (프로필은 $XDG_RUNTIME_DIR 아래 tmpfs → 부팅마다 새 프로필, "복원하시겠습니까" 없음)
#
# 설정(선택, ~/.config/e111/kiosk.env):
#   E111_KIOSK_URL     화면 앱 주소. 기본 http://127.0.0.1:<backend.port>/   (backend.port 는 /etc/e111/common.json, 없으면 8000)
#   E111_KIOSK_WAIT_S  healthz 를 기다리는 초. 기본 20. 0 이면 바로 연다
#   E111_KIOSK_FLAGS   Chromium 에 더 넘길 플래그
# 손으로 시험: WAYLAND_DISPLAY=wayland-0 bash kiosk.sh   (labwc 세션 안 터미널에서)
set -u
RUNTIME="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
SOCK="$RUNTIME/${WAYLAND_DISPLAY:-wayland-0}"
COMMON="${E111_COMMON:-/etc/e111/common.json}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }

cfg() {  # cfg 묶음 키 기본값 — common.json 에서 읽는다. 파일·키 없으면 기본값
  python3 - "$COMMON" "$1" "$2" "$3" <<'PY' 2>/dev/null || printf '%s\n' "$3"
import json, sys
try:
    print(json.load(open(sys.argv[1]))[sys.argv[2]][sys.argv[3]])
except Exception:
    print(sys.argv[4])
PY
}
PORT="$(cfg backend port 8000)"
HPATH="$(cfg backend healthz /healthz)"
URL="${E111_KIOSK_URL:-http://127.0.0.1:$PORT/}"
HEALTH="${E111_KIOSK_HEALTH:-http://127.0.0.1:$PORT$HPATH}"
WAIT="${E111_KIOSK_WAIT_S:-20}"
WAITING="file://$HERE/../kiosk/waiting.html?id=$(hostname)&url=$(printf '%s' "$URL" | sed 's/&/%26/g')&health=$(printf '%s' "$HEALTH" | sed 's/&/%26/g')"

command -v chromium >/dev/null || { log "chromium 없음 (apt:chromium, version-pins.txt)"; exit 1; }

# 1. wayland 소켓
for _ in $(seq 1 60); do [ -S "$SOCK" ] && break; sleep 1; done
[ -S "$SOCK" ] || { log "wayland 소켓 없음: $SOCK (labwc 가 안 떴나?)"; exit 1; }

# 2. healthz 잠깐
START="$WAITING"
if [ "$WAIT" -gt 0 ] 2>/dev/null; then
  for _ in $(seq 1 "$WAIT"); do
    if curl -fsS -m 2 "$HEALTH" >/dev/null 2>&1; then START="$URL"; break; fi
    sleep 1
  done
fi
log "화면: $START (healthz=$HEALTH, 소켓=$SOCK)"

# 3. Chromium. rpi-chromium-mods(/etc/chromium.d) 의 기본 플래그는 chromium 래퍼가 알아서 붙인다
# shellcheck disable=SC2086
exec chromium --kiosk --ozone-platform=wayland \
  --noerrdialogs --disable-infobars --no-first-run --disable-session-crashed-bubble --disable-features=TranslateUI \
  --check-for-update-interval=31536000 --overscroll-history-navigation=0 --touch-events=enabled \
  --autoplay-policy=no-user-gesture-required --password-store=basic \
  --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost" --user-data-dir="$RUNTIME/e111-kiosk" ${E111_KIOSK_FLAGS:-} "$START"
