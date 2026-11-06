> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 지연 예산 1~2초는 번역(MT) 한 구간의 목표로 본다

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 상해 결정

## 고른 것
멘토링 #01 의 "번역 지연 1~2초"를 MT 구간 목표로 이해한다. 멘토 질문에서 뺀다.

## 근거
-141 실측 MT 첫 조각 1.27초·첫 구 2.35초·번역 끝 8.39초(Gemma 4 E2B). 경량 MT 모델로 해 보니 들어오는 것으로 보임(상해 확인, 수치 미기록).

## 다시 볼 조건
경량 모델 Pi 실측이 2초를 넘거나 번역 품질이 떨어지면.
