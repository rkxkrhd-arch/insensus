---
name: feedback-precise-terms
description: "이 프로젝트 문서에서 \"브라우저\"처럼 오프라인 Pi 맥락과 어긋나 보이는 용어를 쓰지 말고 구체적으로 표현할 것"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 7369a402-b57d-4618-94f8-2e08ce3735fb
  modified: 2026-10-13T01:23:58.477Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

"브라우저가 오케스트레이션한다"는 표현을 사용자가 오프라인 Pi 맥락에서 오해했다. Pi 위 Chromium 키오스크의 React 코드는 "화면 앱"으로 부르고, "오케스트레이션"은 단말 간(발언권, 진행자 단말)과 단말 안(처리 순서, 각 단말 백엔드)을 구분해 쓴다.

**Why:** 사용자가 명세서와 맞는지 의심하고 이해를 못 했다고 함 (2026-10-13).
**How to apply:** 새 개념을 문서에 쓸 때 어느 기기·어느 프로세스에서 일어나는지 명시하고, 명세서 조항(F-xx)과 연결한다. 관련: [[project-offline-interpreter]]
