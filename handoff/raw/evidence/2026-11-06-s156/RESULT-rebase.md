> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -156 rebase 결과 (2026-11-06)

## 결론

브랜치를 develop `4eb008d` 위로 rebase 했고, 무음 한도 상수를 20.0 으로 고쳤다. HEAD 는 `dd00a05` 다.
전체 시험은 1284 passed 이고, 노트북 baseline 은 **PASS 94 · FAIL 0 · 관찰 4** 다. 판정은 고치지 않았다.
push 는 하지 않았다. 로컬은 origin 보다 12 앞, 3 뒤다.

## rebase 후 HEAD 와 바뀐 줄

| 항목 | 값 |
|---|---|
| HEAD | `dd00a05` [be-test] 무음 한도 상수를 지금 develop 의 20초로 맞춘다 (S15P31E111-156) |
| 기준 | `4eb008d` (fetch 로 다시 확인. 지시문의 `0b78394` 뒤에 -181 이 들어옴) |
| 커밋 | `c349466` · `d03e01b` · `b36cbfe` · `dd00a05` (옛 `d576e75` · `67b3750` · `e9fecfa` + 새 1개) |
| 충돌 | 없음 |

바뀐 줄은 하나다. `git diff e9fecfa HEAD -- backend/tools` 의 전부다.

`backend/tools/floor_scenario/plan.py:30`

```diff
-SILENCE_LIMIT = 10.0  # 초. 지금 develop 의 무음 한도(device_link.py:24). -168 이 20 으로 바꾸면 여기만 고친다
+SILENCE_LIMIT = 20.0  # 초. 지금 develop 의 무음 한도(device_link.py:24). 코드 값이 바뀌면 여기만 고친다
```

- `TABLE_LIMIT` 은 10.0 그대로다 (`plan.py:68`).
- develop 과의 차이는 `backend/tools/floor_scenario/` 7파일뿐이다 (`git diff --stat origin/develop HEAD`).

## 시험 결과

```
1284 passed, 4 warnings in 86.46s (0:01:26)
```

- 원본: `pytest-rebase.txt`. 커밋 `dd00a05`, skipped 0, exit 0.
- 명령: `E111_TEST_MQTT_HOST=127.0.0.1 E111_TEST_MQTT_PORT=50921 .venv/bin/python -m pytest backend -q -rs`
- 브로커: `infra/scripts/mosquitto/e111.conf` 의 listener 만 바꿔 전용 포트에 띄웠다. 시험 뒤 껐다.
- warning 4개는 `backend/device/tests/test_gpio_led.py` 1개, `test_screen_ws.py` 3개다 (`pytest-rebase.txt:25,55,74,93`). 이번 변경 범위 밖이다.
- `check.sh`: 통과 6 · 주의 0 · 실패 0. 커밋 메시지에 서명 줄 없음.

## baseline 결과

**PASS 94 · FAIL 0 · 관찰 4.** 결과 폴더: `run5-rebase/` (판정표 `run5-rebase/verdict.md`, 커밋 `run5-rebase.commit`, 화면 출력 `run5-rebase.stdout`).

- `local.py` 가 빈 포트에 자기 브로커를 띄운다 (`local.py:51-56`, 이번은 127.0.0.1:56527). 시스템 1883 을 쓰지 않는다.
- 세 단말 코드 해시는 `641ed2f82c44` 로 같다.
- 공통 판정 「plan.SILENCE_LIMIT = 코드 값」은 PASS 다 (plan 20.0 · 코드 20.0).

S별 수와 이전 실행(`run4-final`, 옛 develop · 한도 10초) 비교:

| | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | S11 | 공통 | 합계 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PASS | 4 | 5 | 4 | 8 | 11 | 6 | 8 | 3 | 11 | 18 | 4 | 12 | 94 |
| 관찰 | | | | | | | | | 2 | | 2 | | 4 |

수는 run4 와 칸마다 같다. 판정이 바뀐 줄은 없다. 이름이 바뀐 줄은 S4 「기대 10.0초」→「기대 20.0초」 하나다.

값이 달라진 것:

| S | 항목 | run4 | run5 | 해석 |
|---|---|---|---|---|
| S4 | 마지막 발화 → 무음 반납 | 10.008초 | **20.021초** | 한도 변경대로다 |
| S6 | kill → offline (T0 기준) | 약 5.1초 | 약 5.8초 | 판정 폭 4~8초 안. 아래 설명 |
| S10 | kill → 보냄 → 연결 끊김 → 못 보냄 | T+128 → 130 → 133.10 → 136 | T+138 → 140 → 143.81 → 146 | 시각표가 10초 밀렸다. 순서는 같다 |
| S11 | stop → offline (관찰) | 19.1초 | 약 15.9초 | 합격선 없음. 다섯 번 19.8 · 20.1 · 16.0 · 19.1 · 15.9초 |

S6 이 늘어난 것은 제품 변경 때문으로 보지 않는다. 두 실행 모두 offline 줄이 벽시계 정초 근처에 찍힌다(run4 `11:26:23.022`, run5 S6 `14:15:03.017`, S10 `14:16:15.013`). T0 의 소수부가 run4 는 .908, run5 는 .203 이라, kill + 5초 뒤 다음 정초까지 남는 시간이 약 0.1초와 약 0.8초로 다르다. 브로커 코드를 읽어 확인한 것은 아니다.

관찰 4줄:
- S9: `ssafy-02` 는 요청 중 → 대기 → 요청 중, `ssafy-03` 은 요청 중. 전과 같다.
- S11: 위 표의 시간, 재접속 뒤 버린 줄 없음.

## FAIL 원인

FAIL 이 없어 적을 원인이 없다. 도구 수정도 상수 한 줄 말고 없다. 기대값을 느슨하게 만든 줄도 없다 (`judge.py` 변경 없음).

## 지시와 다르게 한 것

- **rebase 를 두 번 했다.** 지시문은 `0b78394` 를 적었지만 할 일은 `origin/develop` 위다. 첫 rebase 뒤인 14:08 에 -181(`4eb008d`)이 들어와서 전체 시험을 끊고 다시 rebase 했다. 증거의 커밋과 HEAD 를 맞추려는 판단이다. -181 은 `.gitlab-ci.yml` 과 `infra/` 만 바꾼다. 끊은 시험의 숫자는 쓰지 않았고 `pytest-rebase.txt` 를 덮어썼다.
- 시키지 않은 `check.sh` 를 읽기 전용으로 한 번 돌렸다. 커밋 형식 확인용이다.

## 관제 세션이 알아 둘 것 (고치지 않음)

- **push 는 `--force-with-lease` 가 필요하다.** rebase 로 이력이 바뀌었다. origin 은 아직 `e9fecfa` 다.
- **MR !88 본문이 옛 값이다.** MR 수정은 지시 밖이라 그대로 뒀다.
  - pytest 1154 → 1284
  - S4 「10초」·「10.008초」 → 20초 · 20.021초
  - S6 약 5.1초 → 약 5.8초
  - S11 19.1초, 「네 번 16.0~20.1초」 → 15.9초, 다섯 번 15.9~20.1초
  - S10 시각 → T+138 → 140 → 143.81 → 146
  - 리뷰 포인트의 「-168 이 20초로 바꾸면」·「어느 MR 이 먼저 머지돼도」는 끝난 일이다
  - 본문의 코드 링크는 `e9fecfa` 고정이다
- **도구 안 코드 줄 인용이 낡았다.** 45개 중 29개가 다른 줄로 밀렸다. 2개(`device_link.py:24`, `:26`)는 자리는 같고 내용만 바뀌었다. 밀린 것 중 8개는 `run5-rebase/verdict.md` 에도 찍힌다: `floor.py:62·212·230·238`, `floor_link.py:274`, `node.py:316·366`, `settings.py:20`. 예를 들어 `settings.py:20` 은 지금 `settings.py:21` 이고, 주석의 `floor_link.py:247` 은 지금 `floor_link.py:250` 이다. 설명 글자일 뿐이라 PASS·FAIL 에는 영향이 없다.
- 티켓 기록 `tickets/S15P31E111-156.md` 는 옛 값 그대로다. 지시 밖이라 고치지 않았다. merge 때 갱신하면 된다.

## 확인하지 않은 것

- Pi 3대, 핫스팟, 진짜 B, 실물 버튼. 이번도 가짜 B 로 돌았다.
- !86·!87 의 새 동작 넷: 첫 접속 전 조작 거부, 반납 뒤 mic 재개방 방지(`_released`), 장치 실패 반납, `ButtonPress` 사건 길. 도구에 이 넷을 재는 판정 줄이 없고, 도구는 여전히 `/btn` · `/screen` 길로 넣는다. `backend/control/tests/` 의 시험이 passed 인 것만 봤다.
- CI 파이프라인. push 전이라 돌지 않았다.
- offline 이 정초에 찍히는 이유(브로커 코드를 읽지 않음), S11 브로커 timeout 이 식보다 늦는 이유.
- 리뷰 지적 `judge.py:60` 칸 경계. 지시대로 손대지 않았고, 한도 20초에서 이 지적이 판정에 영향을 주는지도 보지 않았다.
- warning 4개의 원인.

DONE
