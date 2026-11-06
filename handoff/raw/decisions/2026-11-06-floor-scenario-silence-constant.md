> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 발언권 판정 도구의 무음 한도 → 도구 안 상수 하나 + 코드 값과 비교하는 판정 한 줄

| 스토리·커밋·MR | S15P31E111-156 · 브랜치 be-test/S15P31E111-156-floor-scenario-3pi · `backend/tools/floor_scenario/plan.py` |
| 누가 정했나 | "상수 한 곳"은 상해 지시. 상수를 도구 안에 두는 것과 비교 줄은 Claude 추천안으로 진행 (속도 모드). 상해 확인 전 |

## 상황
-168 이 무음 한도를 10초에서 20초로 바꾼다(`device_link.py:24`). 판정 도구는 10을 세 군데에 박아 두었고 S4 뒤 시각표도 10초 전제다.
값만 바꾸면 S4 의 무음 반납을 기다리는 동안 S5 조작이 와서 뒤가 줄줄이 FAIL 한다. -156 과 -168 중 무엇이 먼저 머지될지 모른다.

## 고른 것
`plan.SILENCE_LIMIT = 10.0` 을 도구 안에 literal 로 둔다. `schedule()` 이 S4 뒤 줄을 한도 차이만큼 민다. END 는 마지막 줄 + 5초로 따라온다.
`judge.general()` 에 "plan.SILENCE_LIMIT = 코드 값" 판정 한 줄을 둔다. 상수를 안 고치고 돌리면 이 줄이 FAIL 해 원인을 바로 보인다.

## 버린 것
- 코드 값을 import 해서 그대로 쓰기: 손댈 곳이 없어 편하다. 그러나 판정 기대값이 시험 대상에서 나온다. 코드가 잘못 바뀌어도 S4 가 PASS 한다.
- pytest 로 두 값이 같은지 검사: -156 이 먼저 머지되면 -168 파이프라인이 fail 한다. -168 은 이 도구가 범위 밖이다.
- 표의 T 를 전부 `+ late` 로 적기: 40줄이 지저분해진다. 표는 10초 기준으로 두고 함수로 민다.

## 근거
- 코드와 상수를 모두 20으로 바꾼 사본 실행: PASS 94 · FAIL 0 · 관찰 4, 무음 반납 20.030초. 원본 `evidence/2026-11-06-s156/run3-limit20-copy/`
- 10초 실행: PASS 94 · FAIL 0 · 관찰 4, 무음 반납 10.008초. 원본 `evidence/2026-11-06-s156/run4-final/`
- 도구 테스트 20개: 한도 10, 코드·상수 20, 코드 20·상수 10 세 조합에서 모두 passed. 앞 조합만 믿었다가 20에서 3개가 fail 해 T 를 시각표에서 읽게 고쳤다(`e9fecfa`).

## 다시 볼 조건
- -168 머지 뒤 `plan.py:30` 을 20.0 으로 바꾼다.
- 진행자 무음 한도가 참여자와 달라지면 상수를 둘로 나눈다.
