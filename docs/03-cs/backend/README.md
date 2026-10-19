# 백엔드 학습 경로 — 뼈대 + 가장자리 전체

- 작성일: 2026-10-12
- 대상: 상해 (① 네트워크·프로토콜 + ⑥ 백엔드 뼈대, 백엔드 전 영역 학습)
- 전제: Java·Spring 경험 있음, Python은 처음에 가까움
- 원칙: **공부한 것이 그대로 실제 코드가 되게 한다.** 아래 실습 10개를 순서대로 풀면 Pi 없이 "가짜 단말 시뮬레이터"가 완성되고, Pi가 도착하면 가짜 모델만 진짜로 바꾸면 된다.

## 단말 백엔드 전체 그림

```
            ┌──────────────────────── 단말 1대 (Python 프로세스) ────────────────────────┐
 버튼 ──▶ GPIO 드라이버 ─┐                                                              │
                        ├──▶ [상태 머신] ◀──▶ MQTT 클라이언트 ◀──▶ (진행자 단말 broker)
 UI  ◀─▶ HTTP·WS API ───┤      │   ▲                                                    │
                        │      ▼   │                                                    │
 LED ◀── GPIO 드라이버 ◀─┘   [오케스트레이터] ── ASR 워커 / MT 워커 / TTS 워커 (별도 프로세스)
                                   │                                                    │
                              재생 큐 ──▶ 오디오 출력 (이어폰)        로그·DB            │
            └────────────────────────────────────────────────────────────────────────┘
   굵은 부분 = 뼈대(본인)      GPIO·HTTP/WS·재생 큐·오디오·로그 = 가장자리(이정범님)
```

## 2주 학습 계획 (Pi 도착 전에 끝내는 것이 목표)

| 일 | 주제 | 읽을 것 | 실습 |
|---|---|---|---|
| 0 | **원본 코드 읽기** (오케스트레이션이 어디 있는지) | [gemma-translator-walkthrough.md](gemma-translator-walkthrough.md) | `server.py` 따라 읽기 |
| 1 | Java → Python 전환, 타입 힌트, pydantic | [python-backend.md §1~2](python-backend.md) | 실습 1 |
| 2 | MQTT 심화 | [../network/mqtt-deep-dive.md](../network/mqtt-deep-dive.md) | 실습 2 |
| 3 | **asyncio와 스레드 브리지** (이 프로젝트의 핵심 난이도) | [python-backend.md §3~4](python-backend.md) | 실습 3 |
| 4 | 발언권 이론 → 상태 머신 | [../network/floor-control.md](../network/floor-control.md), [python-backend.md §5](python-backend.md) | 실습 4 |
| 5 | 진행자 서버 로직, 타이머 | — | 실습 5 + 금요일 멘토링 |
| 6 | 끊김 감지 (Keep Alive, LWT, 하트비트) | mqtt-deep-dive의 Keep Alive·Will 절 | 실습 6 |
| 7 | **(가장자리)** FastAPI WebSocket | [../network/websocket-local.md](../network/websocket-local.md) | 실습 7 |
| 8 | **(가장자리)** GPIO | [../system/gpio-gpiozero.md](../system/gpio-gpiozero.md) | 실습 8 |
| 9 | 멀티프로세스 모델 워커, GIL | [python-backend.md §6](python-backend.md), [../audio-ai/speech-pipeline-latency.md](../audio-ai/speech-pipeline-latency.md) | 실습 9 |
| 10 | **(가장자리)** 재생 큐, 오디오, systemd | [../audio-ai/digital-audio-basics.md](../audio-ai/digital-audio-basics.md), [../system/linux-systemd-deploy.md](../system/linux-systemd-deploy.md) | 실습 10 |

## 실습 10개 — "가짜 단말 시뮬레이터"

모든 실습은 노트북에서 mosquitto 하나로 진행한다. 각 실습마다 **pytest 테스트를 함께 쓴다** (테스트 ID는 [../../05-plan/test-plan.md](../../05-plan/test-plan.md)).

| # | 만들 것 | 완료 기준 | 나중에 실제 코드에서 |
|---|---|---|---|
| 1 | pydantic 메시지 모델 (`Utterance`, `FloorRequest`, `FloorGrant` …) + JSON 왕복 | 잘못된 JSON은 검증 에러 | `protocol/messages.py` |
| 2 | paho 클라이언트 2개: A가 발화를 publish, B가 수신. A는 자기 메시지를 무시 | T-NET-01, T-NET-02 통과 | `net/mqtt_client.py` |
| 3 | paho 콜백 스레드 → `asyncio.Queue`로 넘겨서 메인 루프에서 처리 | 메시지 1000개 유실·순서 뒤바뀜 없음 | 백엔드 이벤트 루프 |
| 4 | 단말 발언권 상태 머신 (순수 함수, I/O 없음) | 상태 전이표 전부를 테스트로 확인 | `core/floor_state.py` |
| 5 | 진행자 발언권 서버: 대기열, 승인, 회수, 10초 무입력 타임아웃 | T-FLOOR-01~05 (가짜 클라이언트로) | `core/floor_server.py` |
| 6 | 끊김 감지: 클라이언트를 `kill -9` → LWT 도착 시간 측정, 하트비트 방식과 비교 | 측정표 작성, T-FLOOR-06 | 프로토콜 설계 근거 |
| 7 | FastAPI WebSocket으로 상태 변화를 브라우저에 push | 브라우저 콘솔에 실시간 표시 | 이정범님 영역 이해 |
| 8 | gpiozero `MockFactory`로 버튼 → 상태 머신 → LED 색 변경 | 소등 → 주황 점멸 → 초록 → 소등 | 이정범님 영역 이해 |
| 9 | 가짜 ASR·MT·TTS 워커를 별도 프로세스로 띄우고 `sleep`으로 지연 흉내 | 워커가 바쁜 동안에도 MQTT·UI가 멈추지 않음 | 오케스트레이터 골격 |
| 10 | 재생 큐: 적체되면 오래된 항목 폐기 | T-TTS-02 | 이정범님 영역 이해 |

> 실습 5의 결과물은 W1 목표인 "가짜 클라이언트로 발언권 흐름 확인"과 같다. 금요일 멘토링에서 그대로 시연할 수 있다.

## 체크포인트 — 이걸 설명할 수 있으면 백엔드를 "내 것"으로 만든 것

- [ ] paho 콜백은 어느 스레드에서 실행되고, 거기서 asyncio 코드를 바로 부르면 왜 안 되는가
- [ ] 모델 추론을 같은 프로세스 스레드에서 돌리면 무엇이 멈추는가 (GIL)
- [ ] QoS 1에서 중복 수신이 생기는 경우와, 메시지 ID로 거르는 방법
- [ ] 발언권 보유자가 끊겼을 때 진행자 서버가 하는 일과, 그 일이 몇 초 뒤에 일어나는가
- [ ] 진행자 단말이 죽으면 무엇이 멈추고, 예비 단말로 어떻게 복구하는가
- [ ] 무음 10초 타임아웃을 소음이 계속 리셋하지 않게 하려면 무엇을 기준으로 재야 하는가
