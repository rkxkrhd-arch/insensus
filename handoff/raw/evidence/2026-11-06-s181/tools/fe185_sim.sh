#!/bin/sh
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -185 를 흉내 내어 frontend-build 와 같은 명령을 돌린다 (node:24.21.0-slim 안에서). 저장소는 읽기만 한다.
# 입력: /in/tree.tar (git archive HEAD), /in/device_link_168.py (-168 의 파일), /in/vite.sim.ts (보고서 코드를 넣은 설정)
set -u
export npm_config_cache=/tmp/.npm HOME=/tmp

prepare() {  # $1 = 폴더. CI 처럼 저장소 뿌리에 푼다
  rm -rf "$1"; mkdir -p "$1"; tar -xf /in/tree.tar -C "$1"
}
with_185() {  # 보고서 코드를 넣고, 값이 번들에 보이게 한 줄 더한다
  cp /in/vite.sim.ts "$1/frontend/vite.config.ts"
  cat >> "$1/frontend/src/main.tsx" <<'EOF'
declare const __SILENCE_LIMIT_S__: number
;(window as unknown as { __limit: number }).__limit = __SILENCE_LIMIT_S__
EOF
}
build() {  # $1 = 폴더, $2 = 이름. frontend-build 의 script 와 같다
  cd "$1" || return
  cd frontend
  npm ci --no-audit --no-fund >/tmp/ci.log 2>&1; c=$?
  npm run lint >/tmp/lint.log 2>&1; l=$?
  npm run build >/tmp/build.log 2>&1; b=$?
  limit=$(grep -aoh '__limit *= *[0-9.]*' dist/assets/*.js 2>/dev/null | sort -u | tr '\n' ' ')
  echo "[$2] npm ci=$c lint=$l build=$b 번들 값: ${limit:-(없음)}"
  [ "$b" = 0 ] || grep -a -E "찾지 못했다|ENOENT|no such file" /tmp/build.log | head -2 | cut -c1-150
  cd /
}

echo "== 1 -185 없음, 전체 체크아웃 (오늘 develop 과 같다)"
prepare /w/a; build /w/a "185없음"

echo "== 2 -185 있음, 전체 체크아웃, 오늘 파일 (10.0)"
prepare /w/b; with_185 /w/b; build /w/b "185+전체"

echo "== 3 -185 있음, 전체 체크아웃, -168 파일 (20.0)"
prepare /w/c; with_185 /w/c; cp /in/device_link_168.py /w/c/backend/control/device_link.py; build /w/c "185+-168"

echo "== 4 -185 있음, frontend 만 받음 (backend 없음)"
prepare /w/d; with_185 /w/d; rm -rf /w/d/backend; build /w/d "185+frontend만"

echo "== 5 -185 있음, 상수 이름을 바꿈"
prepare /w/e; with_185 /w/e; sed -i 's/^SILENCE_LIMIT_S =/SILENCE_LIMIT =/' /w/e/backend/control/device_link.py; build /w/e "185+이름변경"
