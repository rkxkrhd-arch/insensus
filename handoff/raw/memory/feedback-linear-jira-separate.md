---
name: feedback-linear-jira-separate
description: Linear(개인)와 Jira(팀)를 연동·링크하지 않는다. Linear 이슈에 Jira 키·URL도 넣지 않음
metadata:
  node_type: memory
  type: feedback
  originSessionId: abcacf29-728b-438f-91f2-46fec8f5c7be
  modified: 2026-10-14T08:35:21.601Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Linear와 Jira를 연결하지 않는다. 연동(Sync) 설정은 물론, Linear 이슈·댓글에 Jira 링크나 Jira 키를 넣지 않고, 팀 MR·Jira에 Linear ID(SSA-N)도 넣지 않는다.

**Why:** 2026-10-14 사용자가 "linear와 jira는 연결하지 않도록 주의할 것"이라고 명시. Jira는 팀 작업 정본(SSAFY 사이트), Linear는 개인 층(워크스페이스 ssafy-test-workspace, 프로젝트 P-SSA-20 「S15P31E111 오프라인 통역」: 학습, 개인 할 일, 세션 조율).
**How to apply:** Linear 이슈를 만들 때 Jira 키 대신 문서 경로·브랜치 이름으로 맥락을 적는다. Linear 본문에 `#1`을 쓰면 다른 레포 PR로 자동 연결되고, `x.sh` 같은 파일명은 URL로 바뀌므로 피한다. 관련: [[project-offline-interpreter]]
