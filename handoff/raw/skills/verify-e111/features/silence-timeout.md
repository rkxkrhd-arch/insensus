> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 무음 10초 반납

발언권을 가진 단말이 10초 동안 조용하면 발언권이 저절로 반납된다(D-03). 무음은 가짜 B 가 재고(`fake_b.py`), 반납은 A 가 한다(`node.py` `on_device`). 10초는 마이크가 열린 때부터 재고, 발화 한 줄이 넘어갈 때마다 처음부터 다시 잰다.

## Sub-features

- `st-release` 참여자: 마지막 발화 10초 뒤 `보냄: floor_release timeout` → `발언권: release <단말> timeout` → `나: 대기`.
- `st-mic-closed` 반납 뒤 그 단말에서 친 말은 `못 보냄: 마이크 닫힘` 으로 나가지 않는다.
- `st-moderator` 진행자가 발언자일 때는 MQTT 를 거치지 않고 자기 단말에서 반납한다. `보냄: floor_release` 줄이 없고 `release ssafy-01 timeout` 만 나온다.

## How to get to it (user POV)

- 발언권을 받은 뒤 말을 멈추고 기다린다.

## Driving it with rig.py

Preconditions:

- **가짜 B 가 있는 판**(`doctor` 에 "가짜 B 있음", 지금은 !47). 없으면 "해당 없음"으로 적는다.
- 세션이 있고 발언자가 없다.

- **요청과 승인.** `$R send --run $RUN ssafy-03 /btn`, `$R wait --run $RUN ssafy-01 'request ssafy-03'`, `$R send --run $RUN ssafy-01 '/grant ssafy-03'`, `$R wait --run $RUN ssafy-03 '^나: 발언 중'`.
- **한 줄 말하고 멈춤.** `$R send --run $RUN ssafy-03 'quiet after this'` 뒤 `$R wait --run $RUN ssafy-03 '^보냄 #1: quiet after this'`.
- **반납.** `$R wait --run $RUN ssafy-03 '^보냄: floor_release timeout' --timeout 15`, `$R wait --run $RUN ssafy-03 'release ssafy-03 timeout' --timeout 5`.
- **잴 때.** 같은 로그(ssafy-03.log) 안의 `보냄 #1: quiet after this` 줄과 `보냄: floor_release timeout` 줄의 시각 차. 약 10.0초면 통과. actions.log 의 send 시각과 빼지 않는다.
- **반납 뒤 말.** `$R send --run $RUN ssafy-03 'after release'` 뒤 `$R wait --run $RUN ssafy-03 '^못 보냄: 마이크 닫힘'`. `count` 전부 0.
- **진행자 (선택).** `$R send --run $RUN ssafy-01 /btn` → `'^나: 발언 중'`, `$R send --run $RUN ssafy-01 '진행자 조용'` 뒤 `$R wait --run $RUN ssafy-01 'release ssafy-01 timeout' --timeout 15`. ssafy-01.log 에 `보냄: floor_release` 줄이 없어야 한다.

10/29 확인(!47, RUN 20261029-102440): 참여자 10.004초, 진행자 10.005초.

## Gotchas

- wait 기본 대기는 10초라 반납을 기다릴 때는 `--timeout 15` 를 준다.
- `/` 로 시작하는 명령 줄과, 마이크가 닫혀 버려진 줄은 타이머를 다시 잡지 않는다.
- 가짜 B 가 없는 판(develop, !48·!49·!50)에는 무음 신호가 없어 반납이 일어나지 않는다. 실패로 적지 않는다.
