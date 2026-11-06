> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# Will Delay 안에 돌아온 발언자는 회수한다 (D-89 ②)

- 날짜: 2026-10-30 (멘토링 #04 준비)
- 누가: 조율 세션 추천안, 상해 확인 대기 (속도 모드: 추천안으로 진행 후 보고)

## 상황
멘토링 #04 전에 멘토께 여쭐 것과 우리가 정할 것을 나눴다. 이것은 우리가 정할 수 있는 쪽이다.

## 고른 것
Will Delay 안에 돌아온 발언자는 회수한다 (D-89 ②)

## 이유
끊겼다 3초 만에 돌아온 단말은 발화 번호가 1부터라 듣는 쪽이 중복으로 버린다. 발언을 이어 주면 그 사이 말은 사라진다. 그래서 다시 붙은 발언자는 반납하고 버튼을 다시 누르게 한다. 당장은 !61 의 재시작 간격을 Will Delay(5초)보다 길게 해 달라고 요청했다.

## 근거
!61 리뷰 재현: 3.3초 재시작 → 발화 둘이 duplicate 로 버려짐, 6.5초 → 정상 회수, 잃는 발화 0

## 다시 볼 조건
A 쪽 코드(다시 붙으면 반납)는 다음 스토리로. 멘토가 다르게 말하면 다시 본다
