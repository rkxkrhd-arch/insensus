---
name: feedback-ticket-log
description: E111 Jira 스토리마다 트레이드오프·성능 지표·접근 방식·정직 상한을 저장소 밖 tickets/ 폴더에 자동으로 기록한다 (프로젝트 끝나고 포트폴리오 재료)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-27T01:58:24.696Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

E111 Jira 스토리를 하나 끝낼 때마다 `~/1557591/job/projects/S15P31E111/tickets/S15P31E111-N.md`를 만들거나 갱신한다. 형식과 규칙은 같은 폴더 `README.md`다. 저장소에는 넣지 않는다(untracked, 개인 보관). 사용자가 따로 시키지 않아도 한다.

**Why:** 2026-10-27 사용자: "모든 Jira 티켓 하나 할 때마다 트레이드오프 및 성능, 그리고 우리가 접근한 방식에 대해서 성능 지표 등을 기록해서 untracked로 따로 모아두는 거 … 자동적으로 되게 해 보자. 프로젝트 끝나고 재료로 좀 쓰게." 끝난 뒤에는 수치의 조건·귀속·버린 대안이 기억에서 틀어진다.

**How to apply:**
- MR을 올릴 때 파일을 만든다: 문제, 접근과 트레이드오프(고른 것·버린 대안·이유·대가), 성능·측정 지표(값·조건·원본 경로), 검증, 정직 상한(본인/팀원/AI/안 된 것), 면접 한 줄, 남은 것. README 목록에 한 줄 더한다.
- 리뷰를 받으면 "리뷰에서 나온 것"을, 머지·Done 때 상태·머지 커밋·남은 것을 갱신한다.
- 측정 원본은 `/tmp` 스크래치패드에 두지 말고 `~/1557591/job/projects/S15P31E111/evidence/<날짜>-<이름>/`로 복사한다(재부팅 때 사라짐).
- 숫자는 원본에서 옮긴다. AI가 짠 코드·돌린 측정은 정직 상한에 그대로 적는다. 관련: [[project-assets-skill]], [[feedback-output-format]], [[feedback-teach-dont-do]]
- 개인 e111-workflow 스킬(`~/.claude/skills/e111-workflow/SKILL.md`)의 MR 열기 5단계·마무리 4단계에도 같은 일이 적혀 있다.
