#!/usr/bin/env bash
# touch_map.sh — labwc 터치 매핑(rc.xml <touch … mapToOutput="HDMI-A-N"/>)을 화면이 꽂힌 HDMI 포트에 맞춘다 (S15P31E111-69)
#   mapToOutput 이 화면이 꽂힌 포트와 다르면 터치가 안 먹는다(11/05 실기기 시험 실패 항목, 11/09 4대 중 2대 어긋남).
#
#   1) /sys/class/drm/card*-HDMI-A-*/status 가 connected 인 포트를 찾는다
#   2) 하나면 rc.xml 의 <touch …> 줄 mapToOutput 을 그 포트로. 이미 같으면 아무것도 안 한다. 처음 바꿀 때 한 번만 rc.xml.bak-touch 로 백업
#   3) 바꿨으면 labwc 에 SIGHUP (= labwc --reconfigure: $LABWC_PID 에 SIGHUP, labwc(1)). $LABWC_PID 가 labwc 가 아니면 내 uid 의 labwc 프로세스
#   둘 다 연결 · 연결 없음 · rc.xml 없음 · <touch 줄 없음 · mapToOutput 없음 → 바꾸지 않고 한 줄 남긴다 (줄·속성을 새로 만들지 않는다)
#
# 사용: bash touch_map.sh [--check]      --check = 읽기만 (쓰기·SIGHUP 없음). sudo 없음. 어느 경우든 출력은 한 줄
#   kiosk.sh 가 wayland 소켓을 찾은 뒤 한 번 부른다(실패해도 키오스크는 뜬다). 노트북에서 손으로: e111 touch N|all [--check]
#   끝 코드 0 = 맞음(이미 같음·바꿈·--check 에서 바꿀 값 보임), 1 = 판단 못 해 그대로 둠, 2 = 인자 오류
# 시험용 환경변수: E111_DRM_DIR (기본 /sys/class/drm), E111_LABWC_RC (기본 ${XDG_CONFIG_HOME:-~/.config}/labwc/rc.xml)
set -u
DRM="${E111_DRM_DIR:-/sys/class/drm}"
RC="${E111_LABWC_RC:-${XDG_CONFIG_HOME:-$HOME/.config}/labwc/rc.xml}"
BAK="$RC.bak-touch"
CHECK=0
case "${1:-}" in
  "") ;; --check) CHECK=1 ;;
  -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "touch_map: 모르는 인자: $1 (--check 만)"; exit 2 ;;
esac
say() { printf 'touch_map: %s\n' "$*"; }

# 1. 연결된 HDMI 포트. 디렉터리 이름 card1-HDMI-A-2 → 출력 이름 HDMI-A-2 (wlroots 출력 이름과 같다)
ports=()
for f in "$DRM"/card*-HDMI-A-*/status; do
  [ -r "$f" ] || continue                       # 맞는 게 없으면 패턴 문자열 그대로 들어온다
  [ "$(cat "$f" 2>/dev/null)" = connected ] || continue
  d="${f%/status}"; d="${d##*/}"; ports+=("${d#card*-}")
done
case ${#ports[@]} in
  1) want="${ports[0]}" ;;
  0) say "연결된 HDMI 없음 ($DRM/card*-HDMI-A-*/status) → 그대로 둠"; exit 1 ;;
  *) say "HDMI 가 ${#ports[@]}개 연결(${ports[*]}) → 어느 쪽 화면인지 몰라 그대로 둠"; exit 1 ;;
esac
[[ "$want" =~ ^HDMI-A-[0-9]+$ ]] || { say "포트 이름이 낯섦: $want → 그대로 둠"; exit 1; }

# 2. rc.xml 의 <touch 줄. 한 줄짜리 <touch … mapToOutput="…"/> 만 고친다
[ -f "$RC" ] || { say "$RC 없음 → 그대로 둠"; exit 1; }
tl="$(grep -E '<touch([[:space:]/>]|$)' "$RC" 2>/dev/null)"
[ -n "$tl" ] || { say "$RC 에 <touch 줄 없음 → 만들지 않고 그대로 둠 (화면 $want)"; exit 1; }
cur="$(printf '%s\n' "$tl" | sed -nE 's/.*[[:space:]]mapToOutput="([^"]*)".*/\1/p' | sort -u | paste -sd, -)"
[ -n "$cur" ] || { say "<touch 줄에 mapToOutput 없음 → 넣지 않고 그대로 둠 (화면 $want)"; exit 1; }
[ "$cur" = "$want" ] && { say "이미 맞음: mapToOutput=$want"; exit 0; }
[ $CHECK -eq 1 ] && { say "바꿀 것: mapToOutput $cur → $want (--check, 안 씀)"; exit 0; }

[ -e "$BAK" ] || cp -p "$RC" "$BAK" || { say "백업 실패($BAK) → 그대로 둠"; exit 1; }
tmp="$(mktemp "$RC.XXXXXX" 2>/dev/null)" || { say "임시 파일 실패($RC.XXXXXX) → 그대로 둠"; exit 1; }
if ! { sed -E '/<touch[[:space:]]/ s/([[:space:]]mapToOutput=")[^"]*"/\1'"$want"'"/' "$RC" >"$tmp" \
       && chmod --reference="$RC" "$tmp" && mv -f "$tmp" "$RC"; }; then
  rm -f "$tmp"; say "쓰기 실패($RC) → 그대로 둠"; exit 1
fi

# 3. labwc 가 다시 읽게. 다른 프로세스에 SIGHUP 을 보내면 그 프로세스가 죽으므로 comm 이 labwc 인 것에만 보낸다
hup=""
if [ -n "${LABWC_PID:-}" ] && [ "$(cat "/proc/$LABWC_PID/comm" 2>/dev/null)" = labwc ] && kill -HUP "$LABWC_PID" 2>/dev/null; then
  hup="$LABWC_PID"
else
  for p in $(pgrep -u "$(id -u)" -x labwc 2>/dev/null); do kill -HUP "$p" 2>/dev/null && hup="${hup:+$hup,}$p"; done
fi
if [ -n "$hup" ]; then r="labwc 다시 읽음(SIGHUP pid $hup)"; else r="labwc 프로세스 없음 → 다음 labwc 시작 때 읽힘"; fi
say "mapToOutput $cur → $want (백업 $BAK), $r"
exit 0
