> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 진행자 둘·단말 번호 겹침 경고 (!49 이후)

진행자 단말은 다른 단말들의 device_info(역할·언어·실행 ID)를 듣고, 진행자가 둘이거나 같은 단말 번호로 두 대가 붙으면 표준 오류에 경고를 찍는다. 원인이 사라지면 경고를 고치거나 `경고 풀림` 을 찍는다. 같은 번호 경고는 마지막으로 겹친 뒤 30초가 지나면 사건이 없어도 저절로 풀린다.

## Sub-features

- `dw-two-mods` 진행자가 둘이면 두 진행자 모두에 `경고: 진행자 둘 ssafy-01,ssafy-04`.
- `dw-same-number` 같은 번호로 두 대가 붙으면 진행자에 `경고: … 단말 번호 겹침 ssafy-02`. 두 대가 약 1초마다 서로 끊으며 번갈아 붙는 것을 실행 ID 가 A→B→A 로 되돌아오는 것으로 가린다.
- `dw-update` 원인 하나가 사라지면 남은 경고만 다시 찍는다.
- `dw-clear` 같은 번호 한 대를 끄면 약 30초 뒤 `경고 풀림`.
- `dw-no-false` 단말 하나를 다시 켜는 것은 겹침이 아니다.

## How to get to it (user POV)

- 진행자 단말을 하나 더 켠다. 같은 단말 번호로 설정된 단말을 하나 더 켠다.

## Driving it with rig.py

Preconditions:

- !49(-121) 판. 기본 단말 대신 이렇게 띄운다:
  `RUN=$($R up --repo <-121 체크아웃> --node ssafy-01:moderator:ko --node ssafy-04:moderator:ko --node ssafy-02:participant:ko --node ssafy-02b@ssafy-02:participant:ko | tail -1)`
  (`ssafy-02b@ssafy-02` = rig 안의 이름은 ssafy-02b, 단말 번호는 ssafy-02). doctor 에서 ssafy-02b 는 `나: 연결 끊김` 일 수 있다(번갈아 끊김).

- **진행자 둘.** `$R wait --run $RUN ssafy-01 '경고: .*진행자 둘 ssafy-01,ssafy-04' --since 2000` 과 `$R wait --run $RUN ssafy-04 '경고: .*진행자 둘 ssafy-01,ssafy-04' --since 2000`.
- **번호 겹침.** `$R wait --run $RUN ssafy-01 '경고: .*단말 번호 겹침 ssafy-02' --timeout 15 --since 2000`.
- **하나 정리.** `$R kill --run $RUN ssafy-04`(정상 종료) 뒤 `$R wait --run $RUN ssafy-01 '^경고: 단말 번호 겹침 ssafy-02$' --timeout 5`.
- **풀림.** `$R kill --run $RUN ssafy-02b` 뒤 `$R wait --run $RUN ssafy-01 '^경고 풀림$' --timeout 40`.
- **거짓 경고 없음.** 기본 단말 실행에서 `reconnect.md` 를 돈 뒤 `$R wait --run $RUN ssafy-01 '경고' --timeout 2 --since 2000` 이 종료 코드 1.

10/29 확인(RUN 20261029-102748): 진행자 둘 즉시, 번호 겹침 2.1초, 한 대를 끈 뒤 풀림 30.7초.

## Gotchas

- `--since 2000` 은 "처음부터" 찾으라는 뜻이다. 경고는 띄우는 중(`up` 안)에 이미 찍혀서, 기본(마지막 조작 뒤)으로는 못 찾는다.
- 진행자가 둘이면 floor_state 를 둘이 번갈아 retained 로 덮어써 참여자 상태가 흔들린다. 이 기능은 따로 띄운 실행에서만 돌리고, 다른 기능과 섞지 않는다.
- 다른 판에서는 이 줄들이 없다.
