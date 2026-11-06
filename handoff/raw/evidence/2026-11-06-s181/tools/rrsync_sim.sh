#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# CI 의 rsync 명령이 실제 rrsync 필터를 통과하는지 EC2 에서 본다. 키도 authorized_keys 도 건드리지 않는다.
# -e 자리에 ssh 대신 이 래퍼를 넣는다. sshd 가 강제 명령으로 하는 일(SSH_ORIGINAL_COMMAND 를 채워 rrsync 실행)을 그대로 한다.
set -u
T=$(mktemp -d /tmp/e111-rrsync-sim.XXXXXX)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/target" "$T/src/dist/assets" "$T/src/preview"
echo new > "$T/src/dist/index.html"
echo js > "$T/src/dist/assets/app.js"
for f in server.py Dockerfile compose.yaml VERSION; do echo "$f" > "$T/src/preview/$f"; done
mkdir -p "$T/target/dist"; echo old > "$T/target/dist/stale.js"
cat > "$T/fake-ssh" <<EOF
#!/bin/sh
# rsync 는 "<이 파일> -l <사용자> <호스트> rsync --server ..." 로 부른다. ssh 가 받는 앞부분을 건너뛴다
while [ "\$1" != rsync ]; do shift; done
SSH_ORIGINAL_COMMAND="\$*" exec /usr/bin/rrsync -wo "$T/target"
EOF
chmod +x "$T/fake-ssh"
cd "$T/src"
echo "--- 1 dist (CI 와 같은 옵션)"
rsync -a --delete-delay --delay-updates --chmod=D755,F644 -e "$T/fake-ssh" dist/ "x@h:dist/"; echo "exit=$?"
echo "--- 2 서버 파일 (CI 와 같은 옵션)"
rsync -a --chmod=D755,F644 -e "$T/fake-ssh" preview/server.py preview/Dockerfile preview/compose.yaml preview/VERSION "x@h:./"; echo "exit=$?"
echo "--- 결과"
(cd "$T/target" && find . -type f | sort; stat -c '%a %n' dist dist/index.html)
[ -e "$T/target/dist/stale.js" ] && echo "옛 파일이 남았다" || echo "옛 파일 지워짐"
echo "--- 3 읽기는 막혀야 한다"
rsync -a -e "$T/fake-ssh" "x@h:dist/" "$T/out/" 2>&1 | tail -2; echo "exit=${PIPESTATUS[0]}"
echo "--- 4 셸 명령은 막혀야 한다"
SSH_ORIGINAL_COMMAND="cat /etc/passwd" /usr/bin/rrsync -wo "$T/target" 2>&1 | tail -1; echo "exit=${PIPESTATUS[0]}"
echo "--- 5 폴더 밖 쓰기는 막혀야 한다"
rsync -a -e "$T/fake-ssh" preview/VERSION "x@h:../escape" 2>&1 | tail -1; echo "exit=${PIPESTATUS[0]}"
[ -e "$T/escape" ] && echo "밖에 썼다" || echo "밖에 안 썼다"
