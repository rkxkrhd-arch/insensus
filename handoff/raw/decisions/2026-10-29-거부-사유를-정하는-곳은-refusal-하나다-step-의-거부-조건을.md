> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 거부 사유를 정하는 곳은 refusal 하나다. step 의 거부 조건을 옮겨 왔고, 무작위 3000개 시험이 "사유가 있을 때만 알리지 않는다"를 본다

| 스토리·커밋·MR | S15P31E111-137 · `4c51a26` · 브랜치 `be-feature/S15P31E111-137-screen-ops` · MR 모름 (금요일에 채움) |
| 누가 정했나 | -137 작업 세션 추천안 (속도 모드). 상해 확인 전. 화면 쪽은 이정범이 MR 리뷰에서 합의해야 한다 |
| 바뀐 파일 | 6개 (+180/-35) `backend/contract/events.py`, `backend/contract/tests/test_events.py`, `backend/control/floor.py`, `backend/control/floor_link.py`, `backend/control/tests/test_floor.py`, `backend/control/tests/test_floor_link.py` |

## 상황
step() 은 진행자 조작을 거부할 때 (그대로, None) 만 돌려줬다. 사유를 화면에 돌려주려면 같은 조건을 어딘가에서 다시 따져야 했다. 두 곳에 쓰면 한쪽만 고쳐져 "거부했는데 사유 없음"이 생길 수 있다.

## 고른 것
floor.refusal(floor, event) 하나가 진행자 조작 여섯(Grant·Revoke·ModeratorButton·ScreenToggle·SessionStart·SessionEnd)의 거부 사유를 정한다. step() 은 맨 앞에서 이것을 불러 거부한다. 그래서 "사유가 있을 때만, 그리고 그때는 늘 알리지 않는다".

## 버린 것
- step() 이 (floor, notice, reason) 을 돌려준다 → 부르는 곳과 시험 397줄이 다 바뀐다.
- node.py 에서 조건을 다시 쓴다 → 두 곳이 어긋날 수 있다.

## 근거
control/floor.py refusal·step, test_floor.py 무작위 3000개 시험에 `(reason is None) == (notice is not None)` 검사를 더했다. 커밋 4c51a26.

## 다시 볼 조건
진행자 조작이 아닌 사건(Request 등)에도 화면에 보일 사유가 필요해질 때.
