# 백엔드·네트워크 트랙 읽기 목록 — 공식 문서와 논문

- 작성일: 2026-10-14 · 대상: 상해 (네트워크·프로토콜 + 백엔드 뼈대)
- 링크는 2026-10-14에 접속 확인 (Raspberry Pi 문서는 자동 접속이 막혀 있어 브라우저로 직접 열 것)
- 원칙: **전부 읽지 않는다.** 표에 적힌 절만 읽고, 오른쪽 "읽으면서 답할 질문"에 답하면 그 문서는 끝이다. 질문은 전부 우리가 정해야 할 설계 값과 연결돼 있다.

## 읽는 순서 한눈에

| 주 | 묶음 | 문서 | 시간 |
|---|---|---|---|
| **W1 (이번 주)** | A. 프로토콜 설계에 바로 필요한 것 | MQTT 5.0 명세 일부, mosquitto.conf, paho 2.x | 약 4시간 |
| W1~W2 | B. 파이썬 백엔드 뼈대 | asyncio 개발 가이드, 이벤트 루프, pydantic, pytest-asyncio | 약 3시간 |
| W2 | C. 발언권·분산 이론 | RFC 8855 (BFCP), RFC 4376, Lamport 1978 | 약 3시간 |
| W2~W3 | D. 단말·운영 | NetworkManager, systemd.service, gpiozero, FastAPI WebSocket | 약 2시간 |
| 필요할 때 | E. 다른 트랙 인터페이스 | LiteRT-LM, moonshine 전사 API, 지연 측정 논문 | 약 1.5시간 |

---

## A. 프로토콜 설계에 바로 필요한 것 (W1, 목요일 프로토콜 v1 전에)

### A-1. MQTT Version 5.0 (OASIS Standard) ⭐ 가장 중요

링크: https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html

명세 전체는 매우 길다. 아래 절만 읽는다. **절 이름을 누르면 그 절로 바로 이동한다.**

| 절 | 내용 | 읽으면서 답할 질문 (= 우리 설계 값) |
|---|---|---|
| [3.1.2.10 Keep Alive](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901045) | 클라이언트가 조용하면 언제 끊긴 것으로 보는가 | Keep Alive를 몇 초로 할까? 멘토 기준(약 10초, 재시도 3회)을 만족하는가? |
| [3.1.2.5 Will Flag](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901040), [3.1.3.2.2 Will Delay Interval](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901062) | 비정상 종료 시 브로커가 대신 보내는 유언 메시지 | 참여자 단말이 꺼지면 진행자는 무엇을 받는가? 그 메시지의 토픽과 내용은? |
| [3.1.2.11.2 Session Expiry Interval](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901048) | 재접속 시 구독·대기 메시지 유지 | 잠깐 범위를 벗어났다 돌아온 단말은 놓친 발화를 받아야 하는가? |
| [3.3.1.3 RETAIN](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901104) | 마지막 메시지를 브로커가 보관 | 지금 발언권 상태(누가 말하는 중인지)를 retained로 둘까? 새로 접속한 단말이 바로 알 수 있게 |
| [4.3 Quality of Service levels](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901234) | QoS 0/1/2의 실제 보장 범위 | 발화 원문, 발언권 요청, 승인 각각 QoS 몇? |
| [4.4 Message delivery retry](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901238) | 재전송이 언제 일어나는가 | 재전송은 재접속 때만 일어난다 → 앱 수준 재시도가 필요한가? |
| [4.6 Message ordering](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901240) | 순서 보장 조건 | 승인과 회수가 순서가 뒤집혀 도착할 수 있는가? 순번(seq)이 필요한가? |
| [4.7 Topic Names and Topic Filters](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html#_Toc3901241) | 토픽 구조와 와일드카드 | 토픽 트리를 어떻게 나눌까? (예: `session/<id>/utterance`, `session/<id>/floor/...`) |

> 같이 볼 해설: [../network/mqtt-deep-dive.md](../network/mqtt-deep-dive.md) — 명세 원문이 어려우면 이 문서로 먼저 감을 잡고 원문을 확인한다.

### A-2. mosquitto.conf 매뉴얼

링크: https://mosquitto.org/man/mosquitto-conf-5.html

| 항목 | 읽으면서 답할 질문 |
|---|---|
| `listener`, `allow_anonymous` | mosquitto 2.x는 listener가 없으면 localhost만 받는다. 진행자 AP에서 참여자를 받으려면 무엇을 써야 하나? |
| `listener ... protocol websockets` | React 화면이 브로커에 직접 붙을 필요가 있나, 아니면 백엔드만 붙나? |
| `persistence`, `max_inflight_messages`, `max_queued_messages` | 브로커가 재시작되면 무엇이 남는가? 큐가 쌓이면 어떻게 되나? |
| `$SYS` 토픽 (mosquitto(8) 매뉴얼) | 접속한 단말 목록을 브로커에서 얻을 수 있나? (답: 수만 나옴 → presence 메시지가 필요) |

### A-3. paho-mqtt 2.x 마이그레이션 가이드와 클라이언트 문서

- 마이그레이션: https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html
- 클라이언트 API: https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html

| 항목 | 읽으면서 답할 질문 |
|---|---|
| `CallbackAPIVersion` | 인터넷 예제 대부분은 1.x 방식이다. 2.x에서 `on_connect` 시그니처는 어떻게 다른가? |
| `loop_start()` vs `loop_forever()` | 콜백은 어느 스레드에서 도는가? → [python-backend.md](python-backend.md) §3 |
| `reconnect_delay_set`, `will_set`, MQTT v5 `properties` | 자동 재접속 간격, 유언 설정, 세션 만료를 코드에서 어떻게 넣는가? |

---

## B. 파이썬 백엔드 뼈대 (W1~W2)

| 문서 | 링크 | 읽을 곳 | 읽으면서 답할 질문 |
|---|---|---|---|
| **Developing with asyncio** ⭐ | https://docs.python.org/3/library/asyncio-dev.html | "Concurrency and Multithreading", "Running Blocking Code", "Debug Mode" | 다른 스레드(paho, gpiozero)에서 루프로 일을 넘길 때 왜 `call_soon_threadsafe`여야 하나? 모델 추론 같은 블로킹 코드는 어디서 돌려야 하나? |
| Event Loop | https://docs.python.org/3/library/asyncio-eventloop.html | `call_soon_threadsafe`, `call_later`, `run_in_executor` | 10초 무음 타이머를 `call_later`로 만들고 취소하는 방법은? |
| Queues | https://docs.python.org/3/library/asyncio-queue.html | 전체 (짧음) | 이벤트 버스를 `asyncio.Queue` 하나로 할까, 종류별로 나눌까? |
| concurrent.futures | https://docs.python.org/3/library/concurrent.futures.html | `ProcessPoolExecutor`, `initializer` | 모델을 워커 프로세스에서 한 번만 로드하려면? |
| pydantic Models | https://docs.pydantic.dev/latest/concepts/models/ | "Basic model usage", "Validating data" | 메시지 스키마에 버전 필드를 넣고, 모르는 필드가 오면 무시할까 거부할까? |
| pytest 시작하기 | https://docs.pytest.org/en/stable/getting-started.html | 전체 | — |
| pytest-asyncio | https://pytest-asyncio.readthedocs.io/en/latest/ | 시작 가이드 | async 함수 테스트를 어떻게 쓰나? |

---

## C. 발언권·분산 이론 (W2) — 논문·RFC

발언권 제어는 "회의 발언권"이라는 이름으로 이미 표준화된 문제다. 우리는 MQTT 위에 직접 만들지만, 용어와 실패 사례는 여기서 빌려 온다.

| 문서 | 링크 | 읽을 곳 | 읽으면서 답할 질문 |
|---|---|---|---|
| **RFC 8855 — BFCP (Binary Floor Control Protocol)** ⭐ | https://www.rfc-editor.org/rfc/rfc8855.html | 1~4절 (Introduction, Terminology, Scope, Overview of Operation), 10절 Floor Participant Operations, 11절 Chair Operations. 13절 Floor Control Server Operations는 훑기 | Floor Chair(진행자), Floor Control Server(브로커가 아니라 진행자 단말 백엔드), 요청 상태 값(Pending, Accepted, Granted, Denied, Cancelled, Released, Revoked)를 우리 상태 머신에 어떻게 대응시킬까? |
| RFC 4376 — Requirements for Floor Control Protocols | https://www.rfc-editor.org/rfc/rfc4376.html | 요구사항 목록 전체 (짧음) | 명세서의 발언권 요구(F-07)와 비교해서 빠진 요구사항이 있나? (예: 요청 취소, 대기열 보기, 의장 교체) |
| **Lamport, "Time, Clocks, and the Ordering of Events in a Distributed System" (1978)** | https://lamport.azurewebsites.net/pubs/time-clocks.pdf | 1~3절 (논리 시계) | 단말 시계가 서로 안 맞는다(오프라인이라 NTP 없음). 그래도 "승인이 회수보다 먼저"를 판단하려면 무엇이 필요한가? → 진행자가 매기는 순번 + epoch |

> 같이 볼 해설: [../network/floor-control.md](../network/floor-control.md) — BFCP 개념을 우리 설계에 대응시킨 표가 있다.

---

## D. 단말·운영 (W2~W3)

| 문서 | 링크 | 읽을 곳 | 읽으면서 답할 질문 |
|---|---|---|---|
| NetworkManager nmcli 설정 | https://networkmanager.dev/docs/api/latest/nm-settings-nmcli.html | `802-11-wireless` (`mode ap`), `ipv4.method shared` | 진행자 핫스팟을 nmcli 한 줄로 만들 수 있나? hostapd+dnsmasq 대신 이걸로 갈까? (멘토 허용) |
| Raspberry Pi 공식 문서 — Configuration | https://www.raspberrypi.com/documentation/computers/configuration.html | Networking 절 | Pi OS의 기본 네트워크 도구가 NetworkManager인지 확인 |
| FastAPI WebSockets | https://fastapi.tiangolo.com/advanced/websockets/ | 전체 | 화면 여러 개가 붙을 때 상태를 어떻게 한꺼번에 보낼까? (이정범님 영역) |
| gpiozero Input / Output | https://gpiozero.readthedocs.io/en/stable/api_input.html | `Button` (`bounce_time`, `when_pressed`) | 버튼 콜백도 별도 스레드다. 루프로 어떻게 넘기나? (이정범님 영역) |
| systemd.service | https://manpages.debian.org/trixie/systemd/systemd.service.5.en.html | `Restart=`, `After=`, `Type=` | 백엔드가 죽으면 몇 초 안에 다시 뜨게 할까? 브로커보다 늦게 떠야 하나? (손정민님과 같이) |

---

## E. 다른 트랙과 맞물리는 곳 (필요할 때)

오케스트레이터가 직접 부르는 쪽이라, 인터페이스만 알면 된다.

| 문서 | 링크 | 알아야 할 것 |
|---|---|---|
| LiteRT-LM | https://github.com/google-ai-edge/LiteRT-LM | `litert-lm serve`의 OpenAI 호환 API, 스트리밍(`stream: true`) 지원 여부 → 번역 결과를 문장 단위로 받기 |
| Moonshine 전사 가이드 | https://github.com/moonshine-ai/moonshine/blob/main/docs/using/transcription.md | 스트리밍 전사 API의 이벤트(부분 결과/최종 결과) → 언제 원문을 MQTT로 보낼지 |
| 지연 측정 논문 노트 | [../../02-research/papers/eval-simuleval-average-lagging.md](../../02-research/papers/eval-simuleval-average-lagging.md) | 단말 간 지연을 어떻게 재고 보고할지 (테스트 계획 T-LAT-01) |
| 잡음 할루시네이션 논문 노트 | [../../02-research/papers/noise-whisper-nonspeech-hallucination.md](../../02-research/papers/noise-whisper-nonspeech-hallucination.md) | 무음 10초 타임아웃을 VAD 기준으로 재야 하는 이유 |

---

## 읽은 뒤 산출물

A·C를 읽고 답한 질문들이 그대로 `04-architecture/mqtt-protocol.md`와 `floor-control.md` v1의 재료가 된다. 질문에 대한 답은 아래 표에 적어 두면 설계할 때 바로 쓴다.

| 질문 | 내 답 | 근거 (문서·절) |
|---|---|---|
| Keep Alive 값 | 후보 6초(감지 3~9초) 또는 10초(5~15초). 감지 시간 = 0.5K~1.5K. 브로커 `max_keepalive`로 전 단말 강제 가능(MQTT 5 클라이언트만). "재시도 3회"는 Keep Alive에 없는 개념 → 앱 하트비트 검토 | MQTT 5.0 §3.1.2.10 [MQTT-3.1.2-20~22], mosquitto.conf `max_keepalive` |
| 참여자 유언 메시지 토픽·내용 | 참여자가 CONNECT 때 "나 오프라인" Will을 맡김 → 진행자가 끊김 표시·발언권 회수. 정상 종료(0x00)면 발행 안 됨. Will Delay로 잠깐 끊김 헛경보 방지(재접속 시 취소). 진행자 단말이 꺼지면 브로커도 같이 죽어 진행자 Will은 무의미 → 참여자가 브로커 끊김으로 감지. 토픽 이름은 프로토콜 문서에서 | §3.1.2.5 [MQTT-3.1.2-7, -8], §3.1.3.2.2 [MQTT-3.1.3-9] |
| 세션 유지 (Session Expiry · Clean Start) | 단말 고정 Client ID + Clean Start 0. Session Expiry ≥ Will Delay (아니면 Will Delay가 무의미). 놓친 발화를 살리려면 발화 QoS 1 + Session Expiry ≥ 예상 끊김 시간(60초 이상 후보). 놓친 발화는 화면 텍스트로, 음성은 지금 것만 (⚠️ 멘토 확인) | §3.1.2.11.2 [MQTT-3.1.2-23], §3.1.2.4 |
| 발언권 상태를 retained로? | ⭕ 상태(발언권 상태, 접속 현황)만 RETAIN, QoS 1. 사건(발화 원문, 발언 요청)은 ❌ — 요청은 진행자가 반영해 상태로 만든다. 세션 종료 시 빈 메시지로 지우거나 토픽에 세션 ID. Will("offline", RETAIN) + 접속 시 "online"(RETAIN) = 접속 현황판 | §3.3.1.3 [MQTT-3.3.1-5~11] |
| 메시지 종류별 QoS | 발화 원문 1 + 메시지 ID 중복 제거 / 발언 요청 1 (진행자가 "이미 대기열에 있으면 무시" = 멱등) / 발언권 상태 공지 1 (QoS 0 공지는 브로커가 버릴 수 있음, 상태는 덮어쓰기라 멱등) / 신호 세기 등 주기 보고 0 (곧 새 값, 지난 값은 무의미). QoS 2는 거의 안 씀. QoS는 구간별 적용 → 발행·구독 QoS 둘 다 맞출 것 | §4.3 [MQTT-4.3.1~4.3.3] |
| 순번(seq)·epoch 필요 여부 | | §4.6, Lamport 1978 |
| 토픽 트리 | | §4.7 |
| BFCP 상태 ↔ 우리 상태 대응 | | RFC 8855 |
