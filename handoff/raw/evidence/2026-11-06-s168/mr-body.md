> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-168
- 관련 요구사항: F-07-R10(무음 한도), F-07-R13(늦은 발화)

## 작업 내용

- 무음 한도를 10초에서 20초로 늘린다 (`control/device_link.py:24`). 쉬지 않고 말하면 글자가 늦게 나와 말하는 중에 반납됐다
- 본인 반납이 반영되기 전 floor_state 로 마이크가 다시 열리지 않는다 (`control/floor_link.py:249`). 반납한 (세션, 발언 번호)에서 나를 발언자로 두는 상태면 표시를 유지하고, 상태가 다음으로 넘어가면 푼다
- 진행자 조작을 첫 접속 전에 받지 않는다 (`control/node.py:149`). 받아들이면 화면에는 세션이 열렸는데 참여자는 모른다
- 끊김으로 회수된 발언의 늦은 문장을 버린다 (`control/receive_filter.py:258`). 끊긴 단말의 QoS 1 문장이 재접속 뒤에 와 지난 말이 재생됐다. 로그 사유는 `disconnect` 다
- common.json 은 틀린 키만 기본값을 쓰고 키마다 경고한다 (`control/settings.py:80`). 값 하나 때문에 브로커 주소까지 localhost 로 돌아갔다. 파일을 못 읽으면 지금처럼 통째로 무시하고, device.json 을 읽는 `read_config` 는 바꾸지 않았다
- 무음 값 10초를 박아 둔 주석을 「무음 한도」로 고친다 (`control/floor.py:8`, `:44`, `contract/events.py:457`, `:464`). 주석만 바꾼다

## 완료 조건 (AC)

- [x] 각 문제의 재현 테스트를 먼저 넣고, 고치기 전 fail 을 기록한다
- [x] 다섯 항목을 고치고 backend 테스트 전체가 통과한다
- [x] device.json 을 읽는 read_config 는 지금처럼 전체 무시를 유지한다
- [x] infra/device-config.md 의 관련 문구를 고치고 손정민에게 알린다 (문구는 고쳤다. 알림은 인프라 담당 변경으로 해당 없음)
- [ ] 쉬지 않는 긴 발언에서 20초가 충분한지 Pi 값을 -156 의 무음 시나리오에 남긴다 (Pi 에서 아직 안 쟀다)

## 검증

- `.venv/bin/python -m pytest backend -q`: develop `6cc7930` 위로 rebase 한 뒤 1150 passed, skipped 0 (mosquitto 켠 상태). 이 스토리 전 `d8e1fb5` 는 1134 passed
- 고치기 전 fail: 무음 `silence_limit_s=10.0 != 20.0`, 재개방 `MicOpen(4)` 가 한 번 더 나감, 접속 전 `['session_start', 'resync'] != ['resync', 'session_start']`, 늦은 발화 `PLAY != DROP`, common.json `host` 가 localhost 로 돌아감
- 아래 노트북 실행은 rebase 전에 돌렸다. rebase 로 들어온 것은 화면 앱 커밋뿐이고, 그 뒤 바뀐 것은 주석뿐이다
- 노트북 실행(브로커 1 + 단말 3, stdin 으로 조작): 무음 반납은 마지막 발화 뒤 20.021초
- 노트북 실행: 말하는 단말을 SIGSTOP 으로 멈춰 회수시킨 뒤 SIGCONT. 끊긴 동안 만든 문장이 재접속 뒤 다른 단말에 도착했다. 고친 판은 `버림: disconnect` 로 재생 0번, 이 항목만 끈 판은 두 단말에서 1번씩 재생. 2회 시도 중 2회째에 재현했다. 1회째는 보내는 쪽이 먼저 막았다
- 노트북 실행: 브로커 없이 진행자를 켜고 `/start` → `그대로: /start (disconnected)`. `keepalive_s` 를 0 으로 준 common.json → 경고 한 줄, `TCP 연결 실패: 127.0.0.1:1` (파일의 주소를 유지)
- Pi 와 실물 버튼에서는 돌리지 않았다

## 리뷰 포인트

- 늦은 문장 폐기는 10/28 결정(「끼어들기만 버린다」, F-07-R13)을 바꾼다. 끊김 회수만 더했고 진행자 회수는 그대로 재생한다. 재접속 뒤 온 QoS 1 문장의 처리는 멘토 질문 2번으로 남아 있다. 지금 판단은 「늦은 재생보다 손실이 낫다」다. 답이 다르면 `control/receive_filter.py:258-259` 를 되돌린다
- 무음 20초의 근거: 무음은 마지막 STT 결과 시각으로 잰다. VAD 는 말이 쉬거나 최대 15초가 되면 구간을 닫는다. 11/04 Pi 측정에서 쉬지 않은 26.8초 발언의 첫 결과가 17.47초, 다음이 +10.50초였다 (`device/silence.py:37-39`). 그래서 10초면 말하는 중에 반납된다. 17.47초 기준 20초의 여유는 2.53초다. 충분한지는 Pi 에서 아직 안 쟀다 (-156 무음 시나리오). 옛 SRS 의 F-07-R10 은 10초이고, 잴 기준 자체는 멘토 질문 1번에 있다
- 시간 초과 반납의 재개방은 남겼다. `DeviceLink.held` 는 다음 floor_state 에 풀린다. `test_시간_초과_반납_뒤에도_진행자가_발언자로_두면_마이크를_다시_연다` 가 이 동작을 고정한다. 본인 반납과 맞출지 의견을 주세요
- 화면 앱의 10 고정값은 별도 처리한다. 그 전까지 「침묵 15/10초」로 보인다. develop `6cc7930` 기준 자리: `frontend/src/i18n/strings.ts:63`, `:80`, `:115`, `:132`, `frontend/src/screens/ParticipantScreen.tsx:160`, `frontend/src/v2/i18n.ts:17`, `:56`, `frontend/src/v2/screens/SpeakingScreen.tsx:43`
- AC 의 손정민 알림은 인프라 담당 변경으로 해당 없음
- `device/silence.py:35-47` 의 주석은 device 쪽이라 두었다. 10초 전제 문구가 남아 있다
- !86 (-167) 과 겹친다. 뒤에 머지하는 쪽이 고친다. 로컬에서 합쳐 돌려 봤다
  - `control/floor.py:44` 가 한 줄 충돌한다. `TIMEOUT` 줄은 이 MR 것을 쓰고, 아래에 `DEVICE_FAULT` 줄을 둔다
  - `link_down=True` 때문에 !86 의 `test_button_press.py` 51건이 fail 한다. LINK_UP 없이 누름을 넣는 시험이다. `run()` 과 `moderator()` 에서 `node.link_down = False` 로 준비만 바꾸면 74 passed 다. 합친 트리 전체는 1235 passed
- 본인 반납 명령이 진행자에게 닿지 않으면 마이크는 닫힌 채로 있고 표시는 대기다. 전에는 다음 floor_state 에 다시 열렸다. 버튼 두 번(요청 → 취소) 이나 진행자 회수로 풀린다
- 받는 단말도 같이 끊겨 회수 알림을 못 받으면 늦은 문장은 아직 재생된다. resync 에는 끝난 이유가 없다
- `link_down=True` 로 기존 테스트 14건이 깨졌다. 모두 LINK_UP 없이 진행자 조작을 넣는 테스트라 준비만 바꿨다. 단정은 그대로다. 브로커 테스트는 resync 를 기다리므로 그대로 통과한다

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
