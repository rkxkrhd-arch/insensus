---
name: feedback-code-footnotes
description: "답에서 코드를 말할 때(file:line 근거, 리뷰 지적, 설계 설명) 해당 코드 몇 줄을 각주([^n])로 붙여 사용자가 직접 읽을 수 있게 한다"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-27T23:50:05.491Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

답에서 코드를 근거로 들거나 설명할 때, 본문에는 `path:line`과 한 줄 요지만 쓰고 실제 코드 몇 줄을 Markdown 각주(`[^1]`)로 붙인다. 각주에는 파일·행 번호와 코드 블록(3~15줄, 핵심 줄만)을 넣고, 필요하면 "이 줄이 하는 일" 한 줄을 단다.

**Why:** 2026-10-28 사용자가 "앞으로 코드들은 각주로 넣어서 내가 알 수 있게 할 것, 메모리에 넣어서 계속 유지할 것"이라고 요청했다. 속도 모드([[feedback-teach-dont-do]])로 AI가 코드 대부분을 짜서, 사용자는 파일을 열지 않고도 근거가 된 코드를 바로 봐야 검토·학습이 된다.

**How to apply:**
- 대상: 리뷰 지적, MR 설명, 설계·버그 설명, 팀원 리뷰에 대한 판단 등 코드가 근거인 모든 답. 카파시 뼈대([[feedback-output-format]])는 그대로 두고 근거에 각주를 단다.
- 본문은 짧게 유지한다. 코드는 본문에 늘어놓지 않고 각주로 보낸다.
- 각주 코드는 지금 브랜치·커밋에서 직접 읽은 것만 쓴다. 행 번호는 읽은 판 기준이며, 판(브랜치나 커밋)을 각주 머리에 적는다.
- 길면 자른다(`...`). 한 각주에 한 곳.
