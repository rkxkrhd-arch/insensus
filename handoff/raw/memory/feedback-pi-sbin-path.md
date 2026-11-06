---
name: feedback-pi-sbin-path
description: Pi(Debian trixie)에서 sbin 도구(iw 등) 유무는 일반 사용자 command -v 로 판단하지 않는다 — PATH 에 /usr/sbin 이 없다
metadata:
  node_type: memory
  type: feedback
  originSessionId: 64167324-f273-4475-b7b5-22243a8e852c
  modified: 2026-10-29T08:56:06.047Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Pi OS(Debian 13 trixie)는 일반 사용자 PATH 에 `/usr/sbin`·`/sbin` 이 없다. 그래서 `command -v iw` 가 비어 있거나 exit 127 이 나와도 iw 가 없는 게 아닐 수 있다. `ls -l /usr/sbin/<도구>`, 전체 경로, `sudo` 로 본다.

**Why:** 2026-10-29 !53 첫 리뷰에서 "1호기에 iw 없음"이라고 썼는데, 우리 os-install.md:148 에는 10/21 세 대 모두 `/usr/sbin/iw` 로 읽은 기록이 있었다. 같은 날 오후 리뷰에서 공개로 정정했다. 정민님은 그 주장을 믿고 README 에 "1호기 없음"을 적은 상태였다.

**How to apply:** 팀원에게 "Pi 에 X 가 없다"고 쓰기 전에 sbin 경로와 sudo 로 한 번 더 본다. 팀원 스크립트의 `command -v` 체크도 non-root 로 돌 때 sbin 을 못 보는지 확인한다. [[feedback-read-code-before-push]] [[feedback-team-comment-style]]
