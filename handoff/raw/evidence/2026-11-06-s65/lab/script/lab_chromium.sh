#!/bin/bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# lab_chromium.sh <이름> <kiosk.sh> <초> [정책.json] : 컨테이너 안에서 실제 kiosk.sh + 실제 offline_capture.sh 를 돌린다 (S15P31E111-65)
# 조건: Debian trixie x86_64, --network none, headless. Pi OS arm64 · wayland 가 아니다. rpi-chromium-mods 20260211 의 설정 파일은 그대로 넣는다.
set -u
label=$1; kiosk=$2; secs=$3; policy=${4:-}
cp /rpi/etc/chromium.d/00-rpi-vars /etc/chromium.d/
cp /rpi/etc/chromium/initial_preferences /rpi/etc/chromium/master_preferences /rpi/etc/chromium/bookmarks.html /etc/chromium/
echo 'nameserver 192.0.2.53' > /etc/resolv.conf     # 답이 없는 DNS. 질의는 dummy 로 나가 캡처에 남는다
if [ -n "$policy" ]; then mkdir -p /etc/chromium/policies/managed; cp "$policy" /etc/chromium/policies/managed/e111-offline.json; fi
[ "${LAB_NO_APIKEYS:-0}" = 1 ] && rm -f /etc/chromium.d/apikeys
useradd -m -u 1000 ssafy 2>/dev/null
mkdir -p /srv/app /run/user/1000; chown ssafy /run/user/1000
if [ "${LAB_EXTERNAL_PAGE:-0}" = 1 ]; then ref='<img src="http://cdn.example.com/x.png"><img src="http://8.8.8.8/x.png">'; else ref=''; fi
# 화면 앱이 쓰는 길이 살아 있는지 본다: 같은 주소 fetch, 127.0.0.1 웹소켓(서버가 없어 실패해도 요청 줄은 남는다), localhost
ref="$ref<script>fetch('/ok-fetch').catch(()=>{});try{new WebSocket('ws://127.0.0.1:8000/ok-ws')}catch(e){};fetch('http://localhost:8000/ok-localhost',{mode:'no-cors'}).catch(()=>{})</script>"
printf '<!doctype html><meta charset=utf-8><title>e111</title><h1>화면 앱</h1>%s' "$ref" > /srv/app/index.html
echo ok > /srv/app/healthz
python3 -m http.server 8000 --bind 127.0.0.1 -d /srv/app >"/out/$label.http.log" 2>&1 &
runuser -u ssafy -- python3 -c "import socket,time; s=socket.socket(socket.AF_UNIX); s.bind('/run/user/1000/wayland-0'); s.listen(1); time.sleep(100000)" &
bash /repo/infra/scripts/offline_capture.sh run --seconds "$secs" --out "/out/$label" > "/out/$label.log" 2>&1 &
cap=$!
sleep 3
runuser -u ssafy -- env HOME=/home/ssafy XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 \
  E111_KIOSK_WAIT_S=5 E111_KIOSK_FLAGS="--ozone-platform=headless --headless=new --no-sandbox --disable-gpu ${LAB_FLAGS:-}" \
  bash "$kiosk" > "/out/$label.chromium.log" 2>&1 &
sleep 8; ps -eo args | grep -m1 -E '[c]hromium/chromium .*--user-data-dir' | tr ' ' '\n' | grep -E '^--' | grep -vE 'user-data-dir|field-trial|enable-crash|crashpad|type=' > "/out/$label.flags.txt"
wait "$cap"; echo "rc=$?" >> "/out/$label.log"
pkill -f chromium 2>/dev/null; exit 0
