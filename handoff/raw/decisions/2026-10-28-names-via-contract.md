> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 발언권 이름 겹침 셋 → contract 것을 가져다 쓴다 (같은 MR 안에서)

| 스토리·커밋·MR | S15P31E111-104 · !39 `3e8e7fe` → develop `c01c9dc` |
| 누가 정했나 | 리뷰(이정범) 처방, 상해 동의 |

## 상황
!39(발언권 MQTT)와 !41(A·B 계약)이 같은 이름을 따로 만들었다: `ScreenToggle`, `FloorView`(뜻이 다름), 상태 다섯(한글 값 vs 영문 값). 상태 값이 두 벌이고 묶는 장치가 없어서, LED(-117)가 보는 값과 진짜 상태가 한쪽만 고쳐도 아무 데서도 안 걸리는 상태였다.

## 고른 것
!41 을 먼저 머지하고 !39 가 contract 를 import 한다. `ScreenToggle`·`DeviceStatus` 는 contract 것, `floor_link.FloorView` → `LocalFloor`, 한글은 node.py 의 `STATUS_KO` 표 하나. 다음 MR 로 미루지 않고 이 MR 안에서.

## 버린 것
- 다음 MR 로 미룸: 정범 지적 "어디에 적어 두지 않으면 그대로 남는다".
- 두 벌 + 묶는 시험(`test_contract_reason.py` 같은): 값이 한 벌이면 묶을 것이 없다.

## 근거
- 정범 !39 1차·2차 리뷰, `STATUS_KO` 가 다섯 상태를 덮는지 보는 시험 `test_node.py:347`
- 시험 399 통과 (develop `f6236b4` 위)

## 다시 볼 조건
화면에서 사람용 문구가 필요해지면 `STATUS_KO` 를 contract 로 옮길지.
