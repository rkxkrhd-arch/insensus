> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 무음·장치 실패 반납 직후의 누름은 대기 상태로 판정한다

| 스토리 | S15P31E111-167 |
| 누가 정했나 | Claude (구현 중, 상해가 뒤집을 수 있다) |

## 상황
무음 신호를 받으면 A 는 마이크를 닫고 B 에 대기로 알린다. 그런데 진행자 확인 전까지 `LocalFloor.status` 는 발언 중이고, `DeviceLink.status()` 만 대기였다. 판정을 `view.status` 로 하면 그 사이 온 화면 종료가 받아들여져 반납이 한 번 더 나간다. 판정을 `link.status()` 로 하면 신청이 통과한 뒤 `view.button()` 이 발언 중을 보고 반납을 보낸다.

## 고른 것
`LocalFloor.gave_up()` 을 더해 반납할 때 `_local` 을 대기로 둔다. 버튼 반납과 같은 자리다. `button()` 과 `apply()` 는 고치지 않았다.

## 버린 것
- `button(status)` 처럼 상태를 인자로 넘긴다: `run_command` 에 link 가 없어 표준 입력의 `/btn` 만 다른 상태로 판정한다.
- 확인 전 누름을 전부 거부한다: 화면은 대기를 보여 주는데 신청이 거부된다.

## 근거
테스트 `test_무음_반납_뒤_온_종료는_거부하고_반납을_다시_보내지_않는다`, `test_무음_반납_뒤_진행자_확인_전에_누르면_요청이다`. `gave_up` 을 비우면 후자가 fail 한다 (`evidence/2026-11-06-s167/mutations.txt`). 비웠을 때 종료·취소·물리 버튼은 반납을 한 번 더 보내고 화면 신청은 거부된다 (`evidence/2026-11-06-s167/without-gave-up.txt`). 「`link.status()` 로 판정」 쪽은 코드를 읽고 쓴 것이고 돌려 보지 않았다.
눈에 보이는 변화 하나: 표준 오류의 「나: 대기」가 진행자 확인 뒤가 아니라 반납한 때 찍힌다.

## 다시 볼 조건
-168 이 버튼 반납의 `_local` 유지를 넣으면 `gave_up` 도 같은 표시를 남기게 맞춘다. 합칠 때 본다.
