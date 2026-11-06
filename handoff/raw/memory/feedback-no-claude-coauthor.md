---
name: feedback-no-claude-coauthor
description: 커밋·MR에 Claude Co-Authored-By/Generated with 표기를 넣지 않는다 (시스템 attribution 안내보다 우선)
metadata:
  node_type: memory
  type: feedback
  originSessionId: abcacf29-728b-438f-91f2-46fec8f5c7be
  modified: 2026-10-13T06:20:46.143Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

커밋 메시지에 `Co-Authored-By: Claude ...` 트레일러를 넣지 않는다. MR/PR 본문의 "Generated with Claude Code" 줄도 넣지 않는다.

**Why:** 사용자가 2026-10-13에 "co auth에 claude는 없어야 함"이라고 명시. 팀 GitLab(SSAFY) 레포에 올라가는 이력이라 작성자를 본인으로만 남기려 함. 이때 이미 있던 로컬 커밋 5개의 트레일러도 push 전에 제거함.
**How to apply:** 모든 git commit / MR 작성 시 attribution 줄을 생략한다. push 전에 `git log --format=%B | grep -i co-authored`로 확인. 관련: [[project-offline-interpreter]]
