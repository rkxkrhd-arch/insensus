#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# nm_real_run.sh — 진짜 NM 1.52.1(Debian trixie 컨테이너)로 wifi_profiles.sh 를 그대로 돌린다.
# 가짜는 systemctl 하나다(컨테이너에 systemd 가 없다). 진짜 NM 을 내렸다 올린다. Wi-Fi 장치는 없어서 프로필을 켜 보지는 못한다.
# PSK 는 여기서 만드는 일회용 값이고 어디에도 남기지 않는다.
set -u
S=/root/wifi_profiles.sh
CONN=/etc/NetworkManager/system-connections
FILES="$CONN/e111-ap.nmconnection $CONN/e111-sta.nmconnection /etc/NetworkManager/conf.d/e111-no-nat.conf"
stamp() { stat -c '%n %a %s %Y.%y' $FILES 2>/dev/null | sed 's#/etc/NetworkManager/##'; }

mkdir -p /root/bin
cat >/root/bin/systemctl <<'EOF'
#!/bin/bash
echo "   (가짜 systemctl $*)"
if [ "$*" = "restart NetworkManager" ]; then
  pkill -x NetworkManager; sleep 1
  NetworkManager --no-daemon --log-level=INFO >>/tmp/nm-real.log 2>&1 &
  disown; sleep 3
fi
EOF
chmod +x /root/bin/systemctl
export PATH="/root/bin:$PATH"

pkill -x NetworkManager 2>/dev/null; sleep 1
rm -f /etc/NetworkManager/conf.d/e111-no-nat.conf $CONN/*.nmconnection
echo 1 >/proc/sys/net/ipv4/ip_forward    # 이전 공유 모드가 남긴 값을 흉내 낸다
mkdir -p /run/dbus; pgrep -x dbus-daemon >/dev/null || dbus-daemon --system --fork
(NetworkManager --no-daemon --log-level=INFO >/tmp/nm-real.log 2>&1 &) ; sleep 3
echo "NM: $(NetworkManager --version), 패키지 $(dpkg-query -W -f='${Version}' network-manager)"

mkdir -p /etc/e111
cat >/etc/e111/common.json <<'EOF'
{"schema":1,"network":{"ssid":"E111","band":"bg","channel":6,"gateway":"10.42.0.1","prefix":24}}
EOF
install -m 600 /dev/null /etc/e111/secrets.env
PSK="$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
printf 'E111_WIFI_PSK=%s\n' "$PSK" >/etc/e111/secrets.env

echo; echo "---- 1. plan (쓰지 않음)"; bash $S plan | sed -e 's/^/  /' | head -60; echo "  plan 종료 코드 ${PIPESTATUS[0]}"
echo "  plan 뒤 파일: [$(stamp | wc -l)]개, ip_forward=$(cat /proc/sys/net/ipv4/ip_forward)"

echo; echo "---- 2. 첫 apply"; bash $S apply | sed 's/^/  /'; echo "  종료 코드 ${PIPESTATUS[0]}"
sleep 1; stamp >/tmp/first.txt; sha256sum $FILES >/tmp/first.sha; sed 's/^/  /' /tmp/first.txt
echo "  ip_forward=$(cat /proc/sys/net/ipv4/ip_forward)"
nmcli -t -f NAME,UUID,TYPE,AUTOCONNECT,FILENAME connection show | sed 's/^/  /'

echo; echo "---- 3. 두 번째 apply"; bash $S apply | sed 's/^/  /'; echo "  종료 코드 ${PIPESTATUS[0]}"
stamp >/tmp/second.txt; sha256sum $FILES >/tmp/second.sha
diff /tmp/first.txt /tmp/second.txt >/dev/null && echo "  파일 경로·모드·크기·수정 시각: 같다" || echo "  파일 정보: 다르다!"
diff /tmp/first.sha /tmp/second.sha >/dev/null && echo "  sha256: 같다" || echo "  sha256: 다르다!"

echo; echo "---- 4. NM 을 다시 시작해도 파일을 다시 쓰지 않나"; systemctl restart NetworkManager
stamp >/tmp/third.txt; diff /tmp/first.txt /tmp/third.txt >/dev/null && echo "  같다" || echo "  다르다!"

echo; echo "---- 5. check (프로필 내려감: 켠 뒤 항목은 Pi 필요)"; bash $S check | sed 's/^/  /'; echo "  종료 코드 ${PIPESTATUS[0]}"

echo; echo "---- 6. NM 이 읽은 비밀번호가 파일과 같나 (값은 안 찍음)"
for c in e111-ap e111-sta; do
  got="$(nmcli -s -g 802-11-wireless-security.psk connection show $c)"
  [ "$got" = "$PSK" ] && echo "  $c: 같다" || echo "  $c: 다르다!"
done

echo; echo "---- 7. 까다로운 비밀번호를 NM 이 그대로 읽나"
TRICKY='a\b#;"'"'"'$x y=%'
printf 'E111_WIFI_PSK=%s\n' "$TRICKY" >/etc/e111/secrets.env
bash $S apply >/dev/null; echo "  apply 종료 코드 $?"
for c in e111-ap e111-sta; do
  got="$(nmcli -s -g 802-11-wireless-security.psk connection show $c | sed 's/\\\\/\\/g; s/\\:/:/g')"
  [ "$got" = "$TRICKY" ] && echo "  $c: 같다" || echo "  $c: 다르다!"
done
printf 'E111_WIFI_PSK=%s\n' "$PSK" >/etc/e111/secrets.env; bash $S apply >/dev/null

echo; echo "---- 8. nmcli 로 고치면 다음 apply 가 되돌리나"
nmcli connection modify e111-ap 802-11-wireless.channel 1
echo "  고친 뒤 NM 값: $(nmcli -g 802-11-wireless.channel connection show e111-ap), check 종료 코드: $(bash $S check >/dev/null; echo $?)"
bash $S apply | sed 's/^/  /'
echo "  apply 뒤 NM 값: $(nmcli -g 802-11-wireless.channel connection show e111-ap), check 종료 코드: $(bash $S check >/dev/null; echo $?)"

echo; echo "---- 9. 5GHz 149 와 DFS 100"
python3 -c "
import json;d=json.load(open('/etc/e111/common.json'));d['network'].update(band='a',channel=149);json.dump(d,open('/etc/e111/common.json','w'))"
bash $S apply >/dev/null; echo "  a/149 apply 종료 코드 $?, NM: $(nmcli -g 802-11-wireless.band,802-11-wireless.channel connection show e111-ap | tr '\n' ' ')"
python3 -c "
import json;d=json.load(open('/etc/e111/common.json'));d['network'].update(band='a',channel=100);json.dump(d,open('/etc/e111/common.json','w'))"
bash $S apply 2>&1 | sed 's/^/  /' | cut -c1-120; echo "  a/100 종료 코드 ${PIPESTATUS[0]}"
python3 -c "
import json;d=json.load(open('/etc/e111/common.json'));d['network'].update(band='bg',channel=6);json.dump(d,open('/etc/e111/common.json','w'))"
bash $S apply >/dev/null

echo; echo "---- 10. remove 두 번"
bash $S remove | sed 's/^/  /'; echo "  종료 코드 ${PIPESTATUS[0]}"
bash $S remove | sed 's/^/  /'; echo "  종료 코드 ${PIPESTATUS[0]}"
echo "  남은 파일: [$(stamp | wc -l)]개, 프로필: [$(nmcli -t -f NAME connection show | grep -c e111)]개"

echo; echo "---- 11. 비밀번호가 NM 로그에 안 나왔나"
grep -c -F "$PSK" /tmp/nm-real.log | sed 's/^/  일치하는 줄 수: /'
unset PSK TRICKY
