---
name: feedback-say-side-effects-first
description: 팀원용 산출물을 만들면서 내 PC에 워크트리·브랜치 같은 부수 작업을 할 때는 왜 하는지 먼저 한 줄로 말한다
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-26T01:02:26.418Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

10/26 사용자가 "1단계 파일을 orca cli worktree를 통해서 넣어 보고, 설치 MD를 써 줘"라고 했다. 나는 설명 없이 -86 스토리 워크트리부터 만들고 스킬 복사를 시작했다. 사용자는 "지금 뭐 하고 있는 거야? 다른 사람들이 내 문서로 Orca 워크트리를 쓰게 하라고 했는데 그대로 했음? 왜 내 워크트리를 만들었음?"이라고 물었다.

**Why:** 사용자가 기대한 결과물은 팀원용 문서였다. 내 PC에서 하는 준비 작업(워크트리 생성, 스크립트 수정)은 결과물과 연결이 안 보이면 엉뚱한 일로 읽힌다.

**How to apply:** 결과물이 "남이 쓸 것"인 요청에서는 첫 줄에 (1) 최종 결과물 (2) 그걸 위해 내 PC에서 만드는 것과 이유를 함께 말한다. 예: "팀원용 설치 문서를 씁니다. 저장소에 들어갈 파일은 스토리 브랜치에서만 MR로 들어가서, -86 워크트리를 팀원과 같은 명령으로 만듭니다." 관련: [[feedback-output-format]], [[project-offline-interpreter]]
