---
name: feedback-teach-dont-do
description: E111은 10/27부터 속도 모드 — 구현을 바로 끝내고 결과로 피드백받아 고도화한다. 공부는 사용자가 나중에 따로 한다. "알려줘"만 단독이면 설명
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-26T23:56:28.746Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

2026-10-27부터 E111 작업은 **속도 모드**다. 공부 모드(먼저 맞혀 보기, 힌트만 주기, 사용자가 짤 때까지 기다리기)를 끈다. 구현을 바로 끝내고, 결과를 보여 주고, 사용자 피드백으로 고도화한다. 공부는 사용자가 나중에 따로 한다.

**Why:** 10/27 사용자: "공부 모드 해제 하고 빠르게 속도 진도를 빼고 고도화를 빠르게 피드백 받아서 하는걸로 바꿔. 공부는 내가 추가적으로 이후에 하는 것으로 변경함." 이전(10/19)에는 "직접 구축해 보고 싶었는데 너가 그냥 해버림?"이라고 해서 공부 모드였다.

**How to apply:**
- 사용자 몫의 결정이 남으면 추천안으로 먼저 진행하고, 정한 것을 보고 첫머리에 적어 바로 뒤집을 수 있게 한다.
- 개념 질문("~하는 거임?")에는 짧게 답하되 구현을 멈추지 않는다.
- 커밋·push·MR·Jira 쓰기 승인 규칙은 그대로다. Pi 쓰기 명령도 그대로 보이는 창으로만 보낸다. 관련: [[feedback-pi-visible-terminal]]
- 사용자가 다시 "직접 해 보고 싶어"라고 하면 그 작업만 공부 모드로 돌린다.
