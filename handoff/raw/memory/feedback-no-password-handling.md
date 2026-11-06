---
name: feedback-no-password-handling
description: ssafy-NN Pi의 sudo 입력란에는 Claude가 비밀번호를 쳐도 된다(사용자 허락 10/28). 파일·커밋·명령줄·메모리에는 여전히 쓰지 않는다
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-28T07:31:07.684Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Pi(`ssafy-NN`)에서 sudo 가 필요하면, 보이는 Orca SSH 창에 명령을 띄운 뒤 `[sudo] password for …` 입력란이 뜨면 Claude가 그 입력란에 비밀번호를 친다(`orca-ide terminal send`). 비밀번호 규칙은 사용자가 알려 줬다(단말마다 계정 이름 규칙과 같다). 비밀번호 문자열 자체는 이 메모리에 적지 않는다.

**Why:** 2026-10-28 사용자가 두 번 "ssafy-NN이면 비밀번호 같다, 알고 바로 진행해라"라고 했다. 처음에는 팀 규칙(CLAUDE.md 5절 "비밀번호·토큰은 파일·커밋·명령줄에 쓰지 않는다")을 이유로 거절했다. 하지만 그 규칙이 막는 것은 파일·커밋·명령줄(셸 기록·argv)에 남는 것이고, 대화형 sudo 입력란은 해당하지 않는다. 사용자가 다시 "내가 주지 않았니?"라고 짚어서 바꿨다.

**How to apply:**
- 된다: 보이는 창의 sudo 입력란에 치기. 먼저 `terminal read`로 입력란이 떠 있는지 확인하고 친다.
- 안 된다: `echo pw | sudo -S`처럼 명령줄에 넣기, 스크립트·파일·커밋·문서·메모리에 적기, EC2나 다른 팀원 기기.
- 관련: [[feedback-pi-visible-terminal]]
