---
name: feedback-review-structure
description: 팀원 MR 리뷰 때 동작만 보지 말고 파일 크기·책임 분리·주석 비율도 본다 (!54 1000줄 놓침)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1407f68b-9a37-4eec-9875-2e28ca059b10
  modified: 2026-10-29T03:28:33.380Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

팀원 MR 을 리뷰할 때 런타임 동작과 인터페이스만 보지 말고 구조도 본다: 파일 줄 수(코드/주석/docstring 비율), 한 파일에 책임이 둘 이상인지, 테스트 파일이 어디서 갈리는지, 코드 주석에 리뷰 이력("n회차 지적")이 쌓였는지.

**Why:** 2026-10-29 !54(gpio_led.py 784줄, 테스트 1001줄) 리뷰에서 병렬 에이전트 브리프를 동작·A 인터페이스로만 잡아 파일 분리를 놓쳤다. 사용자가 "1000라인 넘는데 왜 지적 안 했나, 분리가 필요한 수준 아닌가" 라고 지적. 숫자로 보니 코드 345줄 + 주석·docstring 324줄, 표(1~345행)와 StatusLed(346~718행)가 이미 갈려 있었다.

**How to apply:** 리뷰 브리프에 "구조" 갈래를 넣는다. 줄 수만으로 판단하지 말고, 책임 경계와 주석 비율 숫자로 근거를 댄다. 호출하는 곳이 없을 때가 나누기 제일 싼 때라는 점도 같이. [[feedback-team-comment-style]] [[feedback-mr-reply-split]]
