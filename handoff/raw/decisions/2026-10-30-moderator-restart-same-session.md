> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 진행자 앱이 다시 켜지면 같은 세션을 다시 알린다 (지금 동작 유지)

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 조율 세션 추천안, 상해 확인 대기 (속도 모드: 추천안으로 진행 후 보고)

## 상황
멘토링 #04 전에 멘토께 여쭐 것과 우리가 정할 것을 나눴다. 이것은 우리가 정할 수 있는 쪽이다.

## 고른 것
진행자 앱이 다시 켜지면 같은 세션을 다시 알린다 (지금 동작 유지)

## 이유
새 세션을 열면 참여자 모두가 처음부터 들어와야 한다. 지금은 새 epoch 로 상태를 다시 알리고 세션은 이어진다. 진행자가 바뀌는 경우는 ADR-0005 대로 새 세션이다.

## 근거
브로커 재시작 뒤 재구독 2.7·3.4초, 발화 정확히 한 번 전달 (10/28)

## 다시 볼 조건
브로커가 다시 켜질 때 retained 가 사라지는 경우(persistence false)를 시험한 뒤
