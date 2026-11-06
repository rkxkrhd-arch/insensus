> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-184
- 결정: D-89 ② (2026-10-30). 멘토 확인 전입니다

## 작업 내용

- Will Delay(5초) 안에 돌아온 참여자 발언자는 발언권을 내놓고 마이크를 열지 않습니다. 접속 뒤 첫 floor_state 가 나를 발언자로 두면 `floor_release(reason=disconnect)` 를 보냅니다 (`control/floor_link.py:243`, `control/node.py:455`)
- 진행자는 이것을 `revoke {단말} disconnect` 로 알립니다. Will 회수와 같은 값이라 receive_filter, 화면, !88 판정은 고치지 않았습니다 (`control/floor.py:228`)
- 연결만 끊겼다 돌아온 경우도 내놓습니다. 끊긴 동안 말이 사라지는데 마이크가 다시 열려 사람은 모르고 이어 말합니다. 다만 끊긴 사이 새로 승인됐으면 발언 번호가 달라 그대로 말합니다
- 진행자 단말은 달라지지 않았습니다. 판정하는 쪽이라 `link_up` 을 부르지 않습니다 (`control/node.py:512`)
- `floor_release` 의 사유에 `disconnect` 가 늘었습니다. 새 값은 없고 받는 명령의 범위만 넓어졌습니다 (`control/floor_link.py:26`)
- Will Delay 값, 화면 앱은 고치지 않았습니다

## 완료 조건 (AC)

- [x] 재현 테스트를 먼저 넣고 고치기 전 fail 을 기록한다 (실제 브로커)
- [x] 다시 켜진 발언자가 첫 상태를 받으면 발언권을 내놓고 마이크를 열지 않는다
- [x] Wi-Fi 만 잠깐 끊긴 발언자의 처리를 정하고 시험한다 (TCP 중계로 시험했습니다. 실제 Wi-Fi 는 아래)
- [x] 진행자 단말 자신의 재시작은 기존 동작을 유지하거나 달라진 점을 적는다 (달라진 점 없음)
- [x] 다른 단말 화면에 끝난 사유가 보이는 값으로 온다 (`lastEndReason: "disconnect"` 까지 확인. 화면 앱이 아직 이 값을 그리지 않습니다)
- [x] 브로커 테스트와 backend 전체 테스트가 통과한다

## 검증

- `.venv/bin/python -m pytest backend -q -rs`: 1159 passed, skipped 0, 경고 4 (develop `6cc7930` 위, 전용 mosquitto). 이 변경 전 1134 passed
- 고치기 전 fail: `test_speaker_return_broker.py` 3 failed, 4 passed. 셋 다 `발언권: revoke … disconnect` 가 3초 안에 안 나옵니다. 통과한 넷은 진행자 동작과 끊긴 사이 승인을 지키는 시험입니다
- 한 줄 변이 16건을 모두 테스트가 잡았습니다
- 실제 mosquitto 2.0.18, 단말 프로세스 3개, 장면마다 3회. 표의 값은 3회가 같았습니다

| 장면 | 판 | 진행자 발언자 | 돌아와서 마이크 | 돌아온 뒤 2문장 | B 가 못 들은 문장 |
|---|---|---|---|---|---|
| 재시작 3초 | 전 | A 유지 | 열림 | 보냄, duplicate 2 | 2 |
| 재시작 3초 | 후 | 회수 | 안 열림 | 마이크 닫힘 2 | 0 |
| 재시작 8초 | 전 | 회수 (Will) | 안 열림 | 마이크 닫힘 2 | 0 |
| 재시작 8초 | 후 | 회수 (Will) | 안 열림 | 마이크 닫힘 2 | 0 |
| 연결 끊김 3초 | 전 | A 유지 | 열림 | 보냄, 재생 2 | 0 |
| 연결 끊김 3초 | 후 | 회수 | 안 열림 | 마이크 닫힘 2 | 0 |
| 연결 끊김 8초 | 전 | 회수 (Will) | 안 열림 | 마이크 닫힘 2 | 0 |
| 연결 끊김 8초 | 후 | 회수 (Will) | 안 열림 | 마이크 닫힘 2 | 0 |

- 연결 끊김 장면은 끊긴 동안 친 문장 1개가 전·후 모두 마이크가 닫혀 사라집니다. 후에는 돌아온 뒤 문장도 나가지 않지만 단말이 대기로 보입니다. 조용히 사라지던 것이 보이게 바뀐 것이고, 말을 되살린 것은 아닙니다
- TCP 를 연 채 전달만 3초·8초 멈추면 단말과 브로커 모두 끊김을 모릅니다. 전·후 같습니다. 발언자 유지, 그동안의 문장은 풀릴 때 한 번 재생됩니다
- 복귀에서 진행자 회수까지 0.002~0.094초 (노트북)
- Pi 에서는 돌리지 않았습니다

## 리뷰 포인트

- 연결만 끊겨도 내놓는 것이 맞는지 봐 주세요. 이어 말하게 두면 다시 신청은 필요 없지만, 끊긴 동안 말이 사라진 것을 말한 사람이 모릅니다. 멘토 확인 전입니다
- 내놓는 명령이 진행자에게 닿지 않으면 참여자는 대기, 진행자는 발언자로 남습니다. QoS 1 이고, 진행자 회수나 끼어들기로 풀립니다. 이 경우는 재현하지 않았습니다
- 화면 앱은 `lastEndReason` 을 읽지 않습니다 (`frontend/src/types/protocol.ts:28`, `:55` 외에 쓰는 곳이 없습니다). `ReconnectedScreen` 의 「이전 화면으로 돌아갑니다」(`frontend/src/i18n/strings.ts:73`)도 이제 발언 중이던 사람에게는 맞지 않습니다. 이번 범위 밖이라 두었습니다
- !86, !87 과 겹칩니다. !87 은 충돌이 없습니다. !86 은 두 줄이 충돌합니다
  - `control/floor_link.py:26` `RELEASE_REASONS` 는 값 넷을 다 둡니다
  - `control/floor.py:109` `Release.reason` 주석은 합쳐 적습니다
- 셋을 합친 트리: 1261 passed (!86·!87 끼리의 `floor.py:44` 충돌과 `test_button_press.py` 시험 준비를 로컬에서 풀었습니다)
- !87 을 합치면 8초 끊김에서 끊기는 순간 문장은 15초 늦게 도착해 `버림: disconnect` 입니다 (!87 의 의도). 3초 끊김에서는 내놓기보다 먼저 도착해 그대로 재생됩니다
- `test_speaker_return_broker.py` 의 7건은 CI 에 mosquitto 가 없어 skip 됩니다. 브로커 없는 판정 시험은 `test_floor_link.py`, `test_device_link.py` 에 따로 있습니다
- 기존 시험 둘을 바꿨습니다. `test_브로커와_끊기면_…` 은 돌아온 발언자의 마이크가 다시 열리는 것을 고정하고 있어 이름과 기대를 바꿨습니다. `test_링크가_끊겼다_돌아오면_같은_seq_의_retained_를_받는다` 는 같은 seq 를 받는 것만 보도록 상태에서 발언자를 뺐습니다

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
