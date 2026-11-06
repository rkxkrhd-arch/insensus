---
name: project-wireframe-render-check
description: E111 화면 와이어프레임(HTML 한 파일)을 Playwright로 찍어 480x320 넘침을 검사하는 방법과 환경 사실
metadata:
  node_type: memory
  type: project
  originSessionId: cc5a8909-78e6-44cd-933d-6cb342a48315
  modified: 2026-10-23T01:27:53.453Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

S15P31E111-79 화면 와이어프레임은 2026-10-23 사용자 선택으로 **HTML 한 파일**(docs/04-architecture/screen-wireframes.html, 외부 요청 없음)로 만들었다. 틀마다 `figure.frame > .viewport > .screen(480x320)` 구조이고 `--z` 변수로 1x/1.5x/2x 배율을 바꾼다.

이 WSL에는 시스템 Chromium은 없지만 **python playwright 모듈과 캐시 Chromium(~/.cache/ms-playwright)이 있다.** `figure.frame .viewport`를 element screenshot으로 찍고, `.screen` 안 요소의 scrollHeight/clientHeight와 getBoundingClientRect로 넘침을 JS로 검사하면 된다. Linux 대체 글꼴이 Malgun Gothic보다 넓어서 한글이 더 자주 줄바꿈된다. 그래서 `white-space:nowrap`과 `grid-template-columns: minmax(0,1fr)`를 같이 써야 틀이 480px 밖으로 커지지 않는다.

**Why:** 발표 슬라이드용 PNG를 뽑거나 와이어프레임을 고칠 때 같은 검사를 다시 쓸 수 있다.
**How to apply:** 와이어프레임을 고친 뒤 Playwright로 26장을 다시 찍어 넘침 0건을 확인하고 나서 커밋을 제안한다. PNG가 필요하면 device_scale_factor=2로 찍으면 960x640이 나온다. 관련: [[project-offline-interpreter]], [[feedback-precise-terms]].
