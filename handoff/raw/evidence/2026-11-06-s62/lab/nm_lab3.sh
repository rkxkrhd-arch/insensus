#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# nm_lab3.sh — 스크립트가 쓴 설정으로 끝까지: 기본 공유 모드(NAT 있음) → check 가 잡나 → 켜진 채 apply → 내렸다 올림 → 못 나가나
set -u
S=/root/wifi_profiles.sh
export PATH="/root/bin:$PATH"
state() { echo "  ip_forward=$(cat /proc/sys/net/ipv4/ip_forward) masquerade=$(nft list ruleset 2>/dev/null | grep -c masquerade)"; }
out() { CL="$(cat /run/client.pid)"; T="$(ip route show default | awk '{print $3; exit}')"; echo "  참여자 → 윗망 $T: $(nsenter -t "$CL" -n ping -c2 -W2 "$T" >/dev/null 2>&1 && echo '됨 (밖으로 나감)' || echo 안됨)"; }

rm -f /etc/NetworkManager/conf.d/e111-no-nat.conf
bash /root/nm_lab.sh E2E >/dev/null 2>&1
mkdir -p /etc/e111
printf '%s\n' '{"schema":1,"network":{"ssid":"E111","band":"bg","channel":6,"gateway":"10.42.0.1","prefix":24}}' >/etc/e111/common.json
install -m 600 /dev/null /etc/e111/secrets.env
printf 'E111_WIFI_PSK=%s\n' "$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')" >/etc/e111/secrets.env

echo "== 1. 11/05 와 같은 기본 공유 모드가 켜져 있다"; state; out
echo "== 2. check 가 진짜 규칙을 잡나 (실패 줄만)"; bash $S check | grep -E '실패\]' | grep -E 'NAT|ip_forward' | sed 's/^/  /' | cut -c1-110
echo "== 3. 켜진 채로 apply"; bash $S apply | sed 's/^/  /' | cut -c1-120; state; out
echo "== 4. 내렸다 올린다"; nmcli con down lab-shared >/dev/null; sleep 1; nmcli --wait 20 con up lab-shared >/dev/null; sleep 2; state; out
echo "  게이트웨이 ping: $(nsenter -t "$(cat /run/client.pid)" -n ping -c1 -W2 10.42.0.1 >/dev/null 2>&1 && echo 됨 || echo 안됨)"
echo "  DHCP 서버(dnsmasq): $(pgrep -c dnsmasq)개"
echo "== 5. check: NAT 줄"; bash $S check | grep -E 'NAT|ip_forward' | sed 's/^/  /' | cut -c1-100
echo "== 6. remove 뒤 NAT 가 기본값으로 돌아오나 (되돌리기가 진짜 되돌리는지)"
nmcli con down lab-shared >/dev/null; bash $S remove >/dev/null; echo "  remove 종료 코드 $?"
echo 0 >/proc/sys/net/ipv4/ip_forward
nmcli --wait 20 con up lab-shared >/dev/null; sleep 2; state; out
nmcli con down lab-shared >/dev/null
