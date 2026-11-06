---
name: reference-wsl-user-unit-check
description: E111 MR 의 systemd user unit 은 WSL user manager 에서 사본으로 직접 띄워 볼 수 있다 (/run/user/1000/systemd/user)
metadata:
  node_type: memory
  type: reference
  originSessionId: eb407036-d111-40e1-81b8-500497dbd33a
  modified: 2026-10-30T03:15:09.603Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

노트북 WSL 에 systemd 255 user manager 가 돈다(`systemctl --user is-system-running` → running). MR 의 user unit 은 경로(%h/e111/...)만 사본 트리로 바꿔 `/run/user/1000/systemd/user/` 에 두고 daemon-reload 하면 그대로 돌릴 수 있다. 이 폴더는 재부팅 때 사라지고 ~/.config 를 안 건드린다. 끝나면 파일을 지우고 daemon-reload 한다.

!61(-64) 리뷰(10/30)에서 이 방법으로 RestartSec=3 < Will Delay 5 충돌을 재현했다. kill -9 뒤 3.4초에 다시 붙으면 offline 이 안 나간다.

**Why:** Pi 를 안 건드리고도 Restart·ExecStopPost·journald 이름을 실제 systemd 로 증명할 수 있다.
**How to apply:** unit·deploy 관련 MR 리뷰 때 쓴다. 브로커는 다른 세션과 안 겹치게 1896x 처럼 비는 포트를 쓴다. pkill -f 에 패턴을 주면 자기 셸도 죽으니 pid 로 끈다. [[feedback-read-code-before-push]]
