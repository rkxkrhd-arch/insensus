---
name: reference-e111-broker-tests-parallel-sessions
description: E111 pytest on the shared laptop broker 1883 fails when other worktree sessions run at once; use E111_TEST_MQTT_PORT with a private mosquitto for the verdict
metadata:
  node_type: memory
  type: reference
  originSessionId: edd8be16-3c3a-46b2-bcce-9a7ce268541f
  modified: 2026-11-06T03:35:20.869Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

여러 Orca 워크트리 세션이 동시에 `pytest backend` 를 돌리면 노트북 공유 브로커 1883 에서 서로 섞인다. floor/state 토픽이 하나이고 ssafy-91·92 같은 고정 번호도 겹친다.

증상: 코드와 무관한 test_node_broker 3~4건 fail, 실패 메시지에 다른 세션의 단말 번호(`ssafy-m1cf…`). 같은 코드가 1159 passed 도 3 failed 도 나왔고, 고치기 전 develop 사본도 같은 조건에서 4 failed 였다 (2026-11-06, -184).

**쓰는 법:** 전용 브로커를 빈 포트에 띄우고 판정한다. e111.conf 의 listener 줄만 바꾼다.

```bash
PORT=<빈 포트>; sed "s/^listener .*/listener $PORT 127.0.0.1/" infra/scripts/mosquitto/e111.conf > /임시/private.conf
mosquitto -c /임시/private.conf &
E111_TEST_MQTT_PORT=$PORT .venv/bin/python -m pytest backend -q -rs
```

CI(test-backend)에는 mosquitto 가 없어 브로커 시험은 모두 skip 된다. 실제 브로커 검증은 노트북 몫이다.
