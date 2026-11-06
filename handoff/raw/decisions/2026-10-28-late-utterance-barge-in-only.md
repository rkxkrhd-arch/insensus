> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 늦게 온 발화를 버리는 경우 → 진행자 끼어들기만

| 스토리·커밋·MR | S15P31E111-120 · `9d4a0db`, `ede5abf` (MR 전) |
| 누가 정했나 | 상해 (조율 세션이 처음 지시를 잘못 내렸다가 SRS 대로 고침) |

## 상황
발언이 끝난 뒤 네트워크로 늦게 도착한 발화를 재생할지 정해야 했다. 처음 지시는 "진행자 회수·끼어들기면 버림"이었는데, 작업 세션이 옛 SRS 표와 다르다고 짚었다.

## 고른 것
끼어들기(`barge_in`)로 끝난 발언의 늦은 발화만 버린다. 본인 반납·시간 초과·진행자 회수·끊김·세션 종료는 재생한다.

## 버린 것
- 회수·끼어들기 둘 다 버림: SRS 수신 표와 다르다. 회수는 진행자가 말을 하려는 것이 아니라서 마지막 문장을 들려줘도 겹치지 않는다.

## 근거
- 옛 SRS 수신 표 "회수된 발언의 발화가 늦게 도착 → 끼어들기 회수면 버리고, 다른 종료면 재생 (F-07-R13)" (`ee2224e:docs/01-requirements/srs.md:993`)
- 보내는 쪽 규칙은 따로다: 마이크를 닫은 뒤 넘어온 문장은 반납·시간 초과면 보내고 회수 넷이면 버린다 (계약 `events.py:333`, D-32). 받는 쪽은 이미 보내진 발화를 다룬다.

## 다시 볼 조건
끼어들기 직후 진행자 말과 겹치는 일이 실제로 생기면, 또는 회수 뒤 늦은 문장이 혼란을 준다는 피드백이 오면.
