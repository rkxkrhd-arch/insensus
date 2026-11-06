> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 문장 중간 쉼은 시연에서 받아들이고, 줄이는 일은 AI 트랙에 넘긴다

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 조율 세션 추천안, 상해 확인 대기 (속도 모드: 추천안으로 진행 후 보고)

## 상황
멘토링 #04 전에 멘토께 여쭐 것과 우리가 정할 것을 나눴다. 이것은 우리가 정할 수 있는 쪽이다.

## 고른 것
문장 중간 쉼은 시연에서 받아들이고, 줄이는 일은 AI 트랙에 넘긴다

## 이유
쉼은 번역이 끝나기를 기다리는 시간이다(쉼표 없는 긴 구). A 가 고칠 수 있는 곳이 아니다. 구를 길이로도 끊는 값(max_clause_chars 60)을 줄이면 쉼이 짧아질 수 있다.

## 근거
단독 데모 8개 중 5개, 2.0~3.4초

## 다시 볼 조건
시연 리허설에서 사람이 들어 어색하면 AI 트랙과 구 길이를 다시 정한다
