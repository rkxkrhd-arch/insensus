> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 거부 사유는 IF-W07 코드를 따르고 not_speaker(회수 대상이 지금 발언자 아님)·stale_turn(늦게 온 토글)을 더했다. 화면 조작이 대상과 발언 번호를 싣기 때문이다

| 스토리·커밋·MR | S15P31E111-137 · `4c51a26` · 브랜치 `be-feature/S15P31E111-137-screen-ops` · MR 모름 (금요일에 채움) |
| 누가 정했나 | -137 작업 세션 추천안 (속도 모드). 상해 확인 전. 화면 쪽은 이정범이 MR 리뷰에서 합의해야 한다 |
| 바뀐 파일 | 6개 (+180/-35) `backend/contract/events.py`, `backend/contract/tests/test_events.py`, `backend/control/floor.py`, `backend/control/floor_link.py`, `backend/control/tests/test_floor.py`, `backend/control/tests/test_floor_link.py` |

## 상황
화면 조작이 거부되면 사유를 화면에 보여야 한다(F-09-R5). SRS IF-W07 사유 코드는 `floor.revoke` 에 대상이 없다고 가정한다. 우리 계약의 ScreenRevoke·ScreenToggle 은 대상 단말·발언 번호를 싣는다(MR !41). 그래서 IF-W07 에 없는 거부가 두 가지 생긴다.

## 고른 것
RejectReason 11개. IF-W07 코드 9개(not_moderator, disconnected, no_session, session_active, speaker_busy, device_disconnected, not_in_queue, no_speaker, moderator_speaking)에 not_speaker(회수 대상이 지금 발언자가 아님, 두 번 누름)·stale_turn(토글이 본 발언 번호가 다름)을 더했다. 값은 이름의 소문자다(test_events 가 지킨다).

## 버린 것
- 늦은 회수·토글을 no_speaker·speaker_busy 로 뭉친다 → 화면이 "이미 처리됨"과 "지금 못 함"을 구별하지 못한다.
- 사유 없이 거부만 알린다 → F-09-R5 를 못 지킨다.

## 근거
srs.md §5.2.4(IF-W04 표)·§5.2.7(IF-W07 사유 코드), contract/events.py RejectReason, control/tests/test_floor.py 거부 사유 표 시험 14개.

## 다시 볼 조건
이정범이 WS `command.rejected` 사유 이름을 정할 때(D-23). 화면 조작에 cmd_id 를 더하면 not_speaker·stale_turn 이 필요한지 다시 본다.
