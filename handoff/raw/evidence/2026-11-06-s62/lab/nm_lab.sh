#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# nm_lab.sh <상황 이름> — 컨테이너 안에서 진짜 NM 1.52 공유 모드를 veth 로 올려 NAT·포워딩·밖으로 나가기를 잰다.
# 망 구조: [참여자 netns: vethc 10.42.0.50, 기본 경로 → 10.42.0.1] -- [NM: veths 공유 모드 10.42.0.1/24] -- [eth0 = 윗망(도커 브리지)]
# eth0 는 "진행자 단말에 유선이 꽂힌 최악의 경우"를 흉내 낸다.
set -u
CASE="$1"
pkill -x NetworkManager 2>/dev/null; pkill -x nm-dispatcher 2>/dev/null; pkill -x dnsmasq 2>/dev/null; sleep 1
ip link del veths 2>/dev/null
[ -f /run/client.pid ] && kill "$(cat /run/client.pid)" 2>/dev/null
nft flush ruleset 2>/dev/null
echo 0 > /proc/sys/net/ipv4/ip_forward

mkdir -p /run/dbus; pgrep -x dbus-daemon >/dev/null || dbus-daemon --system --fork
mkdir -p /etc/NetworkManager/conf.d /etc/NetworkManager/system-connections
cat > /etc/NetworkManager/conf.d/00-lab.conf <<'EOF'
[main]
no-auto-default=*
[keyfile]
unmanaged-devices=interface-name:eth0
EOF

ip link add veths type veth peer name vethc
unshare -n sleep infinity &
CL=$!; echo "$CL" > /run/client.pid; sleep 0.5
ip link set vethc netns "$CL"
ip link set veths up
nsenter -t "$CL" -n ip link set lo up
nsenter -t "$CL" -n ip link set vethc up
nsenter -t "$CL" -n ip addr add 10.42.0.50/24 dev vethc
nsenter -t "$CL" -n ip route add default via 10.42.0.1

cat > /etc/NetworkManager/system-connections/lab-shared.nmconnection <<'EOF'
[connection]
id=lab-shared
uuid=0a7f6f3c-6a2e-4f6e-9d58-3d2b0a1f0001
type=ethernet
autoconnect=false
interface-name=veths

[ipv4]
address1=10.42.0.1/24
method=shared

[ipv6]
method=disabled
EOF
chmod 600 /etc/NetworkManager/system-connections/lab-shared.nmconnection

NetworkManager --no-daemon --log-level=INFO >/tmp/nm-"$CASE".log 2>&1 &
sleep 3
echo "== $CASE: firewall-backend 설정값 = $(cat /etc/NetworkManager/conf.d/*.conf 2>/dev/null | grep firewall-backend || echo 없음)"
nmcli -t -f GENERAL.STATE dev show veths | head -1
echo "con up: $(nmcli --wait 20 con up lab-shared 2>&1 | tail -1)"
sleep 2
echo "상태: $(nmcli -t -f NAME,DEVICE con show --active | tr '\n' ' ')"
echo "주소: $(ip -4 -o addr show veths | awk '{print $4}')"
echo "dnsmasq: $(pgrep -a dnsmasq | cut -c1-90 || true)"
echo "ip_forward=$(cat /proc/sys/net/ipv4/ip_forward)"
echo "nft masquerade 줄 수=$(nft list ruleset 2>/dev/null | grep -c masquerade)"
echo "iptables nat MASQUERADE 줄 수=$(iptables -t nat -S 2>/dev/null | grep -c MASQUERADE)"
nft list ruleset 2>/dev/null | grep -E '^table|masquerade' | cut -c1-110
TARGET="$(ip route show default | awk '{print $3; exit}')"
echo "참여자 → 게이트웨이 10.42.0.1 ping: $(nsenter -t "$CL" -n ping -c1 -W2 10.42.0.1 >/dev/null 2>&1 && echo 됨 || echo 안됨)"
echo "참여자 → 윗망 $TARGET ping: $(nsenter -t "$CL" -n ping -c2 -W2 "$TARGET" >/dev/null 2>&1 && echo '됨 (밖으로 나감)' || echo '안됨')"
