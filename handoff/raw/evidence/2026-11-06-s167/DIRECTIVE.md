> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-167 참여자 입구 계약과 A 판정 (브랜치 be-feature/S15P31E111-167-button-press, 기준 develop d8e1fb5)
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s167/RESULT.md

## 왜
`--mic --play` 에서 참여자가 발언을 요청할 수 없다. 계약에 넘길 사건이 없다. 11/06 결정: `~/1557591/job/projects/S15P31E111/decisions/2026-11-06-button-press-one-event-with-intent.md` 를 먼저 읽는다. 이정범 원문과 초안 코드: `/mnt/c/Users/SSAFY/Downloads/보낼것_be-a_계약과_A에서_고칠_것.md`.

## 할 일
재현 테스트를 먼저 넣고 fail 을 본 뒤 구현한다.
1. `backend/contract/events.py`
   - `class ButtonIntent(str, Enum)`: request, cancel, release
   - `@dataclass(frozen=True) class ButtonPress: intent: ButtonIntent | None = None; turn: int | None = None` (B → A. intent None = 물리 버튼)
   - 장치 실패 사건: `FaultKind`(mic_open, stt_load), `DeviceFault(kind, turn: int | None)` (B → A)
   - `ToControl`, `CommandResult.command` 타입, `RejectReason.WRONG_STATE = "wrong_state"`, `EndReason.DEVICE_FAULT = "device_fault"`
   - 문구 수정: `NOT_MODERATOR` 주석(`:554`), `CommandResult` 설명(`:574`). 머리의 「남은 둘」(`:44-46`) 갱신. 사건 절의 주석 양식(누가·스레드·언제·왜·버린 대안)을 따른다.
   - `contract/tests/test_events.py` SAMPLES, `floor.Reason` 값 일치(`control/tests/test_contract_reason.py`)
2. `backend/control/node.py`: `on_device` 에 `ButtonPress` 분기.
   - 참여자: link_down 또는 DISCONNECTED → disconnected. 세션 전 → no_session. intent 가 있고 상태가 안 맞으면 wrong_state. 허용 상태: request=IDLE, cancel=REQUESTING 또는 SPEAKING, release=SPEAKING. intent=release 이고 turn 이 있고 다르면 stale_turn. 그 뒤 `view.button()`, `run_command` 의 참여자 가지와 같은 방식으로 QoS 1 publish. 중복되면 헬퍼로 묶는다.
   - 진행자: intent None → `moderate(node, client, ModeratorButton(), ...)`. intent 있음 → wrong_state.
   - 결과: intent 가 있을 때만 `CommandResult` 를 보낸다. 물리 버튼은 보내지 않는다.
   - `DeviceFault`: 발언 중(turn 일치)이면 사유 device_fault 로 반납하고 mic 를 닫는다. 그 외는 로그만. 진행자 화면 표시는 기존 change.reason 경로로 전달되게 하고, 사유 처리 자리(`control/floor.py Reason`, `control/device_link.py` KEPT 등, `control/receive_filter.py`)를 확인한다. 지나친 설계를 하지 않는다.
3. `backend/device/` 와 `frontend/` 는 고치지 않는다(-169, -165 몫). 사건이 늘어 깨지는 device 테스트가 있으면 고치지 말고 목록만 보고한다.

## 테스트 (parametrize)
참여자: 대기/요청 중/발언 중/세션 전/끊김 × 물리/신청/취소/종료. 진행자: 물리/신청. 엇갈림: 무음 반납 뒤 종료, 끼어들기 뒤 종료, 버튼 신청 뒤 화면 신청, 버튼 취소 뒤 화면 취소, 승인과 엇갈린 취소, turn 다른 종료. 물리 버튼에 CommandResult 없음. 장치 실패(발언 중/대기). 한 줄씩 망가뜨려 fail 하는지 몇 곳 확인한다.

## 끝날 때
`pytest backend -q` 통과, `scripts/check.sh` 통과, 커밋. MR 초안(본문)은 RESULT.md 에 적되 만들지 않는다. 리뷰어는 ljb8512, 라벨 be·feature, 마일스톤 M3.
## 공통 규칙
- 이 워크트리 브랜치에서만 고친다. develop 체크아웃은 읽기만 한다. CLAUDE.md 와 .claude/rules/evidence.md 를 따른다.
- Python: `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt` (없으면). 테스트: `.venv/bin/python -m pytest backend -q`. 브로커 테스트를 건너뛰지 않게 mosquitto 를 띄운 상태인지 확인하고, skipped 수를 보고한다.
- 커밋은 해도 된다: `[분류] 요약 (S15P31E111-N)`, Claude 서명 금지. **push, MR 생성, MR 댓글, Jira 쓰기, Pi 접속은 하지 않는다.**
- 코드 주석은 주변 코드 수준과 말투에 맞춘다. 범위 밖 파일을 고치지 않는다.
- 비밀번호·토큰을 파일과 명령줄에 쓰지 않는다.
- 보고 형식: 결론 → 근거(path:line, 명령과 출력) → 지시와 다르게 한 것 → 확인하지 않은 것. 결과는 지시문에 적힌 RESULT.md 에 쓰고 마지막 줄을 DONE 으로 한다. 같은 요약을 터미널에도 낸다.
- 다른 세션이 다른 스토리를 병렬로 고친다. 겹치는 파일은 최소로 고친다. 막히면 추측으로 넓히지 말고 RESULT.md 에 적고 멈춘다.
