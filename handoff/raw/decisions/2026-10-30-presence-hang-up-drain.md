> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-30 presence 정상 종료 경합 → DISCONNECT 뒤 쓰기만 닫고, 브로커가 닫을 때까지 받은 것을 버린다

| 스토리·커밋·MR | S15P31E111-145 · 커밋은 이 결정과 같은 날 (브랜치 be-fix/S15P31E111-145-flaky-fakeb-presence) · MR 아직 없음 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드). 상해 확인 전 |

## 상황
10/29 develop 6판 중 2판에서 `test_정상_종료하면_offline_이_바로_오고_Will_은_안_간다` 가 Will(offline)을 하나 더 받아 깨졌다.
오늘 재현으로 원인을 좁혔다. 브로커에 in-flight 한도(mosquitto 20)를 넘은 QoS 1 이 쌓여 있을 때 단말이 DISCONNECT 를 쓰자마자 소켓을 닫으면,
브로커는 그 앞의 PUBACK 에 답해 다음 QoS 1 을 쓰다 Broken pipe 를 만난다. 그러면 DISCONNECT 를 읽기 전에 끊김으로 처리하고 Will 을 보낸다.
브로커가 바빠 단말의 마지막 패킷을 늦게 읽을 때만 난다. paho 는 DISCONNECT 를 쓴 바로 다음에 소켓을 닫는다(client.py `_packet_write`).

## 고른 것
`presence.hang_up(client)`. paho `on_socket_close`(DISCONNECT 를 다 쓴 뒤, 닫기 직전에 불림)에서 `shutdown(SHUT_WR)` 한 뒤,
브로커가 닫을 때(EOF)까지 받은 것을 버린다. 최대 `CLOSE_WAIT` 1초 (D-17 "종료는 바로").

## 버린 것
- 구독을 먼저 끊고 UNSUBACK 뒤에 끝내기 (어제 진단 사본, 25판 0): presence 하나만이면 되지만 node.py 는 발화·발언권도 구독한다. 끝낼 때마다 구독 목록을 다 알아야 한다. 이미 큐에 들어간 QoS 1 이 UNSUBACK 뒤에도 오는지는 확인하지 않았다.
- 끝내기 전에 0.5초 쉬기 (진단 사본): 원인은 그대로 두고 확률만 낮춘다. 종료가 늘 0.5초 늦다.
- DISCONNECT 바이트를 직접 쓰거나 paho 를 고치기: 해시 고정된 paho 2.1.0 밖의 일. on_socket_close 는 공개 API 다.
- 시험만 고치기(공유 1883 retained 정리): 단말(node.py)도 같은 순서라 실제로 Will 이 나갈 수 있다. 시험만 고치면 그것을 가린다.

## 근거
- 확정 재현 (내 mosquitto 를 SIGSTOP 한 채 끝냄, QoS 1 retained 50개): 고치기 전 5판 5판 fail, 고친 뒤 pass. `evidence/2026-10-30-s145-flaky-fix/runs/red-before-fix-5x.txt`
- 조건 가르기 (probe_stop.py, 각 3판): QoS 1 15개(한도 안) 0 · 30개 3 · 50개 3 · QoS 0 200KB 0 · 쌓인 것 없음 0. 브로커 로그는 Will 판만 `disconnected: Broken pipe`.
- 원래 시험 A/B, retained 300개 넣은 내 브로커, 50판씩: develop 10a3047 2/50 (둘 다 :195 offline 하나 더), 고친 판 0/50.
- 멈추지 않은 브로커에서 hang_up 걸린 시간: 30판 중앙 0.39 ms, 최대 0.72 ms. 브로커 로그 30판 모두 `disconnected.` (`runs/time-hang-up.txt`)

## 다시 볼 조건
- paho 를 2.1.0 에서 올릴 때: on_socket_close 가 여전히 DISCONNECT 를 쓴 뒤·닫기 전에 불리는지 본다.
- node.py:557~559 가 아직 옛 순서(say_offline → disconnect → loop_stop)다. 이 스토리 범위 밖이라 두었다. 고칠 때 hang_up 을 쓴다.
- Pi 에서 종료가 1초 넘게 걸리면 CLOSE_WAIT 를 다시 본다.
