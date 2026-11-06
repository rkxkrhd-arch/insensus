> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-145 flaky 둘 고친 증거 (2026-10-30)

노트북 WSL2 · Python 3.13 (.venv) · paho 2.1.0 · mosquitto 2.0.18. 커밋 ee5b708 (be-fix/S15P31E111-145-flaky-fakeb-presence, origin/develop 10a3047 위).
브로커 시험은 모두 내 mosquitto(빈 포트)에서 돌렸다. 공유 1883 에는 판 돌리기를 하지 않았다.

| 파일 | 무엇 |
|---|---|
| red-state.diff | 고치기 전 상태: 새 시험 + 동작이 같은 껍데기(to_loop·hang_up) |
| runs/red-before-fix.txt · red-before-fix-5x.txt | 고치기 전 새 시험 4개 fail, 5판 5판 같음 |
| runs/green-after-fix.txt | 고친 뒤 test_fake_b·presence 49 passed (-W error::PytestUnhandledThreadExceptionWarning) |
| runs/fakeb-300/ | test_fake_b.py 300판, 같은 -W error. 300/300 pass, 경고 0 |
| runs/broker-20/ · broker-b/ | test_presence_broker.py + test_node_broker.py 20판. 20/20 pass(17개씩), 경고 0 |
| runs/seeded300-before · -after · broker-c/ | retained 300개 넣은 브로커에서 원래 flaky 시험 50판씩. develop 2/50, 고친 판 0/50 |
| runs/time-hang-up.txt | 멈추지 않은 브로커에서 hang_up 30판: 중앙 0.39 ms, 최대 0.72 ms |
| runs/full-backend-after.txt | 전체 backend 760 passed, 경고 1 (device/test_gpio_led, 이 diff 밖) |
| scripts/ | loop.sh, broker.sh, seed.py, time_hang_up.py, probe_stop.py(조건 가르기), probe_hangup.py(멈추지 않은 브로커로는 재현 안 됨을 본 것) |
