#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -168 노트북 시나리오. rig 사용자 길만 쓴다. 인자: RUN 경로
R=~/.claude/skills/verify-e111/scripts/rig.py
RUN=$1
s() { $R send --run "$RUN" "$@" >/dev/null; }
w() { echo "wait $*"; $R wait --run "$RUN" "$@" | cut -c1-140; local rc=${PIPESTATUS[0]}; [ "$rc" = 0 ] || echo "  !! 못 찾음 rc=$rc"; }

echo "## 세션 · 요청 · 승인 · 발화"
s ssafy-01 /start;              w ssafy-03 '발언권: session_start'
s ssafy-02 /btn;                w ssafy-01 'request ssafy-02'
s ssafy-01 '/grant ssafy-02';   w ssafy-02 '^나: 발언 중'
s ssafy-02 '첫 문장';            w ssafy-03 '\[ssafy-02\].*첫 문장'
$R count --run "$RUN" '첫 문장'

echo "## 본인 반납 → 다시 요청 → 다시 승인 (항목 2 의 푸는 길)"
s ssafy-02 /btn;                w ssafy-01 'release ssafy-02 self'
s ssafy-02 /btn;                w ssafy-01 'request ssafy-02'
s ssafy-01 '/grant ssafy-02';   w ssafy-02 '^나: 발언 중'
s ssafy-02 /btn;                w ssafy-01 'release ssafy-02 self'

echo "## 무음 20초 (항목 1)"
s ssafy-03 /btn;                w ssafy-01 'request ssafy-03'
s ssafy-01 '/grant ssafy-03';   w ssafy-03 '^나: 발언 중'
s ssafy-03 'quiet after this';  w ssafy-03 '^보냄 #1: quiet after this'
w ssafy-03 '^보냄: floor_release timeout' --timeout 25
w ssafy-03 'release ssafy-03 timeout' --timeout 5

echo "## 강제 종료 회수 · 다시 켜기"
s ssafy-02 /btn;                w ssafy-01 'request ssafy-02'
s ssafy-01 '/grant ssafy-02';   w ssafy-02 '^나: 발언 중'
$R kill --run "$RUN" ssafy-02 --hard >/dev/null
w ssafy-01 'presence: ssafy-02 offline' --timeout 12
w ssafy-01 'revoke ssafy-02 disconnect'
$R start --run "$RUN" ssafy-02 >/dev/null
w ssafy-01 'presence: ssafy-02 online' --timeout 8
