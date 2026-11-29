#!/usr/bin/env bash
# version_check.sh — 버전 고정표 대조 (N-08-R10, WP-104). 읽기 전용.
# 사용: bash version_check.sh [pins.txt]      고정표와 다른 항목만 표로 출력. 다르면 exit 1
#       bash version_check.sh --dump          현재 값을 pins 형식으로 출력(고정표 갱신용)
# pins.txt 형식 (한 줄 하나, # 주석):
#   os=Debian GNU/Linux 13 (trixie)      kernel=6.18.50+rpt-rpi-2712      python=3.13.5
#   bootloader=2026-05-11                apt:mosquitto=2.0.21-1+deb13u1   pip:litert-lm=0.13.1
#   sha256:/home/*/.litert-lm/models/gemma4-e2b/model.litertlm=181938...   (pip:* 는 E111_VENV 기준)
set -u
VENV="${E111_VENV:-$HOME/e111/gemma-translator/venv}"
PINS="${1:-$(dirname "$0")/../version-pins.txt}"

cur() {  # cur <kind> <name>  → 현재 값
  case "$1" in
    os)     . /etc/os-release; echo "$PRETTY_NAME" ;;
    kernel) uname -r ;;
    python) python3 --version | cut -d' ' -f2 ;;
    bootloader) vcgencmd bootloader_version 2>/dev/null | head -1 | awk '{print $1}' ;;   # YYYY/MM/DD → 아래서 - 로 통일
    apt)    dpkg-query -W -f='${Version}' "$2" 2>/dev/null || echo "(없음)" ;;
    pip)    "$VENV/bin/pip" show "$2" 2>/dev/null | awk '/^Version:/{print $2}' | grep . || echo "(없음)" ;;
    sha256) f="$(ls $2 2>/dev/null | head -1)"; [ -n "$f" ] && sha256sum "$f" | cut -c1-64 || echo "(없음)" ;;
    *)      echo "?" ;;
  esac
}

if [ "${1:-}" = "--dump" ]; then
  echo "# $(hostname) $(date +%F)"
  echo "os=$(cur os)"; echo "kernel=$(cur kernel)"; echo "python=$(cur python)"
  echo "bootloader=$(cur bootloader | tr / -)"
  for p in mosquitto mosquitto-clients network-manager dnsmasq-base chromium labwc pipewire wireplumber python3-gpiozero python3-lgpio libportaudio2 stress-ng rsync; do
    echo "apt:$p=$(cur apt "$p")"
  done
  for p in litert-lm litert-lm-api moonshine-voice paho-mqtt numpy sounddevice; do echo "pip:$p=$(cur pip "$p")"; done
  echo "sha256:$HOME/.litert-lm/models/gemma4-e2b/model.litertlm=$(cur sha256 "$HOME/.litert-lm/models/gemma4-e2b/model.litertlm")"
  exit 0
fi

[ -f "$PINS" ] || { echo "고정표 파일 없음: $PINS"; exit 2; }
printf '# 버전 대조 — %s (%s) vs %s\n\n' "$(hostname)" "$(date +%F)" "$(basename "$PINS")"
printf '| 항목 | 고정표 | 현재 | 결과 |\n|---|---|---|---|\n'
diff=0; total=0
while IFS= read -r line; do
  line="${line%%#*}"; line="$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"; [ -z "$line" ] && continue
  key="${line%%=*}"; want="${line#*=}"
  kind="${key%%:*}"; name="${key#*:}"; [ "$kind" = "$key" ] && name=""
  got="$(cur "$kind" "$name")"
  [ "$kind" = "bootloader" ] && got="$(echo "$got" | tr / -)"
  total=$((total+1))
  if [ "$got" = "$want" ]; then res="OK"; else res="**다름**"; diff=$((diff+1)); fi
  [ "$res" = "OK" ] && [ "${SHOW_ALL:-0}" != "1" ] && continue
  printf '| %s | %s | %s | %s |\n' "$key" "$want" "$got" "$res"
done <"$PINS"
printf '\n%d개 중 %d개 다름 (전부 보려면 SHOW_ALL=1)\n' "$total" "$diff"
[ "$diff" -eq 0 ]
