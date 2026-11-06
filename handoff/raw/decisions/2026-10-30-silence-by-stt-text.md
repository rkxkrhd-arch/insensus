> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 무음 10초는 받아 적은 글자 기준으로 잰다

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 상해 결정

## 고른 것
멘토 답 "마이크에 입력 없이 10초"를 "STT 가 마지막 글자를 낸 뒤 10초"로 이해한다. 지금 계약(events.py:447)과 코드 유지. 멘토 질문에서 뺀다.

## 버린 것
VAD(소리) 기준 (ADR-0003 의 문구). ADR-0003 을 이 결정에 맞게 고칠 것.

## 근거
계약·코드가 이미 글자 기준. 측정은 없음.

## 다시 볼 조건
잡음에 STT 가 헛글자를 내서 반납이 늦어지는 일이 현장에서 보이면.
