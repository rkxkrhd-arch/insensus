> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 재접속

꺼졌던 단말을 다시 켜면 브로커에 다시 붙고, 진행자는 그 단말이 돌아온 것을 알고 지금 발언권 상태를 다시 알린다(resync). 다시 켠 단말은 브로커에 남은 마지막 상태(retained)와 그 뒤의 resync 를 받는다. 꺼져 있던 동안의 발화는 받지 않는다.

## Sub-features

- `rc-online` 다시 켠 단말 → 진행자 `presence: <단말> online` 과 `발언권: resync`.
- `rc-state` 다시 켠 단말: 먼저 마지막 retained `발언권: …` 줄, 이어서 `발언권: resync` 줄.
- `rc-no-queued` 꺼져 있던 동안 다른 단말이 한 발화는 받지 않는다. 새 프로그램은 Clean Start 로 붙어 옛 세션의 대기열을 버린다.
- `rc-speak-again` 다시 켠 단말이 요청·승인을 거쳐 다시 말할 수 있다.

## How to get to it (user POV)

- 꺼졌던 단말의 전원을 다시 켠다.

## Driving it with rig.py

Preconditions:

- `crash-revoke.md` 의 강제 종료 뒤, 진행자 로그에서 `revoke ssafy-02 disconnect` 를 본 상태.

- **꺼진 동안 발화.** `$R send --run $RUN ssafy-03 /btn`, `$R wait --run $RUN ssafy-01 'request ssafy-03'`, `$R send --run $RUN ssafy-01 '/grant ssafy-03'`, `$R wait --run $RUN ssafy-03 '^나: 발언 중'`, `$R send --run $RUN ssafy-03 '큐시험 하나'`, `$R wait --run $RUN ssafy-01 '^\[ssafy-03\] 큐시험 하나'`.
- **다시 켜기.** `$R start --run $RUN ssafy-02`.
- **진행자가 앎.** `$R wait --run $RUN ssafy-01 'presence: ssafy-02 online'`, `$R wait --run $RUN ssafy-01 '발언권: resync'`.
- **상태 받음.** `$R wait --run $RUN ssafy-02 '발언권: grant ssafy-03'`(retained), `$R wait --run $RUN ssafy-02 '발언권: resync'`.
- **쌓인 발화 없음.** `$R count --run $RUN '큐시험 하나'` → `ssafy-01 1`, `ssafy-02 0`, `ssafy-03 0`. `$R wait --run $RUN ssafy-02 '버림: ' --timeout 3` 이 종료 코드 1.
- **다시 말하기.** ssafy-03 발언권을 풀고(가짜 B 판은 무음 반납을 기다림, 아니면 `send ssafy-03 /btn`), `floor-and-delivery.md` 의 요청 → 승인 → 발화를 ssafy-02 로. `count` 가 1·0·1.

10/29 확인: 네 판 모두 통과. `큐시험 하나` 는 다시 켠 ssafy-02 에서 0번.

## Gotchas

- 첫 상태 줄은 마지막 retained 상태라서 `resync` 가 아닐 수 있다(`grant ssafy-03`, `revoke ssafy-02 disconnect` 등). 바로 뒤에 `resync` 가 온다.
- 진행자를 다시 켜고 `/start` 를 안 했다면 다시 켠 참여자는 `나: 대기` 가 아니라 `나: 세션 대기` 다.
- 쌓인 메시지를 받는 경우는 같은 프로그램이 링크만 끊겼다 다시 붙을 때(paho 자동 재접속, Clean Start 0)뿐이다. 이 스킬의 `start` 는 새 프로그램이라 그 경우를 만들지 못한다. 그 경로(-120 의 `unknown_turn`)는 단위 시험 몫이다.
- !49(-121) 판에서 다시 켜도 거짓 `경고: 단말 번호 겹침` 이 나오지 않는다(실행 ID 가 A→B 한 번만 바뀜). 10/29 확인.
