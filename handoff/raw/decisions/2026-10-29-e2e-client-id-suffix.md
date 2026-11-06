> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 기기 간 데모 도구의 MQTT Client ID → <단말>-e2e. sender·토픽은 단말 번호 그대로

| 스토리·커밋·MR | S15P31E111-141 · `38310d9` · 브랜치 `be-test/S15P31E111-141-device-e2e-demo` · MR 아직 |
| 누가 정했나 | -141 작업 세션 추천안. 상해 확인 전 |

## 상황
계약은 Client ID = 단말 번호다. ssafy-01 에는 진행자 node(control.node --name ssafy-01)가 늘 돌고 있고 조율 세션이 끄지 말라고 했다. 같은 Client ID 로 붙으면 브로커가 먼저 붙은 쪽을 끊는다 (control/pub.py ⚠️).

## 고른 것
도구는 Client ID 만 <단말>-e2e 로 쓴다 (common.client_id). 메시지 sender 와 토픽 e111/v1/utterance/<단말> 은 계약대로 단말 번호다.

## 버린 것
- 진행자 node 를 끄고 측정 → 지시에 어긋남.
- 다른 단말 번호로 보냄(예: ssafy-91) → AC 의 "e111/v1/utterance/<단말>" 과 sender 가 실제 단말과 달라진다.

## 근거
ssafy-01 pgrep: pid 6091 control.node --name ssafy-01 --role moderator (10/29 17:4x).

## 다시 볼 조건
계약이 Client ID 규칙을 바꿀 때. 도구를 단말 프로그램 안으로 옮길 때.
