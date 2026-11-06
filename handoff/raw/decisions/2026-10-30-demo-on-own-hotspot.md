> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 시연과 실측은 자체 핫스팟에서 한다

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 조율 세션 추천안, 상해 확인 대기 (속도 모드: 추천안으로 진행 후 보고)

## 상황
멘토링 #04 전에 멘토께 여쭐 것과 우리가 정할 것을 나눴다. 이것은 우리가 정할 수 있는 쪽이다.

## 고른 것
시연과 실측은 자체 핫스팟에서 한다

## 이유
SSAFY Wi-Fi 는 AP 가 한 시간에 Pi 마다 6~16번 끊는다. 끊길 때마다 MQTT 도 끊겨 숫자가 튄다. 제품도 자체 핫스팟으로 돈다(-17 핫스팟 실측).

## 근거
10/30 08:44~10:06, ssafy-01 6회 · -02 11회 · -03 16회

## 다시 볼 조건
핫스팟 실측(-17) 결과가 나오면
