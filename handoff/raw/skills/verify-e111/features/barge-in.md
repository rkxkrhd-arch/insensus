> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 진행자 끼어들기

참여자가 말하는 중에 진행자가 버튼을 누르면, 그 참여자의 발언권이 바로 회수되고 진행자가 말하게 된다. 회수된 참여자는 그 뒤에 친 말을 보내지 못한다. 가짜 B 가 있는 판에서는 다른 단말들이 회수된 참여자의 재생을 멈춘다.

## Sub-features

- `bi-revoke` 진행자 버튼 → 발언자 `revoke <단말> barge_in`, 진행자가 발언 중(발언 번호 +1).
- `bi-idle` 회수된 단말이 같은 처리 안에서 `나: 대기`.
- `bi-stop-play` 회수된 단말이 아닌 모든 단말(진행자 포함)에 `재생 멈춤: <단말>`. 가짜 B 가 있는 판만.
- `bi-not-sent` 회수된 단말이 그 뒤 친 말은 `못 보냄` 으로 나가지 않는다.
- `bi-release` 진행자가 버튼을 한 번 더 누르면 반납.

## How to get to it (user POV)

- 참여자가 발언 중일 때 진행자 단말에서 버튼.

## Driving it with rig.py

Preconditions:

- 세션이 있고 ssafy-02 가 발언 중이다(`floor-and-delivery.md` 의 승인까지).

- **끼어들기.** `$R send --run $RUN ssafy-01 /btn` 뒤 `$R wait --run $RUN ssafy-02 'revoke ssafy-02 barge_in'`, `$R wait --run $RUN ssafy-02 '^나: 대기'`, `$R wait --run $RUN ssafy-01 '^나: 발언 중'`.
- **재생 멈춤 (가짜 B 있는 판).** `$R wait --run $RUN ssafy-03 '^재생 멈춤: ssafy-02'` 와 `$R wait --run $RUN ssafy-01 '^재생 멈춤: ssafy-02'`. 없는 판은 이 줄이 안 나와야 한다(`wait … --timeout 1` 이 종료 코드 1).
- **회수 뒤 말.** `$R send --run $RUN ssafy-02 '끼어든 뒤 말'` 뒤 `$R wait --run $RUN ssafy-02 '^못 보냄'`(가짜 B 있음 `마이크 닫힘`, 없음 `발언권 없음 (나: 대기)`). `$R count --run $RUN '끼어든 뒤 말'` 이 모든 단말에서 0.
- **반납.** `$R send --run $RUN ssafy-01 /btn` 뒤 `$R wait --run $RUN ssafy-01 'release ssafy-01 self'`.

10/29 확인: 네 판 모두 통과. 재생 멈춤은 !47 에서 ssafy-01·ssafy-03 모두, 나머지 판은 안 나옴.

## Gotchas

- **이 기능으로는 마이크 닫힘 시간(D-04)을 잴 수 없다.** `revoke` 줄과 `나: 대기` 줄은 같은 처리 안에서 연달아 찍힌다. 가짜 B 가 있는 판에서는 그 사이에 A 가 B 에 `MicClose` 를 보내므로, 두 줄의 시각 차는 "A 가 마이크 닫기를 보내기까지"의 상한일 뿐이다(10/29 노트북 수 ms). 가짜 B 는 `MicClose` 를 받아도 아무 줄도 찍지 않는다(fake_b.py:68-70). 가짜 B 가 없는 판에는 마이크 자체가 없다.
- 발언자가 없을 때 진행자 버튼은 끼어들기가 아니라 진행자 발언 시작(`grant ssafy-01`)이다. ssafy-02 가 아직 발언 중인지 먼저 확인한다.
- 가짜 B 가 있는 판에서는 무음 10초 타이머가 마지막 발화마다 다시 잰다. 끼어들기 뒤에는 진행자에게도 10초 타이머가 열린다. 반납 단계까지 10초를 넘기면 `release ssafy-01 timeout` 이 먼저 나와 반납 wait 가 실패한다. 승인부터 반납까지 쉬지 않고 돈다.
- !48(-120)의 #5(끼어들기로 끝난 발언의 늦은 발화를 받는 쪽에서 버림, `버림: barge_in`)는 사용자 길로 재현할 수 없다. 회수 알림과 발화가 수 ms 안에 엇갈리는 경합에서만 나온다. verified-unreachable — 단위 시험(`test_receive_filter.py`) 몫. 혹시 나오면 실패가 아니다.
