---
name: reference-broker-test-private-port
description: E111 브로커 시험은 기본이 시스템 mosquitto 1883 이라 다른 세션과 retained floor_state 가 섞여 흔들린다. E111_TEST_MQTT_HOST·PORT 로 전용 브로커를 띄워 가린다
metadata:
  node_type: memory
  type: reference
  originSessionId: 39e3fee0-698b-46e8-870b-7cdde4cb1e0f
  modified: 2026-11-06T04:14:52.737Z
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

`backend/control/tests/test_node_broker.py` 는 기본으로 `localhost:1883` 시스템 mosquitto 를 쓴다. Orca 세션 여럿이 같이 시험을 돌리면 retained `floor_state` 가 섞여 `'보냄 #1' 가 5초 안에 1번 안 나옴` 으로 fail 한다. 판마다 fail 수가 달라진다 (2026-11-06 -183: 8개 → 2개, `review-mr86` 세션과 겹침).

가리는 법: `infra/scripts/mosquitto/e111.conf` 의 listener 를 빈 포트로 바꿔 띄우고 `E111_TEST_MQTT_HOST=127.0.0.1 E111_TEST_MQTT_PORT=<포트> .venv/bin/python -m pytest backend -q`. 전용 브로커에서 통과하면 코드 탓이 아니다. 관련: [[feedback-read-code-before-push]]
