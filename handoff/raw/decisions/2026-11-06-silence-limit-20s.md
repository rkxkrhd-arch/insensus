> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 무음 한도 → 20초 (잠정)

| 스토리·커밋·MR | S15P31E111-168 · `4706616` · [!87](https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/87) |
| 누가 정했나 | 상해 (Jira -168 표, 지시문 evidence/2026-11-06-s168/DIRECTIVE.md) |

## 상황
쉬지 않고 10초 넘게 말하면 STT 글자가 늦게 나와 말하는 중에 반납된다. 무음은 마지막 글자 시각으로 잰다 ([10/30 결정](2026-10-30-silence-by-stt-text.md)).

## 고른 것
`SILENCE_LIMIT_S = 20.0` (`control/device_link.py:24`). 화면 앱의 10초 고정값은 이 스토리에서 고치지 않는다.

## 버린 것
- 10초 유지: 쉬지 않는 26.8초 발언에서 첫 글자가 17.47초, 다음이 +10.50초였다 (`device/silence.py:37-39`). 말하는 중에 반납된다.

## 근거
- 노트북 실측: 마지막 발화 → `floor_release timeout` 20.021초 (`evidence/verify-e111/20261106-105958/ssafy-03.log`).
- 17.47초는 11/04 Pi 측정이다 (`reports/2026-11-06/src/mentoring.tex:87`). 기준 여유는 2.53초다. 20초로 돌린 Pi 값은 없다.
- 옛 SRS 는 10초를 요구한다: F-07-R10, `[멘토 #1]`, F-01-AC6 (`ee2224e:docs/01-requirements/srs.md:1228`, `:502`, `:623`). 옛 SRS 에서 D-03 은 "진행자 발언에도 적용하나" 항목이다 (`:1208`). 지금 문구는 확인하지 않았다.

## 다시 볼 조건
- Pi 에서 쉬지 않는 긴 발언이 20초 안에 글자를 못 내면 (-156 무음 시나리오).
- 멘토나 팀이 10초를 고정 요구사항이라고 하면.
- 발언이 끝난 뒤 20초 동안 다음 사람이 기다리는 것이 길다는 피드백이 오면.
- 멘토 질문 1번(STT 결과와 실제 음성 중 무엇으로 잴까, `mentoring.tex:131`)의 답이 오면.
