#!/usr/bin/env bash
# pi_check.sh — 단말 1대 상태 점검 (읽기 전용, 아무것도 변경하지 않음)
# 단독 실행:  bash pi_check.sh            → key=value 출력
#            bash pi_check.sh --pretty   → 사람이 읽기 좋은 형식
# 러너(check_devices.py)가 ssh로 이 파일을 전송해 실행하고 표로 합친다.
set -u
PRETTY=0; [ "${1:-}" = "--pretty" ] && PRETTY=1

kv() { # kv KEY VALUE
  local v; v="$(printf '%s' "$2" | tr '\n' ' ' | sed 's/|/\\|/g')"
  if [ $PRETTY -eq 1 ]; then printf '%-18s %s\n' "$1" "$v"; else printf '%s=%s\n' "$1" "$v"; fi
}
has() { command -v "$1" >/dev/null 2>&1; }
pkg() { dpkg-query -W -f='${Version}' "$1" 2>/dev/null || echo "-"; }
svc() { systemctl is-active "$1" 2>/dev/null || echo "-"; }
ver_or_dash() { if has "$1"; then "$@" 2>&1 | head -1; else echo "-"; fi; }

kv host        "$(hostname)"
kv user        "$(id -un)"
kv model       "$(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo '-')"
kv os          "$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:--}")"
kv kernel      "$(uname -r)"
kv arch        "$(uname -m)"
kv uptime      "$(uptime -p 2>/dev/null | sed 's/^up //')"
kv mem_total   "$(awk '/MemTotal/{printf "%.1fG",$2/1048576}' /proc/meminfo)"
kv mem_avail   "$(awk '/MemAvailable/{printf "%.1fG",$2/1048576}' /proc/meminfo)"
kv swap_total  "$(awk '/SwapTotal/{printf "%.1fG",$2/1048576}' /proc/meminfo)"
kv disk_root   "$(df -h / | awk 'NR==2{print $2" total / "$4" free ("$5" used)"}')"
kv temp        "$(ver_or_dash vcgencmd measure_temp | sed 's/temp=//')"
# get_throttled 비트: 0 undervolt now, 1 freq capped now, 2 throttled now, 3 soft temp limit now
#                     16 undervolt occurred, 17 freq cap occurred, 18 throttle occurred, 19 soft temp occurred
thr="$(ver_or_dash vcgencmd get_throttled | sed 's/throttled=//')"
decode=""
if [[ "$thr" =~ ^0x[0-9a-fA-F]+$ ]]; then
  n=$((thr))
  [ $((n & 0x1)) -ne 0 ]     && decode+="UNDERVOLT-NOW "
  [ $((n & 0x2)) -ne 0 ]     && decode+="FREQCAP-NOW "
  [ $((n & 0x4)) -ne 0 ]     && decode+="THROTTLED-NOW "
  [ $((n & 0x8)) -ne 0 ]     && decode+="SOFTTEMP-NOW "
  [ $((n & 0x10000)) -ne 0 ] && decode+="undervolt-occurred "
  [ $((n & 0x20000)) -ne 0 ] && decode+="freqcap-occurred "
  [ $((n & 0x40000)) -ne 0 ] && decode+="throttled-occurred "
  [ $((n & 0x80000)) -ne 0 ] && decode+="softtemp-occurred "
  [ -z "$decode" ] && decode="OK"
fi
kv throttled   "$thr ${decode:+($decode)}"
kv volt_core   "$(ver_or_dash vcgencmd measure_volts core | sed 's/volt=//')"
# Pi 5: 전원 협상 결과(mA). 5000이면 5A PD 공급, 3000이면 3A(=USB 전류 600mA 제한, 추론 시 위험)
kv psu_max_mA  "$(od -An -tu4 --endian=big /sys/firmware/devicetree/base/chosen/power/max_current 2>/dev/null | tr -d ' ' || echo '-')"
kv python3     "$(ver_or_dash python3 --version | sed 's/Python //')"
kv pip3        "$(ver_or_dash pip3 --version | awk '{print $2}')"
kv venv_mod    "$(python3 -c 'import venv,ensurepip' 2>/dev/null && echo yes || echo no)"
kv node        "$(ver_or_dash node --version)"
kv npm         "$(ver_or_dash npm --version)"
kv git         "$(ver_or_dash git --version | sed 's/git version //')"
kv mosquitto   "pkg=$(pkg mosquitto) svc=$(svc mosquitto) clients=$(pkg mosquitto-clients)"
kv hostapd     "pkg=$(pkg hostapd) svc=$(svc hostapd)"
kv dnsmasq     "pkg=$(pkg dnsmasq) svc=$(svc dnsmasq)"
kv chromium    "$(pkg chromium) / $(pkg chromium-browser)"
kv netmgr      "NetworkManager=$(svc NetworkManager) dhcpcd=$(svc dhcpcd) wpa_supplicant=$(svc wpa_supplicant)"
wifi_line="$(nmcli -t -f active,ssid,signal,chan dev wifi 2>/dev/null | grep '^yes:' | head -1)"
kv wifi_ssid   "$(echo "$wifi_line" | cut -d: -f2)"
kv wifi_signal "$(echo "$wifi_line" | awk -F: '{if($3!="")print $3"% ch"$4}')"
kv wifi_country "$(iw reg get 2>/dev/null | awk '/country/{print $2; exit}' | tr -d ':'; nmcli -t -f 802-11-wireless.band con show 2>/dev/null | head -0)"
kv ip_wlan0    "$(ip -4 -o addr show wlan0 2>/dev/null | awk '{print $4}')"
kv ip_eth0     "$(ip -4 -o addr show eth0 2>/dev/null | awk '{print $4}')"
kv gpio_group  "$(id -nG | tr ' ' '\n' | grep -E '^(gpio|i2c|spi|audio|video)$' | tr '\n' ',' | sed 's/,$//')"
kv audio_out   "$(aplay -l 2>/dev/null | awk '/^card/{n++; sub(/,.*/,""); sub(/^card [0-9]+: /,""); s=s" "$0} END{print n+0" card(s):"s}')"
kv audio_in    "$(arecord -l 2>/dev/null | awk '/^card/{n++; sub(/,.*/,""); sub(/^card [0-9]+: /,""); s=s" "$0} END{print n+0" card(s):"s}')"
kv display     "$(ls /dev/fb* 2>/dev/null | tr '\n' ' ')"
kv logged_in   "$(who | awk '{print $1"@"$5}' | sort -u | tr '\n' ' ')"
kv home_dirs   "$(ls -d ~/*/ 2>/dev/null | xargs -n1 basename 2>/dev/null | tr '\n' ',' | sed 's/,$//')"
kv venvs       "$(find ~ -maxdepth 3 -name pyvenv.cfg 2>/dev/null | xargs -n1 dirname 2>/dev/null | sed "s|$HOME|~|" | tr '\n' ',' | sed 's/,$//')"
kv apt_recent  "$(grep -h '^Commandline:' /var/log/apt/history.log 2>/dev/null | tail -5 | sed 's/Commandline: //' | tr '\n' ';')"
kv checked_at  "$(date '+%Y-%m-%d %H:%M')"
