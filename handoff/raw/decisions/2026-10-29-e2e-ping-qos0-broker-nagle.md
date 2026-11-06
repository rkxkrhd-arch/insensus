> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 기기 간 데모의 시계 확인 → ping·pong·recv ack 를 QoS 0 으로. 브로커 set_tcp_nodelay 는 이 스토리에서 안 바꾼다

| 스토리·커밋·MR | S15P31E111-141 · `e9c24f6` · 브랜치 `be-test/S15P31E111-141-device-e2e-demo` · MR 아직 |
| 누가 정했나 | -141 작업 세션 추천안 (속도 모드). 상해 확인 전. 브로커 설정은 인프라(손정민)와 정할 일 |

## 상황
AC "publish → 받음 (NTP 시계, RTT 로 교차 확인)". 노트북 mock(로컬 mosquitto, 같은 기계)에서 ping 왕복이 43ms 로 나왔다. 같은 기계라 1ms 아래여야 한다.

## 고른 것
도구만 쓰는 ping·pong·recv ack 를 QoS 0 으로 보낸다. 시계 확인(듣는 쪽 시계 − 말하는 쪽 시계)은 ping 으로 한다. 발화 자체는 계약대로 QoS 1 이라 recv ack 의 RTT/2 칸에는 "브로커 Nagle 이 섞일 수 있음"을 붙여 둔다.

## 버린 것
- 클라이언트 TCP_NODELAY → 실험에서 효과 없음 (붙잡는 쪽이 브로커다).
- 측정용 브로커를 따로 set_tcp_nodelay true 로 띄움 → 제품 설정과 달라진 길을 재게 된다.
- 팀 브로커 설정(infra/scripts/mosquitto/e111.conf)에 set_tcp_nodelay true 를 넣음 → 인프라 몫이고 이 스토리 범위 밖. 보고서에 발견으로 남긴다.

## 근거
노트북 실험 (scratchpad mock/run.sh, 10/29): 브로커 기본값 RTT 중앙 43.8ms, 클라이언트 NODELAY 만 켜도 43.6~43.7ms, 브로커 set_tcp_nodelay true 면 0.7ms. ping QoS 0 으로 바꾼 뒤 기본 브로커에서도 0.7ms. 발화(QoS 1) recv 의 RTT/2 는 여전히 22ms.
mosquitto 기본값 set_tcp_nodelay false. 팀 설정 파일에 그 줄이 없다 (infra/scripts/mosquitto/e111.conf).

## 다시 볼 조건
Pi 실측에서 publish → 받음(NTP)이 수십 ms 로 나오고 ping 은 작을 때. 인프라가 브로커 설정을 바꿀 때.
