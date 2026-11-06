> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 본인 반납 표시를 푸는 때 → 상태가 다음으로 넘어갈 때

| 스토리·커밋·MR | S15P31E111-168 · `98065bc` · [!87](https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/87) |
| 누가 정했나 | 상해 (지시문 "상태가 다음으로 넘어가면 해제"). 구현 모양은 작업 세션 |

## 상황
버튼으로 반납한 뒤, 반납이 진행자에게 닿기 전에 낸 floor_state 가 오면 `_local` 이 지워져 마이크가 다시 열렸다.

## 고른 것
반납한 (세션, 발언 번호)를 `LocalFloor._released` 에 둔다. 그 발언에서 나를 발언자로 두는 상태면 표시를 유지한다. 그 밖의 상태가 오면 푼다 (`control/floor_link.py:249`).

## 버린 것
- `DeviceLink.held` 와 같은 (epoch, seq) 키: 다음 floor_state 에 풀린다. 고치려는 증상이 그대로 남는다.

## 대가
반납 명령이 진행자에게 닿지 않으면 마이크가 닫힌 채로 있다. 전에는 다음 floor_state 에 다시 열렸다. 버튼 두 번(요청 → 취소, floor.py #5) 이나 진행자 회수로 풀린다 (`evidence/2026-11-06-s168/edge-cases.txt` [A]).

## 근거
- 재현 테스트 fail 기록: `evidence/2026-11-06-s168/red-2-reopen.txt`.
- 푸는 조건을 변이 넷으로 망가뜨렸더니 테스트가 모두 잡았다 (`evidence/2026-11-06-s168/RESULT.md`).

## 다시 볼 조건
- 시간 초과 반납에는 같은 재개방이 남아 있다 (`test_device_link.py:494` 가 고정, edge-cases [C]). 맞추기로 하면 `held` 키도 함께 바꾼다.
- 현장에서 반납 명령 유실로 마이크가 닫힌 채 남는 일이 보이면.
