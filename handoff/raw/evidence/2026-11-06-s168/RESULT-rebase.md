> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -168 rebase 결과 (2026-11-06)

지시: `DIRECTIVE-rebase.md`

## 결론

origin/develop `250850e` 위로 rebase 했다. 충돌은 한 줄이다. 시험 수정은 별도 커밋이다. 전용 브로커에서 전체 시험이 통과했다.

push, MR 수정, MR 댓글, Jira 쓰기는 하지 않았다. 원격 !87 은 아직 `550a637` 이다. MR 은 아직 conflict 상태다.

## rebase 후 HEAD

`0a23c53bcbd413bc2cc8bccaf24fbd2b763467ac`

| 새 해시 | 옛 해시 | 내용 | range-diff |
|---|---|---|---|
| `f9d4ce1` | `4706616` | 무음 한도 20초 | 문맥 줄만 다르다. develop 의 `KEPT` 줄이다 |
| `8a7804d` | `98065bc` | 반납 후 재개방 | 같다 |
| `1b28918` | `30bf7fd` | 접속 전 조작 | 같다 |
| `1ac402d` | `24c83a1` | 늦은 문장 | 같다 |
| `e2e9867` | `c5c8b71` | common.json | 같다 |
| `c977d6b` | `550a637` | 주석 「무음 한도」 | 아래 충돌 해결만 다르다 |
| `0a23c53` | 새 커밋 | 시험 준비 | `test_button_press.py` 한 파일 |

## 충돌 해결

`backend/control/floor.py` 한 곳이다. 마지막 주석 커밋에서 났다. MR 본문 42행대로 풀었다.

- `backend/control/floor.py:44` `TIMEOUT = "timeout"  # 시간 초과 (무음 한도)`. !87 쪽이다.
- `backend/control/floor.py:45` `DEVICE_FAULT = "device_fault"  # 장치 실패 (contract DeviceFault)`. -167 쪽이다.
- `backend/control/floor.py:41` docstring 「반납 사유 3개」는 -167 그대로다.

develop 대비 `floor.py` 차이는 주석 두 줄뿐이다 (`:8`, `:44`).

## 51 fail 의 실제 원인과 수정

예상과 같다. 고치기 전 `51 failed, 23 passed` (`rebase-button-press-before.txt`).

원인은 `backend/control/node.py:160` 의 `link_down = True` 초기값이다. 이 시험은 LINK_UP 없이 누름과 조작을 넣는다. 그래서 끊김으로 거부됐다.

시험 파일은 그대로 두고 초기값만 런타임에 False 로 바꿔 쟀다 (`rebase-51-cause.txt`).

| 초기값을 False 로 바꾼 단말 | 결과 | 뜻 |
|---|---|---|
| 없음 | 51 failed, 23 passed | 고치기 전 |
| 전부 | 74 passed | 원인은 이것 하나다 |
| 참여자만 | 14 failed, 60 passed | 남은 14건은 진행자 쪽이다. `node.py:362` `moderate()` |
| 진행자만 | 37 failed, 37 passed | 남은 37건은 참여자 쪽이다. `node.py:400` `press_refusal()` |

수정 (`0a23c53`): 준비 코드만 바꿨다.

- `backend/control/tests/test_button_press.py:95` `run()` 에 `node.link_down = False`
- `backend/control/tests/test_button_press.py:154` `moderator()` 에 `node.link_down = False`
- 바뀐 줄 중 `assert` 는 0줄이다.
- LINK_UP 을 넣지 않은 이유: 진행자 스냅숏이 하나 더 나가 `len(client.sent(FLOOR_STATE)) == len(before)` 단정이 달라진다 (`node.py:560-565`).

시험을 약하게 만들지 않았는지 사본에 변이를 넣어 쟀다 (`rebase-mutation.txt`).

| 변이 | 결과 |
|---|---|
| M1 초기값 False | 1 failed. `test_node.py` 접속 전 거부 시험이 잡는다 |
| M2 `moderate()` 끊김 거부 제거 | 3 failed |
| M3 `press_refusal()` 끊김 거부 제거 | 7 failed |
| M4 `press_refusal()` 의 `node.link_down or` 만 제거 | **214 passed. 못 잡는다** |
| M5 !87 항목 2 되돌림 | 5 failed |

M4 는 develop 원본 `250850e` 에서도 201 passed 로 못 잡는다 (`rebase-full-runs.txt`). 이번 수정 때문이 아니다.

## 시험 결과

전용 브로커 (`E111_TEST_MQTT_HOST=127.0.0.1`, `E111_TEST_MQTT_PORT=<빈 포트>`), 실행마다 새로 띄움.

```
1264 passed, 4 warnings in 82.52s (0:01:22)
```

- HEAD `0a23c53`, `.venv/bin/python -m pytest backend -q -rs` (`rebase-pytest-2.txt`).
- 커밋 전 같은 내용의 1회째도 `1264 passed, 4 warnings in 84.56s` (`rebase-pytest-1.txt`). failed 0, skipped 0.
- 흔들림이 없어 단독 재실행은 하지 않았다.
- develop `250850e` 기준선: `1248 passed, 4 warnings in 84.08s` (`rebase-pytest-develop-base.txt`). 1248 + !87 의 16건 = 1264.
- 경고는 develop 과 같은 시험에서 나온다. `test_gpio_led.py`, `test_screen_ws.py`. 리뷰 기록(`2026-11-06-review/mr87.md`)에서 비교하지 않았다고 적은 것의 답이다.
- `test_button_press.py` 단독: `74 passed in 0.20s` (`rebase-button-press-after.txt`).
- `check.sh`: 통과 9, 주의 1, 실패 0.

실제 프로세스: `evidence/verify-e111/20261106-134850/` (`0a23c53`, 브로커 1 + 단말 3, 가짜 B, 노트북). 못 찾은 줄 0. 발화 재생은 받는 단말 각 1번, 자기 단말 0번. 무음 반납은 20.019초다 (`ssafy-03.log:26-27`). 강제 종료 회수와 재접속이 이어진다.

화면 빌드 정규식: `device_link.py:24` 값 20, 맞는 줄 [24] (`rebase-fe-regex.txt`). 보고서 50행의 정규식을 옮겨 돌렸다.

## 합친 뒤 새로 확인한 것 (고치지 않았다)

-167 입구와 !87 이 만나는 곳을 시험 도우미로 돌렸다 (`rebase_interplay.py`, `rebase-interplay.txt`). 저장소에는 넣지 않았다.

- 첫 접속 전: 참여자 누름, 진행자 버튼, 화면 세션 시작이 모두 `disconnected` 로 거부된다. LINK_UP 뒤에는 받는다. 맞다.
- 화면 반납과 화면 취소 반납: 낡은 floor_state 가 와도 마이크가 다시 열리지 않는다. 물리 버튼과 같다. 맞다.
- **장치 실패 반납: 낡은 floor_state 가 오면 마이크가 다시 열린다 (`MicOpen, MicClose, MicOpen`).** 무음 반납과 같은 경로다. `floor_link.py` `gave_up()` 은 `_released` 를 두지 않는다. !87 이 남긴 「시간 초과 재개방」이 -167 로 장치 실패까지 넓어졌다. 지시 밖이라 그대로 두었다.

`test_button_press.py:42` `LIMIT = 10.0` 은 시험 안의 값이다. `DeviceLink` 에 직접 넘겨 제품 기본값과 상관없다. 그대로 두었다.

## 지시와 다르게 한 것

없다.

참고: `moderator()` 줄은 없어도 된다. `moderator()` 8곳이 모두 `run()` 을 지나고, `run()` 만 고친 상태에서 74 passed 였다 (`rebase-button-press-after.txt`). 지시문과 MR 본문에 둘 다 적혀 있어 둘 다 넣었다.

## push 전에 볼 것

- 브랜치가 원격과 갈라졌다. push 는 `--force-with-lease` 가 필요하다. 원격 기대값은 `550a637` 이다.
- !87 본문이 낡았다. 25행 `6cc7930`·1150 passed, 38행 `6cc7930`, 42-43행 「겹침」이다. 지시대로 고치지 않았다.
- 저장소 밖 기록의 커밋 해시가 낡았다. `tickets/S15P31E111-168.md:46`, `decisions/2026-11-06-*.md`. 머지 때 갱신한다. 이번에는 고치지 않았다.

## 확인하지 않은 것

- Pi, 실물 버튼, 진짜 B, 실제 화면 앱. 지시대로 접속하지 않았다. 20초의 Pi 값도 아직 없다.
- 늦은 문장 실제 브로커 재현(`rig_late.sh`)은 rebase 뒤 다시 돌리지 않았다. 해당 커밋은 range-diff 로 같고, 단위 시험은 통과했다.
- 장치 실패 재개방은 시험 도우미로만 봤다. 실제 브로커에서 돌리지 않았고, 반납이 닿은 뒤 다시 닫히는지까지는 보지 않았다.
- 시스템 1883 에서의 전체 실행. 지시대로 전용 포트만 썼다.
- CI 결과. push 전이라 없다.
- -185 의 실제 `frontend/vite.config.ts`. develop 에 없고 원격에 185 브랜치도 없다.

DONE
