> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-167 결과

## 결론

지시대로 구현하고 커밋했다. 커밋은 `b094035` 하나이고 브랜치는 `be-feature/S15P31E111-167-button-press` 다. push, MR 생성, Jira 쓰기, Pi 접속은 하지 않았다.

`pytest backend -q`: 1220 passed, skipped 0. `check.sh`: 실패 0.

A 쪽은 끝났지만 참여자 버튼은 아직 실제로 동작하지 않는다. DeviceB 와 화면 서버가 이 사건을 올리지 않기 때문이다(-169). 장치 실패도 진행자 화면에 보이지 않는다. 화면 앱에 `lastEndReason` 을 그리는 곳이 없다.

사람이 볼 것 셋:

1. 화면 앱에 스토리가 하나 필요하다. `lastEndReason` 표시와 `wrong_state` 문구다. 지금은 -169 범위에도 없다.
2. -169 에 전할 것이 하나 있다. 모델 로드 실패를 `turn=None` 으로만 보내면 무음 한도까지 발언 중으로 남는다. 아래 「-169 에 넘길 것」을 본다.
3. Jira AC 와 지시문이 한 곳 다르다. 아래 「문서끼리 다른 곳」을 본다. Jira 는 고치지 않았다.

## 근거

### 넣은 것

| 무엇 | 자리 |
|---|---|
| `DeviceFault`, `FaultKind` | `backend/contract/events.py:479`, `:487` |
| `ButtonIntent`, `ButtonPress` | `backend/contract/events.py:589`, `:598` |
| `WRONG_STATE`, `NOT_MODERATOR` 문구 | `backend/contract/events.py:649-650` |
| `CommandResult` 설명과 타입 | `backend/contract/events.py:670`, `:688` |
| `ToControl` | `backend/contract/events.py:718`, `:724` |
| 「남은 둘」 갱신 | `backend/contract/events.py:47` |
| 기본값 규칙의 예외 | `backend/contract/events.py:67` |
| 참여자 판정 | `backend/control/node.py:396` `press_refusal` [^1] |
| 입구 분기 | `backend/control/node.py:413` `on_button`, `:495`, `:502` |
| 스스로 반납하는 길 묶음 | `backend/control/node.py:428` `release_floor` |
| 버튼 명령 보내기 묶음 | `backend/control/node.py:317` `send_button` |
| 사유 자리 | `backend/control/floor.py:45`, `backend/control/floor_link.py:26`, `backend/control/device_link.py:26` |
| 반납 직후 상태 | `backend/control/floor_link.py:294` `gave_up`, `backend/control/device_link.py:127` |

`backend/control/receive_filter.py` 는 고치지 않았다. 끼어들기만 버리므로(`:253`) `device_fault` 로 끝난 발언의 늦은 문장은 그대로 재생된다. 시험 `test_장치_실패로_끝난_발언의_문장은_다른_단말이_재생한다` 가 본다.

### 재현 시험을 먼저 넣은 순서

| 단계 | 명령 | 출력 | 원본 |
|---|---|---|---|
| 계약 전 | `pytest test_button_press.py test_events.py` | `ImportError`, 2 errors | `red-1-before-contract.txt` |
| 계약만 넣음 | 위에 `test_contract_reason.py`, `test_floor.py` 추가 | 69 failed, 191 passed | `red-2-contract-only.txt` |
| 구현 뒤 | `pytest backend -q -rs` | 1220 passed, skipped 0 | `green-full.txt` |

원본은 모두 이 폴더에 있다. 기준선(develop `d8e1fb5`)은 1134 passed, skipped 0 이다. 늘어난 86건 중 74건이 `backend/control/tests/test_button_press.py` 다.

경고 4건은 기준선에도 같은 수로 있었다. 끝 부분에 보이는 것은 gpiozero 의 `_blink_device` 스레드 예외다. 이 변경과 상관없다.

브로커: `/usr/sbin/mosquitto -c /etc/mosquitto/mosquitto.conf` 가 1883 에서 떠 있었다. 건너뛴 시험은 없다.

device 시험: 깨진 것이 없다. 고칠 목록도 없다.

### 시험 범위

- 참여자: 대기, 요청 중, 발언 중, 세션 전, 끊김 × 물리, 신청, 취소, 종료. 20칸이다.
- 진행자: 물리(켜기, 끄기, 끼어들기, 세션 전, 끊김), 뜻 셋 × 세션 전, 대기, 발언 중.
- 엇갈림: 무음 반납 뒤 종료, 끼어들기 뒤 종료, 버튼 신청 뒤 화면 신청, 버튼 취소 뒤 화면 취소, 승인과 엇갈린 취소(양쪽 순서와 진행자 쪽), turn 다른 종료, 재승인 뒤 늦은 종료.
- 물리 버튼에 `CommandResult` 없음: 표의 물리 칸 전부와 진행자 쪽에서 본다.
- 장치 실패: 발언 중, 대기, 요청 중, 세션 전, 늦은 번호, 번호 없음, 두 번, 진행자 자신, 진행자 화면 사유, 늦은 문장.

### 한 줄씩 망가뜨린 결과

사본에서 24건을 고쳐 돌렸고 23건을 잡았다(`mutations.txt`). 작업 트리는 고치지 않았다.

처음에는 22건이었다. 「반납 명령 QoS 0」을 못 잡아서 시험의 FakeClient 가 QoS 를 적게 고쳤다.

남은 1건은 `node.link_down` 만 뺀 것이다. 지금은 도달할 수 없는 상태다. `LINK_DOWN` 이 `link_lost()` 도 같이 부른다(`backend/control/node.py:571-572`). 지시문대로 조건은 두었고, 억지 상태를 만드는 시험은 쓰지 않았다.

### 실제 브로커로 돌린 것

전용 mosquitto 에 진행자와 참여자를 붙이고 B → A 입구로 사건을 넣었다. 24개 항목이 모두 통과했다(`two-devices.txt`, 스크립트 `two_devices.py`).

진행자 쪽 B 는 진짜 `ScreenServer` 에 사건을 넘겼고, 화면 봉투의 `lastEndReason` 이 `device_fault` 다. 저장소에는 넣지 않았다.

### 화면 앱 쪽 사실 (고치지 않음)

- `lastEndReason` 은 타입에만 있다. 그리는 곳이 없다. `git grep lastEndReason -- frontend/src` 는 `frontend/src/types/protocol.ts:28`, `:55` 두 줄뿐이다.
- `EndReason` 타입에 `device_fault` 가 없다(`frontend/src/types/protocol.ts:21`).
- `REJECT_REASON_KO`, `_EN` 에 `wrong_state` 가 없다(`frontend/src/i18n/strings.ts:12`, `:26`). 값이 없으면 배너를 안 그린다(`frontend/src/components/RejectionBanner.tsx:10`). 그래서 `wrong_state` 거부는 화면에 아무것도 안 뜬다. 코드를 읽고 쓴 것이고 화면 앱을 띄워 보지는 않았다.

### -169 에 넘길 것

- 모델 로드 실패: `DeviceFault(STT_LOAD, None)` 은 A 가 로그만 남긴다. 지시문의 「그 외는 로그만」대로다. B 는 그 뒤 `_asr` 를 끄고 마이크를 연다(`backend/device/device_b.py:454-461`). 그래서 다음 발언은 무음 한도까지 발언 중으로 남는다. 바로 반납시키려면 B 가 `MicOpen` 을 받았을 때 `DeviceFault(STT_LOAD, turn)` 을 보내야 한다.
- `ButtonPress` 는 기본값이 있어서, 화면 변환에서 `intent` 를 빠뜨리면 조용히 물리 버튼이 된다. 그러면 결과도 안 돌아가 `_pending` 에 남는다.
- 낡은 주석: `backend/device/device_b.py:75`, `:179-180`, `backend/device/screen_ws.py:133-138`. `device/` 는 범위 밖이라 두었다.

## 지시와 다르게 한 것

1. 지시문 할 일에 없는 `backend/control/fake_b.py` 주석 두 줄을 고쳤다. 지운 「남은 둘」을 가리키고 있었다. 동작은 그대로다.
2. 지시문에 없는 `LocalFloor.gave_up()` 을 더했다(`backend/control/floor_link.py:294`). 무음 반납 뒤 종료 장면에 필요했다. 비우면 종료, 취소, 물리 버튼이 반납을 한 번 더 보내고 화면 신청은 거부된다(`without-gave-up.txt`). 동작이 하나 바뀐다. 표준 오류의 「나: 대기」가 진행자 확인 뒤가 아니라 반납한 때 찍힌다.
3. 지시에 없는 실제 브로커 실행을 더했다. 결과물은 이 폴더에만 있다.
4. 결정 기록을 하나 더했다: `decisions/2026-11-06-give-up-judged-as-idle.md`. 저장소 밖이다. 사용자의 기존 작업 규칙을 따른 것이고 지시문에는 없다.

### 문서끼리 다른 곳

- Jira AC 는 상태가 안 맞으면 전부 `wrong_state` 로 읽힌다. 지시문은 끊김에 `disconnected`, 세션 전에 `no_session` 을 쓴다. 지시문을 따랐다. Jira 는 사람이 고칠지 정한다.
- 계약의 「기본값을 두지 않는다」와 `ButtonPress` 의 기본값이 어긋난다. 지시문과 결정 기록대로 기본값을 두고, 규칙에 예외를 적고, 시험 둘에서 뺐다(`backend/contract/events.py:67`, `backend/contract/tests/test_events.py`).

## 확인하지 않은 것

- 실물 버튼, 진짜 DeviceB, 화면 앱을 거친 경로. B 쪽 연결이 아직 없다(-169).
- 화면 봉투는 `_floor_message()` 로 읽었다. 진짜 WebSocket 으로 받아 보지 않았다.
- 엇갈림 장면의 실제 빈도.
- `verify-e111` 스킬은 돌리지 않았다. 대신 브로커 시험과 위 실행을 돌렸다.
- -168 과 합친 결과. 커밋 `14f2fe4` 와는 글자 충돌이 없다(`git merge-tree --write-tree`). 그 워크트리의 커밋 전 변경(`_local` 유지)은 넣어 보지 않았다. 그 변경이 들어오면 `gave_up` 도 같은 표시를 남기게 맞춰야 한다. 안 맞추면 무음·장치 실패 반납 뒤 옛 floor_state 에 마이크가 다시 열리는 일이 그대로 남는다. 이것은 코드를 읽고 판단한 것이다.
- ADR-0004 원문. 저장소에 없다. Jira 와 결정 기록의 문장만 봤다.
- 이정범 리뷰. 계약은 그 승인이 합의다(`backend/contract/events.py:17`).
- `/estimate 3h` 는 제가 넣은 임시값이다. 스토리 포인트 3 에서 그대로 옮겼다. MR 전에 고친다.
- 티켓 기록(`tickets/S15P31E111-167.md`)은 만들지 않았다. MR 을 만들 때 쓰는 문서다.

## MR 초안 (만들지 않음)

- 제목: `[be-feature] 참여자 버튼과 장치 실패를 계약 사건으로 받아 A 가 판정한다 (S15P31E111-167)`
- 대상: `develop`
- 리뷰어: `ljb8512`
- 라벨: `be`, `feature`
- 마일스톤: M3 발언권·대기열
- 형식 검사: `check.sh --title … --body mr-body.md` 실패 0 (`check.txt`). 본문 파일은 이 폴더의 `mr-body.md` 이고 아래와 같다.

[^1]: `backend/control/node.py:396-410`
    ```python
    def press_refusal(node, press):
        view = node.view
        status = view.status
        if node.link_down or status == DeviceStatus.DISCONNECTED:
            return RejectReason.DISCONNECTED
        if status == DeviceStatus.SESSION_WAIT:
            return RejectReason.NO_SESSION
        if press.intent is None:
            return None  # 물리 버튼. 뜻은 상태로 정한다
        if status not in INTENT_STATUS[press.intent]:
            return RejectReason.WRONG_STATE
        if press.intent == ButtonIntent.RELEASE and press.turn not in (None, view.turn):
            return RejectReason.STALE_TURN
        return None
    ```

```markdown
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-167
- 이어지는 스토리: S15P31E111-169 (DeviceB 입구 연결)

## 작업 내용

- 계약에 `ButtonPress`, `ButtonIntent`, `DeviceFault`, `FaultKind`, `wrong_state`, `device_fault` 를 추가했습니다. 이정범님 11/05 제안(사건 하나)에 화면 버튼의 뜻(`intent`)을 더한 모양입니다.
- 물리 버튼은 `intent` 없이 받아 A 가 상태로 뜻을 정합니다. 화면 버튼은 실은 뜻이 상태와 맞을 때만 받고, 아니면 `wrong_state` 로 거부합니다. 화면 취소가 발언 중에 닿으면 반납입니다.
- 진행자 단말의 물리 버튼은 `ModeratorButton` 으로 처리하고, `intent` 가 있으면 거부합니다. `CommandResult` 는 화면 버튼에만 돌려줍니다.
- `DeviceFault` 는 지금 열린 마이크의 발언 번호일 때만 `device_fault` 로 반납합니다. 그 밖에는 로그만 남깁니다. 진행자에게는 기존 `FloorView.reason` 경로로 갑니다.
- 무음·장치 실패로 반납한 직후의 누름도 B 에 알린 상태로 판정하도록 `LocalFloor.gave_up()` 을 더했습니다. 없으면 무음 반납 뒤 진행자 확인 전에 온 종료·취소·물리 버튼이 반납을 한 번 더 보내고, 화면 신청은 거부됩니다.
- `backend/device/`, `frontend/` 는 고치지 않았습니다.

## 완료 조건 (AC)

- [x] 계약에 `ButtonPress`, `ButtonIntent`, 장치 실패 사건을 추가하고 `ToControl`, `CommandResult.command` 에 넣는다
- [x] `RejectReason` 에 `wrong_state`, `EndReason` 에 `device_fault` 를 추가한다
- [x] 참여자 단말의 `ButtonPress` 를 처리한다. 화면 조작 일괄 거부 문구를 고친다
- [x] 진행자 단말의 물리 버튼은 `ModeratorButton` 으로 처리하고, `intent` 가 있으면 거부한다
- [x] 물리 버튼은 `CommandResult` 를 돌려주지 않는다
- [x] 입력 × 역할 × 상태 조합과 엇갈림 장면을 단위 테스트로 확인한다
- [ ] 계약 MR 의 리뷰어에 이정범을 지정한다 (MR 만들 때)

## 검증

- `.venv/bin/python -m pytest backend -q -rs`: 1220 passed, skipped 0 (mosquitto 1883 실행 중). 기준선 1134 passed. device 테스트는 깨진 것이 없습니다.
- 재현 순서: 계약 전 ImportError, 계약만 넣은 뒤 69 failed, 구현 뒤 전부 pass.
- 한 줄 변이 24건 중 23건을 테스트가 잡습니다. 남은 1건(`node.link_down` 만 뺌)은 지금 도달할 수 없는 상태입니다. `LINK_DOWN` 이 `link_lost()` 도 함께 부릅니다.
- 전용 mosquitto 에 진행자·참여자를 붙여 B → A 입구로 사건을 넣어 봤습니다. 24개 항목이 통과했고 화면 봉투의 `lastEndReason` 이 `device_fault` 입니다. 노트북에서 스크립트로 넣은 것이고 저장소에는 없습니다.
- 실물 버튼, 진짜 DeviceB, 화면 앱을 거친 경로는 돌려 보지 않았습니다 (-169).

## 리뷰 포인트

- 이정범님: `contract/events.py` 는 함께 합의하는 자리입니다. `ButtonPress` 만 기본값이 있습니다. 칸이 비어 있는 것이 물리 버튼이라는 뜻이라 규칙에 예외를 적었습니다. -169 에서 화면 버튼에 `intent` 를 빠뜨리면 조용히 물리 버튼이 되니 그 자리를 같이 봐 주세요.
- 모델 로드 실패: `DeviceFault(STT_LOAD, None)` 은 A 가 로그만 남깁니다. 그 뒤 승인된 발언을 바로 반납시키려면 -169 에서 `MicOpen` 을 받았을 때 `DeviceFault(STT_LOAD, turn)` 을 보내야 합니다. `None` 만 보내면 무음 한도까지 발언 중으로 남습니다.
- 화면 앱은 `lastEndReason` 을 그리는 곳이 없고 `wrong_state` 문구가 없습니다. 이 MR 뒤에도 진행자 화면에 장치 실패가 보이지 않습니다. 화면 쪽 스토리가 필요합니다.
- `turn` 없는 종료는 재승인 뒤 늦게 오면 새 발언을 끝냅니다. 테스트 `test_재승인_뒤_늦은_종료는_번호가_있어야_거른다` 가 이 한계를 적어 둡니다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [ ] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)

/assign me
/label ~be ~feature
/milestone %"M3 발언권·대기열"
/estimate 3h
```

## MR (2026-11-06, 사용자 승인 뒤 MR.md 대로)

MR URL: https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/86

- 위 「MR 초안」은 MR 전 판이다. 올라간 본문은 이 폴더의 `mr-body.md` 이고, GitLab 에서 다시 읽어 파일과 같은 것을 확인했다(`mr-86.json`).
- 커밋: rebase 로 `b094035` → `a1c32e8`. 기준은 develop `6cc7930` 이다. 새로 들어온 것은 frontend(-180)뿐이고 backend 차이는 없다.
- rebase 뒤 `pytest backend -q -rs`: 1220 passed, skipped 0, mosquitto 1883 실행 중(`green-full-rebased.txt`). `check.sh`: 실패 0(`check-rebased.txt`).
- GitLab 값: 라벨 be·feature, 마일스톤 M3 발언권·대기열, 담당 dev.pelikan, 리뷰어 ljb8512, 예상 3h, squash 켬, 병합 가능, 충돌 없음.
- 리뷰 포인트에 -169 로 넘길 것 둘(`ButtonPress` 기본값, `STT_LOAD` turn None)을 넣었다.
- 티켓 기록: `~/1557591/job/projects/S15P31E111/tickets/S15P31E111-167.md`, 같은 폴더 README 목록에 한 줄.
- Jira 쓰기와 merge 는 하지 않았다. Jira 는 이미 In Progress 다.

초안과 달라진 것:

- MR 제목은 초안과 다르다. 지시한 명령에 `--title` 이 없어 Jira 제목에서 나왔다: `[be-feature] 참여자 입구 계약과 A 판정: 버튼 Event, 화면 요청·취소·반납, 장치 실패 반납 (S15P31E111-167)`. 커밋 제목은 초안 그대로다.
- 초안 끝의 quick action 줄을 뺐다. 스크립트가 같은 값을 API 필드로 넣는다.
- 리뷰 포인트에 -168 과 `gave_up` 을 맞출 일을 한 줄 더했다.

파이프라인 274202 (`a1c32e8`): success. lint, test-backend, eval-dry, eval-asr-dry 통과. eval-mt-pi 는 수동 작업이라 돌지 않았다(`pipeline-274202.txt`).

## FE -185 보고 대조 (2026-11-06)

대상: `S15P31E111-185 반영 보고.md`. 대조 기준은 MR !86 의 `a1c32e8` 이다.

결론: 보고서에 적힌 값과 이름은 백엔드 코드와 모두 맞다. 다만 FE 코드는 읽지 못했다. 보고서가 기준으로 든 `bc561d5` 는 저장소에도 GitLab 에도 없다. 그래서 이 대조는 보고서 글과 develop 의 화면 타입까지다.

사용자 보고 둘:

1. FE 코드 미확인: `bc561d5` 조회는 404 이고, 브랜치 `fe-feature/S15P31E111-185-floor-reasons-silence` 와 그 MR 은 0건이다. Jira -185 는 To Do 다. push 되면 다시 대조할 수 있다.
2. 값은 맞지만 보고서 설명과 동작이 어긋나는 곳이 하나 있다. 아래 「맞지 않는 곳」을 본다.

### 맞는 것

| 이름 | 백엔드 | 보고서 | 결과 |
|---|---|---|---|
| `wrong_state` | `backend/contract/events.py:650` | 0절, 3·4절 | 같음 |
| `device_fault` | `backend/contract/events.py:92`, `backend/control/floor.py:45` | 0절, 2절 | 같음 |
| `lastEndReason` | `backend/device/screen_ws.py:598`, `:635` | 2절 | 같음 |
| `EndReason` 값 7개 | `backend/contract/events.py:81` | 2절 표 7개 | 집합이 같음 |
| `RejectReason` 값 12개 | `backend/contract/events.py:641` | develop 화면 타입 11개 + `wrong_state` | 집합이 같음 |
| `command.rejected` 의 `reason`, `cmd_id` | `backend/device/screen_ws.py:532-534`, `:538` | 3·4절 코드 | 같음 |
| `SILENCE_LIMIT_S` | `backend/control/device_link.py:24` (-167 10.0, !87 -168 20.0) | 1절 정규식 | 보고서 정규식으로 10.0, 10.0, 20.0 을 읽음 |
| `MicOpen.silence_limit_s` | `backend/contract/events.py:144` | 부탁 절 | 같음 |
| 지우는 자리 | `backend/device/screen_ws.py:368`, `:373`, `:383` | 2절 인용 | 줄이 맞음 |

집합 비교 원본: `fe-185-contract-check.txt`, 스크립트 `fe185_check.py`. develop 화면 타입에 없는 백엔드 값은 `device_fault`, `wrong_state` 하나씩이고, 보고서가 더한 값과 같다.

### 맞지 않는 곳

보고서 2절은 「다음 사람이 말하기 시작하면 이 문구도 없어집니다」라고 적었다. `barge_in` 은 그렇지 않다. 끼어들기는 끝난 사유와 새 발언자를 한 번에 알리므로 값이 안 지워진다 [^2].

진행자 Node 와 진짜 `ScreenServer` 로 돌린 결과다:

| 사건 | `currentSpeaker` | `lastEndReason` |
|---|---|---|
| 승인 | ssafy-02 | 없음 |
| 끼어들기 | ssafy-01 | `barge_in` |
| 진행자 반납 | 없음 | `self` |

보고서대로 「발언자 없음」 자리에만 그린다면, `barge_in` 문구 「진행자 발언으로 끊겼습니다」는 진행자 대기열 화면에 뜨지 않는다. 발언자가 없어질 때는 값이 이미 `self` 다. 이 판단은 보고서의 설명을 근거로 한 것이다. FE 코드는 못 읽었다. `device_fault`, `moderator` 는 같은 실행에서 발언자 없음과 함께 왔고, `timeout`, `disconnect` 는 돌리지 않았다.

`barge_in` 표시는 Jira -185 의 선택 항목이고 AC 가 아니다. 그대로 둘지는 사람이 정한다.

### 확인하지 않은 것

- `bc561d5` 의 실제 코드: `protocol.ts`, `strings.ts`, `HostScreen.tsx`, `sessionStore.tsx`, `vite.config.ts`.
- 보고서의 빌드 결과(10, 20, 빌드 실패). 정규식만 Python 으로 돌렸고 vite 빌드는 하지 않았다.
- 화면을 띄워 받아 본 것. 진짜 WebSocket 으로 받아 본 것.

### 낡은 말 (고치지 않음)

- MR !86 리뷰 포인트와 `tickets/S15P31E111-167.md` 의 「화면 쪽 스토리가 필요합니다」는 -185 가 생겨 낡았다. 이번 요청이 대조뿐이라 두었다.
- 보고서의 「-167의 `screen_ws.py`」: -167 은 이 파일을 고치지 않았다. 줄 번호는 develop 과 같아 대조에는 영향이 없다.

MR 댓글, Jira 쓰기, 코드 변경은 하지 않았다.

[^2]: `backend/device/screen_ws.py:367-373`
    ```python
    if event.ended is not None and event.reason is not None:
        self._last_end = event.reason.value
    elif event.speaker is not None:
        self._last_end = None
    ```

DONE
