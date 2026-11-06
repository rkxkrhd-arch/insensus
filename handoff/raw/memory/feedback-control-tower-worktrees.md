---
name: feedback-control-tower-worktrees
description: E111 조율 세션은 관제탑 역할이다. 독립 기능·실행 단위는 전부 Orca CLI 워크트리 세션으로 돌린다. 인프로세스 하위 에이전트로 일하지 않는다
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-11-06T03:03:46.538Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

조율 세션은 관제만 한다: 지시, 상태 확인, 코드 읽기, 보고. 독립적으로 실행할 수 있는 일은 코드 작업이 아니어도(자산 문서, 조사 포함) `orca-ide worktree create`/`start-story --orca` 로 워크트리와 터미널을 만들어 그 세션에 맡긴다. Agent 도구로 이 세션 안에서 돌리지 않는다.

**Why:** 사용자가 2026-11-06에 명시했다. "여기는 관제탑 역할임", "모든 독립적 기능·실행 단위는 워크트리 orca cli worktree 만들어서". 세션을 눈으로 보고 개입할 수 있어야 한다.

사용자는 이 창에 언제든 프롬프트를 넣을 수 있어야 한다("여기는 항상 내 프롬프트는 넣을 수 있는 환경"). 세션 생성처럼 오래 걸리는 명령도 `run_in_background` 로 돌리고 짧게 응답한다.

**How to apply:** 작업이 들어오면 먼저 나누고, 단위마다 지시문을 evidence 폴더에 쓴 뒤 워크트리 터미널에 보낸다. scratchpad 는 사라질 수 있으니 지시문과 결과를 개인 폴더에 둔다. 관련: [[feedback-pi-visible-terminal]], [[feedback-read-code-before-push]].
