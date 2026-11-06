#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# nm_lab2.sh — nm_lab.sh 로 못 본 것 셋을 잰다.
set -u
stop_nm() { pkill -x NetworkManager 2>/dev/null; sleep 1; pkill -x dnsmasq 2>/dev/null; sleep 0.5; }
start_nm() { NetworkManager --no-daemon --log-level=INFO >>/tmp/nm-lab2.log 2>&1 & sleep 3; }
state() { echo "  ip_forward=$(cat /proc/sys/net/ipv4/ip_forward) masquerade=$(nft list ruleset 2>/dev/null | grep -c masquerade)"; }
CONF=/etc/NetworkManager/conf.d/e111-no-nat.conf

echo "== 1. 기본 공유 모드 켠 뒤 내리면 ip_forward 가 남나"
rm -f "$CONF"; stop_nm; nft flush ruleset; echo 0 >/proc/sys/net/ipv4/ip_forward; start_nm
nmcli --wait 20 con up lab-shared >/dev/null; echo " up:"; state
nmcli con down lab-shared >/dev/null; sleep 1; echo " down:"; state

echo "== 2. 돌고 있는 NM 에 설정을 넣고 reload 만 하면 반영되나 (ip_forward 는 0 으로 맞추고 시작)"
echo 0 >/proc/sys/net/ipv4/ip_forward
printf '[main]\nfirewall-backend=none\n' >"$CONF"
nmcli general reload conf; echo " reload conf 종료 코드 $?"
nmcli --wait 20 con up lab-shared >/dev/null; echo " up (reload 뒤):"; state
nmcli con down lab-shared >/dev/null; sleep 1
echo 0 >/proc/sys/net/ipv4/ip_forward; nft flush ruleset
stop_nm; start_nm
nmcli --wait 20 con up lab-shared >/dev/null; echo " up (NM 재시작 뒤):"; state

echo "== 3. none 에서 ip_forward 를 건드리나: 1 로 두고 켜면 그대로인가 (이전 값이 남은 단말)"
nmcli con down lab-shared >/dev/null; sleep 1
echo 1 >/proc/sys/net/ipv4/ip_forward
nmcli --wait 20 con up lab-shared >/dev/null; echo " up (시작 값 1):"; state
nmcli con down lab-shared >/dev/null; sleep 1
echo 0 >/proc/sys/net/ipv4/ip_forward

echo "== 4. none 에서 DHCP 임대가 되나 (busybox udhcpc, 참여자 netns)"
nmcli --wait 20 con up lab-shared >/dev/null
CL="$(cat /run/client.pid)"
nsenter -t "$CL" -n ip addr flush dev vethc
nsenter -t "$CL" -n ip route flush table main 2>/dev/null
cat >/tmp/udhcpc.sh <<'EOF'
#!/bin/sh
[ "$1" = bound ] && echo "  임대: ip=$ip mask=$subnet router=$router dns=$dns lease=$lease"
exit 0
EOF
chmod +x /tmp/udhcpc.sh
nsenter -t "$CL" -n busybox udhcpc -i vethc -n -q -f -T 2 -t 5 -s /tmp/udhcpc.sh 2>&1 | grep -E '임대|failed|No lease' | cut -c1-120
nmcli con down lab-shared >/dev/null; sleep 1

echo "== 5. STA 쪽 never-default: 진짜 NM DHCP 로 기본 경로가 생기나 (같은 netns 의 새 veth)"
ip link add vethap type veth peer name vethst; ip link set vethap up; ip link set vethst up
sed -e 's/lab-shared/lab-ap2/; s/0a7f6f3c-6a2e-4f6e-9d58-3d2b0a1f0001/0a7f6f3c-6a2e-4f6e-9d58-3d2b0a1f0002/; s/interface-name=veths/interface-name=vethap/' \
  /etc/NetworkManager/system-connections/lab-shared.nmconnection >/etc/NetworkManager/system-connections/lab-ap2.nmconnection
for variant in plain never; do
  cat >/etc/NetworkManager/system-connections/lab-sta.nmconnection <<EOF
[connection]
id=lab-sta
uuid=0a7f6f3c-6a2e-4f6e-9d58-3d2b0a1f0003
type=ethernet
autoconnect=false
interface-name=vethst

[ipv4]
method=auto
$( [ "$variant" = never ] && printf 'never-default=true\nignore-auto-dns=true\n' )

[ipv6]
method=disabled
EOF
  chmod 600 /etc/NetworkManager/system-connections/lab-*.nmconnection
  nmcli connection reload; sleep 1
  nmcli --wait 20 con up lab-ap2 >/dev/null
  echo " [$variant] sta up: $(nmcli --wait 25 con up lab-sta 2>&1 | tail -1 | cut -c1-70)"
  sleep 1
  echo "   주소: $(ip -4 -o addr show vethst | awk '{print $4}')  기본 경로(dev vethst): [$(ip route show default dev vethst)]"
  echo "   DNS: [$(nmcli -g IP4.DNS dev show vethst)]"
  nmcli con down lab-sta >/dev/null 2>&1; nmcli con down lab-ap2 >/dev/null 2>&1; sleep 1
done
ip link del vethap
rm -f /etc/NetworkManager/system-connections/lab-sta.nmconnection /etc/NetworkManager/system-connections/lab-ap2.nmconnection
nmcli connection reload
