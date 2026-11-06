> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-03 Pi 3대 무인 발언권 시나리오의 시각 기준 → 벽시계가 아니라 T0(세션 시작 알림)

| 스토리·커밋·MR | S15P31E111-156 · 브랜치 be-test/S15P31E111-156-floor-scenario-3pi · `backend/tools/floor_scenario/` · MR 아직 없음 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드). 상해 확인 전 |

## 상황
점심시간에 사람이 버튼을 못 누르는 동안 Pi 3대(ssafy-01 진행자, -02 ko, -03 en)에서 S1~S11 을 돌려야 한다.
조율 세션의 지시는 "가짜 B 표준 입력을 시각표대로 넣는다"였다. 시각표를 무엇에 맞출지 정해야 했다.
- 핫스팟(오프라인)에서는 Pi 시계가 NTP 로 맞는다는 보장이 없다.
- 보이는 Orca 창 세 개에 명령을 보내는 시간도 1~3초씩 어긋난다.
- 무음 10초(device_link.py:24) 안에 승인 → 발화 → 반납이 끝나야 하고, 끼어들기는 참여자가 발언 중일 때 와야 한다. 몇 초 어긋나면 시나리오가 무너진다.

## 고른 것
각 Pi 가 자기 단말의 `발언권: session_start` 줄을 찍은 때를 T0 로 잡고, 그 뒤 T 초마다 넣는다(plan.py).
세 단말이 같은 floor_state 알림 하나로 T0 를 잡으므로 어긋남은 그 알림의 도착 차이뿐이다.
진행자 feeder 는 참여자 둘의 `presence: … online` 을 본 뒤 2초 기다려 `/screen start` 를 넣는다.
브로커에 남은 지난 session_start(retained)는 구독 뒤 1초 안에 오므로 T0 로 쓰지 않는다(feeder.py RETAINED_GAP).
진행자 조작은 `/start`·`/grant` 가 아니라 `/screen start·grant·toggle·end` 로 넣는다(AC 의 "진행자 화면 명령", 화면 앱과 같은 길).

## 버린 것
- 벽시계 시각표(`--at 12:40:00`): Pi 시계 차가 그대로 들어온다. 핫스팟에서 시계를 맞출 방법을 확인하지 않았다.
- 각 feeder 가 켜진 때부터 재기: 창 세 개에 명령을 넣는 시차(초 단위)가 들어온다.
- 줄마다 다른 단말의 결과를 기다리는 사건 구동(rig.py 방식): 단말 하나는 다른 단말의 로그를 못 본다. 노트북 한 곳에서 MQTT 로 지휘하면 되지만 도구가 커지고, 지휘자가 죽으면 전부 멈춘다.

## 근거
- 노트북 local-1·2·3 (11/03): 세 단말 T0 줄 벽시계가 1ms 안 (예: 09:45:52.611 / .612 / .612). 판정 PASS, FAIL 0.
- 같은 local 실행에서 S9 동시 요청의 두 floor_request 가 같은 ms 에 진행자에 닿았다. 시각표가 ms 단위로 맞는다는 뜻이다.
- 결과 폴더: /tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/s156/ (임시, 정리되면 사라짐)

## 다시 볼 조건
- Pi Wi-Fi 에서 판정표의 T0 시각이 100ms 넘게 어긋나면, S9 "동시"가 동시가 아니다. 그때는 진행자가 MQTT 로 신호를 보내는 방식을 다시 본다.
- 시각표 간격(2초)이 Pi 에서 모자라 FAIL 이 나면 간격을 늘린다(END 160초).
