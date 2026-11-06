> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-156
- 관련 요구사항: F-03, F-12

이 MR 로 스토리가 끝나지 않는다. 판정 도구와 노트북 baseline 까지다. Pi 3대(SSAFY_202)와 핫스팟 실행이 남았다.

## 작업 내용

발언권 시나리오 S1~S11 을 사람 손 없이 돌리고 판정표를 만드는 테스트 도구다. `backend/tools/floor_scenario/` 만 추가한다. 단말 코드는 바꾸지 않는다.

- `plan.py` 시각표. 세 단말이 같은 `session_start` 알림을 T0 로 잡아서 Pi 시계가 달라도 맞는다
- `feeder.py` 단말마다 하나. `control.node --log` 를 띄우고 가짜 B stdin 으로 버튼·화면 명령·발화를 넣는다. kill -9, SIGSTOP/SIGCONT, 재시작도 한다
- `judge.py` 세 단말 로그를 모아 `verdict.md` 를 만든다. 칸은 PASS · FAIL · 관찰이다
- `local.py` 노트북에서 브로커 + feeder 3 + judge 를 한 번에 돌린다

## 완료 조건 (AC)

- [x] 시나리오 표 S1~S11 을 쓴다(세션 시작, 요청·승인, 발화 정확히 1번, 반납·무음 10초, 끼어들기, 강제 종료 회수, 재접속, 진행자 둘 경고, 동시 요청, 진행자 끊김, 멈춤 감지)
- [x] 노트북에서 S1~S8 기준선을 돈다
- [ ] Pi 3대(SSAFY_202)에서 같은 시나리오를 실물 버튼과 진행자 화면 명령으로 돌고, 각 결과 줄(시각 포함)을 남긴다
- [ ] 핫스팟(오프라인)에서 한 번 더 돈다
- [ ] 기대와 다른 동작은 버그 스토리로 나눈다

노트북에서는 기대와 다른 동작이 없어서 나눈 버그 스토리가 없다. 마지막 칸은 Pi 결과까지 본 뒤 닫는다.

## 검증

로컬에서 브로커 1 + 단말 3 으로 돌렸다 (mosquitto 2.0.18, `cd backend && ../.venv/bin/python -m tools.floor_scenario.local`). 가짜 B 라 실물 버튼·마이크·스피커는 쓰지 않았다.

**결과: PASS 94 · FAIL 0 · 관찰 4.** `pytest backend -q` 는 1154 passed, skipped 0 이다. warning 4개는 `device/tests` 의 thread exception warning 이고 이 MR 과 무관하다.

| S | 조작 | 기대 (지금 develop) | 결과 |
|---|---|---|---|
| S1 세션 시작 | 화면 명령 start | 세 단말에 session_start, 세션 ID 같음 | PASS 4 |
| S2 요청·승인 | 말 → 버튼 → 화면 명령 grant | 발언권 없는 말은 안 나감. 요청 중 → 대기열 → 발언 중 | PASS 5 |
| S3 발화 정확히 1번 | ko 두 줄 | 다른 단말 1번, 자기 단말 0번, 번역 표시 | PASS 4 |
| S4 반납·무음 | 버튼 반납, en 한 줄 뒤 침묵 | 마지막 말 뒤 10초에 timeout 반납 | PASS 8, 10.008초 |
| S5 끼어들기 | 진행자 버튼 | 즉시 회수, 재생 멈춤, 회수 뒤 말은 안 나감 | PASS 11 |
| S6 강제 종료 회수 | 발언 중 kill -9 | Will Delay 뒤 offline, 회수 | PASS 6, 약 5.1초 |
| S7 재접속 | 꺼진 동안 다른 단말 발화, 다시 켬 | 쌓인 발화 안 옴, resync, 다시 승인 | PASS 8 |
| S8 진행자 둘 | `ssafy-99` 진행자를 더 켬 | 진행자 1명 고정 결정이라 경고만 확인 | PASS 3 |
| S9 동시 요청 | 두 참여자가 같은 T 에 버튼 | 도착 순서 대기, 자동 승인 없음 | PASS 11, 관찰 2 |
| S10 진행자 끊김 | 발언 중 진행자 kill -9 | 감지 뒤 mic 닫힘, 끊긴 동안 버튼 무시, 다시 켜면 새 세션 | PASS 18 |
| S11 멈춤 감지 | 발언 중 SIGSTOP | offline·회수·재접속. 시간은 합격선 없이 관찰 | PASS 4, 관찰 2, 19.1초 |

공통 판정 12줄(Traceback 없음, 화면 명령 거부 없음, 코드 해시 등)도 PASS 다.

관찰 4줄은 이렇다. S9 는 늦게 닿은 단말의 상태 줄이 `요청 중 → 대기 → 요청 중` 으로 깜빡인다 ([floor_link.py:247](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/control/floor_link.py#L247)). 먼저 닿은 단말은 `요청 중` 그대로다. S11 은 멈춘 뒤 offline 까지 19.1초이고, 같은 날 네 번 돌려 16.0~20.1초였다. 재접속 뒤 버린 줄은 없었다.

## 리뷰 포인트

무음 한도는 [plan.py:30](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/plan.py#L30) 한 곳이다. -168 이 20초로 바꾸면 이 줄만 고친다. S4 뒤 시각표는 [schedule()](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/plan.py#L134) 이 민다. 코드와 상수를 둘 다 20초로 바꾼 사본으로 돌려 봤다: PASS 94, 무음 반납 20.030초, 도구 테스트 20 passed. pytest 는 상수를 코드 값과 비교하지 않아서 어느 MR 이 먼저 머지돼도 fail 하지 않는다 (코드 20 · 상수 10 조합도 20 passed). 상수를 안 고치고 돌리면 [공통 판정 한 줄](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/judge.py#L371)이 FAIL 해서 원인이 바로 보인다.

S10 은 [ko 가 발언 중일 때 진행자를 죽이고](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/plan.py#L119) [ko 의 `연결 끊김` 줄을 경계로](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/judge.py#L317) 앞 말은 나가고 뒤 말은 `못 보냄` 인지 본다. 노트북 값은 T+128 kill → T+130 보냄 → T+133.10 연결 끊김 → T+136 못 보냄이다.

[judge.py:54](https://lab.ssafy.com/s15-final/S15P31E111/-/blob/e9fecfa7a90425b8f30cd5c2abc397a48ae24eed/backend/tools/floor_scenario/judge.py#L54) 는 flaky 를 고친 줄이다. `4.108 - 2.108` 이 2 보다 작아서 T 와 같은 ms 에 찍힌 줄이 칸 밖으로 밀렸고 S2 가 한 번 fail 했다. T 를 ms 로 반올림한다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [x] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
