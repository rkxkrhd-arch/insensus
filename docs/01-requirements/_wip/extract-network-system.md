# 자료 추출 보고서 ② 네트워크·단말 백엔드·화면 앱·하드웨어·배포 (2026-10-14)

> 에이전트 추출 결과 원본. SRS 작성 재료이며 MR 전에 지운다.

# SRS 자료 추출 보고서: 네트워크 · 단말 백엔드 · 화면 앱 · 하드웨어 · 배포

## 0. 읽은 자료, 약어, 표기 규칙

**지정 자료** (저장소 루트 `/home/ssafy/orca/workspaces/S15P31E111/backend`)

| 약어 | 경로 |
|---|---|
| NR | `docs/03-cs/network/README.md` |
| MQ | `docs/03-cs/network/mqtt-deep-dive.md` |
| WF | `docs/03-cs/network/wifi-softap.md` |
| FC | `docs/03-cs/network/floor-control.md` (CS 이론 문서) |
| WS | `docs/03-cs/network/websocket-local.md` |
| LR | `docs/03-cs/network/transport-abstraction-lora.md` |
| SR | `docs/03-cs/system/README.md` |
| UI | `docs/03-cs/system/frontend-kiosk-ui.md` |
| GP | `docs/03-cs/system/gpio-gpiozero.md` |
| SD | `docs/03-cs/system/linux-systemd-deploy.md` |
| PW | `docs/03-cs/system/raspberry-pi5-power-thermal.md` |
| BR | `docs/03-cs/backend/README.md` |
| PB | `docs/03-cs/backend/python-backend.md` |
| RL | 브랜치 `be-docs/S15P31E111-12-reading-list`의 `docs/03-cs/backend/reading-list.md` |
| MR | 같은 브랜치의 `docs/03-cs/backend/mqtt-review-01.md` |
| J15 | Jira S15P31E111-15 |
| SS / TR / GL | `docs/01-requirements/spec-summary.md` / `traceability.md` / `docs/GLOSSARY.md` |

**교차 확인용으로 더 읽은 자료** (지정 범위 밖이다. CS 문서에서 "미정"인 항목이 이미 결정됐는지 확인하는 데만 썼다)
- PDF: `docs/01-requirements/spec-original.pdf`의 텍스트 원문
- ADR-0001~0005: `docs/adr/`
- AFC: `docs/04-architecture/floor-control.md` (발언권 상태 머신, 10/13)
- SC: `docs/04-architecture/scenarios.md`
- TP / RR: `docs/05-plan/test-plan.md` / `risk-register.md`
- M1: `docs/meetings/2026-10-mentoring-01.md`
- HW브랜치: `common-docs/S15P31E111-14-hardware-risks`의 risk-register와 mentoring 변경분

**확인 불가 1건.** J15 설명에는 `src/types/protocol.ts`라는 **파일 이름만** 있고 내용은 없다.
- 변경 이력(10/14 14:22~14:23)도 담당자·우선순위·기한·스토리 포인트 변경뿐이다.
- 이 저장소의 모든 브랜치와 로컬 워크스페이스에 해당 파일이 없다.
- 그래서 프론트 WS 메시지 타입 초안은 **확인할 수 없다**. 문서에 남은 타입은 UI §4의 TS 스케치 하나다.

**수치 태그.** 문서 안에 **실측값은 하나도 없다.** 실측은 모두 "1주차 과제"로 남아 있다. 이 보고서는 다음 태그로 구분한다.
- (조사): 공식 또는 2차 출처
- (계산): 문서 안에서 계산한 값
- (예시): 문서가 제안한 시작값으로, 확정이 아니다
- (멘토): 멘토가 정한 값
- (결정): ADR·AFC·SC에서 이미 정한 것

---

## 공통 A. MQTT 계층 (F-04·F-05·F-07·F-12·F-14·N-03에 공통)

### 1. 확인된 사실·수치

**QoS·재전송·순서** (MQ §1, §8. MQTT 3.1.1/5.0 OASIS https://docs.oasis-open.org/mqtt/mqtt/v5.0/os/mqtt-v5.0-os.html)
- QoS는 클라이언트↔브로커 구간(hop-by-hop) 보장이다. 구독자 앱이 처리했다는 보장은 아니다.
- 실효 QoS는 min(발행 QoS, 구독 QoS)이다(§3.8.4).
- 재전송은 **Clean Start=0으로 재접속할 때만** 일어난다(5.0 §4.4). TCP가 살아 있는 동안에는 QoS 1 재전송이 없다. paho 2.x에서 `message_retry_set()`이 제거된 것도 이와 맞는다.
- 순서 보장은 "**같은 발행자·같은 토픽·같은 QoS**"까지다(§4.6, [MQTT-4.6.0-5/6]). 토픽이 다르거나, 발행자가 다르거나, QoS가 다르면 순서를 보장하지 않는다.

**Retained** (MQ §2, MR §4. 5.0 §3.3.1.3)
- 토픽당 1개만 남고, 새 메시지가 오면 교체된다.
- 0바이트 페이로드를 RETAIN=1로 보내면 삭제된다.
- 공유 구독에는 전달되지 않는다.
- 5.0의 Retain Handling은 0/1/2 값을 갖는다.
- QoS 0으로 보낸 retained는 서버가 버릴 수 있다(MR §4-7).

**세션** (MQ §3)
- 5.0에서 Session Expiry Interval(SEI)이 없으면 0이다. 연결이 끊기는 즉시 세션이 끝난다.
- `0xFFFFFFFF`면 만료가 없다.
- paho 2.x의 기본값은 `clean_start=MQTT_CLEAN_START_FIRST_ONLY`다.
- 같은 client_id로 두 연결이 오면 기존 연결이 끊긴다(§3.1.4 takeover). 두 프로세스가 같은 ID를 쓰면 서로 끊어 대는 flapping이 생긴다.

**Keep Alive** (MQ §4, MR §1. §3.1.2.10)
- 16bit 초 단위이며 최대 65,535초다.
- 서버는 **1.5×K** 동안 아무것도 못 받으면 연결을 끊는다. 0이면 비활성이다.
- 끊김 감지 시간 D ∈ (0.5K, 1.5K] (계산). 여기에 Will Delay와 브로커 타이머 해상도가 더해진다.

| K | 감지 범위 | 문서 평가 |
|---|---|---|
| 60초 (paho 기본) | 30~90초 | 멘토 기준보다 너무 느림 |
| 10초 | 5~15초 | |
| 8초 | 4~12초 | MR §7 셀프 체크 |
| 6초 | 3~9초 | "10초 안팎 목표에 근접" |
| 4초 | 2~6초 | 오탐 가능성 |

- 5.0에는 Server Keep Alive가 있다. mosquitto `max_keepalive`(기본 0=무제한)로 강제할 수 있고, 5.0 클라이언트에만 적용된다.

**Will** (MQ §5, MR §2. 3.1.1 §3.1.2.5, 5.0 §3.1.3.2)
- 비정상 종료 때 발행된다. I/O 오류, 1.5K 초과, DISCONNECT 없이 닫힘, 프로토콜 오류가 해당한다.
- 정상 DISCONNECT(0x00)면 Will이 삭제된다. 5.0에서 reason **0x04**로 끊으면 정상 종료여도 발행된다.
- Will Delay는 "지연 시간 경과"와 "세션 종료" 중 먼저 오는 시점에 발행된다. 따라서 **SEI ≥ Will Delay**여야 의미가 있다. 지연 시간 안에 재접속하면 발행되지 않는다.

**Message Expiry** (MQ §6. 5.0 §3.3.2.3.3)
- 브로커는 남은 시간만큼 줄여서 전달한다. retained에도 적용된다.

**토픽** (MQ §9. §4.7)
- 와일드카드는 필터에서만 쓴다.
- `$`로 시작하는 토픽은 `#`·`+` 필터에 매칭되지 않는다.
- 대소문자를 구분하고, 선행 `/`는 빈 레벨을 만든다.

**mosquitto** (MQ §10. https://mosquitto.org/man/mosquitto-conf-5.html)
- **2.x는 listener가 없으면 localhost만 받는다.** listener를 정의하면 `allow_anonymous` 기본값이 false다. "다른 Pi에서 접속이 안 돼요"의 1순위 원인이다.
- 기본값: `persistence false`, `max_inflight_messages 20`, `max_queued_messages 1000`, `sys_interval 10`, `autosave_interval 1800`, `persistent_client_expiration` 없음.
- `$SYS/broker/clients/connected`는 **수만** 준다. `…/active`는 deprecated다. 최신 문서는 내장 persistence 대신 플러그인을 권장한다는 문구가 있다(버전 확인 필요).

**paho-mqtt 2.x** (MQ §11. https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html)
- `CallbackAPIVersion`이 첫 인자로 필수다. VERSION1은 deprecated다.
- 마이그레이션 문서 기준 지원 Python은 **3.7~3.12**다.
- VERSION2 콜백 시그니처는 3.1.1과 5.0에서 같다.
- `on_connect(client, userdata, flags, reason_code, properties)`: `flags.session_present`, `reason_code.is_failure`로 확인한다.
- `on_subscribe(client, userdata, mid, reason_codes, properties)`: 값이 128 이상이면 실패다.
- `publish()`는 `MQTTMessageInfo`를 반환하며 `wait_for_publish()`를 쓸 수 있다.
- 기본값: `max_inflight_messages_set` 20, `reconnect_delay_set` 1~120초 지수 증가, keepalive 60.
- `loop_forever(retry_first_connection=False)`가 기본이라 **첫 연결 실패는 예외**로 나온다.
- 콜백은 paho 네트워크 스레드에서 실행된다.

**MQTT 5.0** 지원: mosquitto 2.x와 paho 2.x 모두 지원한다(MQ §0). 5.0의 Request/Response(Response Topic, Correlation Data)와 User Properties도 쓸 수 있다. 다만 LoRa로 옮기기 어렵다(MQ §0).

### 2. 구현에 필요한 구체 정보

- **mosquitto.conf 예시** (MQ §10, 값은 설계 때 결정)

```
/etc/mosquitto/conf.d/orca.conf
per_listener_settings false
listener 1883 0.0.0.0        # 대안: listener 1883 10.42.0.1
allow_anonymous true
persistence false
max_inflight_messages 20
max_queued_messages 1000
sys_interval 10
# max_keepalive 10
# websockets 리스너: 우리 구조(React↔Python↔MQTT)에서는 불필요
```

- **paho 초기화 예시** (MQ §11): connect 전에 will_set을 부르고, on_connect에서 subscribe한다.

```python
Client(CallbackAPIVersion.VERSION2, client_id="p03", protocol=MQTTv5)
will_set("room/v1/presence/p03", b"offline", qos=1, retain=True)
reconnect_delay_set(min_delay=1, max_delay=8)
connect("10.42.0.1", 1883, keepalive=6)
loop_start()
```

- **Presence 패턴** (MQ §5, MR §5)
  1. CONNECT에 Will(`offline`, retain, QoS 1)을 등록한다.
  2. CONNACK 직후 `online`(retain, QoS 1)을 발행한다.
  3. 정상 종료할 때는 `offline`을 발행한 뒤 DISCONNECT한다.
  4. `presence/+`를 구독하면 현재 접속 현황을 바로 받는다.
- **토픽 범주** (MQ §9): 최소 5개가 필요하다. 발화 이벤트 / 발언권 명령(참여자→진행자) / 발언권 이벤트(진행자→전체) / 발언권 상태(retained) / presence(retained+Will).
- **토픽 권장 구조** (MQ §9): `{app}/{version}/{room}/{kind}/{deviceId}` 형식에 버전 레벨을 포함한다. 명령·이벤트·상태를 토픽으로 나누고 상태만 retained로 둔다.
- **메시지 모델** (PB §2, pydantic): 모델 검증 실패는 `ValidationError`로 거부한다.

```python
Utterance(
    v: int = 1,
    msg_id: str,                        # uuid
    sender: str,                        # device_id
    lang: Lang,                         # StrEnum ko/en
    text: str = Field(max_length=500),
    ts_ms: int,                         # 송신 단말 기준 시각, "단말 간 비교 금지"
)
# model_validate_json / model_dump_json
```

- **Transport 추상화** (LR §1.1, 확정안 아님)
  - `Channel`: {UTTERANCE, FLOOR_CMD(participant→moderator), FLOOR_STATE(moderator→all 스냅샷), PRESENCE}
  - `Envelope(channel, sender_id, msg_id:int, payload:bytes, target:str|None)`
  - `LinkInfo(connected, rssi_dbm, mtu)`
  - `Transport`: `start/stop/send(env, *, reliable, retain_as_state=False)/on_receive/on_link_change/link_info`
  - 구현체: MqttTransport / LoRaTransport / LoopbackTransport(테스트용). 토픽 문자열은 MqttTransport 안에서만 쓴다.
- **멱등·순서** (FC §6)
  - msg_id dedup: 최근 N개 또는 T초를 LRU로 기억한다.
  - 상태 통지형: `holder=P3, seq=42` 형태로 보낸다.
  - 요청마다 req_id를 붙인다.
  - 진행자 단말이 단조 증가 seq를 붙이고, 참여자는 `seq ≤ 내가 아는 최신 seq`인 통지를 무시한다.
  - 재시작 대비로 **epoch + seq** 쌍을 쓰거나 seq를 영속화한다.
- **스레드 경계** (PB §3, WS §3): `on_message`에서 `loop.call_soon_threadsafe(queue.put_nowait, evt)`로 넘긴다. 대안은 `asyncio.run_coroutine_threadsafe` 또는 aiomqtt다.
- **RL「읽은 뒤 산출물」의 "내 답"** (설계 후보, 미확정)

| 질문 | 후보 |
|---|---|
| Keep Alive | 6초(감지 3~9초) 또는 10초(5~15초). `max_keepalive`로 강제 가능. "재시도 3회"는 Keep Alive에 없는 개념이라 앱 heartbeat 검토 |
| Will | 참여자가 "offline" Will을 맡긴다. 진행자 단말이 꺼지면 브로커도 같이 꺼지므로 진행자 Will은 무의미하다. 참여자는 브로커 끊김으로 감지한다 |
| 세션 | 단말 고정 client ID + Clean Start 0 + SEI ≥ Will Delay. 놓친 발화를 살리려면 발화 QoS 1 + SEI 60초 이상이 후보. **놓친 발화는 화면 텍스트로만, 음성은 지금 것만** (⚠️ 멘토 확인) |
| retained | 상태(발언권 상태, 접속 현황)만 QoS 1로 건다. 사건(발화 원문, 발언 요청)은 걸지 않는다. 세션 종료 때 빈 메시지로 지우거나 토픽에 세션 ID를 넣는다 |
| QoS | 발화 1 + msg_id dedup / 발언 요청 1(진행자 쪽에서 멱등 처리) / 발언권 상태 1 / 신호 세기 같은 주기 보고 0 / QoS 2는 거의 쓰지 않음 |
| 빈칸 | seq·epoch, 토픽 트리, BFCP 상태 대응 |

- **코드 모듈 경로 후보** (BR 실습표): `protocol/messages.py`, `net/mqtt_client.py`, `core/floor_state.py`, `core/floor_server.py`

### 3. 미정 사항

- **MQTT 버전.** 3.1.1과 5.0 중 무엇으로 고정할지, 5.0 기능(No Local·Will Delay·Message Expiry)에 프로토콜 의미를 맡길지가 미정이다(MQ 질문 1).
  - 문서 추천: VERSION2 + MQTTv5로 통일하고, sender_id·msg_id·timestamp는 페이로드에도 중복해서 넣는다(MQ §0, §11).
- 종류별 QoS, client_id 규칙(기기 시리얼?), Clean Start·SEI 값(MQ 질문 2·4)
- retained 대상과 진행자 앱 재시작 때 정리·재발행 절차(MQ 질문 5)
- Will Delay 값(MQ 예시 3~5초, 질문 6)
- 발화 만료 기준: Message Expiry 대 ts 기반 폐기(MQ 질문 7)
- mosquitto 인증, 바인딩, persistence, `$SYS` 사용 여부(MQ 질문 8)
- **토픽 트리, seq·epoch 규칙, BFCP 대응.** RL 표에서 빈칸이다. 토픽 예시도 문서마다 다르다(4절 참고).
- msg_id 형식: uuid 문자열(PB) / 발신자별 단조 증가 정수(LR) / `{device}-{counter}`(FC §6.1)
- 직렬화와 버전 필드: JSON 대 CBOR·MessagePack. 버전 필드를 처음부터 넣을지(NR 질문 4, LR 질문 2). LR 권장은 "처음엔 JSON + 스키마 버전"이다.
- 발화 텍스트 최대 바이트 상한(LR 질문 3). 기기 ID를 문자열로 할지, 0~15 정수로 할지(LR 질문 4)
- Transport 인터페이스를 1주차에 확정할지(LR 질문 1). paho(스레드) 대 aiomqtt(WS 질문 3, PB §3 "팀 합의 후")
- **의존 관계.** `04-architecture/mqtt-protocol.md`(작성 예정, W1)와 버전 고정표(손정민, N-08)가 모두 미작성이다.

---

## 공통 B. 단말 백엔드 프로세스 구조

### 1. 확인된 사실

- **실행 방식 3종** (PB §3): paho(`loop_start`)와 gpiozero(`when_pressed`)는 **각자 자체 스레드**에서 돈다. FastAPI/WS와 타이머는 **asyncio 메인 루프**에서 돈다.
- **규칙** (PB §3): 모든 이벤트를 루프 하나로 모으고, 상태 변경은 그 루프 안에서만 한다. 그러면 락이 필요 없다. 다른 스레드에서 루프로 넘길 때는 `call_soon_threadsafe`를 쓴다.
- **금지** (PB §4): 루프 안에서 `time.sleep()`이나 모델 추론 같은 동기 호출을 하면 MQTT·UI·타이머가 모두 멈춘다.
- **GIL** (PB §6): ASR·MT·TTS는 각각 별도 프로세스로 띄우는 것이 기본안이다(PB는 "ADR-004 후보"라고 적었다).
  - `ProcessPoolExecutor(max_workers=1, initializer=_init)`는 결과를 한 번에 받는다.
  - 스트리밍하려면 `multiprocessing.Queue`를 쓰는 전용 워커가 필요하다.
  - 동시 발화가 1명이므로 단말당 번역 워커는 1개면 된다.
- **워커 관리** (SD §2.3): 6주 프로젝트에서는 백엔드가 자식 프로세스로 관리하고, 워커가 죽으면 백엔드가 다시 띄우는 쪽을 권장한다.
- **타이머** (PB §4): `loop.call_later`로 걸고 `TimerHandle.cancel()`로 리셋한다. 무음 10초 타이머에 쓴다.
- **역할 분담** (BR 그림)
  - 뼈대(상태 머신, MQTT 클라이언트, 오케스트레이터): 상해
  - 가장자리(GPIO, HTTP·WS API, 재생 큐, 오디오, 로그·DB): 이정범
- **Python 버전** (PB 머리말): "Trixie 기반 → Python 3.13 예상", 버전은 손정민 버전 고정표를 따른다.
- **도구** (PB §1, §8): uv 또는 pip+venv, 오프라인 설치용 wheel 사전 다운로드, pytest, pytest-asyncio, mypy/pyright, gpiozero MockFactory, 노트북 mosquitto

### 2. 구현에 필요한 구체 정보

- PB §3에 이벤트 루프 + paho 브리지 코드 골격이 있다. `Client(VERSION2, client_id="dev-01")`, `keepalive=6`, `subscribe("demo/#", qos=1)`을 쓴다.
- PB §6에 ProcessPoolExecutor 골격이 있다. `if __name__ == "__main__"`이 필수다.
- 실습 10개(BR)가 완료 기준과 테스트 ID까지 포함해 단계별 착수 순서가 된다. 실습 3의 완료 기준은 "메시지 1000개 유실·순서 뒤바뀜 없음", 실습 9는 "워커가 바쁜 동안 MQTT·UI가 멈추지 않음"이다.

### 3. 미정

- FastAPI 대 aiohttp(WS 질문 3)
- 이벤트 버스를 `asyncio.Queue` 하나로 할지, 종류별로 나눌지(RL B)
- pydantic이 모르는 필드를 무시할지 거부할지(RL B)
- 워커를 별도 systemd 유닛으로 둘지, 자식 프로세스로 둘지(SD §2.3은 자식 프로세스 권장)
- aiomqtt 도입 여부(PB §3)

---

## 공통 C. 화면 앱 ↔ 단말 백엔드 (F-09·F-10·F-11·F-12 표시)

### 1. 확인된 사실

- 화면 앱과 백엔드는 같은 Pi에서 localhost로 통신한다. 문제는 프로세스 재시작과 새로고침뿐이다(WS §1).
- WebSocket API는 **자동 재연결이 없다**(MDN, WS §4).
- 흔한 패턴은 "**명령은 HTTP POST, 이벤트는 WS push**"다. 대안은 전부 WS로 하거나 SSE를 쓰는 것이다(WS §1).
- **상태의 주인은 백엔드다.** 화면 앱은 표시와 의도 전달만 한다. 낙관적 업데이트는 금지다(UI §4).
- **J15 개요**
  - 상태: To Do, High, SP 3, 기한 2026-10-14, 담당 이승현
  - 에픽: S15P31E111-6「단말 화면 · 설정」
  - 스프린트: "W1 기반 고정(10/12~10/16)". 목표는 "인터페이스 계약 v1(MQTT·WS·모델 래퍼)"다.
  - 관련 요구사항: F-10, F-11
- **J15 완료 조건(AC)**
  - 설정 화면: 역할 **Host/Guest**, 언어 **KO/EN**, Join
  - 참여자 화면 4개 상태가 목업 이벤트로 전환된다: **수신 중 / 발언 요청 중 / 발언 중 / 통신 범위 이탈**
  - 진행자 화면: 발언 중 표시, 대기열 목록, 승인/회수 버튼
  - 480x320 고정 레이아웃에서 깨지지 않는다
  - 목업 레이어가 `src/types/protocol.ts`(내용 확인 불가)를 그대로 쓴다

### 2. 구현에 필요한 구체 정보

- **서버** (WS §2)
  - FastAPI `@app.websocket("/ws")`: accept 직후 `{"type":"snapshot", **current_state()}`를 보낸다.
  - `clients: set[WebSocket]`에 연결을 모아 broadcast하고, 송신 실패한 소켓은 제거한다.
  - **127.0.0.1에 바인딩한다.**
- MQTT 메시지를 그대로 넘기지 말고 **UI용 이벤트로 바꾼다.** 번역 결과는 넣고 내부 필드는 뺀다(WS §3).
- **재연결**: `onclose`에서 지수 백오프로 다시 붙는다. 간격은 문서마다 다르다(4절). 끊긴 동안 "연결 중…" 오버레이를 띄우고, 재연결 직후 snapshot으로 전체를 다시 맞춘다(WS §4, UI §4).
- **생존 확인**: WS ping/pong(RFC 6455 §5.5.2~3) 또는 앱 heartbeat
- **연결 상태 3종을 구분해 표시**한다(WS §4).
  1. 화면 앱↔백엔드 끊김(로컬 문제)
  2. 백엔드↔브로커 끊김(네트워크·진행자 문제)
  3. 신호 약함(RSSI)
- **TS 타입 스케치** (UI §4)

```ts
type State = "IDLE" | "REQUESTING" | "SPEAKING" | "END";
type ServerMsg =
  | { type: "snapshot"; state: State; deviceId: string; lang: string; lastText?: string }
  | { type: "state"; state: State }
  | { type: "caption"; text: string; final: boolean }
  | { type: "health"; throttled: string; tempC: number };
// 클라이언트 → 서버: 의도만 보낸다. 예: {"type":"button"}
```

- **서빙** (UI §3)
  - 개발 PC에서 `npm run build`로 만든 `dist/`만 배포한다. Pi에는 Node.js가 필요 없다.
  - 백엔드가 `dist/`를 정적 마운트하고, SPA의 알 수 없는 경로는 `index.html`로 보낸다.
  - Vite `base: "./"` 또는 `"/"`를 쓴다.
  - 같은 origin(`http://localhost:8000`, 예시)에서 페이지와 WS를 함께 제공하므로 CORS 문제가 없다.
- **헬스 체크**: kiosk.sh가 백엔드의 `/healthz`를 기다린다(UI §4, SD §4.2).

### 3. 미정

- 명령을 HTTP로 보낼지, 전부 WS로 할지, SSE를 쓸지(WS 질문 1)
- UI 이벤트 스키마와 snapshot 포맷을 누가, 언제 확정할지(WS 질문 2). `04-architecture/ws-events.md`(⑤⑥)는 작성 예정이다.
- 백엔드가 재시작될 때 화면 동작(WS 질문 4)과 연결 상태 3종의 표시 방법(WS 질문 5)
- 백엔드 포트(8000은 예시)와 빌드 산출물 경로 합의(UI §3)

---

## F-04 원문 텍스트 1:N 브로드캐스트

### 1. 확인된 사실·수치

- **명세**: "발화 원문 텍스트를 전 단말에 배포, 각 단말이 자체 판단하여 번역·재생"(PDF, SS §3)
- **멘토**: "텍스트만 전송"(TR). 트랙 ①, 검증 T-NET-01(1명 발화 → 3대 수신, 모든 단말에 1회씩 도착), 마일스톤 M2
- **전송 단위 = 발화** (결정: ADR-0001 accepted). 원문 메시지에는 발언 번호와 발화 번호가 들어가야 한다. SC S-02의 utterance 필드 후보는 발신 단말 ID, 언어, 원문, 발언 번호, 발화 번호다.
- **UDP 브로드캐스트를 쓰지 않는 근거** (WF §1.5, RFC 9119 §3.1.1~3.1.4, §4.3)
  - Wi-Fi 브로드캐스트·멀티캐스트에는 ACK와 재전송이 없다. 5% 이상 손실도 드물지 않다.
  - 가장 느린 basic rate로 보내고, DTIM까지 버퍼링되어 늦어진다.
  - MQTT는 TCP 유니캐스트라 802.11 ACK와 재전송을 그대로 누린다. 참여자 10명이면 10번 보내지만 텍스트라 무시할 만하다.
- **무선 구간** (WF §1.1): STA끼리 통신하면 AP를 거쳐 2-hop이 된다. 하지만 브로커가 AP 자신이므로 MQTT는 1-hop이다.
- **크기** (LR §2.3, WF §1.2)
  - 한글은 UTF-8에서 글자당 3바이트다. 20자면 약 55바이트(계산)다. JSON으로 감싸면 50바이트 이상 늘어난다.
  - Wi-Fi에서는 텍스트 수백 바이트 수준이라 대역폭이 아니라 연결 안정성이 관건이다.

### 2. 구현 정보

- **QoS 후보**: MQ §1은 "QoS 0 또는 QoS 1 + Message Expiry", RL은 "QoS 1 + msg_id dedup"이다.
- **retained로 걸지 않는다.** 사건 메시지라서, 걸면 새로 켠 단말이 몇 분 전 발화를 재생한다(MQ §2, MR §4-4).
- **만료** (MQ §6): Message Expiry를 수 초~수십 초로 거는 것이 후보다. 대안은 페이로드 timestamp로 앱이 버리는 방식이다.
- **발행 시점**: ASR 부분 결과와 최종 결과 중 무엇을 언제 보낼지는 ASR 트랙과 맞춰야 한다(NR §5). ADR-0001은 "발화가 끝날 때마다"로 정했다.

### 3. 미정

- QoS, 만료 시간, 토픽 이름, 필드 확정(mqtt-protocol.md)
- 놓친 발화 처리: "화면 텍스트만, 음성은 현재 것만"(RL, MR, ⚠️ 멘토 확인 중). 이 안은 SEI ≥ 60초 + QoS 1이 전제라 Message Expiry 안과 충돌한다(4절).
- 쉼 길이와 발화 최대 길이: ASR 트랙(차서영)이 실측으로 정한다(ADR-0001, SC 질문 4)
- 텍스트 길이 상한: pydantic `max_length=500`(문자, 예시) 대 LoRa를 대비한 바이트 상한(LR 질문 3)

---

## F-05 자기 발화 필터

### 1. 확인된 사실

- **명세**: 발신자 ID 기반(SS). 트랙 ①⑥, T-NET-02(자기 발화를 재생하지 않음)
- **MQTT 5.0 No Local** 구독 옵션(§3.8.3.1)을 쓰면 브로커가 자기 메시지를 대신 걸러 준다. 3.1.1에는 없다. 공유 구독에서 No Local을 쓰면 프로토콜 오류다(MQ §0, §7).
- LR §1.1은 self-filtering을 **상위 계층에서 sender_id로도** 하고, No Local은 보너스로 보라고 한다.

### 2. 구현 정보

- `Utterance.sender`를 자기 발화 필터용 device_id로 쓴다(PB §2). 수신한 sender가 내 단말 번호와 같으면 번역·TTS를 하지 않는다.
- 발신자 ID 위치(MQ §9-5)
  - 토픽에 넣으면 ACL과 필터가 쉽다.
  - 페이로드에 넣으면 LoRa 같은 비MQTT 전송으로 옮기기 쉽다.
  - 둘 다 넣는 것도 흔하다.
- client_id는 단말마다 고정한다(MQ §3).

### 3. 미정

- No Local 사용 여부(MQ 질문 1)
- 발신자 ID 형식과 값(4절의 단말 번호 불일치 참고)
- 자기 발화를 **화면에** 표시할지: 어느 문서에도 없다(5절)

---

## F-07 발언권 (진행자 승인·회수·우선권)

### 1. 확인된 사실·근거

- **명세**: "동시 1명만 발화 가능하도록 토큰 관리, 진행자가 승인·회수 및 우선권 보유"(PDF)
- **멘토**: 빈 발언권을 자동 부여하지 않고 "관리자가 부여"한다. 진행자 교체는 수동이다(TR, M1). 검증 T-FLOOR-01~06, 마일스톤 M3
- **중앙집중형을 고른 근거** (FC §1~2)
  - 토큰 링, Ricart–Agrawala 같은 분산 상호배제는 권한자가 없는 환경용이다.
  - 불변식: holder는 항상 최대 1명이다. 모든 상태 변경은 서버에서 직렬화한다.
  - 참여자 화면은 서버 상태의 사본일 뿐이다.
- **BFCP 대응** (RFC 8855 2021, RFC 4582 대체. FC §3. https://www.rfc-editor.org/rfc/rfc8855.html)

| BFCP 용어 | 우리 설계 |
|---|---|
| Floor Control Server | **진행자 단말의 앱 로직** (브로커가 아니다) |
| Floor Chair | 진행자(사람 + UI) |
| Floor Participant | 참여자 단말 |
| Floor Request ID | 요청 식별자 |
| Beneficiary | 진행자가 특정 참여자를 지명하는 경우와 비슷 |
| Priority | 진행자 우선권 |

  - REQUEST-STATUS 값: 1 Pending, 2 Accepted, 3 Granted, 4 Denied, 5 Cancelled, 6 Released, 7 Revoked. Queue Position(8bit)은 Accepted일 때만 의미가 있다(§5.2.5).
  - 프리미티브: FloorRequest, FloorRelease(획득 전 취소에도 쓴다), FloorRequestStatus, ChairAction, Hello/HelloAck, FloorStatus
  - 서버는 ChairAction을 그대로 따르지 않을 수도 있다(§4.2). UDP 모드에서는 피어당 미완료 요청 트랜잭션이 1개다(§6.2).
  - 가져올 아이디어(FC §3.3): ① 요청 ID ② 상태 통지형 전달 ③ Cancel과 Release 통합 ④ Chair와 Server의 논리적 분리
- **경쟁 조건** (FC §5)
  - 동시 요청은 서버 도착 순서가 공식 순서다. 시계가 동기화되어 있지 않아 누가 먼저 눌렀는지는 판별할 수 없고, 판별할 필요도 없다.
  - 그 밖의 경우: cancel과 grant가 엇갈림, 끊긴 요청자에게 grant, 발언자 끊김, 진행자 끊김(Pi 전체 다운과 앱만 다운을 구분)
- **장애 감지** (FC §7.1): 정확성과 속도는 트레이드오프다(Chandra & Toueg 1996). 멘토의 "느려도 OK"는 정확성을 택하라는 뜻으로 해석된다(⚠️ 문서의 해석).
- **자동 승계를 배제하는 근거 5가지** (FC §8): split-brain, 진행자 Pi=AP·브로커라는 물리적 현실, 감지가 느리고 부정확함, 사회적 맥락, 빈 발언권 자동 부여 금지와 같은 논리
- **시계** (FC §6.2): Pi 5는 RTC를 탑재했지만 배터리는 별도다. NTP가 없다. Lamport 1978을 참고한다.

**교차 확인: 이미 결정된 것**
- ADR-0004(accepted): 진행자 단말 하나가 받은 순서대로 결정한다.
  - 승인 뒤 도착한 취소는 반납(사유 본인 반납)으로 처리한다.
  - 끼어들기로 끊긴 참여자의 요청은 대기열에 다시 넣지 않는다.
  - 대기열에 있던 단말이 끊기면 대기열에서 뺀다.
- ADR-0002(**proposed**): 우선권 = 즉시 회수 후 끼어들기
- ADR-0003(accepted): 시간 초과는 발언 단말이 판정한다.
- ADR-0005(accepted): 진행자를 교체하면 새 세션으로 시작한다.
- AFC
  - 전역 상태는 세 값의 묶음이다: 세션(없음/진행 중), 현재 발언자(없음/참여자 X/진행자), 대기열(도착 순서).
  - 이벤트 처리표 #1~#15와 라운드 3 Q1~Q7이 있다. Q1 진행자 버튼 재입력 = 반납, Q3 승인 ack 없음 ⚠️, Q4 발언 중 승인은 막음 ⚠️, Q5 대기열 무제한(최대 9), Q7 발언 최대 시간 없음 ⚠️
- SC 메시지 11종: `device_info`, `device_presence`, `session_start`, `session_end`, `floor_request`, `floor_cancel`, `floor_grant`, `floor_release`, `floor_revoke`, `floor_state`, `utterance`
  - 반납 사유 2개: 본인 반납, 시간 초과
  - 회수 사유 4개: 진행자 회수, 진행자 끼어들기 ⚠️, 연결 끊김, 세션 종료

### 2. 구현 정보

- **상태 머신을 순수 함수로** (PB §5)

```python
step(state, event) -> (next_state, effects)
S = {IDLE, REQUESTING, SPEAKING}
E = {BUTTON, GRANTED, REVOKED, SILENCE_TIMEOUT}
# 효과: publish_request / publish_cancel / publish_release / open_mic / close_mic
# 정의되지 않은 조합은 무시한다. pytest로 전이를 고정한다.
```

- **진행자 쪽 서버** (BR 실습 5): 대기열, 승인, 회수, 10초 무입력. 가짜 클라이언트로 T-FLOOR-01~05를 검증한다.
- **상태 통지형 메시지와 retained**
  - FC §9 정상 흐름: `state: queue=[r7 Pending], seq=41 (retained)` → `holder=P3(r7 Granted), seq=42` → `holder=none, seq=43`
  - 발언권 상태는 retained, QoS 1로 건다(RL, MR).
  - persistence가 꺼져 있으면 진행자 Pi를 재부팅할 때 retained가 사라진다. 그래서 진행자 앱이 시작할 때 상태를 다시 발행한다(MQ §2).
- **진행자 앱 Will** (MQ §5): 진행자 앱도 Will을 등록한다. 브로커는 살아 있고 앱만 죽은 경우를 이것으로 알 수 있다.
- **상태 머신 설계 체크리스트** (FC §4.3): 모든 (상태, 이벤트) 쌍, 종료 상태에서 들어온 이벤트, 타이머 소유자, 서버 재시작

### 3. 미정 (FC의 설계 질문과 현재 상태)

| FC 질문 | 현재 상태 |
|---|---|
| Q1 이벤트형 대 스냅샷형 대 혼합 | **미결.** AFC는 "발언권 상태"를 알리는 방식으로 썼는데, SC 메시지 목록에는 `floor_grant`·`floor_revoke` 이벤트도 대상 단말에게 보낸다. RL과 MR은 "사건은 진행자에게만, 진행자가 상태를 공지"라는 입장이다 |
| Q2 대기열과 순번 공개 | 대기열을 두고, 참여자에게 순번은 보여 주지 않는다(SC S-06) |
| Q3 Deny | AFC에 명시적인 거절이 없다. 승인 불가는 UI에서 막는다(#7, Q4). ⚠️ 거절 메시지는 정의되지 않음 |
| Q4 취소·승인 엇갈림 | 결정됨(ADR-0004, AFC #5) |
| Q5 무입력 타이머 소유자 | 발언 단말이 판정한다(ADR-0003). 서버 백업 타이머는 두지 않고 끊김 감지가 대신한다 |
| Q6 grant ack | 보내지 않는다(AFC Q3 ⚠️) |
| Q7 진행자 앱만 다운됐을 때 현재 발언자 처리, 재시작 시 복원 대 리셋 | **미결.** ADR-0005는 단말 교체만 다룬다. MR 답 4는 "앱 재시작이면 retained로 복구 가능"을 설명할 뿐 정하지는 않았다 |
| Q8 msg_id 형식, dedup 창, seq·epoch | 미결(RL 빈칸) |
| Q9 우선권 | ADR-0002 proposed, 멘토 확인 대기 |
| Q10 이양 범위 | ADR-0005: 예비 단말을 진행자로 부팅하고 같은 SSID를 쓰며 새 세션으로 시작한다. ⚠️ 살아 있는 진행자끼리 이양하는 절차는 없다 |

- 멘토 확인 대기(M1): 진행자 발언에도 무음 10초를 적용하는지(AFC Q2), 세션 전 요청을 무시하는 것(⚠️ 명세 근거 없음)

---

## F-08 물리 버튼 + LED

### 1. 확인된 사실·수치

- **명세**: 대기(소등) → 요청(주황 점멸, 다시 누르면 취소) → 발언 중(초록 점등, 마이크 개방) → 종료(본인 반납 / 진행자 회수 / 시간 초과)
- **멘토**: 시간 초과 = **마이크 무입력 10초**(TR). 검증 T-HW-01(소등→주황 점멸→초록→소등), T-FLOOR-04. 트랙 ⑥③, M4
- **GPIO 기초** (GP §1)
  - 40핀 헤더, **논리 전압 3.3V**. 5V 신호를 직접 넣으면 안 된다.
  - gpiozero는 기본이 BCM 번호다. `"BOARD11"` 같은 물리 번호 문자열도 받는다. 배선도에는 둘 다 적는다.
  - LED에는 직렬 저항(보통 수백 Ω)이 필수다.
- **Pull-up·pull-down** (GP §2. https://gpiozero.readthedocs.io/en/stable/api_input.html)
  - 기본 `pull_up=True`: 버튼을 GPIO와 **GND** 사이에 연결하고, 누르면 LOW다.
  - `pull_up=False`: 반대편을 3V3에 연결한다.
  - `pull_up=None`: 외부 저항을 달고 `active_state`를 지정한다.
  - **권장: 기본값 + GPIO–GND 연결**
- **Debounce** (GP §3)
  - `bounce_time` 기본값은 None(디바운스 없음)이다. 채터링이 곧 "요청→즉시 취소" 버그가 된다.
  - 길게 누르기: `hold_time` 기본 1초, `hold_repeat` 기본 False
- **Pi 5와 gpiozero** (GP §4. https://gpiozero.readthedocs.io/en/latest/api_pins.html)
  - Pi 5의 GPIO는 **RP1**에 연결되어 있다. 그래서 RPi.GPIO는 동작하지 않는다(2차 출처).
  - gpiozero 공식 문서: "**Only lgpio works on the Pi 5.**" 기본 팩토리 시도 순서는 lgpio → rpigpio → pigpio → native다.
  - gpiozero 2.0부터 LGPIOFactory가 기본이다. `GPIOZERO_PIN_FACTORY`로 강제 지정할 수 있다.
  - gpiochip4 대 gpiochip0은 자료가 상반된다 ❓ 확인불가. `gpiodetect`/`gpioinfo`로 확인한다.
  - 권한: `gpio` 그룹(Pi OS 기본 사용자는 포함)
- **출력 API** (GP §5. https://gpiozero.readthedocs.io/en/stable/api_output.html)

```python
RGBLED(red, green, blue, active_high=True, initial_value=(0,0,0), pwm=True, pin_factory=None)
RGBLED.blink(on_time=1, off_time=1, fade_in_time=0, fade_out_time=0,
             on_color=(1,1,1), off_color=(0,0,0), n=None, background=True)
RGBLED.pulse(...)
```

  - `.color=(r,g,b)`는 각 0~1이다. pwm=True면 색을 섞어 **주황**을 만들 수 있다.
  - **Common anode면 `active_high=False`**(공식 문서 명시)
  - `background=True`면 `.off()`나 `.color=` 설정 시 기존 blink가 멈춘다.
  - lgpio의 PWM 방식과 깜빡임 품질은 ❓ 확인불가
- **콜백 스레드**: `when_pressed`는 gpiozero 내부 스레드에서 호출되므로 `call_soon_threadsafe`로 넘긴다(GP §6).
- **하드웨어 현황** (HW브랜치)
  - 버튼·LED·쿨러·USB 오디오·microSD가 미지급이라 구매를 요청했다.
  - R-18: "신청 장비 외 임의 추가·전기 커스터마이징 금지". GPIO는 스태킹 헤더와 브레드보드로 납땜 없이 연결한다.

### 2. 구현 정보

- **GP §6 스케치 값** (모두 예시)
  - `Button(17, pull_up=True, bounce_time=0.05)`
  - `RGBLED(red=5, green=6, blue=13, active_high=True)`. 문서 표현은 "핀·극성은 배선에 맞게"다.
  - `ORANGE=(1.0, 0.35, 0.0)`(LED마다 색감이 달라 실물 보고 조정), `GREEN=(0,1,0)`
  - 요청 중: `blink(on_time=0.4, off_time=0.4, on_color=ORANGE)`
  - **상태 전이 후 300ms 안의 입력은 무시**(상태 머신 레벨 연타 방지)
  - 종료 시 `led.close()`, `btn.close()`. systemd 재시작 때 핀이 점유된 채 남는 것을 막는다.
- systemd 유닛에 `Environment=GPIOZERO_PIN_FACTORY=lgpio`(GP §4, SD §2.1)
- venv: `python3 -m venv --system-site-packages .venv`로 apt의 `python3-gpiozero`·`python3-lgpio`를 쓴다. pip로 lgpio를 빌드하는 방법은 ❓.
- **테스트** (GP §7, PB §8)
  - `Device.pin_factory = MockFactory(pin_class=MockPWMPin)`. RGBLED(pwm)에는 PWM 핀이 필요하다.
  - `pin(17).drive_low()`가 누름, `drive_high()`가 뗌이다. 환경변수 `GPIOZERO_PIN_FACTORY=mock`도 된다.
- **같은 처리 경로** (GP §6): 화면 터치와 물리 버튼이 같은 `on_button` 경로를 탄다. 백엔드가 단일 진실 공급원이다.
- **교차 확인: AFC §3 참여자 표**

| 상태 | LED | 마이크 | 버튼 |
|---|---|---|---|
| 세션 대기 | 소등 | 닫힘 | 무시 |
| 대기 | 소등 | 닫힘 | 요청 |
| 요청 중 | 주황 점멸 | 닫힘 | 취소 |
| 발언 중 | 초록 | **열림** | 반납 |
| 연결 끊김 | **빨강 점멸 ⚠️** | 닫힘 | 무시 |

  - 주황 점멸과 소등은 **버튼을 누르는 즉시 로컬에서** 바꾼다.
  - 초록과 마이크 개방은 **진행자 단말이 "발언자 = 나"를 알린 뒤에만** 한다.
- **무음 10초** (ADR-0003, PB §4, BR 체크포인트, RL E)
  - 발언 단말이 VAD로 재고 `call_later`로 타이머를 건다. 말소리가 감지되면 `TimerHandle.cancel()`로 리셋한다.
  - 소음이 타이머를 계속 리셋하지 않도록 **VAD 기준**으로 잰다.

### 3. 미정

- **핀과 배선**: BCM·물리 핀 번호, 배선도, 저항값, LED common anode/cathode(SR §3 #5), 버튼 부품
- 주황 색 값, 점멸 주기, bounce_time, 최소 입력 간격: 실측 필요
- 발언 중 버튼을 누르면 종료인지: SR §3 #6과 GP §6에서는 ❓다. 명세의 "본인 반납"과 AFC로 **사실상 반납으로 결정**됐다.
- END 상태가 필요한지: GP에는 있고 PB·AFC에는 없다.
- 연결 끊김 LED를 빨강 점멸로 할지(⚠️ 멘토 확인). 설정 오류 LED(빨강, SD §6)와 저전압 경고 LED(PW §6 "고려")까지 아우르는 **통합 LED 패턴 표가 없다.**
- 진행자 단말의 LED·버튼 동작표: 없다
- 마이크 개방·폐쇄를 오디오 파이프라인에 지시하는 인터페이스: GP 스케치에 "TODO"로만 남아 있다
- `hold_time`(길게 누르기) 기능을 쓸지

---

## F-09 진행자 대기열 UI

### 1. 확인된 사실

- **명세**: 요청자 목록, 승인, 회수. 산출물은 "진행자 모드 UI(발언권 대기열, 승인·회수 제어, **세션 관리**)"다(SS §7).
- **멘토**: 진행자 교체는 수동. 트랙 ⑤, 검증 T-UI-01(480x320에서 터치 조작 가능), M3
- **J15**: 진행자 화면에 발언 중 표시, 대기열 목록, 승인/회수 버튼
- **교차 확인** (AFC, SC)
  - 대기열은 도착 순서로 쌓고 제한이 없다(최대 9).
  - 승인 조건: 발언자가 없고, X가 대기열에 있고 연결되어 있을 것(#6)
  - 누가 발언 중이면 승인을 막는다(Q4). 끊긴 단말은 승인을 거부하고 "연결 끊김"을 표시한다(#7).
  - 단말 목록에 단말 번호, 언어, 연결 상태를 보여 주고 이름 입력은 없다(S-01).
  - 세션 시작과 종료(S-01, S-10)
- **접속 인원** (MQ §10)
  - `$SYS/broker/clients/connected`는 진행자 앱과 디버그 클라이언트까지 세고, 최대 10초 늦다.
  - 정확한 목록은 presence 토픽이 낫다.
- **승인 판단 보조** (FC §5.3③): 승인하기 전에 해당 참여자의 presence와 RSSI 경고를 같이 보여 준다.

### 2. 구현 정보

- 화면 앱은 진행자 백엔드의 전역 상태(세션, 현재 발언자, 대기열)를 snapshot과 state 이벤트로 받는다. 승인·회수는 의도만 보낸다(공통 C).

### 3. 미정·빈 곳

- 480x320에 대기열 9명과 단말 목록을 어떻게 배치할지. UI §2는 "스크롤 피하기"를 권장한다.
- 세션 시작·종료 UI 흐름, 회수 확인 UX
- RSSI를 진행자에게 보고할지와 주기(WF 질문 7)

---

## F-10 부팅 후 역할·언어 설정

### 1. 확인된 사실

- **명세**: 역할(진행자/참여자), 언어(한/영). 트랙 ⑤⑥, 검증 T-UI-02, M2
- **GL**: "단말은 부팅할 때 역할과 언어를 정한다"
- **J15**: 설정 화면에서 역할 Host/Guest, 언어 KO/EN, Join을 고른다.
- **SD §6 장치별 설정**
  - `/etc/interp/device.env`를 systemd `EnvironmentFile=`로 주입한다.

```
DEVICE_ID=dev-03
ROLE=participant          # participant | moderator
LANG_IN=ko
LANG_OUT=en
MQTT_HOST=192.168.50.1
```

  - 대안: 부트 파티션의 `/boot/firmware/interp-device.env`. FAT라 PC에서 바로 편집할 수 있고, 부팅 때 `/etc/interp/`로 복사한다.
  - hostname을 DEVICE_ID와 맞춘다(`dev-03.local`).
  - 시작할 때 설정을 검증하고, 누락이면 **LED 빨강 + 로그 후 종료**한다. 재시작 루프를 막으려고 종료 코드를 구분하고 `RestartPreventExitStatus=`를 쓴다.
  - 장치별 값은 코드에 하드코딩하지 않는다.
- **교차 확인**
  - ADR-0005: SSID와 비밀번호는 모든 이미지에 같은 값으로 넣고, **진행자 역할로 부팅한 단말만** 무선망을 연다.
  - SC S-01: 참여자는 설정 후 `device_info`(단말 번호, 역할, 언어)를 알린다.
- PB의 `Lang` StrEnum은 `ko`/`en`이다.

### 3. 미정

- **설정 방식**: 화면 앱에서 부팅할 때마다 고를지(J15, 명세 문언), device.env를 미리 써 둘지(SD). 두 방식이 모두 있고 관계가 정해지지 않았다.
- 언어 필드를 1개로 할지(F-10), 2개(`LANG_IN`/`LANG_OUT`, SD)로 할지
- 역할을 고른 뒤 AP·mosquitto 기동이나 참여자 STA 접속을 누가 어떤 권한으로 하는지: **없다**(5절)
- 재부팅 후 설정을 기억할지와 저장 위치: **없다**
- 진행자가 이미 있는데 다른 단말도 진행자를 고르는 경우(같은 SSID 충돌): **없다**

---

## F-11 화면 표시 (480x320, Chromium 키오스크)

### 1. 확인된 사실·수치

- **명세**: 현재 발화자, 원문, 번역문, 발언권 상태. 480x320(TR), 트랙 ⑤, 검증 T-UI-03, M3
- **화면 제약** (UI §1)
  - 한 화면의 한계는 상태 1개 + 주요 액션 1~2개 + 최근 텍스트 1~2줄이다.
  - 물리 크기는 약 3.5인치급 ❓(모델 확정 후 확인)
- **터치 타깃** (UI §1)
  - 물리 크기 **9~10mm 이상**. 예를 들어 폭이 74mm면 1mm≈6.5px이라 10mm≈65px(계산, 패널 실측 후 확정)
  - 메인 버튼(발언 요청/취소)은 화면 높이의 1/3 이상
- **글자 크기와 상태 표시** (UI §1)
  - 본문 18~20px 이상, 상태 표시 28px 이상(1m 거리에서 보고 조정)
  - **색만으로 상태를 구분하지 않는다.** LED와 같은 색에 텍스트 라벨을 붙인다.
- **CSS** (UI §2)

```css
html, body, #root { width: 480px; height: 320px; margin: 0; overflow: hidden; }
* { user-select: none; -webkit-tap-highlight-color: transparent; touch-action: manipulation; }
```

  - hover 대신 `:active`로 피드백한다. 스크롤을 피하고, 긴 번역문은 **마지막 2줄 + 말줄임**으로 보여 준다.
- **오프라인** (UI §5)
  - CDN 금지(Google Fonts, unpkg 등)
  - 한글 폰트는 woff2로 로컬 번들한다(Pretendard·Noto Sans KR 등, 라이선스 확인, 굵기 1~2개, 서브셋).
  - 아이콘은 SVG나 npm으로 번들한다. 분석·에러 리포팅 SDK는 제거한다.
  - 인터넷을 끊은 PC에서 `dist/`를 열어 외부 요청이 0인지 확인한다.
- **성능** (UI §6)
  - 무한 애니메이션, 블러, 그림자를 남발하지 않는다. 깜빡임은 CSS opacity로 표현한다.
  - **자막은 100~200ms 단위로 묶어서** 반영한다.
- **디스플레이 서버** (SD §4.1. https://www.raspberrypi.com/documentation/computers/configuration.html)
  - Bookworm 이후 **Wayland + labwc**가 기본이다. 초기 Bookworm은 Wayfire였고 2024년 10월경 labwc로 바뀌었다.
  - `wayfire.ini`나 `lxsession` autostart를 쓰는 가이드는 현재 구성과 맞지 않는다.
  - X11 전환: raspi-config → 6 Advanced Options → A7 Wayland → W1 X11(비권장) / W2 Labwc
  - 480x320 SPI 터치 디스플레이가 labwc에서 동작하는지는 ❓. **1주차 최우선 확인 항목**이다(SR §3 #3, RR R-14).
- **교차 확인** (SC, AFC)
  - 적체로 버려진 발화도 원문은 표시한다(S-08).
  - 끼어들기로 회수된 발화는 재생을 버리되 화면 원문은 남긴다(S-04).
  - 참여자 문구: "세션 시작 전 / 요청 중 / 발언 중 / 진행자와 연결 끊김"(AFC §3)

### 2. 구현 정보 (키오스크 실행, SD §4.2. https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/)

- `~/.config/labwc/autostart`에 `/home/<user>/interp/deploy/kiosk.sh &`를 넣는다.
- `kiosk.sh`

```bash
until curl -sf http://localhost:8000/healthz >/dev/null; do sleep 1; done
exec chromium "$URL" --kiosk --noerrdialogs --disable-infobars --no-first-run \
     --start-maximized --disable-pinch --overscroll-history-navigation=0
```

  - 공식 튜토리얼 플래그에는 `--enable-features=OverlayScrollbar`도 있다.
  - Chromium이 죽어도 다시 뜨도록 `while true; do chromium …; sleep 2; done`로 감쌀 수 있다.
- 실행 파일 이름은 `chromium`이다. 예전 Bookworm 이미지에서는 `chromium-browser`였다 ❓(`which`로 확인). `--disable-pinch`와 `--overscroll-history-navigation=0`도 버전별로 동작 확인이 필요하다 ❓.
- **자동 로그인**: raspi-config → System Options → Boot / Auto Login → Desktop Autologin
- **화면 꺼짐**: 기본 **10분(600초)** 무입력이면 블랭킹된다. raspi-config Display Options에서 끈다.

### 3. 미정

- 디스플레이 모델, 인터페이스(SPI/HDMI/DSI), 드라이버, 실제 DPI, 회전·터치 보정
- 표시 항목 우선순위와 레이아웃: 원문·번역문·발화자·발언권 상태에 연결 상태 3종까지
- 자기 발화를 표시할지
- 화면 터치로도 발언을 요청할 수 있게 할지(UI §1의 "메인 버튼" 대 F-08의 물리 버튼)
- 한글 폰트 선정

---

## F-12 통신 범위 이탈 경고

### 1. 확인된 사실·수치

- **명세**: "통신 범위 이탈 경고"만 있다. 산출물에 "통신 두절 감지"가 있다(PDF).
- **멘토**: "**10초 이상, 재시도 3회**, 느린 감지 허용, RSSI 경고는 보조"(TR, M1)
- **검증**
  - T-NET-03: 참여자 전원 차단 → 진행자 화면에 끊김 표시
  - T-NET-04: 참여자가 멀어짐 → 경고, 복귀하면 자동 재접속
  - 트랙 ①, M4
- **구현 두 안** (MQ §4)
  - (A) **Keep Alive만**: K≈6~7초면 최악 9~10.5초에 브로커가 끊고 Will을 발행한다. PINGREQ는 재시도가 아니라 주기적 생존 신호라서 "3회 재시도"와 1:1로 대응하지 않는다.
  - (B) **앱 heartbeat**: 예를 들어 3초 주기로 보내고 3회 연속 못 받으면 이탈로 판정한다(9~12초, 계산). 전송 방식과 무관하게 LoRa에서도 동작한다.
- **참여자 쪽 감지** (MQ §4): PINGRESP를 못 받거나 TCP 오류가 나야 안다. paho가 PINGRESP를 얼마나 기다리는지는 ❓. 실측을 권장한다.
- **hostapd `ap_max_inactivity`** 기본 **300초** (WF §3.2, NR §4. 출처는 hostapd 메일링 https://lists.infradead.org/pipermail/hostap/2011-September/023995.html, 공식 conf 원문 ❓)
  - Wi-Fi 연결 목록은 이탈 판정 근거로 쓰기에 너무 느리다.
- **두 단계 경고** (MQ §4)
  1. 참여자 단말이 RSSI로 **사전 경고**
  2. 진행자 단말이 keepalive나 heartbeat 만료로 **이탈 확정**
- **RSSI 기준** (WF §1.4)
  - -50 dBm은 아주 좋음, -70대는 보통, -80 이하는 불안정해지기 시작한다(업계 경험칙, 표준 아님).
  - 몸 방향, 손 위치, 사람 밀집 때문에 **±5~10 dB 흔들림이 흔하다.**
  - `nmcli` SIGNAL은 0~100 **퍼센트**이고 `iw` signal은 **dBm**이다. 혼동하지 않는다.
- **진행자 단말이 죽는 두 경우** (MQ §5, FC §5.5)
  - Pi 전체 다운: 브로커도 같이 죽으므로 참여자 쪽 연결 끊김으로만 안다.
  - 앱만 다운: 진행자 앱 Will로 알 수 있다.

### 2. 구현 정보

- **참여자 측 RSSI 읽기** (WF §7.1)
  - `iw dev wlan0 link`의 `signal`
  - `cat /proc/net/wireless`의 level(dBm). 폴링하기 쉽다.
  - `nmcli -t -f IN-USE,SSID,SIGNAL device wifi`는 스캔 캐시 기반이라 느리다.
- **판정 방식** (WF §7.1, 모두 예시값이며 10m 실측으로 확정): 1초마다 폴링하고 최근 5개로 이동평균을 낸 뒤 히스테리시스를 적용한다.

```
OK   → WEAK: 평균 < -75 dBm, 3초 지속
WEAK → OK  : 평균 > -70 dBm, 3초 지속
OK·WEAK → LOST: MQTT 끊김
LOST → OK  : 재연결 + RSSI 정상
```

- **보조 지표**: tx bitrate 하락, `iw dev wlan0 station dump`의 `tx retries`·`tx failed`. 연결이 완전히 끊기면 RSSI를 못 읽으므로 MQTT `on_disconnect`로 "연결 끊김"을 표시한다.
- **진행자 측(AP)** (WF §7.2)
  - `iw dev wlan0 station dump`로 `inactive time`, `signal`, `signal avg`, `tx retries/failed`를 본다.
  - MAC과 client_id를 짝지어야 한다. presence에 MAC을 넣거나, DHCP 리스와 IP로 연결한다.
- **RSSI 보고 방식** (WF §7, RL)
  - 참여자가 RSSI를 주기적으로 발행하는 방식(QoS 0)은 LoRa와 일관된다.
  - 진행자가 station dump를 직접 읽는 방식은 Wi-Fi 전용이다.
- **순간 끊김 오탐 줄이기** (MQ §5): Will Delay 3~5초 + SEI > Will Delay
- **끊김 처리** (교차 확인, AFC #9·#10): 발언자면 회수(사유 연결 끊김), 대기열에 있으면 제거한다.
- **실측 방법** (NR 실습 체크리스트): `nmcli radio wifi off`, 전원 뽑기, 10m 밖으로 걷기를 하면서 keepalive 값을 바꿔 가며 Will이 몇 초 뒤 도착하는지 스톱워치로 잰다.

### 3. 미정

- keepalive와 heartbeat 중 무엇을 쓸지, K 값, heartbeat 주기, Will Delay 값(MQ 질문 3·6)
- ⚠️ "**10초 이상**"의 해석. "최소 10초가 지난 뒤 판정"으로 읽으면 K=6(최소 3초)이나 3초×3회(최소 9초)는 맞지 않는다. "대략 10초 수준"으로 읽으면 맞는다. 문서들은 "10초 안팎"으로 다루고 있다.
- RSSI 임계값, 평균 창, 히스테리시스(10m 실측 후)(WF 질문 6). RSSI를 진행자에게 보고할지와 주기(WF 질문 7)
- 경고를 진행자 화면과 이탈한 본인 단말 양쪽에 띄울지(SC 질문 9, 멘토 확인)
- 본인 단말 LED를 빨강 점멸로 할지 ⚠️
- 진행자 Pi 전체 다운과 앱만 다운을 화면에서 어떻게 구분해 보여 줄지(MQ 질문 9)

---

## F-14 자체 무선망 (~10m, SoftAP, NetworkManager 허용)

### 1. 확인된 사실·수치

- **명세**: 진행자 단말의 Wi-Fi SoftAP(hostapd + dnsmasq). "**Pi 5 내장 Wi-Fi 사용, 추가 통신 모듈 없음**". 외부 공유기와 인터넷 없이 근거리 약 10m(PDF)
- **멘토**: NM으로 대체 가능. "특정 기술 강제보다 원활한 결과에 집중"(M1). 검증 T-NET-05, M4
- **Pi 5 무선** (WF §1.2)
  - "Dual-band 802.11ac", BT 5.0/BLE(공식 https://www.raspberrypi.com/products/raspberry-pi-5/)
  - 칩은 **CYW43455**, 1×1, 최대 80MHz(2차 출처 https://wifidiving.substack.com/p/raspberry-pi-5-in-built-wifi)
- **대역** (WF §1.2)
  - 2.4GHz: 한국 1~13, 비중첩 1/6/11
  - 5GHz: 36~48, 149~161/165. 52~144는 DFS라 SoftAP에서 보통 쓰지 않는다.
  - **WLAN country = KR 필수.** 설정하지 않으면 rfkill로 막히거나 채널이 제한된다(raspi-config → Localisation → WLAN Country).
- **비콘과 연결 과정** (WF §1.3): 비콘 약 100 TU 주기(1 TU = 1024µs). WPA2 비밀번호는 EAPOL 4-way에서 검증된다.
- **AP 동시 접속 수: 공식 수치 없음** ❓ (WF §2.1, https://github.com/raspberrypi/linux/issues/3010)
  - Raspberry Pi 엔지니어 pelwell(2019-11): "19 and 14 sounds pretty good". 문맥상 43455→14로 읽히지만 명시적 매핑은 아니다.
  - minimal 펌웨어 `cyfmac43455-sdio-minimal.bin`은 "up to 19 clients"를 지원한다는 인용이 있다(2022-01).
  - 30대 목표에 대해: "not achievable"
  - Pi 4 사용자 보고: 5대, 7대, "때때로 10대 미만"에서 문제가 생겼다.
  - Pi 5는 Pi 4와 **같은 칩·펌웨어**이고 SDIO만 빠르다.
  - Infineon 커뮤니티에는 8 또는 16에서 제한됐다는 글이 있다 ❓.
- **결론** (WF §2.1): 10대는 이론상 가능 범위지만 여유가 작고 공식 보증이 없다. **1주차에 실기 10대 + MQTT 30분 테스트**가 필요하다.
- **기타 제약** (WF §2.2)
  - AP와 STA를 동시에 운용하면 불안정하다. **진행자 단말은 AP 전용**으로 쓴다.
  - **WPA3 AP는 어렵다**(포럼). WPA2-PSK를 가정한다.
  - PMF 때문에 인증 타임아웃이 나면 `wifi-sec.pmf disable`로 회피한 사례가 있다(Pi 3B 사례, Pi 5는 ❓).
- **NetworkManager** (WF §3.1, https://www.raspberrypi.com/news/bookworm-the-new-version-of-raspberry-pi-os/)
  - Bookworm부터 **기본 네트워크 관리자**(dhcpcd 대체). 업그레이드 설치는 자동으로 바뀌지 않는다.
  - Netplan이 source of truth라는 언급이 있다 ❓(`/etc/netplan/` 확인).
- **NM 핫스팟 대 hostapd** (WF §3.2, https://networkmanager.dev/docs/api/latest/nm-settings-nmcli.html)

| 항목 | NM `ipv4.method shared` | hostapd + dnsmasq |
|---|---|---|
| DHCP·DNS | NM이 dnsmasq로 기동(`dnsmasq-base` 필요) | 별도 dnsmasq |
| 기본 주소 | **10.42.x.1/24** | 직접 지정(예: 192.168.4.1/24) |
| 리스 | 기본 **3600초**(`ipv4.shared-dhcp-lease-time`) | dnsmasq 설정 |
| AP 데몬 | wpa_supplicant AP 모드(공식 문구 ❓) | hostapd |
| 세밀한 제어 | 제한적 | `max_num_sta`, `ap_max_inactivity`, `beacon_int`, `dtim_period`, `ap_isolate` |
| Bookworm과 충돌 | 없음 | `nmcli dev set wlan0 managed no` 필요 |

- **DHCP** (WF §4. RFC 2131 §3.1, §4.4.5): DORA. T1 = 리스×0.5, T2 = ×0.875. **브로커 주소 = 게이트웨이 주소**다.
- **mDNS** (WF §5): avahi가 기본 탑재(224.0.0.251:5353)되어 있다. 멀티캐스트 약점이 있으니 개발 편의용으로만 쓴다.
- **인터넷 없는 AP** (WF §6)
  - OS가 연결성 검사에 실패하면 다른 망으로 자동 전환할 수 있다.
  - NM connectivity check는 `[connectivity]` 설정이 있을 때만 동작한다. Pi OS 기본 활성 여부는 ❓(`nmcli networking connectivity`로 확인).

### 2. 구현 정보

- **공식 튜토리얼 방식** (WF §3.3)

```bash
sudo nmcli device wifi hotspot ssid <SSID> password <PASSWORD> ifname wlan0
nmcli connection
sudo nmcli connection modify <UUID> connection.autoconnect yes connection.autoconnect-priority 100
```

- **세밀한 방식** (WF §3.3, 값은 예시)

```bash
sudo nmcli connection add type wifi ifname wlan0 con-name orca-ap autoconnect yes ssid ORCA-ROOM \
  802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel 6 \
  ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk '...'
sudo nmcli connection up orca-ap
```

- **고정 리스** (WF §4.1)
  - NM: `/etc/NetworkManager/dnsmasq-shared.d/*.conf`에 `dhcp-host=<MAC>,10.42.0.11` ❓(버전 확인)
  - hostapd 방식: `/etc/dnsmasq.conf`
  - MQTT 신원은 client_id라서 고정 리스가 필수는 아니다.
- **참여자 Wi-Fi 프로필** (WF §6): **우리 SSID만 저장**하거나 `autoconnect-priority`를 최상위로 둔다. SSAFY 교육장 Wi-Fi 등에 붙을 위험이 있다.
- **부팅 순서** (WF §8)
  - NetworkManager(AP up, 10.42.0.1) → mosquitto → 진행자 앱 → 백엔드·키오스크
  - mosquitto를 특정 IP에 바인딩하면 AP IP가 생기기 전에 시작될 때 실패한다. `0.0.0.0` + 방화벽을 쓰거나 `After=NetworkManager-wait-online.service`를 지정한다.
  - 참여자는 첫 연결 실패에 대비한 재시도 루프가 필요하다.
- **실습** (NR): `nmcli device wifi hotspot` 후 `iw dev wlan0 station dump`를 보고, `mosquitto_sub -v -t '$SYS/broker/clients/#'`로 접속 수를 관찰한다.
- **교차 확인** (ADR-0005): 같은 SSID·PSK를 이미지에 넣고, 진행자 역할일 때만 AP를 연다.

### 3. 미정

- **NM 대 hostapd 최종 선택** (WF 질문 1): WF 추천은 "6주 일정에서 **NM이 위험이 낮다**"이고, 두 방식 모두 한 번은 띄워 보라고 한다. 아키텍처 README에 ADR 후보로 올라 있다.
- 2.4 대 5GHz, 채널을 고정할지 현장에서 바꿀지(WF 질문 2, NR 질문 3)
- 10대가 불안정할 때 대안(WF 질문 3): minimal 펌웨어, 참여자 수 축소, USB 동글. 동글은 명세 "추가 통신 모듈 없음"과 충돌하므로 멘토 확인이 필요하다.
- 참여자가 브로커 주소를 아는 방법: 상수, DHCP 게이트웨이, mDNS(WF 질문 4)
- 회의실 여러 곳에서 동시에 운용할지: SSID 충돌·채널 간섭(WF 질문 5. SSID 고정은 ADR-0005로 결정됨)
- 참여자 단말에 다른 Wi-Fi 프로필을 남길지(WF 질문 8)
- **실측 대상**: 10대 동시 접속, 10m 도달·안정성, 대역별 간섭

---

## N-01 완전 오프라인

### 1. 확인된 사실

- **명세**: 외부 API와 인터넷 없음. 인터넷은 초기 셋업 때 모델 다운로드에만 쓴다(PDF). 검증은 인터넷을 차단한 상태에서 전 시나리오를 돌리는 것이다(TR).
- **관련 대응**
  - 화면 앱 CDN 금지와 로컬 폰트(UI §5)
  - mDNS를 핵심 경로에 두지 않음, NM 연결성 검사, 다른 SSID로 자동 전환되는 위험(WF §5~6)
  - NTP 없음 → 물리 시계를 믿지 않는다(FC §6.2)
  - `network-online.target`은 "한 번 연결됨"이라는 뜻일 뿐이고 **부팅을 최대 90초 늦출 수 있다.** 오프라인 장비에서는 네트워크 대기를 부팅 필수 조건으로 만들지 않는다(SD §2.2, https://systemd.io/NETWORK_ONLINE/).
  - 설치 방식 C는 첫 설치에 인터넷이 필요하다. 오프라인 현장에는 골든 이미지(A)가 안전하다. 모델 파일은 USB나 공유 폴더로 복사하고 체크섬으로 검증한다(SD §5).
  - Pi에서 오프라인 설치를 하려면 wheel을 미리 받아 둔다(PB §1).

### 3. 미정

- chrony(SD §1 "선택", SR W4 "측정용")를 오프라인에서 쓸 때의 시간원. RR R-12는 "진행자 단말을 시간 서버로"를 제안했지만 구성은 없다.

---

## N-03 단말 10대 내외, 실기기 3~4대

### 1. 확인된 사실

- **멘토**: "N은 많아야 10명 내외, 최소 기기 3~4대"(M1). 검증 T-NET-06(가상 클라이언트 포함 10대, 메시지 유실 없음, 지연 기록)
- **가상 클라이언트의 한계** (NR 실습 체크리스트): 노트북의 가상 클라이언트는 **Wi-Fi STA 수에 들어가지 않는다.** 그래서 AP 접속 한계는 검증하지 못한다.
- **규모 관련 수치**
  - mosquitto 기본값: inflight 20, queued 1000
  - Pi 10대 규모에서는 QoS 2도 성능 문제가 없다(MQ §1).
  - 공유 구독은 쓰지 않는다(MQ §7).
  - 대기열은 최대 9명이다(AFC Q5).
  - LoRa로 옮기면 10대의 상태 브로드캐스트, 발화, ack가 겹쳐 채널이 포화된다(LR §2.3).
- **교차 확인**
  - HW브랜치: Pi 5 8GB **3대 수령**(R-15 해소). 네 번째 이후 단말은 노트북 가상 클라이언트로 대체한다(R-17).
  - RR R-07: 노트북·폰을 포함해 10대 접속을 실측한다.

### 3. 미정

- 실제 STA 10대를 확보하는 방법(NR 질문 2)
- "10대"에 진행자가 포함되는지(4절)

---

## N-05 전 단말 동일 이미지 · 예비 단말 즉시 교체

### 1. 확인된 사실

- **명세**: 전 단말 동일 구성, 고장 나면 예비 단말로 즉시 대체, "단일 장애점 없음"(PDF)
- **SS §8 ⚠️**: 실제로는 진행자 단말이 단일 장애점(AP+브로커)이다. "어느 단말이든 진행자로 즉시 교체 가능"으로 해석한다.
- 트랙 ⑥, 검증 T-OPS-01(재구성까지 걸린 시간 **기록**)
- **OS** (SD §0)
  - 현재 최신 Raspberry Pi OS는 **Debian Trixie 기반**이고 Bookworm은 이전 버전이다(https://www.raspberrypi.com/documentation/computers/os.html).
  - Bookworm 이후 시스템 Python에 pip 설치가 막혀 있다("externally managed"). venv를 쓴다.
- **복제 방식** (SD §5)

| 방식 | 내용 | 비고 |
|---|---|---|
| A 골든 이미지 | 1대를 완성해 `.img`로 떠서 굽는다 | 가장 빠르고 완전 동일. 이미지가 수 GB |
| B rpi-clone | https://github.com/geerlingguy/rpi-clone, `-s host`로 hostname 변경 | Pi 5/Trixie 지원 ❓ |
| C 기본 이미지 + setup.sh | Imager로 공식 OS를 굽고 `git pull && ./deploy/setup.sh` | 재현 가능. 첫 설치에 인터넷 필요 |

  - **권장: C로 시작해 안정화되면 A로 확정**
- **Imager 2.0** (SD §5, https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/): OS 커스터마이징을 cloud-init(`user-data`, `meta-data`, `network-config`)으로 만든다. Trixie 기반부터 firstrun.sh에서 전환이 시작됐다. Bookworm 이미지는 firstrun.sh일 수 있다 ❓.
- **복제 주의** (SD §5): `/etc/machine-id`와 SSH host key가 모두 같아질 수 있다. 정리 절차는 ❓(팀 검증 필요).
- **교차 확인**
  - ADR-0005
  - HW브랜치 R-16: microSD가 미지급이라 USB로 부팅한다. 골든 이미지는 `dd` 이미지로 보관한다.

### 2. 구현 정보

- **setup.sh** (SD §5, 멱등)

```bash
set -euo pipefail
sudo apt-get install -y python3-venv python3-gpiozero python3-lgpio libportaudio2 mosquitto-clients chrony
[ -d .venv ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
mkdir -p ~/.config/systemd/user ~/.config/labwc
install -m644 deploy/interp-backend.service ~/.config/systemd/user/
grep -q kiosk.sh ~/.config/labwc/autostart 2>/dev/null || echo "$PWD/deploy/kiosk.sh &" >> ~/.config/labwc/autostart
systemctl --user daemon-reload && systemctl --user enable interp-backend
sudo loginctl enable-linger "$USER"
```

  - 모델 파일(GB 단위)은 git이 아니라 USB에서 복사하고 체크섬으로 검증한다.
- **systemd user 유닛** (SD §2.1): `~/.config/systemd/user/interp-backend.service`

```ini
[Unit]
After=network-online.target pipewire.service
Wants=network-online.target

[Service]
Type=exec
WorkingDirectory=%h/interp
EnvironmentFile=/etc/interp/device.env
Environment=GPIOZERO_PIN_FACTORY=lgpio
Environment=PYTHONUNBUFFERED=1
ExecStart=%h/interp/.venv/bin/python -m backend
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
```

  - 등록: `systemctl --user daemon-reload`, `systemctl --user enable --now interp-backend`, `sudo loginctl enable-linger $USER`
  - **user service로 두는 이유**: PipeWire가 로그인 사용자 세션에서 돌기 때문이다.
  - user 유닛에서 `network-online.target`이 시스템 쪽과 그대로 연결되는지는 ❓
- **지시어** (SD §2.2. https://manpages.debian.org/trixie/systemd/systemd.service.5.en.html)
  - `Type=exec`가 장기 실행 서비스에 권장된다.
  - `Restart=` 기본값은 no. `on-failure`는 0이 아닌 종료코드, 시그널, 타임아웃, watchdog 때 재시작한다.
  - `RestartSec` 기본 100ms
  - 재시작 폭주 제한: `StartLimitIntervalSec` 10초 / `StartLimitBurst` 5. 이를 넘으면 포기한다.
  - `TimeoutStopSec` 기본 90초. SIGTERM 핸들러에서 빨리 정리해야 재시작이 늦어지지 않는다.
- **부팅 순서** (SD §1)
  - systemd가 mosquitto(진행자만)와 chrony(선택)를 띄운다.
  - 자동 로그인 → labwc → PipeWire/WirePlumber → interp-backend(user) → labwc autostart → kiosk.sh → Chromium

### 3. 미정

- **OS를 Bookworm으로 고정할지 Trixie로 갈지**(SR §3 #1, SD §0). 이미지 파일과 버전을 기록해야 한다.
- 복제 방식, machine-id·SSH key 정리 절차
- 동일 이미지에서 역할별로 브로커와 AP를 켜는 방식: **없다**(5절)
- 예비 단말 교체 절차가 담긴 운용 가이드: 미작성

---

## N-06 30분 연속 시연

### 1. 확인된 사실

- **명세**: "30분 내외 시연 기준"(PDF). 검증 T-E2E-02(30분 연속, 재부팅·크래시 없음)
- **관련 목표와 위험 요소**
  - 전원 사전검증: 최종 구성에서 최악 부하 30분 동안 저전압 이력 비트 0, 리부트 0, 85°C 미도달. 합격 기준은 최고 온도 **80°C 미만**(여유 목표)(PW §5)
  - AP 10대 + MQTT 30분 유지 테스트(WF §2.1)
  - 화면 블랭킹 600초 → 비활성(SD §4.2)
  - 장애 복구 테스트(워커 죽이기)는 W5(SR §5)
  - journald 상한을 둔다(SD §3).

### 3. 빈 곳

- 시연 중 장애에서 복구하는 데 걸릴 목표 시간: 없다

---

## N-07 언더볼티지 재부팅 없음 (선행 검증)

### 1. 확인된 사실·수치 (PW §2~5. https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)

- **전원 요구사항**
  - 정격: "5V/5A DC via USB-C, with PD"
  - 최소(부팅 가능): 5V **3A**(15W)
  - 권장: USB-PD **5V 5A**(25W)
- **USB 주변기기 전류 한도**
  - 5A 전원으로 인식되면 **1.6A**, 그 외에는 **600mA**
  - 3A 전원에서 USB 부팅은 기본 비활성이다.
  - **팬 커넥터도 USB 주변기기와 같은 한도를 나눠 쓴다.**
- 보드 자체 소비(bare-board): 800mA
- **저전압 감지**: 4.63V(±5%) 미만이면 감지되고 커널 로그에 남는다.
- **부스트 모듈**: 대개 PD 협상을 하지 않는다 ❓(모듈 사양 확인 필요). 그러면 3A 전원으로 간주된다.
- **우회 설정**
  - `PSU_MAX_CURRENT`(EEPROM, Pi 5 전용, 보통 3000 또는 5000, `sudo rpi-eeprom-config --edit`)
  - `usb_max_current_enable=1`(`/boot/firmware/config.txt`)
  - ⚠️ 이 설정은 "전원이 정말 5A를 준다"는 **약속**이다. 실제로 못 주면 전압이 무너진다.
- **배터리 + 부스트 구성**
  - 배터리 잔량이 낮을 때 가장 취약하다.
  - 케이블 저항: 5A에서 0.05Ω만 돼도 0.25V가 떨어진다(계산). 5A를 지원하는 e-marker 케이블을 쓴다.
- **입력 전압 확인**: `vcgencmd pmic_read_adc EXT5V_V` ❓(공식 문서에서 확인하지 못함)
- **`vcgencmd get_throttled` 비트** (https://www.raspberrypi.com/documentation/computers/os.html)

| 비트 | 값 | 의미 |
|---|---|---|
| 0 | 0x1 | 지금 저전압 |
| 1 | 0x2 | 지금 Arm 클럭 제한 |
| 2 | 0x4 | 지금 스로틀링 |
| 3 | 0x8 | 지금 soft 온도 제한 |
| 16 | 0x10000 | 부팅 후 저전압 이력 |
| 17 | 0x20000 | 클럭 제한 이력 |
| 18 | 0x40000 | 스로틀링 이력 |
| 19 | 0x80000 | soft 온도 제한 이력 |

  - 예: `0x50000`이면 과거에 저전압이 있었고 그로 인해 스로틀링이 있었다는 뜻이다.
  - 저전압이 급격하면 플래그가 기록되기 전에 리셋될 수 있다.
- **발열** (PW §4)
  - 80~85°C에서 Arm 코어가 점진적으로 스로틀링된다. 85°C에서 Arm과 GPU 모두 스로틀링된다.
  - 공식 팬 곡선: 50°C 미만 꺼짐, 50°C 30%, 60°C 50%, 67.5°C 70%, 75°C 100%. 내려갈 때는 각 기준보다 5°C 낮아져야 감속한다.
  - Active Cooler: 4핀, 5V, PWM과 타코미터, 최대 8000 RPM ±15%. 소비 전력은 미기재 ❓.
- **교차 확인**
  - 멘토: 개발 중에는 어댑터 OK(M1)
  - HW브랜치 R-05: 공식 27W PD 어댑터 3개 수령. 배터리 구성(18650·부스트)은 미지급이다.
  - RR R-13: 3A 전원이면 USB 600mA 제한

### 2. 구현 정보

- **준비** (PW §5.1)
  - 최종 구성 그대로 연결한다.
  - persistent journal: `sudo mkdir -p /var/log/journal && sudo systemctl restart systemd-journald`
  - `sudo apt install stress-ng`
  - 리부트 후 `get_throttled`가 `0x0`인지 확인한다.
- **로거** (PW §5.2): `power_log.sh`가 1초 간격으로 CSV를 남긴다. 컬럼은 `ts,temp_c,arm_hz,throttled,ext5v`이고 매 줄 `sync`한다.
- **부하 시나리오** (PW §5.3)

| 단계 | 시간 | 부하 |
|---|---|---|
| A | 5분 | 유휴 |
| B | 10분 | `stress-ng --cpu 4 --timeout 600s` |
| C | 10분 | 실제 LLM 번역 루프 + ASR 녹음 + TTS 재생 |
| D | 5분 | C를 10초 간격으로 켰다 껐다 반복 |
| E | — | 배터리 20% 상태에서 C·D 재실행 |

- **실패 시 대응 순서** (PW §5.4): 케이블 교체 → 부스트 용량 상향 → 배터리 병렬 → LLM 스레드 축소 → 출력 측 캐패시터 ❓
- **리부트 분석**: `journalctl -b -1 -k | tail -50`, `journalctl --list-boots`
- **소프트웨어** (PW §3, §6)
  - 백엔드가 **10초마다** `get_throttled`를 읽어 화면과 로그에 남긴다. WS `health` 메시지에 `throttled`와 `tempC`를 싣는다.
  - PW §3에 Python 해석기 코드가 있다.

### 3. 미정

- 부스트 모듈의 PD 지원, `PSU_MAX_CURRENT`·`usb_max_current_enable` 적용 여부(HW 담당 합의)
- 출력 측 캐패시터, 저전압 시 절전 모드(선택), 이력 비트 경고 LED 패턴
- 배터리 구성 자체: 교보재 규정 R-18

---

## O-01 GPS 지점 콘텐츠

- **확인된 것**: 명세 원문뿐이다(PDF). 우선순위 3, 트랙 ⑥(TR).
- **빈 곳**: 담당 범위 문서 어디에도 GPS 하드웨어, 인터페이스(UART/USB/GPIO), 위치 판정, 콘텐츠 형식, 캐싱이 **전혀 없다.**

## O-02 대화 로그 저장·내보내기

### 1. 확인된 사실

- **명세**: 세션 종료 후 원문·번역문 로그를 저장하고 내보낸다. 발화자 구분 표시(알림음·보이스 구분)를 한다(PDF).
- 우선순위 **1**("구현이 쉽고 시연 효과가 큼"), 트랙 ⑥⑤(TR)
- **세션은 로그 저장 단위**다(GL). ADR-0005에 따라 로그는 세션별로 따로 남는다.
- DB는 "SQLite 등 경량 DB" 중 팀이 고른다(SS §5). 로그와 DB는 가장자리 영역이며 담당은 이정범이다(BR).
- **운영 로그** (SD §3): stdout에 한 줄 JSON을 찍으면 journald가 모은다. `utt_id`로 grep하고, `journalctl --user -u interp-backend -o json-pretty`로 본다.

### 3. 빈 곳

- 저장 주체: 진행자 단말만인지, 전 단말인지
- DB 스키마
- 내보내기 매체(USB? HTTP 다운로드?)와 포맷
- 단말 간 시각 불일치(`ts_ms` 단말 간 비교 금지, PB §2)를 고려한 정렬 기준
- 알림음·보이스 구분 방식

## O-04 3D 프린팅 케이스·배터리 일체형

- **멘토**: 외장이 있으면 좋지만 기능이 먼저(M1). 우선순위 3(TR)
- **열** (PW §4): 케이스에 넣으면 공기 흐름이 막혀 쿨러 효과가 줄어든다. **최종 케이스 상태로 테스트**한다.
- **교차 확인**: R-18이 케이스 가공을 제한한다.
- **빈 곳**: 케이스 설계, 치수, 버튼·LED·디스플레이 배치, 배터리 일체 구조

## O-05 LoRa 확장

### 1. 확인된 사실·수치 (LR)

- **Wi-Fi와 LoRa 비교** (LR §1): Wi-Fi는 수십 Mbps, TCP, 브로커가 있다. LoRa는 수백 bps~수 kbps이고 브로커가 없으며 패킷이 수백 바이트 이하다. 앱 로직이 `paho.publish`를 직접 부르면 교체할 때 전부 고쳐야 한다.
- **우리 용도는 raw LoRa P2P**다. LoRaWAN은 게이트웨이가 필요하다.
- **변조 파라미터**
  - BW 125/250/500 kHz
  - SF 7~12. SF가 1 오르면 airtime이 약 2배가 된다.
  - CR 4/5~4/8
  - `T_sym = 2^SF / BW`. SF12/125k면 32.8ms다.
  - PHY 최대 페이로드 255B(SX127x)
- **Time-on-air** (LR §2.1, SX1276 공식 기반 계산. 프리앰블 8, CR 4/5, CRC on, explicit header)

| 설정 | 20B | 50B | 100B | 200B |
|---|---|---|---|---|
| SF7/125k | 57ms | 98ms | 174ms | 318ms |
| SF9/125k | 185ms | 329ms | 554ms | 1.0s |
| SF11/250k | 330ms | 576ms | 944ms | 1.68s |
| SF12/125k | 1.32s | 2.30s | 3.94s | 7.22s |

- **규제** (LR §2.2)
  - KR920~923은 TTN 표 기준으로 **duty cycle 대신 LBT**, 최대 EIRP +14 dBm, dwell 제한 없음(https://www.thethingsnetwork.org/docs/lorawan/regional-parameters/other/).
  - 국내 전파법 고시 원문은 ❓. LoRa Alliance RP002 원문 표도 ❓ 미확인이다.
  - EU868은 대부분 1%, 일부 10%다.
  - 공유 채널이라 동시 송신은 충돌이다.
- **Meshtastic** (LR §3, https://meshtastic.org/docs/overview/radio-settings/)
  - 프리셋: Short Fast SF7/250k 10.94kbps, Medium Fast SF9/250k 3.52kbps, **Long Fast SF11/250k 1.07kbps**, Long Moderate SF11/125k 4/8 0.34kbps. 이론치다.
  - 앱 페이로드는 약 233B이지만 문서마다 233/237/240이 섞여 있다 ❓. "약 200바이트대"로 기억하면 된다.
  - Linux native 지원 여부·버전 ❓

### 2. 구현 정보 (LR §2.3 설계 지침)

1. 바이너리 직렬화(CBOR, MessagePack, protobuf)와 1바이트 메시지 타입
2. 짧은 텍스트에 범용 압축은 이득이 작다. Unishox 계열 문자열 압축은 ❓.
3. 긴 발화는 분할하거나 최대 길이를 제한한다(BFCP RFC 8855도 UDP용 단편화를 도입했다).
4. 상태는 변경 시 + 저주기로 재방송한다(retained 대체).
5. 기기 ID는 1바이트로 한다.
6. ack와 재전송은 발언권 명령에만 쓴다.

- **Transport 설계 포인트** (공통 A 참고)
  - `reliable`, `retain_as_state` 같은 의도를 노출하고 `mtu`도 노출한다.
  - presence는 Will 대신 `on_link_change` + 앱 heartbeat로 일반화한다. LoRa에는 Will이 없다.

### 3. 미정 (LR 질문 1~6)

- 인터페이스 확정 시점, 직렬화, 길이 상한, ID 형식, 5.0 기능 은닉 여부
- **LoRa를 실제로 데모할지, 모듈 확보와 국내 규제 확인은 누가 할지**

---

## 4. 문서끼리 어긋나는 곳

### 4-1. 내용 불일치

| # | 위치 A | 위치 B | 어긋나는 내용 | ID |
|---|---|---|---|---|
| 1 | FC §3.2 표 "Revoked: revoke, **timeout**", §4.1 "Granted → Revoked: 무입력 timeout" | GL "시간 초과 = **반납**의 한 종류", ADR-0003, SC(반납 사유 = 시간 초과) | 시간 초과를 회수로 볼지 반납으로 볼지 | F-07·F-08 |
| 2 | FC §7.3 "양쪽 모두 + **서버 백업 타이머**" | ADR-0003: 진행자 쪽 판정을 기각하고 끊김 감지로 대체 | 진행자 단말 쪽 무음 타이머를 둘지 | F-08 |
| 3 | FC §4.1 "Pending → Denied: … 참가자 이탈" | ADR-0004 / AFC #10 "대기열에서 뺀다"(Denied 상태 없음) | 대기 중 이탈한 요청의 처리 | F-07 |
| 4 | GP §6 "취소 직후 온 승인은 **무시** + 진행자에게 취소를 다시 알림" | SC S-05 단계 4 "승인으로 확정됐으면 곧바로 반납하거나 무음 10초", ADR-0004 / AFC #5. AFC §3 상태도에는 대기→발언중 전이가 없지만 "진행자 단말 쪽으로 덮어쓴다"는 원칙이 있다 | 취소 후 승인을 받은 참여자 단말의 동작 | F-07·F-08 |
| 5 | GP §6 상태 IDLE/REQUESTING/SPEAKING/**END**, UI §4 `State`에 END 포함 | PB §5 IDLE/REQUESTING/SPEAKING. AFC §3 세션대기/대기/요청중/발언중/**연결끊김**. J15 **수신 중**/발언 요청 중/발언 중/통신 범위 이탈 | 참여자 상태의 개수와 이름 | F-08·F-11 |
| 6 | UI §4 "낙관적 업데이트 금지"(화면 앱 ↔ 단말 백엔드) | AFC §3 "주황 점멸·소등은 로컬 즉시 = **낙관적 표시**"(단말 ↔ 진행자 단말) | 같은 "낙관적"이 서로 다른 층을 가리켜 혼동된다. 두 층을 구분해 적어야 한다 ⚠️ | F-08·F-11 |
| 7 | WS §4 재연결 백오프 "0.5, 1, 2 … **최대 5초**" | UI §4 "**최대 2~3초**" | 화면 앱 재연결 상한 | F-11 |
| 8 | SD §6 `MQTT_HOST=192.168.50.1` | WF §3.2·§3.3, MQ §11 `10.42.0.1`(NM 기본). WF §3.2 hostapd 예시 `192.168.4.1` | 브로커·AP 주소 | F-14 |
| 9 | GL 단말 번호 예시 `tr-01` | PB·SD·MR `dev-03`/`dev-01`. MQ·LR·FC `p03`/`P3`. LR "1바이트 번호"(0~15). MQ §3 "기기 시리얼 기반" client_id | 단말 번호·client_id·sender 형식 | F-05·F-10 |
| 10 | PB `msg_id: str`(uuid) | LR `msg_id: int`(발신자별 단조 증가), LR 예시 `"msg_id":123`, FC `{device}-{counter}` | msg_id 형식 | 공통 A |
| 11 | MQ §9: 토픽 범주 **5개**(발언권 이벤트 포함) | LR `Channel` **4개**(FLOOR_EVENT 없음, 세션·단말 정보 채널도 없음). SC 메시지 11종(`session_*`, `device_info` 포함) | 전송 채널 분류 | 공통 A |
| 12 | MQ §11 `room/v1/presence/p03`, MQ §2 `room/floor/state` | RL `session/<id>/utterance`, `session/<id>/floor/...`. MR `floor/state`, `presence/dev-03`, `session/<세션ID>/floor/state` | 토픽 예시가 제각각(모두 예시) | 공통 A |
| 13 | MQ §6 "발화에 **짧은 만료**(수 초~수십 초)", MQ §3 "놓친 건 놓친 것" | RL·MR "발화 QoS 1 + **SEI 60초 이상**으로 놓친 발화를 살려 화면에 표시" | 놓친 발화를 보관할지 버릴지 | F-04 |
| 14 | MQ §0·§6 "페이로드 **timestamp**로 앱이 만료 판단" | PB §2 `ts_ms`는 "**단말 간 비교 금지**", FC §6.2 "물리 시계를 믿지 않는다(NTP 없음)" | 수신 단말이 송신 시각으로 만료를 판단하려면 시계 동기화가 필요하다 ⚠️(내 해석) | F-04 |
| 15 | MQ §4 "K=6초(3~9초)가 '10초 안팎' 목표에 근접", RL 후보 6초(3~9초) | 멘토 "**10초 이상**"(TR·M1·T-NET-03) | 최소 감지 시간이 10초보다 짧아질 수 있다 ⚠️ | F-12 |
| 16 | NR 머리말 "사회자 1 + 참가자 **최대 ~10대**", WF §2.1 "참가자 ~10대 + 사회자 자신" | N-03 "단말 10대 내외", AFC Q5 "10대 내외라 대기열 최대 9명" | 10대에 진행자가 포함되는지(STA 10대 대 9대) | N-03·F-14 |
| 17 | SR §1·§5, SD §5 "**6대**에 같은 이미지", "4주차 6대 배포" | N-03 10대, PDF "3대 이상", HW브랜치 3대 수령 | 단말 대수 | N-03·N-05 |
| 18 | SD §0 "기획서에는 **Bookworm**" | PDF에는 "Raspberry Pi OS (64-bit)"만 있고 버전이 없다. PB §0 "Trixie → Python 3.13 예상". RR R-01(numpy 2.5.1은 3.12+ 필요, Bookworm 3.11 불가 → Trixie), R-14 "현재 OS(Trixie)". SR §3 #1 "1주차 결정" | OS 버전의 근거와 결정 상태 | N-05 |
| 19 | PB "Python 3.13 예상" | MQ §11 paho 2.x 지원 "Python 3.7~3.12(마이그레이션 문서 기준)" | 버전 호환 확인 필요 ⚠️ | 공통 B·N-08 |
| 20 | SD §1 "mosquitto.service(**브로커 장치/모더레이터만**)", SD §5 setup.sh는 `mosquitto-clients`만 설치 | ADR-0005 "모든 이미지 동일, 진행자 역할로 부팅한 단말만 무선망 개방", N-05 | 예비 단말이 진행자가 되려면 브로커가 모든 이미지에 있어야 한다 | N-05·F-10 |
| 21 | SD §6 설정은 `device.env`(부팅 **전** 파일, `ROLE`·`LANG_IN`·`LANG_OUT`) | F-10 "부팅 **후** 설정", J15 설정 화면(Host/Guest, KO/EN, Join), GL "부팅할 때 정한다" | 설정 시점·방식, 언어 필드 수 | F-10 |
| 22 | SD §2.1 예시 유닛에 `After=/Wants=network-online.target` | SD §2.2 "오프라인 장비에서 네트워크 대기를 부팅 필수 조건으로 만들지 마세요"(최대 90초 지연). WF §8은 mosquitto에 `After=NetworkManager-wait-online.service`를 제안 | 같은 문서 안에서 긴장 관계 ⚠️ | N-01·N-05 |
| 23 | SD §6 "설정 누락 시 LED **빨강**" | AFC Q6 "연결 끊김 **빨강 점멸** ⚠️", PW §6 "이력 비트 시 경고 LED 패턴 고려" | LED 색 의미가 겹친다 | F-08·F-12 |
| 24 | SR §3 #6, GP §6 "발언 중 버튼 = 종료인지 ❓ 기획 확정" | 명세 F-08 "본인 반납", AFC §3 "발언 중 버튼 = 반납" | CS 문서의 ❓가 이미 해소됐다 | F-08 |
| 25 | FC 질문 4·5·6, MQ 질문 일부, SC 열린 질문 2·5·6·7·8·10·11 | ADR-0004·0005, AFC §7(라운드 3) | CS 문서에 "미정"으로 남았지만 이미 결정됨 | F-07 |
| 26 | PB §6 "**ADR-004** 후보"(모델별 프로세스) | 실제 ADR-0004는 "발언권 결정은 진행자 단말 하나" | ADR 번호 충돌 | 공통 B |
| 27 | M1 "**ADR-001** 후보"(NM AP), RR R-04 "**ADR-002/003**"(ASR/TTS) | 실제 ADR-0001(발화 단위), 0002(우선권), 0003(시간 초과) | ADR 번호 충돌 | F-14 |
| 28 | PDF·SS §8 "단일 장애점 없음" | SS §8 ⚠️, FC §1·§8, RR R-06 "진행자 단말이 SPOF" | 명세 문언과 실제 구조. 해석으로 대응 중 | N-05 |
| 29 | MQ §11 첫 연결은 `loop_forever(retry_first_connection=False)` 기본이라 예외 | PB §3 예제는 `connect()` 직후 `loop_start()`만 하고 첫 연결 실패를 처리하지 않는다 | 부팅 직후 AP·브로커가 아직 없을 때 대비가 빠짐 ⚠️ | F-14 |
| 30 | UI §1 "메인 버튼(발언 요청/취소)", GP §6 "UI(터치)와 물리 버튼이 같은 경로" | F-08은 물리 버튼만 명시. J15 참여자 화면 AC에 버튼 언급 없음 | 화면 터치로도 발언을 요청할 수 있는지 | F-08·F-11 |

### 4-2. 용어 (GLOSSARY 기준)

| GL 표준 | 문서에서 쓰인 다른 표현 (위치) |
|---|---|
| **진행자** (쓰지 않는 말: 관리자, 사회자, chair) | **사회자**: NR, MQ, WF, FC 전반. **모더레이터·moderator**: SR §0, GP §6, SD §1·§6 `ROLE=moderator`, LR `FLOOR_CMD`. **관리자**: M1 멘토 인용, TR F-07 "관리자가 부여". **Host**: J15. **Chair**: FC(BFCP 용어로) |
| **참여자** (쓰지 않는 말: 청취자, 사용자) | **참가자**: NR, MQ, WF, FC, LR. **participant**: SD `ROLE=participant`. **Guest**: J15 |
| **단말** (쓰지 않는 말: 디바이스, 노드, 클라이언트, 무전기) | **디바이스**: NR "디바이스 내부 UI 연결", WS §2 "디바이스에서의 서버". **기기·장치·장비**: SD, PW, SR, WS 제목. **Pi**: 다수. **클라이언트**: NR 그림, BR "가짜 클라이언트", TP T-NET-06 "가상 클라이언트"(MQTT 클라이언트 뜻이면 허용 가능) |
| **단말 번호** (쓰지 않는 말: 호스트명 뜻으로) | `DEVICE_ID`, `device_id`, `deviceId`, `sender`, `sender_id`, client_id. SD §6 "hostname도 DEVICE_ID와 맞추면"(GL은 둘을 구분) |
| **화면 앱** (쓰지 않는 말: 브라우저, 웹페이지, 프론트) | **브라우저**: WS §1·§4 "브라우저 새로고침", "브라우저 WebSocket", MQ §10, BR 실습 7 "브라우저에 push·콘솔". **프론트**: NR §5 "프론트 트랙", WS 질문 2. **React·kiosk·UI·키오스크**: 다수 |
| **발언권** (쓰지 않는 말: 토큰, 마이크 권한, floor) | **토큰**: PDF·SS F-07 원문, TR "발언권 토큰", FC §2 "token 모델". **floor**: FC 전반, 메시지 이름 `floor_*`(코드 식별자) |
| **대기열** (쓰지 않는 말: 큐) | **queue**: FC §2 그림, §4.3. **큐**: M1 "관리자가 큐를 관리". TR F-06 "TTS 순차 큐"는 재생 큐라 다른 개념 |
| **승인 / 반납 / 회수** (쓰지 않는 말: grant, release, revoke) | grant, release, revoke, cancel: FC, MQ, GP, PB 효과 이름, SC 메시지 이름(`floor_grant` 등) |
| **시간 초과** (쓰지 않는 말: 타임아웃) | **타임아웃**: GP §6, BR 실습 5 "10초 무입력 타임아웃". **timeout**: FC. `SILENCE_TIMEOUT`: PB(코드) |
| **발화** (쓰지 않는 말: 세그먼트, 문장, 청크, utterance) | `Utterance`(PB 클래스), `utterance`(SC 메시지), `utt`(LR), `utt_id`(SD). 코드 식별자로 쓰는 것을 허용할지 정해야 한다 |
| **세션** (쓰지 않는 말: 회의, 방, 채널) | **회의**: FC §8 "회의 진행 권한", WF 질문 5 "회의마다·다수 회의실", MQ §10 "짧은 회의 단위 서비스", SD §4.2 "회의 중 꺼지면". **방·room**: MR 단톡방 비유, MQ 토픽 `room/…`, SSID `ORCA-ROOM`. **"MQTT 세션"**(Clean Start, Session Expiry)과 GL의 세션(운용 단위)이 RL·MR 같은 표 안에서 섞인다 ⚠️ |
| **이탈** (쓰지 않는 말: 접속 해제, 오프라인 뜻으로) | **연결 끊김**: AFC 상태 이름, SC. **통신 범위 이탈**: J15. **LOST/WEAK**: WF. `"offline"` payload: MQ·MR(값으로는 무방) |
| **진행자 교체** (쓰지 않는 말: 자동 승계, 페일오버) | FC §8 "수동 이양", FC 질문 10 "사회자 이양" |
| 언어 표기 | GL·SS "한/영", PB·SD `ko`/`en`, J15 `KO`/`EN` |

---

## 5. 빈 곳 (SRS로 개발하려면 필요한데 어느 문서에도 없는 정보)

1. **WS 메시지 타입 초안**(`src/types/protocol.ts`, J15): 내용에 접근할 수 없다. `ws-events.md`도 작성 예정이다. [F-09·F-10·F-11·F-12]
2. **MQTT 프로토콜 명세 전체**: 토픽 트리, 메시지별 필드·타입, QoS 표, retained 목록, LWT 토픽과 내용, 버전 필드, msg_id 형식, dedup 창, seq·epoch, 세션 ID 생성 규칙. `mqtt-protocol.md`가 미작성이다. [공통 A]
3. **역할 선택과 네트워크 기동 연결**: 화면 앱에서 역할을 고르면 진행자 단말에서는 NM AP 프로필 up + mosquitto 시작, 참여자 단말에서는 STA 접속이 일어나야 한다. 이 메커니즘과, user service가 `nmcli`나 `systemctl`(시스템 서비스)을 부를 권한(sudo, polkit 등)이 어디에도 없다. [F-10·F-14·N-05]
4. **동일 이미지 구성 요소**: setup.sh에 `mosquitto`(브로커) 설치, mosquitto 설정 배포, NM 핫스팟·STA 프로필 생성, WLAN country KR 설정이 없다. [N-05·F-14]
5. **설정 영속**: 역할·언어를 재부팅 후에도 기억하는지, 저장 위치(env 파일, SQLite 등)를 정한 문서가 없다. [F-10]
6. **단말 번호 부여**: 동일 이미지에서 단말 번호(물리 라벨)를 어떻게 넣는지(부트 파티션 파일? 첫 부팅 화면?)와 최종 형식 [F-05·F-10·N-05]
7. **진행자 단말 자신의 처리 경로**: 자기 브로커에 붙는 주소(localhost 대 10.42.0.1), 진행자 단말의 수신·번역·자기 발화 필터 [F-04·F-05]
8. **LED 패턴 전체 표**: 부팅 중, 백엔드 미기동, 세션 대기, 설정 오류, 연결 끊김, 저전압 이력, 진행자 단말 각 상태. 진행자 단말의 LED·버튼 동작도 없다. [F-08·F-12·N-07]
9. **하드웨어 사양**: 버튼·LED 부품, 핀 배정(BCM·물리), 배선도, 저항값, LED 극성. 디스플레이 모델, 인터페이스, 드라이버, 물리 크기, 회전, 터치 보정 [F-08·F-11]
10. **마이크 개방·폐쇄 인터페이스**: 상태 머신이 오디오·ASR 파이프라인에 open·close를 지시하는 방식, VAD 무음 이벤트를 상태 머신으로 보내는 방식 [F-08]
11. **F-12 판정 파라미터의 실측값 전부**: Will 도착 시간, RSSI-거리 관계, paho 쪽 브로커 끊김 감지 시간 ❓ [F-12]
12. **진행자 화면 상세**: 대기열 9명과 단말 목록 배치, 세션 시작·종료 흐름, 승인·회수 확인, 접속 인원 표시 출처 [F-09]
13. **화면 표시 상세**: 원문·번역문 동시 표시 방식, 자기 발화 표시 여부, 터치로 발언 요청 가능 여부, 한글 폰트 [F-11]
14. **백엔드 HTTP API 목록**: 등장하는 엔드포인트는 `/healthz`, `/ws`뿐이다. 포트는 8000(예시)이다. [공통 C]
15. **DB(SQLite) 사용 범위와 스키마**, O-02 로그의 저장 주체·포맷·내보내기 매체·정렬 기준 [O-02]
16. **시간 동기화**: chrony를 오프라인에서 구성하는 방법(시간원) [N-01·O-02]
17. **보안 결정**: 익명 MQTT 허용 여부, PSK 관리, mosquitto 바인딩 인터페이스 [F-14]
18. **목표 시간**: 부팅부터 사용 가능까지, 예비 단말 교체(T-OPS-01은 "기록"만), 장애 복구 [N-05·N-06]
19. **안전 종료**: 전원을 끊을 때 SD·USB 손상 대책, 종료 버튼 또는 절차 [N-05·N-06]
20. **배터리 잔량 표시** [N-07·O-04]
21. **버전 고정표(N-08)**: OS 이미지, Python, paho, mosquitto, gpiozero/lgpio, FastAPI/aiohttp, pydantic, Chromium, Node/React/Vite 버전이 미작성이다(손정민 담당). [공통 B]
22. **진행자 앱만 재시작했을 때** 발언권 상태를 복원할지 리셋할지 [F-07]
23. **회의실 여러 곳 동시 운용** 여부 [F-14]
24. **O-01 GPS 전부**, **O-04 케이스 설계 전부**, **O-05 LoRa 하드웨어와 국내 규제 원문** ❓

---

## 6. 필요 지식 → 학습 문서 매핑

| 개념 | 파일 · 절 (외부 원문) |
|---|---|
| 3.1.1 대 5.0 차이 | MQ §0 |
| QoS 보장 범위, 재전송 시점 | MQ §1. RL A-1 (5.0 §4.3, §4.4) |
| Retained, 상태 대 사건 | MQ §2. MR §4. RL A-1 (§3.3.1.3) |
| 세션: Clean Start, Session Expiry | MQ §3. MR §3. RL A-1 (§3.1.2.4, §3.1.2.11.2) |
| Keep Alive 1.5배 규칙, 감지 시간 계산 | MQ §4. MR §1. RL A-1 (§3.1.2.10) |
| Will, Will Delay, presence 패턴 | MQ §5. MR §2·§5. RL A-1 (§3.1.2.5, §3.1.3.2.2) |
| Message Expiry | MQ §6 |
| 공유 구독(쓰지 않음) | MQ §7 |
| 메시지 순서 보장 | MQ §8. RL A-1 (§4.6) |
| 토픽 설계 | MQ §9. RL A-1 (§4.7) |
| mosquitto.conf, `$SYS` | MQ §10. RL A-2 |
| paho 2.x API, 콜백 스레드 | MQ §11. RL A-3 |
| asyncio와 스레드 브리지 | PB §3~4. WS §3. RL B (asyncio-dev, Event Loop, Queues) |
| pydantic 메시지 모델 | PB §2. RL B |
| 상태 머신 순수 함수, pytest | PB §5, §8 |
| 모델 워커 멀티프로세스, GIL | PB §6. SD §2.3. RL B (concurrent.futures) |
| 재생 큐(deque maxlen) | PB §7 |
| Java→Python 대응 | PB §1. SR §4(웹 백엔드 대응표) |
| 발언권 문제 정의, 중앙집중형 | FC §1~2 |
| BFCP 용어, 상태, 프리미티브 | FC §3. RL C (RFC 8855 §1~4, §10, §11, §13) · RFC 4376 |
| 상태 머신 설계 체크리스트 | FC §4 |
| 경쟁 조건 | FC §5 |
| 멱등성, msg_id, seq, Lamport | FC §6. RL C (Lamport 1978 §1~3) |
| 장애 감지, φ accrual | FC §7 |
| 자동 승계 배제 논리 | FC §8 |
| 802.11 AP/STA, 채널, 비콘, RSSI | WF §1.1~1.4 |
| Wi-Fi 멀티캐스트 약점 | WF §1.5 (RFC 9119) |
| CYW43455 AP 한계 | WF §2 |
| NM 핫스팟 대 hostapd+dnsmasq | WF §3. RL D (nmcli settings, RPi Configuration Networking) |
| DHCP, mDNS, 인터넷 없는 AP | WF §4~6 |
| RSSI 기반 이탈 경고 | WF §7 |
| 부팅 순서(네트워크 쪽) | WF §8. SD §1 |
| HTTP 대 WebSocket 대 SSE, 재연결, snapshot | WS §1~4. RL D (FastAPI WebSockets) |
| 전송 계층 추상화 | LR §1 |
| LoRa PHY, airtime, KR920 규제, Meshtastic | LR §2~3 |
| 480x320 UI 제약, 레이아웃 | UI §1~2 |
| 빌드·서빙, 오프라인 자산 | UI §3, §5 |
| 화면 앱 상태 동기화 | UI §4 |
| 화면 앱 성능 | UI §6 |
| GPIO 기초, pull-up, debounce | GP §1~3. RL D (gpiozero Input) |
| Pi 5 RP1·lgpio | GP §4 |
| RGBLED API | GP §5 |
| 상태 → LED 매핑, asyncio 연동 | GP §6 (+ AFC §3 교차) |
| Mock 테스트 | GP §7. PB §8 |
| systemd 유닛·지시어 | SD §2. RL D (systemd.service) |
| journald | SD §3 |
| Chromium 키오스크(labwc) | SD §4 |
| 이미지 복제, setup.sh | SD §5 |
| 장치별 설정 분리 | SD §6 |
| Pi 5 전원 요구 | PW §2 |
| `get_throttled` 해석 | PW §3 |
| 발열, 팬 곡선 | PW §4 |
| 전원 사전검증 절차 | PW §5 |
| 백엔드 학습 순서, 실습 10개, 체크포인트 | BR 전체 |
| System 트랙 1주차 확정 사항, 읽는 순서 | SR §2~3 |
| 네트워크 트랙 학습 순서, 핵심 수치 요약 | NR §2, §4 |