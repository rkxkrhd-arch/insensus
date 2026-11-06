---
name: feedback-decision-records
description: "E111에서 결정이 나면 그 자리에서 결정 기록 한 장을 저장소 밖 decisions/ 폴더에 쓴다 (상황·고른 것·버린 것·근거·다시 볼 조건). 금요일 \"금주의 고민\"의 재료"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-29T00:09:32.171Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

E111에서 결정이 나면(사용자가 고르거나, 리뷰로 정해지거나, 팀·멘토가 정함) 그 자리에서 `~/1557591/job/projects/S15P31E111/decisions/YYYY-MM-DD-짧은-이름.md` 한 장을 쓰고 `README.md` 목록에 한 줄 더한다. 틀은 그 README에 있다: 스토리·커밋·MR, 누가 정했나, 상황, 고른 것, 버린 것(이유), 근거(숫자·코드 줄·출처), 다시 볼 조건.

**Why:** 2026-10-29 사용자가 "결정했을 때 근거, 그때의 상황, 이유가 있어야 한다"며 매주 금요일 오전 "금주의 고민·트레이드오프 선택"을 자동으로 남기고 싶어 했다. 커밋 한 줄로는 상황이 안 남는다. 결정은 대부분 조율 세션과 이야기하다 나오므로 그 순간에 쓰는 것이 가장 정확하다. 저장소에는 올리지 않는다(untracked). 워크트리는 머지 때 지우므로 저장소 안에 두면 사라진다.

**How to apply:**
- 결정이 나오면 답을 끝내기 전에 한 장을 쓴다. 모르는 칸은 비워 두고 "모름"이라고 적는다.
- 커밋 본문의 `결정:` 줄은 빠진 것을 잡는 그물이다(공용 `.git/hooks/post-commit`, 개인용, 10/29 새 세션이 만드는 중). 그 훅이 만든 빈 장은 금요일 초안 때 채운다.
- 금요일 오전: decisions/ + tickets/ 를 모아 `weekly/YYYY-Www.md` "금주의 고민" 초안.
- 관련: [[feedback-ticket-log]] [[feedback-output-format]]
