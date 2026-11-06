#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 끊긴 단말의 QoS 1 문장이 재접속 뒤 오는 경로. 이 RUN 의 ssafy-02 만 SIGSTOP/SIGCONT 한다. 인자: RUN 경로
R=~/.claude/skills/verify-e111/scripts/rig.py
RUN=$1
s() { $R send --run "$RUN" "$@" >/dev/null; }
w() { echo "wait $*"; $R wait --run "$RUN" "$@" | cut -c1-140; local rc=${PIPESTATUS[0]}; [ "$rc" = 0 ] || echo "  !! 못 찾음 rc=$rc"; return "$rc"; }

for try in 1 2 3; do
  text="늦은 문장 $try"
  echo "## 시도 $try"
  s ssafy-02 /btn;              w ssafy-01 'request ssafy-02' || exit 1
  s ssafy-01 '/grant ssafy-02'; w ssafy-02 '^나: 발언 중' || exit 1
  s ssafy-02 "말하던 문장 $try"; w ssafy-03 "\[ssafy-02\].*말하던 문장 $try" || exit 1

  pid=$($R doctor --run "$RUN" 2>&1 | awk '/ ssafy-02 /{for(i=1;i<=NF;i++) if($i=="pid") print $(i+1)}')
  echo "ssafy-02 pid=$pid SIGSTOP"
  kill -STOP "$pid"
  s ssafy-02 "$text"            # 표준 입력 파이프에 남는다. 멈춰 있어 못 읽는다
  w ssafy-01 'presence: ssafy-02 offline' --timeout 25 || { kill -CONT "$pid"; exit 1; }
  w ssafy-01 'revoke ssafy-02 disconnect' || { kill -CONT "$pid"; exit 1; }
  w ssafy-03 'revoke ssafy-02 disconnect'
  echo "ssafy-02 SIGCONT"
  kill -CONT "$pid"
  w ssafy-02 '^접속:' --timeout 15
  if w ssafy-03 '\[ssafy-02\].*늦은 문장' --timeout 6; then
    echo "결과: 받는 단말이 재생했다"
    $R count --run "$RUN" "$text"
    grep -nE "보냄 #[0-9]+: $text|연결 없음|못 보냄|끊김:|접속:" "$RUN/ssafy-02.log" | tail -6 | cut -c1-120
    exit 0
  fi
  echo "결과: 받는 단말에 안 왔다. 보내는 쪽 줄:"
  grep -nE "$text|연결 없음|못 보냄|끊김:|^.*접속:" "$RUN/ssafy-02.log" | tail -5 | cut -c1-120
  $R count --run "$RUN" "$text"
  w ssafy-01 'presence: ssafy-02 online' --timeout 8
done
exit 2
