> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 발언권 요청·승인과 발화 전달

참여자가 버튼으로 발언권을 요청하고, 진행자가 승인하면 그 참여자만 말할 수 있다. 말한 한 줄은 다른 단말마다 정확히 한 번 재생되고, 말한 단말에서는 재생되지 않는다. 듣는 단말의 언어가 다르면 번역 표시가 붙는다(가짜 B 가 있는 판).

## Sub-features

- `fd-session` 진행자가 세션을 시작하면 모든 단말이 같은 세션을 받는다.
- `fd-no-floor` 발언권 없이 친 줄은 나가지 않는다.
- `fd-request` 참여자 버튼 → 바로 `나: 요청 중`, 진행자 대기열에 들어간다.
- `fd-grant` 진행자 승인 → 그 참여자가 발언 중이 된다.
- `fd-deliver` 발화가 다른 단말에 정확히 한 번, 자기 단말 0번.
- `fd-translate` 언어가 다른 단말에는 `(번역 ko→en)` 같은 표시. 가짜 B 가 있는 판만.

## How to get to it (user POV)

- 진행자 단말에서 세션 시작, 참여자 단말에서 버튼, 진행자 단말에서 승인, 참여자가 말한다.

## Driving it with rig.py

Preconditions:

- `doctor` 전부 `ok`. 세션이 없는 상태.

- **세션 시작.** `$R send --run $RUN ssafy-01 /start` 뒤 `$R wait --run $RUN ssafy-03 '발언권: session_start'`. 같은 `세션 s-…` 값이 찍힌다.
- **발언권 없이 말하기.** `$R send --run $RUN ssafy-02 '아직 발언권 없음'` 뒤 `$R wait --run $RUN ssafy-02 '^못 보냄'`. 문구는 판마다 다르다: 가짜 B 있음 `못 보냄: 마이크 닫힘`, 없음 `못 보냄: 발언권 없음 (나: 대기)`.
- **요청.** `$R send --run $RUN ssafy-02 /btn` 뒤 `$R wait --run $RUN ssafy-01 '발언권: request ssafy-02'`.
- **승인.** `$R send --run $RUN ssafy-01 '/grant ssafy-02'` 뒤 `$R wait --run $RUN ssafy-02 '^나: 발언 중'`.
- **발화.** `$R send --run $RUN ssafy-02 '출구는 어디에 있나요'` 뒤 `$R wait --run $RUN ssafy-03 '^\[ssafy-02\] 출구는 어디에 있나요'` 와 `$R wait --run $RUN ssafy-01 '^\[ssafy-02\] 출구는 어디에 있나요'`. 두 단말 모두 wait 로 확인한 뒤 센다(sleep 로 때우지 않는다).
- **증거.** `$R count --run $RUN '출구는 어디에 있나요'` → `ssafy-01 1`, `ssafy-02 0`, `ssafy-03 1`(가짜 B 있는 판은 `번역 ko→en`). `$R count --run $RUN '아직 발언권 없음'` → 전부 0.

10/29 확인: !47·!48·!49·!50 네 판 모두 통과 (RUN 20261029-102440, -102646, -102724, -102913).

## Gotchas

- 가짜 B 가 있는 판(!47 이후)만: 승인 뒤 10초 동안 아무 말도 안 하면 무음 반납이 먼저 일어난다. 승인과 발화 사이를 10초 안에 둔다.
- `count` 는 원문이 정확히 같은 줄만 센다. 띄어쓰기와 물음표까지 같게 보낸다.
- !50(-55) 판을 `--node-args=--log` 로 띄우면 표준 출력에 `{` 로 시작하는 JSON 줄이 섞인다. `count` 숫자는 그대로다.
- !48(-120) 판은 발화가 발언권 알림보다 먼저 오면 받는 단말 표준 오류에 `발언 N 이 발언권 상태보다 먼저 옴` 을 찍고 재생한다. 실패가 아니다(10/29 실행에서는 0번).
