---
name: feedback-read-code-before-push
description: 작업 세션이 만든 커밋은 push·보고 전에 조율 세션이 diff를 줄마다 읽는다. 세션 보고와 시험 통과만 믿지 않는다 (10/28 지적)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-28T06:39:35.170Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Orca 작업 세션(워크트리 에이전트)이 만든 커밋은 push하기 전, 그리고 "끝났다"고 보고하기 전에 조율 세션이 diff를 직접 줄마다 읽는다. 시험 이름과 확인하는 내용도 훑는다. 코드가 기대는 가정은 정의 쪽 코드와 대조한다(예: 위치 인자 순서, 상태 값이 비어 있을 수 있는지).

**Why:** 2026-10-28 사용자가 "코드 다 읽어서 해야지 왜 안 읽었음?"이라고 지적했다. 그날 -55·-120·-121·-99 결과를 세션 보고·커밋·`❓` 표시만 보고 "확인하지 않은 것"에 "코드를 줄마다 읽지는 않았다"고 적었다. 읽어 보니 시험은 통과했지만 고칠 것이 나왔다. 계약 예시의 옛 인자(`--session`), 저절로 안 풀리는 경고(-121), 영어 시험 이름(-55)이었다.

**How to apply:** 세션 결과가 오면 `git diff <바탕>..HEAD`를 읽고 나서 보고한다. 보고에는 읽은 결과(문제 없음 / 고칠 것)를 적는다. "코드는 안 읽었다"를 확인하지 않은 것에 넣고 넘어가지 않는다. 관련: [[feedback-output-format]]
