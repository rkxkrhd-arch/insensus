---
name: feedback-mr-reply-split
description: "E111 MR 리뷰 답글은 내 MR이면 각 워크트리 세션이 검증 결과로 초안, 팀원 MR 리뷰는 조율 세션에서 병렬로"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-29T03:00:55.315Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

상해 본인 MR(!48 등)에 달린 리뷰의 답글 초안은 그 스토리 워크트리 세션이 쓰게 한다. 조율 세션은 확인된 사실(시험 수, 통합 판 결과, 증거 경로, 커밋)을 지시 파일로 넘기고, 세션은 `Downloads/E111_답글_MR<번호>_<날짜>.md` 에 초안만 쓴다. 팀원 MR(정범 !54 등) 리뷰는 조율 세션에서 바로, 갈래를 나눠 병렬(에이전트)로 하고 핵심 주장은 직접 재현해 본 뒤 초안을 쓴다.

**Why:** 2026-10-29 사용자가 "내가 작성한 MR은 각 워크트리에서 초안 작성할 수 있도록 하고 검증내용 바탕으로, 정범의 MR은 여기서 바로 빠르게 병렬적으로" 라고 지시. 조율 세션이 혼자 묶어 쓴 초안은 지웠다.

**How to apply:** 리뷰가 오면 MR마다 지시 파일(공통 규칙 + 확인된 사실)을 써서 해당 세션 터미널에 보낸다. 초안은 조율 세션이 다 읽고 확인 안 된 문장을 걸러 낸 뒤 사용자에게 보인다. 올리기는 사용자 지시 뒤. [[feedback-read-code-before-push]] [[feedback-output-format]]
