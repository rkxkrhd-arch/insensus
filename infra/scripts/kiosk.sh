#!/usr/bin/env bash
# kiosk.sh — e111-kiosk.service 의 ExecStart (S15P31E111-64)
#   1) labwc 의 wayland 소켓을 기다린다 (최대 60초. 없으면 exit 1 → systemd 가 1초 뒤 다시 부른다)
#      소켓이 있으면 touch_map.sh 로 터치 매핑을 꽂힌 HDMI 포트에 맞춘다 (-69, 실패해도 계속)
#   2) 백엔드 /healthz 를 잠깐 기다린다 (기본 20초). 응답하면 화면 앱 URL, 아니면 대기 화면(waiting.html)으로 연다.
#      대기 화면은 스스로 healthz 를 폴링하다가 응답이 오면 화면 앱으로 넘어간다.
#   3) exec chromium --kiosk  (프로필은 $XDG_RUNTIME_DIR 아래 tmpfs → 부팅마다 새 프로필, "복원하시겠습니까" 없음)
#      화면 앱 주소 밖의 이름은 풀지 않는다(--host-resolver-rules, N-01-R1). 왜 이 규칙인지는 infra/offline-lockdown.md §3
#
# 설정(선택, ~/.config/e111/kiosk.env):
#   E111_KIOSK_URL     화면 앱 주소. 기본 http://127.0.0.1:<backend.port>/   (backend.port 는 /etc/e111/common.json, 없으면 8000)
#   E111_KIOSK_WAIT_S  healthz 를 기다리는 초. 기본 20. 0 이면 바로 연다
#   E111_KIOSK_FLAGS   Chromium 에 더 넘길 플래그. 뒤에 오므로 같은 스위치면 이 값이 이긴다
#                      화면 앱의 외부 참조를 찾을 때: E111_KIOSK_FLAGS=--host-resolver-rules=  (규칙을 비운다, offline-lockdown.md §4)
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

# 1'. 터치 매핑을 화면이 꽂힌 HDMI 포트에 맞춘다(labwc rc.xml, -69). labwc 가 뜬 뒤라 SIGHUP 을 받을 수 있다. 실패해도 계속
bash "$HERE/touch_map.sh" || true

# 2. healthz 잠깐
START="$WAITING"
if [ "$WAIT" -gt 0 ] 2>/dev/null; then
  for _ in $(seq 1 "$WAIT"); do
    if curl -fsS -m 2 "$HEALTH" >/dev/null 2>&1; then START="$URL"; break; fi
    sleep 1
  done
fi
log "화면: $START (healthz=$HEALTH, 소켓=$SOCK)"

# 3. Chromium. /etc/chromium.d 의 기본 플래그는 chromium 래퍼가 알아서 붙인다
#    래퍼는 --enable-remote-extensions 가 없을 때만 백그라운드 통신을 끄는데, /etc/chromium.d/extensions 와 rpi-chromium-mods 가 그 플래그를 넣는다
#    --disable-* 만으로는 외부 이름 조회가 0 이 안 된다. 그래서 화면 앱 주소 밖의 이름을 아예 풀지 않는다 (쌍따옴표 안 공백까지 인자 하나다)
#    번역 제안 창을 끄는 기능 이름은 지금 Chromium 에서 Translate 다. TranslateUI 는 옛 이름이라 같이 둔다 (-235)
APP_HOST="$(printf '%s' "$URL" | sed -E 's#^[a-z]+://(\[[^]]*\]|[^/:]*).*#\1#')"
NO_OUTSIDE="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"
case "$APP_HOST" in 127.0.0.1|localhost|"") ;; *) NO_OUTSIDE="$NO_OUTSIDE, EXCLUDE $APP_HOST" ;; esac
# 번역 창: 기능 이름이 Chromium 판에 따라 다르다. 단말의 154~155 는 Translate, 옛 판은 TranslateUI 라 둘 다 적는다
#   (S15P31E111-235 — TranslateUI 만 있을 때 화면 오른쪽 위에 「번역할까요?」 가 떴다). 페이지도 번역을 거절한다 (frontend/index.html)
# shellcheck disable=SC2086
exec chromium --kiosk --ozone-platform=wayland \
  --noerrdialogs --disable-infobars --no-first-run --disable-session-crashed-bubble --disable-features=Translate,TranslateUI \
  --check-for-update-interval=31536000 --overscroll-history-navigation=0 --touch-events=enabled \
  --autoplay-policy=no-user-gesture-required --password-store=basic \
  --disable-background-networking --disable-component-update --disable-extensions \
  --host-resolver-rules="$NO_OUTSIDE" \
  --user-data-dir="$RUNTIME/e111-kiosk" ${E111_KIOSK_FLAGS:-} "$START"
