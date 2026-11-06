#!/bin/bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# Pi 3대 보이는 창에 명령을 보내고 결과 줄을 기다린다
H1=term_97d09199-7c33-4969-9e10-bd7cea57b8b5; H2=term_677ed4bc-e388-443c-9c81-b06a6d35805e; H3=term_5c9dcb24-f075-4c2a-a217-fffd15644b93
tail_of(){ orca-ide terminal read --terminal $1 --limit 80 --json < /dev/null 2>/dev/null | python3 -c "import json,sys; print('\n'.join(x.rstrip() for x in json.load(sys.stdin)['result']['terminal']['tail']))"; }
cnt(){ tail_of $1 | grep -c -E "$2"; }
send(){ orca-ide terminal send --terminal $1 --text "$2" --enter --json < /dev/null >/dev/null 2>&1; }
step(){ local name=$1 hs=$2 txt=$3 hw=$4 re=$5 before=0; [ -n "$hs" ] && { before=$(cnt $hw "$re"); send $hs "$txt"; }
  for i in $(seq 1 24); do [ $(cnt $hw "$re") -gt $before ] && { echo "PASS $name | $(tail_of $hw | grep -E "$re" | tail -1 | cut -c1-110)"; return 0; }; sleep 0.5; done; echo "FAIL $name"; }
step session $H1 /start $H3 '발언권: session_start'
step request $H2 /btn $H1 'request ssafy-02'
step grant $H1 '/grant ssafy-02' $H2 '나: 발언 중'
step deliver-03 $H2 'Pi 통합 판 발화' $H3 '\[ssafy-02\] Pi 통합 판 발화 \(번역 ko→en\)'
step deliver-01 "" "" $H1 '\[ssafy-02\] Pi 통합 판 발화$'
step el-recv-03 "" "" $H3 '"stage": ?"mqtt_recv"'
step barge $H1 /btn $H2 'revoke ssafy-02 barge_in'
step stop-play "" "" $H3 '재생 멈춤: ssafy-02'
