---
name: feedback-pi-visible-terminal
description: "Pi에 쓰는 명령은 사용자가 보는 Orca SSH 창으로 보내고, 다른 팀원이 쓰는 Pi는 읽기 확인도 하지 않는다"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 6f6d3838-b05c-442d-a8b4-736ed593e785
  modified: 2026-10-30T00:48:35.194Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Pi(라즈베리파이)에 무언가를 설치·변경하는 명령은 Orca에 SSH 창을 열어(`orca-ide terminal split --command 'ssh -t -o ServerAliveInterval=15 ...'`) 그 창에 `orca-ide terminal send`로 보낸다. 사용자가 진행을 직접 보고 싶어 한다(10/19 "저 창에 명령을 보내봐 내가 볼 수 있게").

다른 팀원이 작업 중인 Pi(10/19에는 3호기)는 읽기 전용 확인도 하지 않는다. 필요하면 사용자에게 먼저 묻는다(10/19 "3호기는 건들지마 다른 사람이 하고 있으니까").

**Why:** Claude의 직접 `ssh` 원격 쓰기는 auto mode 분류기가 거부했고, 사용자는 공용 단말에서 무엇이 실행되는지 보길 원한다. 다른 사람의 작업 중인 기기는 상태가 계속 바뀌고, 그 사람의 일이다.

**How to apply:** Pi 작업 전에 `orca-ide terminal list --worktree active`로 창을 확인하고, 명령 끝에 `date "+%T STEPn-DONE"` 표시를 붙여 Monitor로 완료를 본다. 감시 조건에 명령 줄 자체와 겹치는 글자(예: `Traceback`)를 쓰지 않는다. 보내기 직전에 창 끝 줄이 `ssafy-NN@ssafy-NN` 프롬프트인지 본다 — ssh 가 끊긴 창은 노트북 셸로 돌아가 있어서, 10/30 Pi 3 정리용 `pkill -f 'pw-top -b'` 가 노트북에서 돌아 이 세션의 셸을 죽였다. 관련: [[project-offline-interpreter]]
