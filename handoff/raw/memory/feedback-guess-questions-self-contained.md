---
name: feedback-guess-questions-self-contained
description: "공부 모드의 \"실행 전에 맞혀 보기\" 질문은 풀 때 필요한 데이터 모양·코드 줄을 질문 안에 다 넣는다"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 22088829-98eb-4171-a852-d4913adb62c6
  modified: 2026-10-26T05:18:47.937Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

맞히기 질문을 낼 때, 그 답을 내는 데 필요한 것(입력 데이터의 모양, 그 데이터를 다루는 코드 줄)을 질문 안이나 바로 위에 다 보여 준다. 화면에 없는 지식(메시지 스키마, 다른 파일의 상수 순서 등)이 필요하면 질문을 내기 전에 먼저 보여 준다.

**Why:** 10/26 -44 공부 세션에서 `b'{"type": "utterance"}'`가 오면 무엇이 찍히나를 물었는데, utterance 메시지의 필드 모양과 REQUIRED 순서를 보여 주지 않았다. 사용자는 "그 JSON 형식을 미리 알고 있어야 푸는거잖아 장난함?"이라고 했다. 사용자는 Java 개발자이고 Python과 이 프로젝트의 MQTT 스키마가 처음이다.

**How to apply:** 질문을 내기 전에 "이 답을 내려면 무엇을 알아야 하나"를 적어 보고, 그중 화면에 없는 것은 질문 안에 붙인다. 관련: [[feedback-teach-dont-do]]
