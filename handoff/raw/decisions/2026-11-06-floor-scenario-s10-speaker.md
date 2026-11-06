> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 S10 「감지 뒤 mic 닫힘」 판정 → 표에 글만 쓰지 않고 시각표에 발언자를 넣어 잰다

| 스토리·커밋·MR | S15P31E111-156 · 브랜치 be-test/S15P31E111-156-floor-scenario-3pi · `backend/tools/floor_scenario/plan.py`, `judge.py` |
| 누가 정했나 | 문구는 상해 지시. 조작을 넣어 판정한 것은 Claude 추천안으로 진행 (속도 모드). 상해 확인 전 |

## 상황
지시는 S10 을 「감지 뒤 mic 닫힘」으로 적으라는 것이었다. 그런데 기존 시각표는 T+128 에 진행자를 죽일 때 발언자가 없었다(en 은 S11 에서 회수됐다).
그대로 적으면 그 문장을 뒷받침하는 로그가 없다.

## 고른 것
시각표에 넣었다: T+124 ko 버튼, T+126 ko 승인, T+130 ko 발화(Will Delay 안), T+136 ko 발화(감지 뒤). 진행자는 T+128 에 그대로 죽는다.
판정은 ko 의 「나: 연결 끊김」 줄을 기준으로 가른다. 그 앞 말은 나가고, 그 뒤 말은 「못 보냄: 마이크 닫힘」이어야 한다.

## 버린 것
- 표에 글만 쓰고 "시각표로 재지 않음"으로 남기기: 범위는 가장 작다. 그러나 판정 기준 칸과 이번 결과 칸을 채울 수 없다.
- 정해진 T 로 칸을 가르기: 감지가 늦으면 "감지 뒤"를 잘못 판정한다. 그래서 칸 경계를 감지 줄로 잡았다.

## 근거
- 11/06 노트북: T+128 죽임 → T+130 보냄 #1 → T+133.10 연결 끊김 → T+136 못 보냄. 원본 `evidence/2026-11-06-s156/run4-final/`
- `floor_link.py:259-262, 268-269`, `node.py:517`, `device_link.py:95-97`

## 다시 볼 조건
- 진짜 B 로 돌릴 때: 지금 근거는 가짜 B 의 마이크 줄이다. 진짜 B 의 MicClose 처리는 이 판정이 재지 않는다.
- D-04 의 "1초 이내" 예산을 S10 에 걸어야 하면 감지부터 닫힘까지를 따로 잰다.
