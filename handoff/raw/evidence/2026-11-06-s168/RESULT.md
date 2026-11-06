> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-168 결과

**지금 상태: MR [!87](https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/87) 열림. 맨 아래 「MR 단계 결과」가 이 문서의 앞 내용보다 우선한다.**

아래 절은 MR 전에 쓴 것이다. 판: `be-fix/S15P31E111-168-floor-settings` @ `724be70`, 기준 develop `d8e1fb5`. 커밋 해시와 화면 앱 행 번호는 그 판 기준이다.

## 결론

다섯 항목을 모두 고쳤다. `pytest backend -q`는 1150 passed, skipped 0이다. `check.sh`는 실패 0이다.

AC 5개 중 4개가 끝났다. 남은 1개는 사람 몫이다: Pi 값 남기기. 손정민 알림은 인프라 담당 변경으로 해당 없다 (MR.md).

머지 전에 볼 것이 셋 있다.

1. **20초는 옛 SRS의 10초와 다르다.** 옛 SRS에서 10초의 출처는 F-07-R10과 `[멘토 #1]`이다. D-03은 "진행자 발언에도 적용하나" 항목이다. 그래서 스토리의 "D-03 확인"으로는 질문이 풀리지 않는다.
2. **항목 4는 이전 결정을 뒤집는다.** 옛 SRS의 F-07-R13 행과 10/28·10/29 결정 기록은 "끼어들기만 버린다, 끊김은 재생한다"이다.
3. **시간 초과 반납에는 같은 재개방이 남았다.** 기존 테스트가 이 동작을 고정한다. 그래서 바꾸지 않았다.

## 근거

### 항목별

| 항목 | 커밋 | 고친 곳 | 재현 테스트 | 고치기 전 fail | fail 기록 |
|---|---|---|---|---|---|
| 무음 한도 | `14f2fe4` | `control/device_link.py:24` | `test_device_link.py:162` | `silence_limit_s=10.0 != 20.0` | `red-1-silence.txt` |
| 반납 후 재개방 | `8563685` | `control/floor_link.py:232,249-251,295`[^1] | `test_floor_link.py:274,283,291`, `test_device_link.py:470` | `MicOpen(4)` 한 번 더 | `red-2-reopen.txt` |
| 접속 전 조작 | `2be8945` | `control/node.py:149` | `test_node.py:626` | `['session_start','resync'] != ['resync','session_start']` | `red-3-before-connect.txt` |
| 늦은 발화 | `7bf414f` | `control/receive_filter.py:68,258-259`[^2] | `test_receive_filter.py:298,308`, `test_device_link.py:368` | `PLAY != DROP` | `red-4-late-utterance.txt` |
| common.json | `724be70` | `control/settings.py:80-105`[^3], `infra/device-config.md:88-89` | `test_settings.py:183,193,205` | host 가 localhost 로 돌아감 | `red-5-common-json.txt` |

fail 기록 파일은 이 폴더에 있다. `node.py`는 `:149` 한 줄만 바꿨다. `:500`은 이미 첫 LINK_UP에서 False로 바꾼다.

- AC 3 (`read_config` 전체 무시 유지): `control/settings.py:64`는 바꾸지 않았다. `test_settings.py:61`이 그대로 통과한다.
- 본인 반납·시간 초과·진행자 회수의 PLAY: `test_receive_filter.py:291`이 그대로 본다.
- 끊김을 PLAY로 고정하던 파라미터 1건은 뺐다. 항목 4의 의도된 변경이다.
- 수정 전에도 통과한 `test_floor_link.py:308`(표시를 푸는 조건) 등 6건이 빈 시험이 아닌지 변이로 봤다. 표시를 풀지 않으면 4 failed. 발언자·세션·발언 번호 조건을 하나씩 빼면 각 1 failed.

### 전체 시험

```
$ .venv/bin/python -m pytest backend -q -rs
1150 passed, 4 warnings in 83.58s      # skipped 0. 기준선 d8e1fb5: 1134 passed, 4 warnings
$ pgrep -a mosquitto
217 /usr/sbin/mosquitto -c /etc/mosquitto/mosquitto.conf     # 127.0.0.1:1883
$ bash .claude/skills/e111-workflow/scripts/check.sh --title '...' --body mr-body.md
통과 11 · 주의 0 · 실패 0
```

경고 4건은 `test_gpio_led.py`, `test_screen_ws.py`에서 나온다. 수는 기준선과 같다. 이 스토리와 무관한 파일이다. 원본: `pytest-final.txt`, `check-final.txt`.

### `link_down=True` 로 깨진 테스트 14건

전부 의도된 변경으로 판단했다. 첫 조작이 `disconnected`로 거부되어 뒤 단정이 무너졌다(`link-down-breakage.txt`). 전부 접속 뒤의 규칙을 보는 테스트이고, 접속 전 동작을 고정한 테스트는 없었다. 그래서 준비만 바꿨다: `moderator()` 도우미(`test_node.py:413`, `test_device_link.py`)가 `link_down=False`인 진행자를 만든다. **기존 단정은 하나도 바꾸지 않았다.**

| 테스트 | 보는 것 |
|---|---|
| `test_device_link` 진행자_단말은_대기열에_요청이_있으면_알린다 | 대기열 표시 |
| `test_device_link` 진행자_단말도_자기_세션의_시작과_끝을_알린다 | 세션 사건 순서 |
| `test_device_link` 진행자의_무음_신호는_진행자_단말에서_바로_반납한다 | 진행자 시간 초과 |
| `test_device_link` 화면_조작은_B_입구로_받아_판정하고_결과를_하나_돌려준다 | 결과 1개, `no_session` |
| `test_node` 진행자는_명령을_판정해_retained_로_알린다 | 명령 판정 |
| `test_node` 진행자_버튼은_끼어들기이고_진행자가_발화를_보낸다 | 끼어들기 |
| `test_node` 진행자_거부는_보내지_않고_그대로라고_찍는다 | `not_in_queue` 거부 |
| `test_node` 옛_취소가_QoS_1_로_다시_와도_새_발언을_끝내지_않는다 | 명령 중복 |
| `test_node` 진행자는_다른_자리에서_온_명령을_버린다 | 토픽·sender 검사 |
| `test_node` 진행자는_화면_조작_다섯을_판정해_알리고_조작마다_결과를_하나_돌려준다 | 화면 조작 다섯 |
| `test_node` 회수를_두_번_눌러도_그_사이_승인된_다음_발언자는_회수하지_않는다 | 회수 대상 검사 |
| `test_node` 같은_발언_번호의_토글은_한_번만_바꾸고_승인_뒤_늦게_온_토글은_끼어들지_않는다 | 토글 발언 번호 |
| `test_node` 발언자가_offline_이면_회수하고_online_이면_다시_알린다 | 처리표 #9·#14 |
| `test_node` 대기열의_단말이_offline_이면_뺀다 | 처리표 #10 |

브로커 테스트는 깨지지 않았다. `발언권: resync`를 기다린 뒤 `/start`를 보낸다(`test_node_broker.py:171`). 화면 앱에는 이 거부 문구가 이미 있다(`frontend/src/i18n/strings.ts:22`, develop).

### 실제 프로세스 (노트북, 브로커 1 + 단말 3)

증거 폴더는 `evidence/verify-e111/`이다. 고친 판은 `20261106-105958`이다.

- **무음 20초:** `ssafy-03.log` `11:00:00.546 보냄 #1` → `11:00:20.567 보냄: floor_release timeout`. 차이 20.021초.
- **늦은 문장, 고친 판:** ssafy-02를 SIGSTOP으로 멈췄다. 회수된 뒤 SIGCONT로 깨웠다. 2회 시도 중 2회째에 재현했다. `ssafy-02.log:74 연결 없음 #2` → `:77 접속: Success` → `ssafy-03.log:49 11:01:35.147 버림: disconnect`, `ssafy-01.log:45` 도 같다. 재생은 셋 모두 0번이다. 1회째는 보내는 쪽이 먼저 막았다(`못 보냄: 마이크 닫힘`).
- **늦은 문장, 대조 판 `20261106-110210`:** 항목 4만 끄고 같은 장면을 돌렸다. `ssafy-03.log:27 [ssafy-02] 늦은 문장 2`, `ssafy-01.log:28`. 재생 1번씩이다. 이 판은 커밋된 코드가 아니다. 폴더에 `NOTE-대조판.txt`를 남겼다.
- **접속 전 조작 · common.json:** 브로커 없이 진행자를 켰다(`no-broker-moderator.txt`).

```
공통 설정 무시: common.json mqtt.keepalive_s 값이 틀림, 기본값을 쓴다
TCP 연결 실패: 127.0.0.1:1 (다시 시도함)      # 파일의 host·port 를 유지했다
그대로: /start (disconnected)
```

- **그대로 동작:** 요청·승인·발화 정확히 한 번, 본인 반납 후 재요청·재승인, 강제 종료 회수와 재접속(`20261106-105958/scene.txt`).

### 고치지 않은 경계 동작

세 장면을 실제 코드로 돌렸다(`edge-cases.txt`, `edge_cases.py`).

- **A. 본인 반납 명령이 사라진 경우:** 마이크는 닫힌 채 표시는 대기다. 전에는 다음 floor_state에 다시 열렸다. 버튼 두 번(요청 → 취소)이나 진행자 회수로 풀린다. 항목 2의 대가다.
- **B. 받는 단말도 같이 끊겨 회수 알림을 못 받은 경우:** 늦은 문장은 **아직 재생된다**. 스냅숏의 `change`는 resync라 끝난 이유가 없다(`control/receive_filter.py:183-187`). 범위 밖으로 두고 보고한다.
- **C. 시간 초과 반납 뒤 같은 발언의 floor_state:** `['MicOpen','MicClose','MicOpen']`. 마이크가 다시 열린다[^4]. `test_device_link.py:494`가 이 동작을 고정한다. 의견: 본인 반납과 맞추는 쪽이 낫다. 20초 무음 뒤 다른 참여자의 요청 하나로 마이크가 열리기 때문이다. 다만 그 테스트의 결정을 뒤집는 일이라 사용자 결정이 필요하다.

### 화면 앱의 10초 고정값 (develop `d8e1fb5`, 고치지 않음)

- `frontend/src/i18n/strings.ts:64`, `:81`, `:119`, `:136`
- `frontend/src/screens/ParticipantScreen.tsx:155` `progress={silenceSec / 10}`. 상한이 없다
- `frontend/src/v2/i18n.ts:17`, `:57`
- `frontend/src/v2/screens/SpeakingScreen.tsx:43` `Math.min(1, silenceSec / 10)`
- `frontend/README.md:38` 설명 글
- Jira 댓글의 `frontend/src/state/sessionStore.tsx:105`는 지금 해당하지 않는다. `3f22348`에는 `Math.min(10, …)`이 있었다. `d8e1fb5`에는 없다. 지금은 서버 값을 쓴다(`:108`).

### 10초를 전제하는 주석 (고치지 않음)

- `backend/device/silence.py:37`, `:42`, `:45`, `:97`. 지시대로 보고만 한다. `:45`의 "D-03(한도 10초)"는 위 결론 1번과 어긋난다.
- `backend/control/floor.py:8`, `:44`
- `backend/contract/events.py:457`, `:464`. -167이 고치는 파일이다.
- `backend/device/tests/test_silence.py:259`
- 테스트의 `LIMIT = 10.0`(`test_device_link.py`, `backend/tests/test_device_b_end_to_end.py:33`)과 `MicOpen(1, 10.0)`(`test_device_b.py`)은 값을 직접 넘긴다. 기본값과 무관하다. 그대로 뒀다.
- 저장소 밖: 개인 스킬 `verify-e111/features/silence-timeout.md`의 `--timeout 15`는 이제 실패한다. `--timeout 25`가 필요하다. 고치지 않았다.

## 지시와 다르게 한 것

- **CLAUDE.md와 다르게 옛 문서를 읽었다.** CLAUDE.md는 `docs/...`를 찾지 말고 사용자에게 물으라고 한다. 승인 질문 없이 진행하라는 지시라서, 결정 기록과 `floor.py:5`가 가리킨 `ee2224e`를 읽기만 했다. 코드에는 쓰지 않았다. MR 초안의 F-07-R10·F-07-R13은 이 옛 판 기준이다. evidence.md 규칙대로 출처 확인을 부탁한다.
- **"사유 값 갱신"을 새 값으로 해석했다.** `barge_in`을 함께 쓰지 않고 `Reason.DISCONNECT = "disconnect"`를 더했다. 로그에서 가르기 위해서다. `eval`, `sim`, `infra`, `frontend/src`에서 이 사유 글자를 읽는 곳은 없다.

지시에 없지만 더한 것:

- verify-e111 rig 실행과 SIGSTOP 재현. 이 RUN의 단말에만 신호를 보냈고 `down`에서 남은 프로세스 없음을 확인했다.
- 변이 시험과 대조 판을 위해 `floor_link.py`, `receive_filter.py`를 잠깐 고치고 `git checkout --`로 되돌렸다. 지금 트리는 깨끗하고, 되돌린 뒤 전체 시험을 다시 돌렸다.
- 결정 기록 3장: `decisions/2026-11-06-late-utterance-drop-disconnect.md`, `-silence-limit-20s.md`, `-release-hold-until-moved.md`. 목록 3줄. 저장소 밖이다.
- `open-mr.sh` 미리보기(읽기만). 기본 초안 `/tmp/e111-mr/be-fix__S15P31E111-168-floor-settings.md`를 `mr-body.md`와 같게 맞췄다.

## 미해결

- **D-03 원문 미확인.** 팀 보관본을 보지 않았다. 옛 판에는 `ee2224e:docs/01-requirements/srs.md:1208` "진행자 발언에도 무음 10초 시간 초과 적용 ⚠️ D-03"이라고 적혀 있다. 10초 자체는 같은 파일 `:502`(`[멘토 #1]`), `:1228`(F-07-R10), `:623`(F-01-AC6)에 있다.
- **20초가 Pi에서 충분한지 미측정.** `device/silence.py:38`의 쉬지 않는 26.8초 발언에서 첫 글자가 17.47초다. 이 값 기준 여유는 2.53초다. 의견: VAD 끊는 길이가 15초(`:45`)라서 받아 적기가 느린 Pi에서는 여유가 더 적을 수 있다. 그래서 측정이 먼저다.
- F-07-R13을 바꿀지. 옛 표(`ee2224e:docs/01-requirements/srs.md:993`)와 이 구현이 다르다.
- 시간 초과 쪽 재개방(C)을 맞출지.

## 확인하지 않은 것

- 팀 보관본의 F-07-R10, F-07-R13, D-03 지금 문구.
- Pi, 실물 버튼, 진짜 B, 화면 앱에서의 동작. 전부 노트북 가짜 B로만 돌렸다.
- 재개방(항목 2)을 실제 프로세스로 돌리지 않았다. 브로커가 같은 PC라 경합을 사용자 길로 못 만든다. 단위 시험만 있다.
- 늦은 문장을 실제 네트워크 단절로 재현하지 않았다. SIGSTOP으로 대신했다.
- ~~`silence.py:38`의 17.47초를 어느 기기에서 쟀는지.~~ MR 단계에서 확인했다. 11/04 Pi 측정이다 (`reports/2026-11-06/src/mentoring.tex:87`).
- 2026-11-05 시험 4회차 잘림이 무음 반납 때문인지. 로그를 보지 않았다.
- `ParticipantScreen.tsx:155`의 progress가 1을 넘을 때 화면 모양.
- ~~-167과 합친 결과.~~ MR 단계에서 돌렸다. 맨 아래 「MR 단계 결과」를 본다. `send_button`이 `view.button()`을 불러 항목 2가 적용된다.
- 다른 세션의 -156 사본 판(`evidence/2026-11-06-s156/run3-limit20-copy/verdict.md`, PASS 94·FAIL 0, 20.030초)은 코드가 `7f92510c0ec9`라 이 브랜치의 근거로 쓰지 않았다.

## MR 초안 (MR 전 판)

MR 전에 쓴 초안이다. 실제로 올린 본문은 `mr-body.md`다. 그 파일에는 rebase 뒤 값과 MR.md의 리뷰 포인트가 들어 있다.

리뷰어 `ljb8512` · 라벨 `be`, `fix` · 마일스톤 M3 발언권·대기열 · 예상 2h.

제목: `[be-fix] 발언권·설정 수정: 무음 한도 20초, 반납 후 mic 재개방, 접속 전 조작, 늦은 발화, common.json (S15P31E111-168)`

````markdown
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-168
- 관련 요구사항: F-07-R10(무음 한도), F-07-R13(늦은 발화)

## 작업 내용

- 무음 한도를 10초에서 20초로 늘린다 (`control/device_link.py:24`). 쉬지 않고 말하면 글자가 늦게 나와 말하는 중에 반납됐다
- 본인 반납이 반영되기 전 floor_state 로 마이크가 다시 열리지 않는다 (`control/floor_link.py:249`). 반납한 (세션, 발언 번호)에서 나를 발언자로 두는 상태면 표시를 유지하고, 상태가 다음으로 넘어가면 푼다
- 진행자 조작을 첫 접속 전에 받지 않는다 (`control/node.py:149`). 받아들이면 화면에는 세션이 열렸는데 참여자는 모른다
- 끊김으로 회수된 발언의 늦은 문장을 버린다 (`control/receive_filter.py:258`). 끊긴 단말의 QoS 1 문장이 재접속 뒤에 와 지난 말이 재생됐다. 로그 사유는 `disconnect` 다
- common.json 은 틀린 키만 기본값을 쓰고 키마다 경고한다 (`control/settings.py:80`). 값 하나 때문에 브로커 주소까지 localhost 로 돌아갔다. 파일을 못 읽으면 지금처럼 통째로 무시하고, device.json 을 읽는 `read_config` 는 바꾸지 않았다

화면 앱의 10초 고정값은 이 MR 에서 고치지 않았다. 고칠 자리는 리뷰 포인트에 적었다.

## 완료 조건 (AC)

- [x] 각 문제의 재현 테스트를 먼저 넣고, 고치기 전 fail 을 기록한다
- [x] 다섯 항목을 고치고 backend 테스트 전체가 통과한다
- [x] device.json 을 읽는 read_config 는 지금처럼 전체 무시를 유지한다
- [ ] infra/device-config.md 의 관련 문구를 고치고 손정민에게 알린다 (문구는 고쳤다. 알리는 일이 남았다)
- [ ] 쉬지 않는 긴 발언에서 20초가 충분한지 Pi 값을 -156 의 무음 시나리오에 남긴다 (Pi 에서 아직 안 쟀다)

## 검증

- `.venv/bin/python -m pytest backend -q`: 1150 passed, skipped 0 (mosquitto 켠 상태). 기준선 d8e1fb5 는 1134 passed
- 고치기 전 fail: 무음 `silence_limit_s=10.0 != 20.0`, 재개방 `MicOpen(4)` 가 한 번 더 나감, 접속 전 `['session_start', 'resync'] != ['resync', 'session_start']`, 늦은 발화 `PLAY != DROP`, common.json `host` 가 localhost 로 돌아감
- 노트북 실행(브로커 1 + 단말 3, stdin 으로 조작): 무음 반납은 마지막 발화 뒤 20.021초
- 노트북 실행: 말하는 단말을 SIGSTOP 으로 멈춰 회수시킨 뒤 SIGCONT. 끊긴 동안 만든 문장이 재접속 뒤 다른 단말에 도착했다. 고친 판은 `버림: disconnect` 로 재생 0번, 이 항목만 끈 판은 두 단말에서 1번씩 재생
- 노트북 실행: 브로커 없이 진행자를 켜고 `/start` → `그대로: /start (disconnected)`. `keepalive_s` 를 0 으로 준 common.json → 경고 한 줄, `TCP 연결 실패: 127.0.0.1:1` (파일의 주소를 유지)
- Pi 와 실물 버튼에서는 돌리지 않았다

## 리뷰 포인트

- 늦은 발화: 옛 SRS 표(F-07-R13)는 끼어들기만 버리고 다른 종료는 재생한다. 이 MR 은 끊김 회수도 버린다. 진행자 회수는 그대로 재생한다
- 무음 한도: 옛 SRS 의 F-07-R10 은 10초다. 20초로 올려도 되는지 같이 봐 주세요
- 시간 초과 쪽(`DeviceLink.held`)은 바꾸지 않았다. `test_시간_초과_반납_뒤에도_진행자가_발언자로_두면_마이크를_다시_연다` 가 이 동작을 고정한다. 그래서 시간 초과 뒤에는 같은 재개방이 남아 있다. 본인 반납과 맞출지 의견을 주세요
- 본인 반납 명령이 진행자에게 닿지 않으면 마이크는 닫힌 채로 있고 표시는 대기다. 전에는 다음 floor_state 에 다시 열렸다. 버튼 두 번(요청 → 취소) 이나 진행자 회수로 풀린다
- 받는 단말도 같이 끊겨 회수 알림을 못 받으면 늦은 문장은 아직 재생된다. resync 에는 끝난 이유가 없다
- `link_down=True` 로 테스트 14건이 깨졌다. 모두 LINK_UP 없이 진행자 조작을 넣는 테스트라 준비만 바꿨다. 단정은 그대로다. 브로커 테스트는 resync 를 기다리므로 그대로 통과한다
- 화면 앱은 머지 뒤 「침묵 15/10초」로 보인다. 고칠 자리: `frontend/src/i18n/strings.ts:64,81,119,136`, `frontend/src/screens/ParticipantScreen.tsx:155`, `frontend/src/v2/i18n.ts:17,57`, `frontend/src/v2/screens/SpeakingScreen.tsx:43`

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [ ] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
````

[^1]: `backend/control/floor_link.py:248-251` (`724be70`). 나를 발언자로 두는 같은 발언이면 표시를 유지한다.
    ```python
    # 반납이 닿기 전에 낸 floor_state 는 아직 나를 발언자로 둔다. 이것으로 표시를 지우면 마이크가 다시 열린다 (-168)
    if self.speaker != self.me or (self.session_id, self.turn) != self._released:
        self._local = None
        self._released = None
    ```

[^2]: `backend/control/receive_filter.py:256-259` (`724be70`).
    ```python
    elif known[1] == EndReason.BARGE_IN:  # F-07-R13
        return Judgement(Verdict.DROP, Reason.BARGE_IN)
    elif known[1] == EndReason.DISCONNECT:  # 재접속 뒤에 온 지난 말이다 (S15P31E111-168)
        return Judgement(Verdict.DROP, Reason.DISCONNECT)
    ```

[^3]: `backend/control/settings.py:88-92`, `:101-103` (`724be70`). 지시의 `:88`, `:98` 자리다. `:84`의 파일 전체 무시는 그대로다.
    ```python
    if not isinstance(section, dict):
        problem = f"{group} 가 dict 아님, 기본값을 쓴다"
        if problem not in problems:  # 묶음 안의 키마다 같은 줄을 남기지 않는다
            problems.append(problem)
        continue
    ...
    if not ok:
        problems.append(f"{group}.{key} 값이 틀림, 기본값을 쓴다")
        continue
    ```

[^4]: `backend/control/device_link.py:119`, `:126` (`724be70`, 바꾸지 않음). 키가 (epoch, seq)라서 다음 floor_state에 풀린다.
    ```python
    self.held = (view.epoch, view.seq)
    ...
    if view.status == DeviceStatus.SPEAKING and self.held == (view.epoch, view.seq):
        return DeviceStatus.IDLE
    ```

## MR 단계 결과 (MR.md 지시, 2026-11-06)

### 결론

MR !87을 열었다. 판 `550a637`, 기준 develop `6cc7930`. rebase 뒤 `pytest backend -q`는 1150 passed, skipped 0이다. Jira 쓰기와 merge는 하지 않았다.

**!86(-167)과 겹친다. 뒤에 머지하는 쪽이 고쳐야 한다.** 고치지 않으면 `test_button_press.py` 51건이 fail 한다. MR 리뷰 포인트에 적었다.

### 근거

```
$ git range-diff d8e1fb5..724be70 origin/develop..HEAD~1     # 다섯 커밋 모두 "=" (내용 같음)
14f2fe4 → 4706616 무음 한도
8563685 → 98065bc 반납 후 재개방
2be8945 → 30bf7fd 접속 전 조작
7bf414f → 24c83a1 늦은 발화
724be70 → c5c8b71 common.json
         + 550a637 주석을 「무음 한도」로 (floor.py:8, :44, events.py:457, :464)
$ .venv/bin/python -m pytest backend -q -rs     # mosquitto pid 217, 127.0.0.1:1883
1150 passed, 4 warnings in 89.82s               # skipped 0. 경고는 test_gpio_led.py 4건
$ check.sh                                      # 통과 8 · 주의 1 · 실패 0 (주의: 컨벤션 문서가 저장소에 없다)
$ open-mr.sh ... --body-file mr-body.md         # 미리보기: 통과 12 · 주의 1 · 실패 0
$ open-mr.sh ... --apply                        # MR !87 생성, 예상 시간 2h 기록
```

GitLab API로 다시 읽은 값: opened · develop ← `be-fix/S15P31E111-168-floor-settings` · 라벨 `be`, `fix` · 마일스톤 M3 발언권·대기열 · 담당자 `dev.pelikan` · 리뷰어 `ljb8512` · 예상 2h · squash · `mergeable` · 원격 `550a637` = 로컬 · 본문의 개인 경로·도구 이름 0건. Jira는 In Progress 그대로다. 원본: `pytest-rebased.txt`, `check-rebased.txt`, `open-mr-preview.txt`, `open-mr-apply.txt`.

리뷰 포인트의 출처:

- 멘토 질문 2번: 「재접속 뒤 온 QoS 1 문장을 어떻게 처리할까?」 (`reports/2026-11-06/src/mentoring.tex:132`). 1번은 잴 기준이다 (`:131`).
- 무음 20초의 근거: 11/04 Pi 측정, 쉬지 않은 26.8초 발언의 첫 결과 17.47초 (`mentoring.tex:87`, `device/silence.py:37-39`).

**!86과 합친 시험** (로컬 임시 트리에서만. 지금은 지웠다. !86 브랜치는 건드리지 않았다):

- `git merge-tree --write-tree HEAD be-feature/S15P31E111-167-button-press` → `control/floor.py` 충돌 1건. 원인은 `550a637`의 `:44` 주석과, !86이 바로 아래 넣은 `DEVICE_FAULT` 줄이다. 주석 커밋을 빼면 충돌이 없다. 지시가 그 줄을 지정해서 커밋을 유지했다.
- 충돌을 풀고 돌리면 54 failed: `test_button_press.py` 51건, `test_node_broker.py` 3건 (`merged-with-167.txt`). 브로커 3건은 임시 트리에 `infra/`를 안 풀어서 난 것이다.
- `test_button_press.py`의 `run()`과 `moderator()`에 `node.link_down = False`를 넣으면 74 passed (`merged-167-button-setup-fixed.txt`). 합친 트리 전체는 1235 passed, skipped 1 (`merged-167-full.txt`). skipped는 `ai/`를 안 풀어서다.
- 그래서 51건은 시험 준비 문제다. 제품 코드의 의미 충돌은 나오지 않았다.

### 지시와 다르게 한 것

- 없다. 지시에 없지만 더한 것은 !86과 합친 시험, 결정 기록 3장의 해시·출처 갱신, 이 문서 앞부분의 낡은 문구 정정이다.
- AC 4번을 `[x]`로 표시하고 「알림은 인프라 담당 변경으로 해당 없음」을 적었다.

### 다음 할 일 (사람)

- !86과 !87의 머지 순서를 정한다. 뒤에 머지하는 쪽에 위 두 가지(`floor.py:44`, `test_button_press.py` 준비)를 넘긴다. 끝나는 조건: 둘 다 머지한 develop에서 `pytest backend -q`가 통과한다.
- 머지 뒤 Jira를 Done으로 옮긴다. 지금 Jira는 이미 In Progress라 옮길 것이 없다.
- 머지 전에 `/spend`로 실제 시간을 적는다.
- -156 무음 시나리오에서 20초 Pi 값을 잰다 (AC 5번). -156 AC 문구는 아직 「무음 10초」다.
- 화면 앱의 10 고정값 담당을 정한다.

### 확인하지 않은 것

- 티켓 기록의 「본인」 칸. Jira와 지시문에서 확인한 일만 적었다. 더 한 일이 있으면 더해 달라.
- GitLab CI 결과. `detailed_merge_status`가 `mergeable`인 것만 봤다.
- 새 인프라 담당이 누구인지와 그에게 common.json 문구 변경을 알릴지.

티켓 기록: `~/1557591/job/projects/S15P31E111/tickets/S15P31E111-168.md`, README 목록에 한 줄 더했다.

MR: https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/87

## 화면 빌드 정규식 확인 (-185 FE 보고, 2026-11-06)

### 결론

**지금 줄은 화면 빌드 정규식에 맞다.** `backend/control/device_link.py:24`에서 값 20을 읽는다. 이름과 위치는 바꾸지 않았다. 코드 변경과 커밋은 없다. MR 댓글과 Jira 쓰기도 하지 않았다.

화면의 10 고정값은 -185가 맡았다. !87 머지 뒤 `frontend/dist`를 다시 빌드해야 20이 보인다.

### 근거

FE 보고 50행의 정규식을 node v24로 돌렸다. 원본: `fe-185-regex.txt`, `check_fe_regex.mjs`.

```
정규식 /^SILENCE_LIMIT_S\s*=\s*(\d+(?:\.\d+)?)/m
!87 HEAD 550a637: 값 20 · 맞는 줄 [24] · 잡힌 글자 "SILENCE_LIMIT_S = 20.0"
!87 원격:         값 20 · 맞는 줄 [24] · 잡힌 글자 "SILENCE_LIMIT_S = 20.0"
워크트리:         값 20 · 맞는 줄 [24] · 잡힌 글자 "SILENCE_LIMIT_S = 20.0"
develop 6cc7930:  값 10 · 맞는 줄 [24] · 잡힌 글자 "SILENCE_LIMIT_S = 10.0"
```

- 맞는 줄은 파일에 하나뿐이다. `:52`의 `silence_limit_s=SILENCE_LIMIT_S`는 줄 머리가 아니라 잡히지 않는다.
- 파이썬이 읽은 값도 20.0이다. 화면에는 `Number("20.0")`이라 20으로 간다.
- 파일 경로 `frontend/` 기준 `../backend/control/device_link.py`가 이 브랜치에 있다.
- FE 보고 63·64행의 값(develop 10, -168 20)과 같다.

대조 줄로 검사가 실패할 수 있음을 확인했다.

| 줄 | 결과 |
|---|---|
| `SILENCE_LIMIT = 20.0` | 찾지 못함 (빌드 실패) |
| `SILENCE_LIMIT_S: float = 20.0` | 찾지 못함 (빌드 실패) |
| `    SILENCE_LIMIT_S = 20.0` | 찾지 못함 (빌드 실패) |
| `# SILENCE_LIMIT_S = 20.0` | 찾지 못함 (빌드 실패) |
| `SILENCE_LIMIT_S = 20` | 20 |
| `SILENCE_LIMIT_S = 12.5  # 설명` | 12.5 |
| `SILENCE_LIMIT_S = 2e1` | **2 (빌드 통과, 값이 틀림)** |
| `SILENCE_LIMIT_S = 1_000` | **1 (빌드 통과, 값이 틀림)** |
| `SILENCE_LIMIT_S = 10 * 2` | **10 (빌드 통과, 값이 틀림)** |

### 같이 알릴 것

- FE 보고 106행의 안전장치는 이름·위치 변경만 막는다. 위 표의 굵은 세 줄처럼 숫자 표기를 바꾸면 빌드가 통과하고 틀린 값이 들어간다. 지금 줄은 해당하지 않는다. 앞으로 이 줄의 값은 `20.0`처럼 숫자만 쓴다.
- !87 본문의 「화면 앱의 10 고정값은 별도 처리한다. 그 전까지 「침묵 15/10초」로 보인다」는 -185가 들어오고 다시 빌드한 뒤에야 풀린다. 지시대로 !87 본문은 고치지 않았다. 본문의 화면 앱 행 번호는 `6cc7930` 기준이다.
- `frontend/dist`는 git에 없다(`git check-ignore`, 추적 0개). `backend/main.py:26`의 기본 번들이 이 폴더다. 그래서 !87 머지 후 번들을 다시 빌드하지 않으면 화면은 10, 백엔드는 20이 된다.

### 지시와 다르게 한 것

없다.

### 확인하지 않은 것

- **실제 `frontend/vite.config.ts`.** `bc561d5`가 이 저장소에 없고, 원격에 185 브랜치도 없다(`git ls-remote`, 11/06 확인). 정규식은 보고서 50행에서 옮겼다. 브랜치가 올라오면 `vite.config.ts:8-23`과 대조해야 한다.
- **실제 화면 빌드.** 정규식만 돌렸다. 빌드는 FE 보고의 세 조건 결과만 있다.
- `frontend/README.md:38`의 「무음 10초」 설명 글을 -185가 고쳤는지. 코드 여덟 곳(문구 6, 막대 2)은 FE 보고 57행과 내 목록의 수가 같다.
- Pi 단말의 번들을 언제 누가 빌드하는지. `infra`에서 `frontend/dist`, `npm run build`, `vite build`를 찾지 못했다.

DONE
