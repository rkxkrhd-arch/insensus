> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 D-04 회수·끊김 뒤 마이크 닫힘 허용 시간 → 1초 이내

| 스토리·커밋·MR | S15P31E111-106 · 코드는 !39 (`9d9b450`) |
| 누가 정했나 | 상해 (10/28 저녁). ⚠️ 옛 SRS 결정 표의 결정 주체는 "팀" — 이정범(LED)·권준선(ASR stop()) 확인 전 |

## 상황
발언권이 회수되거나 진행자와 끊기면 참여자 단말의 마이크를 닫아야 한다(F-12-R6, F-07-R5). 옛 SRS 시험 T-FLOOR-03 에는 "즉시"로만 있어 숫자로 판정할 수 없었다. 단말 사이 시계는 비교하지 않는다(A-05).

## 고른 것
1초 이내. 참여자 단말이 발언권 상태를 받은 시각(또는 끊김을 알아챈 시각)부터 **자기 시계로** 잰다. ASR `stop()`·LED 소등도 같은 시간 안.

## 버린 것
- 0.5초: ASR `stop()` 이 작업 스레드를 기다리면 넘칠 수 있다. Pi 실측 전이라 근거가 없다.
- 수치 없이 "즉시": 시험으로 판정할 수 없다.

## 근거
- 옛 SRS 결정 표 D-04 추천안 "1초 이내" (`ee2224e:docs/01-requirements/srs.md:4101`)
- develop 코드는 상태를 받거나 끊김(LINK_DOWN)을 알면 단말 상태만 바로 바꾼다(`LocalFloor.link_lost()`). B 에 `MicClose` 를 보내는 것은 !47(-99) 뒤, 같은 사건 처리 안에서(`device_link.sync`)
- 알아채는 시간 자체는 따로 본다: T-NET-08 브로커 멈춤 감지 7.9~13.4초 (-106 Jira 댓글)

## 다시 볼 조건
Pi 3대 시험에서 닫힘이 1초를 넘기면. ASR 래퍼가 붙은 뒤(정범 B 어댑터) 다시 잰다.
