> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 강제 종료 뒤 회수

발언 중인 단말이 갑자기 죽으면 브로커가 그 단말의 Will(offline)을 Will 지연 5초 뒤에 알리고, 진행자가 발언권을 회수한다. 정상 종료는 offline 을 바로 보낸다. 진행자 프로그램만 죽으면 참여자들이 진행자 offline 을 받고 연결 끊김 상태가 된다.

## Sub-features

- `cr-speaker` 발언 중 참여자 SIGKILL → 약 5초 뒤 진행자 `presence: <단말> offline` → `발언권: revoke <단말> disconnect`. 죽은 단말 로그 끝은 `exit| -9`.
- `cr-graceful` 정상 종료(SIGINT) → 끈 단말 `끝` 과 `exit| 0`, 진행자는 1초 안에 `presence: <단말> offline`.
- `cr-moderator` 진행자만 SIGKILL (브로커는 살아 있음) → 약 5~6초 뒤 참여자 `presence: ssafy-01 offline` → `나: 연결 끊김` (T-NET-09). 진행자를 다시 켜면 새 epoch 라 `나: 세션 대기`.
- `cr-quick-restart` 죽은 단말을 5초 안에 다시 켜면 Will 이 나가지 않는다(offline·회수 없음, online 만).

## How to get to it (user POV)

- 발언 중인 단말의 전원을 뽑거나 프로그램이 죽은 경우. 진행자 단말의 프로그램만 죽은 경우.

## Driving it with rig.py

Preconditions:

- 세션이 있다.

- **발언 중으로 만들기.** `$R send --run $RUN ssafy-02 /btn`, `$R wait --run $RUN ssafy-01 'request ssafy-02'`, `$R send --run $RUN ssafy-01 '/grant ssafy-02'`, `$R wait --run $RUN ssafy-02 '^나: 발언 중'`.
- **강제 종료.** 바로 `$R kill --run $RUN ssafy-02 --hard`.
- **회수.** `$R wait --run $RUN ssafy-01 'presence: ssafy-02 offline' --timeout 12` 뒤 `$R wait --run $RUN ssafy-01 'revoke ssafy-02 disconnect'`. ssafy-03 로그에도 같은 두 줄이 나온다.
- **정상 종료.** `$R kill --run $RUN ssafy-03`(SIGINT) 뒤 `$R wait --run $RUN ssafy-01 'presence: ssafy-03 offline' --timeout 2`. 끝나면 `$R start --run $RUN ssafy-03`.
- **진행자만 죽기.** 살아 있는 참여자로 본다. `$R kill --run $RUN ssafy-01 --hard` 뒤 `$R wait --run $RUN ssafy-03 'presence: ssafy-01 offline' --timeout 12`, `$R wait --run $RUN ssafy-03 '^나: 연결 끊김'`. 다시 켜기: `$R start --run $RUN ssafy-01` 뒤 `$R wait --run $RUN ssafy-03 '^나: 세션 대기'`.
- **바로 다시 켜기 (선택).** `$R kill --run $RUN ssafy-02 --hard` 바로 뒤 `$R start --run $RUN ssafy-02`. `$R wait --run $RUN ssafy-01 'presence: ssafy-02 offline' --timeout 8` 이 종료 코드 1(안 나옴)이어야 한다.

10/29 확인: 네 판 모두 통과. !47 노트북에서 SIGKILL → offline 5.1초, 진행자만 죽음 → 참여자 연결 끊김 6.0초, 정상 종료 → offline 즉시, 바로 다시 켜기 → offline 없음.

## Gotchas

- 이미 죽인 단말의 로그는 새 줄이 생기지 않는다. 결과는 살아 있는 단말의 로그에서 기다린다.
- 가짜 B 가 있는 판에서는 승인 뒤 10초 안에 kill 한다. 늦으면 무음 반납이 먼저 일어나 발언자가 없어지고, 그러면 `revoke … disconnect` 줄이 나오지 않는다.
- 진행자를 다시 켜면 세션이 없어진다. 다음 기능 전에 `/start` 를 다시 한다.
- ⚠️ 발언 중이던 단말이 죽고 5초 안에 다시 켜지면, 새 프로그램이 브로커에 남은 `grant <단말>` 을 받아 버튼 없이 바로 `나: 발언 중` 이 된다(가짜 B 판이면 마이크도 열림). 무음 10초 뒤에야 풀린다(10/29 !47 RUN 20261029-102440 ssafy-02.log). 제품 쪽 판단이 필요한 동작이다. 검증 실패로 적지 않고 보고한다.
- 시간은 같은 PC 라 actions.log 의 kill 시각과 다른 단말 로그를 빼도 되지만, Pi 로 옮기면 단말 사이 시각을 빼지 않는다.
