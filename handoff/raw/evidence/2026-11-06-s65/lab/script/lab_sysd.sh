#!/bin/bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# lab_sysd.sh <단계>: 진짜 systemd·NetworkManager 컨테이너(e111-s65-sysd)에서 offline_lockdown.sh·offline_capture.sh 를 돌린다 (S15P31E111-65)
# 조건: Debian trixie x86_64, --network none, 무선 장치 없음. rpi-connect·wayvnc 유닛 파일만 Pi 패키지에서 복사(바이너리 없음).
C=e111-s65-sysd
L=/repo/infra/scripts/offline_lockdown.sh
CAP=/repo/infra/scripts/offline_capture.sh
as_user() { docker exec -u ssafy-02 -e HOME=/home/ssafy-02 -e XDG_RUNTIME_DIR=/run/user/1000 "$C" bash -c "$1"; }
as_root() { docker exec "$C" bash -c "$1"; }
show() { printf '\n$ %s\n' "$1"; as_user "$1"; printf '(종료 코드 %s)\n' "$?"; }
snapshot() {
  as_root 'for u in systemd-timesyncd.service apt-daily.timer apt-daily-upgrade.timer packagekit.service wayvnc.service; do printf "%-32s %-10s %s\n" "$u" "$(systemctl is-enabled $u 2>/dev/null)" "$(systemctl is-active $u 2>/dev/null)"; done; for u in rpi-connect.service rpi-connect-signin.path; do printf "global %-25s %s\n" "$u" "$(systemctl --global is-enabled $u 2>/dev/null)"; done; timedatectl show -p NTP; NetworkManager --print-config | grep -A3 "^\[connectivity" | grep -E "uri|enabled"; echo "ConnectivityCheckEnabled $(busctl get-property org.freedesktop.NetworkManager /org/freedesktop/NetworkManager org.freedesktop.NetworkManager ConnectivityCheckEnabled)"; nmcli -t -f NAME,AUTOCONNECT,AUTOCONNECT-PRIORITY con show | sort'
}
case "$1" in
setup)
  as_root 'echo "nameserver 192.0.2.53" > /etc/resolv.conf
    nmcli -w 5 con add type wifi ifname wlan0 con-name SSAFY_202 ssid SSAFY_202 >/dev/null
    nmcli -w 5 con add type wifi ifname wlan0 con-name PELIKAN ssid PELIKAN connection.autoconnect-priority 5 >/dev/null
    nmcli -w 5 con add type wifi ifname wlan0 con-name e111-sta ssid E111 >/dev/null
    nmcli -w 5 con add type wifi ifname wlan0 con-name e111-hotspot ssid E111 802-11-wireless.mode ap ipv4.method shared connection.autoconnect no >/dev/null'
  as_user 'mkdir -p ~/.config/e111 ~/.config/systemd/user; echo "EC2_HOST=" > ~/.config/e111/logship.env; cp /repo/infra/monitoring/pi/e111-logship.service /repo/infra/monitoring/pi/e111-logship.timer ~/.config/systemd/user/; systemctl --user daemon-reload; systemctl --user enable --now e111-logship.timer >/dev/null 2>&1; systemctl --user is-enabled e111-logship.timer'
  snapshot ;;
baseline)
  as_root 'echo "nameserver 192.0.2.53" > /etc/resolv.conf; (sleep 5; systemctl restart systemd-timesyncd) & exec bash '$CAP' run --seconds 45 --out /tmp/baseline'; echo "(종료 코드 $?)" ;;
lock)
  show "bash $L | tail -32"
  show "bash $L status | tail -8"
  show "bash $L apply"
  show "bash $L status"
  show "bash $L apply | tail -3"
  show "bash $L plan --profiles | tail -12"
  show "bash $L apply --profiles | tail -12"
  show "bash $L status --profiles | tail -14"
  show "bash $L apply --profiles | tail -2"
  printf '\n---- 상태\n'; snapshot
  printf '\n---- 시작 시도\n'; as_root 'systemctl start systemd-timesyncd 2>&1 | head -1; systemctl start apt-daily.service 2>&1 | head -1; timedatectl set-ntp true 2>&1 | head -1' ;;
after-reboot)
  show "bash $L status --profiles | tail -32"
  printf '\n---- 상태\n'; snapshot ;;
arm)
  as_root "bash $CAP arm 1 --out /home/ssafy-02/e111-offline"; as_root 'systemctl is-enabled e111-offline-capture.service; systemctl cat e111-offline-capture.service | grep -E "ExecStart|Before|Type"' ;;
boot-result)
  as_root 'systemctl list-unit-files e111-offline-capture.service --no-legend; d=$(ls -d /home/ssafy-02/e111-offline/*/ | tail -1); echo "$d"; ls "$d"; cat "$d/meta.env"; cat "$d/verdict.md"; echo "---- 순서"; journalctl -b -o short-precise --no-pager | grep -E "E111 외부 접속 캡처|Starting network-manager|Starting NetworkManager|Started NetworkManager" | head -8 | cut -c1-120'
  ;;
revert)
  show "bash $L revert"
  show "bash $L revert"
  show "bash $L status | tail -3"
  printf '\n---- 상태\n'; snapshot
  as_user 'systemctl --user is-enabled e111-logship.timer; ls ~/.config/e111/' ;;
esac
