> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-28 Pi 로그 운반기 켜는 법 → sudo 되면 타이머, 아니면 cron

| 스토리·커밋·MR | S15P31E111-115 · !44 (`1f2d60f` README) |
| 누가 정했나 | 상해 (비밀번호를 그 자리에서 치기 어려워서) |

## 상황
사용자 systemd 타이머는 부팅 뒤 로그인 없이 돌려면 `loginctl enable-linger`(sudo)가 필요했다. 2호기는 sudo 로 켰고, 1·3호기는 sudo 없이 켜야 했다.

## 고른 것
두 길을 다 README 에 둔다(4a 타이머+linger, 4b 사용자 crontab+`flock -n`). 둘을 같이 켜지 않는다.

## 버린 것
- 타이머만: sudo 를 못 치는 단말에서 못 켠다.
- cron 만: 겹쳐 띄우는 것을 막으려면 `flock` 이 필요하고, 타이머는 그게 기본이다.

## 근거
- EC2 누적(10/28 16:23): 01 131줄 · 02 126줄 · 03 130줄
- 2호기(타이머)만 1시간 상태 점이 51개(나머지 59~60): 타이머 AccuracySec 기본값 때문(의견)

## 다시 볼 조건
운용 이미지 직전(전부 뺀다). 2호기 점 빠짐이 계속되면 `AccuracySec=1s` 또는 cron 으로 통일.
