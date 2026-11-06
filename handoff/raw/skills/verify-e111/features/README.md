> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 백엔드 A 검증 지도

단말 여러 대(기본: 진행자 ssafy-01 ko, 참여자 ssafy-02 ko, 참여자 ssafy-03 en)로 사용자가 겪는 동작을 증명하는 순서의 정본이다. 기능 파일을 고르고 그 순서대로 돈다.

## 기본 조건

- `SKILL.md` 의 Launch 로 띄운 `RUN` 하나에서 시작한다. `doctor` 가 전부 `ok` 여야 한다.
- 세션이 없으면 `send ssafy-01 /start` 뒤 `wait ssafy-03 '발언권: session_start'` 로 시작한다. 이미 시작했으면 다시 하지 않는다.
- 이 실행이 띄우지 않은 브로커나 단말은 조종하지 않는다.
- `doctor` 의 "가짜 B 있음/없음"으로 판을 가린다. 가짜 B 는 !47(-99) 이후 판에만 있다.

## 조종 규칙

- 명령은 그대로 친다. 단말 이름, `/grant ssafy-02` 같은 띄어쓰기를 바꾸지 않는다.
- send 하나 뒤에는 wait 하나로 결과를 확인한다. 기다리는 줄이 안 나오면 그 기능은 실패다. 순서를 바꾸거나 기준을 낮춰 통과시키지 않는다. `sleep` 으로 때우지 않는다.
- 결과는 살아 있는 단말의 로그에서 기다린다. 죽인 단말의 로그에는 새 줄이 생기지 않는다.
- 가짜 B 가 있는 판에서는 무음 10초가 지나면 발언권이 저절로 반납된다. 발언권을 잡은 뒤에는 10초 안에 다음 조작을 한다.
- 시간을 잴 때는 같은 단말 로그 안의 두 줄 차이를 쓴다.

## 보고

- 기능 ID, 쓴 `RUN` 경로, 결과 줄(시각 포함)을 같이 적는다.
- 판이 맞지 않아 돌지 못한 기능은 "해당 없음", 사용자 길로 만들 수 없는 경우는 "verified-unreachable"과 그 이유로 적는다. 다른 길로 통과했다고 적지 않는다.

## 기능

| 파일 | 기능 | 판 |
|---|---|---|
| [floor-and-delivery.md](floor-and-delivery.md) | 세션 시작 → 요청 → 승인 → 발화가 다른 단말에 정확히 한 번 | 모든 판 (번역 표시는 가짜 B 판) |
| [barge-in.md](barge-in.md) | 진행자 끼어들기, 회수된 단말은 더 못 보냄 | 모든 판 (`재생 멈춤` 은 가짜 B 판) |
| [silence-timeout.md](silence-timeout.md) | 무음 10초 뒤 발언권 반납 | 가짜 B 판만 (!47 이후) |
| [crash-revoke.md](crash-revoke.md) | 강제 종료 → Will → 회수, 정상 종료, 진행자만 죽었을 때, 5초 안에 다시 켜기 | 모든 판 |
| [reconnect.md](reconnect.md) | 다시 켜면 retained 상태와 resync 를 받고, 꺼진 동안의 발화는 받지 않음 | 모든 판 |
| [device-warnings.md](device-warnings.md) | 진행자 둘·단말 번호 겹침 경고와 풀림 | !49(-121) 이후 |
| [event-log.md](event-log.md) | `--log` 로 켠 MQTT 사건 로그 (JSON 줄) | !50(-55) 이후 |

마지막 점검: 2026-10-29 `/pstack:maintain-verification-skill` (develop e58e38b + !47 73a2a76, !48 9b7d506, !49 4a49185, !50 e37c669).

## 기능 파일 모양

H1 제목과 한 문단 설명, 그다음 H2 네 개를 이 순서로 둔다: `Sub-features`, `How to get to it (user POV)`, `Driving it with rig.py`, `Gotchas`.
