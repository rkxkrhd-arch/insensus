> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 node.py 는 --log 를 줄 때만 쓴다. 안 주면 표준 출력이 전과 같다. main.py --gpio 와 같이 줄 수 있다.

| 스토리·커밋·MR | S15P31E111-55 · `c05f6d6` · 브랜치 `be-feature/S15P31E111-55-event-log` · MR 모름 (금요일에 채움) |
| 누가 정했나 | 모름 (금요일에 채움) |
| 바뀐 파일 | 6개 (+391/-4) `backend/contract/eventlog.py`, `backend/contract/tests/test_eventlog.py`, `backend/control/mqtt_log.py`, `backend/control/node.py`, `backend/control/tests/test_mqtt_log.py`, `backend/tests/test_main.py` |

<!-- post-commit 훅이 만든 빈 장. 모름 칸을 채운 뒤 이 줄은 지워도 된다. -->

## 상황
모름 (금요일에 채움)

## 고른 것
모름 (금요일에 채움)

## 버린 것
- 파일에 쓰기(--log PATH). 단말은 journald 로 모은다.
- logging 모듈. 필드를 지키려면 Formatter 를 따로 짜야 해서 지키는 곳이 둘이 된다.
- on_message 시각을 RECEIVED 사건에 싣기. node.py 와 시험 여러 곳이 바뀐다. mqtt_log.py 에 ❓ 로 남겼다.

## 근거
- SRS N-02 계측 로그 형식(git show 80e99d8:docs/01-requirements/srs.md), Jira S15P31E111-55 완료 조건.

## 다시 볼 조건
모름 (금요일에 채움)
