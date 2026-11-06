> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-184 결과

판: `be-feature/S15P31E111-184-reconnect-release` @ `a751045` (재현 시험 `e8d7cf2`, 수정 `a751045`). 기준 develop `6cc7930`. 11/06 오후 기준 develop 은 그대로다. push, MR, Jira 쓰기, Pi 접속은 하지 않았다.

## 결론

Will Delay 안에 돌아온 참여자 발언자는 이제 발언권을 내놓고 마이크를 열지 않는다. 재시작 3초에서 보내고 못 듣던 문장 2개가 0개가 됐다. AC 6개를 모두 채웠다. `pytest backend -q` 는 전용 브로커에서 1159 passed, skipped 0 이다. `check.sh` 는 실패 0 이다.

말을 되살린 것은 아니다. 조용히 사라지던 것을 단말이 「대기」로 보이게 바꿨다. 돌아온 뒤 친 문장은 다시 승인받기 전까지 나가지 않는다.

사람이 정할 것이 셋 있다.

1. **연결만 끊긴 경우도 내놓게 정했다.** 이 세션의 추천안이다. 짧은 TCP 끊김에도 다시 신청과 승인이 필요하다. 근거는 아래 「(나) 추천안」에 있다.
2. **진행자 재시작 결정 기록이 실제 동작과 다르다.** 기록은 「세션은 이어진다」고 적었다. 실측은 세션이 사라진다. 지시대로 동작은 안 바꿨다. 기록을 고칠지 동작을 고칠지 정해야 한다.
3. **화면 앱이 끝난 사유를 그리지 않는다.** 값은 웹소켓까지 온다. AC 5번은 값까지만 채웠다.

## 근거

### 지금 동작과 고친 동작

실제 mosquitto 2.0.18(e111.conf, 전용 포트), 단말 프로세스 3개(진행자 M, 말하는 A, 듣는 B), 가짜 B, 노트북 WSL2. 장면마다 3회다. 아래 값은 복귀·offline 시각을 빼면 3회 모두 같았다. 두 시각은 범위로 적었다. 원본: `table-before.txt`, `table-after.txt`, `matrix/`.

| 장면 | 판 | 실제 복귀 | 진행자 상태 | 돌아와서 마이크 | 돌아온 뒤 2문장 | B 재생 | 보내고 못 들음 | 마이크 닫혀 안 나감 |
|---|---|---|---|---|---|---|---|---|
| 재시작 3초 | 전 | 3.1초 | A 발언 중, 모름 | **열림** | 보냄, `duplicate` 2 | 0 | **2** | 0 |
| 재시작 3초 | 후 | 3.1초 | `revoke A disconnect` | 안 열림 | 안 나감 | 0 | 0 | 2 |
| 재시작 8초 | 전 | 8.1~8.8초 | Will 로 회수, offline 5.3~5.9초 | 안 열림 | 안 나감 | 0 | 0 | 2 |
| 재시작 8초 | 후 | 8.1초 | Will 로 회수, offline 5.1~6.0초 | 안 열림 | 안 나감 | 0 | 0 | 2 |
| 연결 끊김 3초 | 전 | 3.0초 | A 발언 중, 모름 | **열림** | 보냄, 재생 | 2 | 0 | 끊긴 동안 1 |
| 연결 끊김 3초 | 후 | 3.0초 | `revoke A disconnect` | 안 열림 | 안 나감 | 0 | 0 | 끊긴 동안 1, 돌아온 뒤 2 |
| 연결 끊김 8초 | 전 | 15.0초 | Will 로 회수, offline 5.5~5.7초 | 안 열림 | 안 나감 | 0 | 0 | 끊긴 동안 1, 돌아온 뒤 2 |
| 연결 끊김 8초 | 후 | 15.0초 | Will 로 회수, offline 5.8~5.9초 | 안 열림 | 안 나감 | 0 | 0 | 끊긴 동안 1, 돌아온 뒤 2 |
| 전달만 멈춤 3초 (추가) | 전·후 | 3.07초 | A 발언 중, 끊김 아님 | 닫힌 적 없음 | 보냄, 재생 | 2 | 0 | 0 |
| 전달만 멈춤 8초 (추가) | 전·후 | 8.07초 | A 발언 중, 끊김 아님 | 닫힌 적 없음 | 보냄, 재생 | 2 | 0 | 0 |

표를 읽는 법: 「보내고 못 들음」은 말한 사람이 나갔다고 믿는데 사라진 문장이다. 이것이 이번에 없앤 문제다. 「마이크 닫혀 안 나감」은 단말이 연결 끊김이나 대기로 보이는 동안 친 문장이다. 재시작 장면의 끊긴 동안은 프로세스가 없어 세지 않았다. 후에는 모든 장면에서 다시 신청하고 승인받으면 B 가 재생했다 (재생 1).

고친 뒤 복귀에서 진행자 회수까지 0.002~0.094초, B 가 알기까지 0.046~0.138초다. 다시 신청 전 마이크 열림은 6회 모두 0번이다 (`return-latency.txt`).

### 고친 곳

접속 뒤 첫 floor_state 가 나를 발언자로 적고 있으면 내놓는다.[^1] 진행자 쪽은 끊김 회수와 같은 값으로 알린다.[^2] 그래서 receive_filter, device_link, 화면, !88 판정을 고치지 않았다. LINK_UP 에서 참여자만 켜므로 진행자는 동작이 그대로다.[^3]

### (나) 추천안: 연결만 끊겨도 내놓는다

(가)와 근거가 다르다. 프로세스가 살아 있어 발화 번호가 이어진다. 고치기 전에도 돌아온 뒤 2문장이 재생됐다. 그래서 이어 말하게 두는 안도 근거가 있다. 그래도 내놓는 쪽을 골랐다.

- 끊긴 동안 친 문장은 전·후 모두 사라진다. 이어 주면 마이크가 다시 열려 말한 사람이 그 사실을 모른다.
- 복귀가 Will Delay 를 넘으면 어차피 회수된다. 내놓으면 3초와 8초의 결과가 같다.
- 비용이 걸리는 범위가 좁다. TCP 가 살아 있으면(전달만 멈춤 3·8초) 끊김 자체가 안 일어나 발언권을 잃지 않는다.

약점: 실제 Wi-Fi 에서 TCP 가 닫히는 일이 얼마나 잦은지 재지 않았다. 잦으면 다시 본다. 버린 안과 다시 볼 조건은 결정 기록에 있다: `../../decisions/2026-11-06-d89-link-return-gives-back.md`.

### 보낸 QoS 1 문장

TCP 를 멈춰 브로커에 안 닿게 한 뒤 끊었다. paho 가 복귀 때 다시 보낸다.

| 장면 | 이 브랜치 전·후 | !87 까지 합치면 |
|---|---|---|
| 끊김 3초 | 3.0초 늦게 B 재생 1 | 같다. 재생 1 |
| 끊김 8초 | 15.0초 늦게 B 재생 1 | 재생 0, `버림: disconnect` (!87 의 의도) |
| 재시작 | 프로세스가 없어 다시 보내지 않는다. 시험하지 않았다 | |

3초 장면에서 문장이 내놓기보다 먼저 닿는 이유: 복귀 문장은 접속 직후 보내고, 내놓기는 floor_state 를 받은 뒤 같은 TCP 로 보낸다. 브로커는 순서대로 처리한다 (`test_끊기는_순간_보낸_문장은_돌아올_때_한_번_재생된다`, !87 합친 트리에서 3회 재생 1).

### AC 대조

| AC | 상태 | 근거 |
|---|---|---|
| 재현 테스트 먼저, 고치기 전 fail 기록 (실제 브로커) | 됨 | `red-final.txt`: 3 failed, 4 passed. 커밋 `e8d7cf2` 가 먼저다. 통과한 넷은 진행자 동작과 끊긴 사이 승인을 지키는 시험이다 |
| 다시 켜진 발언자는 내놓고 마이크를 열지 않는다 | 됨 | `test_speaker_return_broker.py:170`, 표 |
| Wi-Fi 만 잠깐 끊긴 처리를 정하고 시험한다 | 됨, 단 TCP 중계로 | `test_speaker_return_broker.py:198`, 위 추천안. 실제 Wi-Fi 는 아니다 |
| 진행자 자신의 재시작은 유지하거나 달라진 점을 적는다 | 유지 | 진행자 네 장면 전·후 값 같음 (`table-before.txt`, `table-after.txt` modself·modpart), `test_speaker_return_broker.py:296` |
| 다른 단말 화면에 끝난 사유가 보이는 값으로 온다 | 값까지 | `FloorView.reason=disconnect` (`test_device_link.py` 돌아온 발언자의 끝난 사유), 웹소켓 `lastEndReason: "disconnect"` (`screen-ws-disconnect.txt`, 기존 시험 사본의 값만 바꿔 돌림). 화면 앱은 안 그린다 |
| 브로커 테스트와 backend 전체가 통과한다 | 됨 | `green-full-private-broker.txt`: 1159 passed, skipped 0, 경고 4. 경고 4는 기준선에도 같은 수다 |

### 검증

- 한 줄 변이 16건을 모두 잡았다. 15건은 단위 시험, 「진행자도 link_up」 1건은 브로커 시험만 잡는다 (`mutations.txt`). 원본 코드는 사본에서만 바꿨다.
- 브로커 시험 7건을 5번 연속 돌렸다. 모두 7 passed 다.
- `check.sh` 통과 8 · 주의 1 · 실패 0 (`check-final.txt`). 주의 1은 컨벤션 문서가 저장소에 없다는 것이다.
- CI 에는 mosquitto 가 없다. mosquitto 를 뺀 PATH 로 돌리면 새 브로커 시험 7건이 skip 되고 단위 시험은 돈다. CI 에서 지키는 것은 단위 시험과 메시지 왕복 시험이다 (`test_floor_link.py`).

### !86, !87 과의 겹침

두 MR 위에 쌓지 않았다. 임시 복제본에서만 합쳐 봤다 (`overlap.txt`).

| 합친 것 | 충돌 | 시험 |
|---|---|---|
| 이 브랜치 + !87 `550a637` | 없음 | 1175 passed (`merged-87.txt`) |
| 이 브랜치 + !87 + !86 `a1c32e8` | 3곳 | 풀고 나서 1261 passed (`merged-87-86-fixed.txt`, 전용 브로커) |

충돌 3곳 중 2곳이 이 브랜치와 !86 사이다. 뒤에 머지하는 쪽이 푼다.

- `control/floor_link.py:26` `RELEASE_REASONS`: 값 넷(self, timeout, device_fault, disconnect)을 다 둔다.
- `control/floor.py:109` `Release.reason` 주석: 합쳐 적는다.
- `control/floor.py:44` 는 !86·!87 끼리의 충돌이다. `test_button_press.py` 51건의 시험 준비도 그 둘 사이 문제다 (-168 기록과 같다).

이름이 비슷한 것이 하나 있다. !86 의 `LocalFloor.gave_up()`(무음·장치 실패로 스스로 반납)과 이 브랜치의 `give_back()`(돌아와서 내놓음)이다. 동작은 겹치지 않는다. 합친 트리에서 시험이 통과한다.

## 지시와 다르게 한 것

- **「끊김 3초」는 포트를 2.8초 닫았다.** paho 재시도가 약 1, 3, 7, 15초라 3.0초면 경합한다. 실제 복귀는 3.0초다. 8초는 8초 닫았고 15.0초에 돌아왔다.
- **표에 장면을 더했다.** 「전달만 멈춤 3·8초」와 진행자 장면 넷이다. 실제 Wi-Fi 에서는 TCP 가 안 닫힐 수 있어서다. 지시한 네 장면은 그대로 있다.
- **「잃은 발화 수」를 두 칸으로 나눴다.** 한 칸이면 후가 「0」으로 보여 실제보다 좋아 보인다.
- **연결 끊김 고치기 전 장면을 다시 쟀다.** 끊긴 동안 문장을 재려고 도구를 고친 뒤 cut3·cut8 을 다시 돌렸다. `matrix-before-cut.jsonl` 이 최종 값이다. `matrix-before.jsonl` 의 cut 줄에는 그 칸이 없다.
- **커밋을 둘로 나눴다.** 재현 시험, 수정 순서다. 지시문의 형식은 같다.
- **MR 초안을 RESULT 안이 아니라 파일로 뒀다.** `mr-body.md` 다. 아래에 명령이 있다.
- 공유 브로커 1883 대신 전용 브로커 결과로 판정했다. 다른 세션과 섞이기 때문이다 (아래).

## 사실과 다른 곳

- **`decisions/2026-10-30-moderator-restart-same-session.md`:** 「세션은 이어진다」고 적었다. 실측은 진행자 앱을 다시 켜면 세션이 없어진다. 모든 단말이 「세션 대기」로 간다 (`modself-restart3`, `modpart-restart3`, 전·후 같음).[^4] 그 기록의 「브로커 재시작 뒤 재구독」 근거는 진행자 앱 재시작과 다른 장면이다.
- **`decisions/2026-10-30-d89-revoke-on-return.md`:** 「끊겼다 3초 만에 돌아온 단말은 발화 번호가 1부터」는 재시작에만 맞다. 연결만 끊기면 번호가 이어진다 (cut3 전 `#1`~`#6`).
- **`ReconnectedScreen` 문구 「이전 화면으로 돌아갑니다」** (`frontend/src/i18n/strings.ts:73`): 이제 발언 중이던 사람은 대기 화면으로 간다. 범위 밖이라 안 고쳤다.
- **스킬 문서** `docs/05-plan/git-jira-convention.md` 는 저장소에 없다 (CLAUDE.md 의 10/27 결정과 같다). 라벨은 스크립트 기본값으로 점검했다.
- **공유 브로커:** 1883 에서 같은 코드가 1159 passed 도, 3 failed 도 나왔다. 실패 메시지에 다른 세션의 단말 번호(`ssafy-m1cf…`)가 섞였다. 그 시각 `review-mr86`·`review-mr87` 의 pytest 가 같은 포트를 썼다. 고치기 전 develop 사본도 같은 조건에서 4 failed 였다 (`shared-1883-note.txt`). 세션을 병렬로 돌릴 때 생기는 일이다. `E111_TEST_MQTT_PORT` 로 포트를 나누면 피한다.

## 확인하지 않은 것

- 실제 Wi-Fi 끊김에서 TCP 가 닫히는지, Pi 값 (지시문: Pi 접속 안 함). 노트북 프록시 값이다.
- 멘토 확인 (전이다. MR 초안에 적었다).
- D-89 ② 를 상해가 확인했는지. 결정 기록에는 「확인 대기」로 있고 Jira 에는 「결정」으로 있다.
- 내놓는 명령이 진행자에게 닿지 않는 경우. 코드로는 참여자 대기, 진행자 발언자로 남고 진행자 회수나 끼어들기로 풀린다. 재현하지 않았다.
- 진짜 B(device/), 실물 버튼, 화면 앱 실행. 가짜 B 와 웹소켓 단위 시험까지 봤다.
- 끊기는 순간 문장이 B 에 두 번 오는 이유. 전·후 모두 `버림: duplicate` 1회로 재생은 한 번이다. A 가 두 번 보내는지, 브로커가 두 번 주는지 가르지 않았다.
- 재시작 때 프로세스가 죽기 직전 문장. 이 장면은 재지 않았다.
- CI 파이프라인. push 하지 않아 안 돌았다.
- 전달 멈춤이 Keep Alive 를 넘는 경우 (이 표는 8초까지다). 기존 -100 실측 범위라 다시 재지 않았다.

## MR 초안

| 칸 | 값 |
|---|---|
| 제목 | `[be-feature] 돌아온 발언자는 발언권을 내놓고 마이크를 열지 않는다 (S15P31E111-184)` |
| 대상 | `develop` ← `be-feature/S15P31E111-184-reconnect-release` |
| 리뷰어 | ljb8512 |
| 라벨 | be, feature |
| 마일스톤 | M3 발언권·대기열 (id 830) |
| 예상 | 2h |
| 본문 | `mr-body.md` (멘토 확인 전이라고 적었다) |

미리보기까지 돌렸다 (`open-mr-preview.txt`, 실패 0). 올릴 때 사용자가 저장소 워크트리에서 실행한다.

```bash
bash ~/.claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M3 --estimate 2h \
  --title '돌아온 발언자는 발언권을 내놓고 마이크를 열지 않는다' \
  --body-file ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s184/mr-body.md --apply
```

Jira 는 이미 In Progress 다. 옮길 것이 없다. 머지 뒤 Done 은 사람이 옮긴다.

## 남긴 기록

- 티켓: `../../tickets/S15P31E111-184.md`, 목록 `../../tickets/README.md`
- 결정: `../../decisions/2026-11-06-d89-link-return-gives-back.md`, 목록 `../../decisions/README.md`
- 측정 도구: `rig.py`(장면), `table.py`(표), `mutations.py`(변이)
- 세션 임시 사본(`before`, `after`, `mc`, `mut`)은 scratchpad 에 있다. 저장소 워크트리는 깨끗하다.

[^1]: `backend/control/floor_link.py:243-247`
    ```python
    held = self.epoch is None or (self.session_id, self.turn) == (data["session_id"], data["turn"])
    if self._link_new and held and data["speaker"] == self.me:
        self._given_back = (data["session_id"], data["turn"])
        self._give_back_unsent = True
    self._link_new = False
    ```

[^2]: `backend/control/floor.py:225-229` (주석 한 줄 생략)
    ```python
    if floor.speaker == x and floor.turn == turn:  # 8. 다음 사람에게 넘기지 않는다
        floor = replace(floor, speaker=None)
        kind = Kind.REVOKE if reason == Reason.DISCONNECT else Kind.RELEASE
        return floor, _notice(floor, kind, x, reason)
    ```

[^3]: `backend/control/node.py:508-512` (주석 한 줄 생략)
    ```python
    if node.moderator:
        publish_state(node, client, node.moderator.snapshot())
    else:
        node.view.link_up()
    ```

[^4]: `backend/control/floor_link.py:180-182`. 판정 상태는 메모리에 있고 앱을 켤 때 새로 만든다.
    ```python
    def __init__(self, me, epoch=None):
        self.me = me
        self.floor = Floor(me)
    ```

DONE
