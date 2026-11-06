> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-184 돌아온 발언자 회수 (브랜치 be-feature/S15P31E111-184-reconnect-release)
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s184/RESULT.md (마지막 줄 DONE). Jira 본문의 AC 를 따른다. 결정 기록: ~/1557591/job/projects/S15P31E111/decisions/2026-10-30-d89-revoke-on-return.md

## 먼저 볼 것
- `backend/control/floor_link.py` LocalFloor, `backend/control/device_link.py`(sync, _end_reason), `backend/control/node.py`(LINK_UP·LINK_DOWN, on_state), `backend/control/presence.py`, `backend/control/floor.py`(Release, Disconnect, Reconnect, _resync), `backend/control/receive_filter.py`.
- 지금 동작을 먼저 실제 브로커로 재현한다. 두 경우를 나눈다: (가) 프로세스 재시작 3초: 발화 번호가 1부터 다시 시작한다(node.py 머리 주석). (나) 프로세스는 살고 연결만 3초 끊김: 발화 번호가 이어진다. 결정 기록의 근거는 (가)다. (나)도 내놓게 할지는 근거를 적어 추천안으로 정한다. 보낸 QoS 1 문장의 처리도 함께 본다.

## 만들 것
재현 테스트 먼저. 사유는 기존 값으로 끝나게 한다(새 값이 필요하면 이유를 적고 계약을 최소로 넓힌다). 참고: !87(-168)이 receive_filter 에서 disconnect 로 끝난 발언의 늦은 문장을 버린다. !86(-167)이 node.py, device_link.py 를 고쳤다. 기준은 최신 origin/develop 이고, 겹치면 최소로 고쳐 겹침을 RESULT 에 적는다. 두 MR 위에 쌓지 않는다.
진행자 단말 자신이 발언 중 재시작하는 경우(2026-10-30-moderator-restart-same-session.md)는 동작을 바꾸지 않는 쪽을 기본으로 하고 달라지면 적는다.

## 검증
실제 mosquitto 로 재시작 3초·8초, 연결 끊김 3초·8초. 각 표: 진행자 상태, 마이크 열림, 받는 단말 재생 수, 잃은 발화 수. 고치기 전과 후를 나란히. `pytest backend -q`(skipped 확인), `check.sh`. 한 줄을 망가뜨려 fail 을 확인한다.

## 규칙
CLAUDE.md, .claude/rules/evidence.md 를 따른다. 커밋 `[be-feature] 요약 (S15P31E111-184)`, Claude 서명 금지. **push, MR 생성, Jira 쓰기, Pi 접속은 하지 않는다.** MR 초안은 RESULT 에 적는다(리뷰어 ljb8512, 라벨 be·feature, 마일스톤 M3). 티켓 기록 tickets/S15P31E111-184.md + README, 결정 기록 한 장. 보고: 결론 → 근거 → 지시와 다르게 한 것 → 확인하지 않은 것. 멘토 확인 전이라는 점을 MR 초안에 적는다.
