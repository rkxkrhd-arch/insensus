# MQTT 프로토콜 v1

| 항목 | 내용 |
|---|---|
| 작성일 | 2026-10-15 |
| 담당 트랙 | ① 네트워크·프로토콜 (상해, 백엔드 A) |
| 상태 | **v1 초안.** 10/16 멘토링에서 리뷰 요청. ⚠️ 표시는 근거 없이 우리가 정한 값이거나 실측·멘토 확인이 남은 것 |
| 근거 | [scenarios.md](scenarios.md) 메시지 목록, [floor-control.md](floor-control.md), [ADR-0001~0005](../adr/), [멘토링 #1](../meetings/2026-10-mentoring-01.md), [03-cs/backend/reading-list.md](../03-cs/backend/reading-list.md) 「읽은 뒤 산출물」, [03-cs/network/mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md), SRS F-04·F-05·F-07 (브랜치 `common-docs/S15P31E111-18-srs`) |
| 위치 | 명세 → [시나리오](scenarios.md) → [상태 머신](floor-control.md) → **프로토콜(이 문서)** |

> 이 문서는 단말끼리 MQTT로 **무엇을, 어느 토픽에, 어떤 전달 방식으로** 주고받는지만 정한다. "어떤 상태에서 무엇이 되는가"는 [floor-control.md](floor-control.md)가 정본이다.
> 단말 안(백엔드 A ↔ B, 백엔드 ↔ 화면 앱)의 주고받기는 이 문서 범위가 아니다. MQTT는 백엔드 A만 쓴다.

## 1. 전제

| 항목 | 값 | 근거 |
|---|---|---|
| 브로커 | 진행자 단말의 mosquitto 하나. 진행자 단말 자신도 `localhost`로 같은 브로커에 붙는다 | 명세 p.2, SRS F-04 구현 참고 |
| 브로커 주소 (참여자) | 진행자 단말의 무선망 게이트웨이 주소. NetworkManager 핫스팟이면 기본 `10.42.0.1` ⚠️ | 무선망 방식 미정(D-16) |
| MQTT 버전 | **5.0** | No Local, Will Delay, Session Expiry를 쓴다. mosquitto 2.x·paho 2.x 모두 지원 |
| 클라이언트 | paho-mqtt 2.x, `CallbackAPIVersion.VERSION2`, `protocol=MQTTv5` | ⚠️ paho 2.x 문서의 지원 Python은 3.7~3.12. 우리 Pi는 3.13.5라 설치·동작을 먼저 확인한다 |
| 직렬화 | JSON, UTF-8, 한 메시지 = 한 JSON 객체 | 사람이 로그를 읽을 수 있다. LoRa로 갈 때 바꾼다(O-05) |
| 클라이언트 ID | **단말 번호** (현재 호스트 이름 `ssafy-0N`, 형식은 V-4에서 확정) | 같은 ID로 두 번째 접속이 오면 브로커가 먼저 것을 끊는다(MQTT 5.0 §3.1.4). 그래서 단말 번호 중복은 설정 단계에서 막는다(SRS F-05) |

## 2. 결정 요약

| 항목 | 결정 | 이유 |
|---|---|---|
| 상태와 사건 | **상태**(발언권 상태, 단말 정보, 접속 현황)만 retained. **사건**(발화 원문, 발언권 요청·취소·반납)은 retained 아님 | 새로 붙은 단말이 기다리지 않고 현재 상태를 받는다(F-07-R4). 사건을 retained로 두면 재접속할 때 지난 요청이 다시 들어온다 |
| 승인·회수 | **별도 메시지를 두지 않는다.** 진행자 단말이 발언권 상태(`floor_state`) 하나를 고쳐 다시 알리고, 무엇이 바뀌었는지는 그 안의 `change`에 적는다 ⚠️ D-07 | 토픽이 다르면 MQTT가 순서를 보장하지 않는다(MQTT 5.0 §4.6). 상태 하나만 있으면 순서·중복·새 접속자 문제가 한 번에 풀린다 |
| 세션 시작·종료 | 역시 `floor_state`의 변화로 알린다 | 진행자 단말의 전역 상태는 세션·현재 발언자·대기열 세 값의 묶음이다(floor-control §2) |
| QoS | 모든 메시지 **QoS 1**. 발행·구독 둘 다 1 | 실효 QoS는 둘 중 작은 값이다(MQTT 5.0 §3.8.4). QoS 1 중복은 앱이 거른다(§6) |
| 끊김 감지 | Keep Alive **6초** + Will Delay **3초** → 끊긴 뒤 약 6~12초에 `offline` ⚠️ | 멘토 "10초 이상, 재시도 3회, 느려도 됨". 실측으로 확정(T-NET-03) |
| MQTT 세션 | Clean Start **0**, Session Expiry **60초** ⚠️ | 잠깐 끊겼다 돌아오면 구독과 그사이 발화가 브로커에 남는다. 놓친 발화를 어떻게 보여 줄지는 D-09(멘토) |
| 순서·중복 | `floor_state`는 `epoch` + `seq`, 발화는 (세션, 발언 번호, 발신 단말, 발화 번호)로 거른다 | §6 |

## 3. 토픽

접두어 `e111/v1/`. `v1`은 프로토콜 버전이다. 호환되지 않게 바꾸면 `v2`로 올린다.
방(room) 단계는 두지 않는다. 진행자 단말 하나가 무선망과 브로커를 함께 열어서 브로커 하나에 세션은 하나뿐이다(ADR-0005).

| 토픽 | 메시지 | 보냄 → 받음 | QoS | retained |
|---|---|---|---|---|
| `e111/v1/device/{단말 번호}/info` | `device_info` | 모든 단말 → 모든 단말(주로 진행자) | 1 | ✅ |
| `e111/v1/device/{단말 번호}/presence` | `device_presence` (`online` / `offline`) | 모든 단말(끊기면 브로커가 Will로 대신) → 모든 단말 | 1 | ✅ |
| `e111/v1/floor/state` | `floor_state` | 진행자 → 모든 단말 | 1 | ✅ |
| `e111/v1/floor/cmd/{단말 번호}` | `floor_request`, `floor_cancel`, `floor_release` | 참여자 → 진행자 | 1 | ❌ |
| `e111/v1/utterance/{단말 번호}` | `utterance` (발화 원문) | 발언 중인 단말 → 모든 단말 | 1 | ❌ |

**구독**

| 누가 | 구독 필터 | 옵션 |
|---|---|---|
| 모든 단말 | `e111/v1/floor/state` | QoS 1 |
| 모든 단말 | `e111/v1/utterance/+` | QoS 1, **No Local** ⚠️ (자기 발화를 브로커가 돌려보내지 않음. 그래도 발신 단말 번호 검사는 그대로 한다, F-05-R1) |
| 모든 단말 | `e111/v1/device/+/presence` | QoS 1. 참여자는 진행자 단말의 `offline`으로 "진행자 앱만 죽은 경우"를 안다 |
| 진행자 | `e111/v1/floor/cmd/+`, `e111/v1/device/+/info` | QoS 1 |

토픽 끝의 단말 번호는 보낸 단말을 가리킨다. 하지만 자기 발화 판단과 발언권 판단은 **페이로드의 `sender`**로 한다(F-05-R2). 토픽은 구독을 나누는 데만 쓴다.

**진행자 단말 자신의 조작은 MQTT를 거치지 않는다** ⚠️ D-06. 진행자 버튼과 진행자 화면 조작(승인·회수·세션 시작·종료)은 진행자 단말 백엔드 안에서 바로 상태 머신에 들어간다. MQTT로 나가는 것은 그 결과인 `floor_state`뿐이다.

### 시나리오 메시지 11종 ↔ 이 문서

| 시나리오의 메시지 | 이 문서에서 |
|---|---|
| `device_info` | `e111/v1/device/{n}/info` |
| `device_presence` | `e111/v1/device/{n}/presence` + Will |
| `session_start`, `session_end` | `floor_state`의 `change.kind` = `session_start` / `session_end` |
| `floor_request`, `floor_cancel`, `floor_release` | `e111/v1/floor/cmd/{n}` |
| `floor_grant`, `floor_revoke` | `floor_state`의 `change.kind` = `grant` / `revoke` |
| `floor_state` | `e111/v1/floor/state` |
| `utterance` | `e111/v1/utterance/{n}` |

## 4. 메시지 스키마

### 4.1 공통 필드

모든 메시지에 들어간다.

| 필드 | 타입 | 뜻 |
|---|---|---|
| `v` | int | 스키마 버전. 지금 `1` |
| `type` | string | 메시지 종류 (아래 각 절의 이름) |
| `msg_id` | string | uuid4 16진 32자. 로그 추적용 |
| `sender` | string | 보낸 단말 번호 |
| `sent_at_ms` | int | 보낸 단말 시계의 Unix 밀리초. **로그용이다. 다른 단말 시각과 비교하지 않는다**(SRS A-05) |

받는 쪽은 모르는 필드를 무시한다. 필수 필드가 없거나 타입이 틀리면 버리고 로그를 남긴다 ⚠️.

### 4.2 `device_info` (retained)

```json
{"v":1,"type":"device_info","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,
 "role":"participant","lang":"en","app_version":"0.1.0"}
```

| 필드 | 값 |
|---|---|
| `role` | `moderator`(진행자) / `participant`(참여자) |
| `lang` | `ko` / `en`. 언어 목록은 하드코딩하지 않는다(O-03) |
| `app_version` | 단말 소프트웨어 버전. 세 대 버전이 다르면 진행자 화면에 보인다 |

접속할 때마다(CONNACK 직후) 다시 보낸다. 진행자는 이 목록으로 단말 번호 중복과 역할 충돌(진행자 둘)을 진행자 화면에 경고한다(SRS F-05 예외).

### 4.3 `device_presence` (retained, Will)

```json
{"v":1,"type":"device_presence","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,"status":"online"}
```

1. CONNECT 때 Will을 맡긴다: 같은 토픽, `status: "offline"`, QoS 1, retained, **Will Delay 3초**.
2. CONNACK 직후 `status: "online"`을 retained로 보낸다.
3. 정상 종료할 때는 `offline`을 보낸 뒤 DISCONNECT(0x00)한다. 이때 Will은 발행되지 않는다.

Will 페이로드는 CONNECT 때 만들어 두므로 `msg_id`·`sent_at_ms`가 실제 끊긴 시점과 다르다. 받는 쪽은 Will의 시각을 쓰지 않는다.

진행자 단말 Pi가 통째로 꺼지면 브로커도 함께 꺼져서 진행자의 Will은 나가지 않는다. 참여자는 자기 연결이 끊긴 것으로 알아챈다(§5). 진행자 **앱만** 죽으면 브로커는 살아 있으므로 진행자의 Will이 나간다.

### 4.4 `floor_state` (retained, 진행자만 보냄)

```json
{"v":1,"type":"floor_state","msg_id":"…","sender":"ssafy-01","sent_at_ms":1760510000000,
 "epoch":"7f3a9c21","seq":42,
 "session_id":"s-7f3a9c21-1","speaker":"ssafy-02","turn":7,"queue":["ssafy-03"],
 "change":{"kind":"grant","device":"ssafy-02","reason":null}}
```

| 필드 | 뜻 |
|---|---|
| `epoch` | 진행자 앱이 시작할 때마다 새로 만드는 8자 16진 값 |
| `seq` | 같은 `epoch` 안에서 보낼 때마다 1씩 늘어난다 |
| `session_id` | 세션이 없으면 `null`. 세션을 시작할 때 진행자가 만든다(`s-{epoch}-{n}`) |
| `speaker` | 현재 발언자 단말 번호. 없으면 `null`. 진행자가 말하면 진행자 단말 번호 |
| `turn` | **발언 번호.** 진행자가 발언권을 줄 때(승인, 진행자 발언 시작)마다 1씩 늘린다. 발화 메시지가 이 값을 쓴다(D-07) |
| `queue` | 대기열. 진행자 단말에 도착한 순서. 참여자 화면에는 순번을 보이지 않는다(S-06) |
| `change` | 이번에 무엇이 바뀌었나. 화면 표시와 재생 큐 판단에 쓴다 |

`change.kind`와 `reason`

| `kind` | 언제 | `reason` |
|---|---|---|
| `session_start` / `session_end` | 세션 시작·종료 | — |
| `request` / `cancel` | 대기열에 넣음·뺌 | — |
| `grant` | 승인, 또는 진행자 발언 시작 | — |
| `release` | 반납 | `self`(본인 반납) / `timeout`(시간 초과) |
| `revoke` | 회수 | `moderator`(진행자 회수) / `barge_in`(진행자 끼어들기) / `disconnect`(연결 끊김) / `session_end`(세션 종료) |
| `dequeue` | 대기열에 있던 단말이 끊겨서 뺌 | `disconnect` |
| `resync` | 상태는 그대로이고 다시 알리기만 함 (늦게 온 취소·반납, 중복 요청, 재접속) | — |

반납 사유 2개, 회수 사유 4개는 SRS F-07-R17과 같다. `barge_in`은 ADR-0002가 proposed라 멘토 확인 전이다 ⚠️.

**보낼 때**: floor-control.md §5 처리표에서 "보냄"이 ✅인 모든 줄. 진행자 앱이 시작하면 브로커에 남아 있던 지난 `floor_state`를 덮어쓰도록 새 `epoch`, `session_id: null`로 한 번 보낸다(앱 재시작 = 새 세션 ⚠️, 진행자 교체와 같게 ADR-0005).

**받을 때 (모든 단말)**

1. `epoch`가 내가 아는 값과 다르면 받아들이고 기억한 `seq`를 버린다.
2. `epoch`가 같고 `seq` ≤ 내가 아는 최신 `seq`면 무시한다(중복·재전송).
3. 그 밖에는 로컬 상태를 이 값으로 **덮어쓴다**(floor-control §3 "진행자 단말 쪽으로 덮어쓴다").
4. `speaker`가 나면 마이크를 열고, 아니면 즉시 닫는다(F-07-R5).
5. `change.kind = revoke`이고 `reason = barge_in`이면 그 단말(`change.device`)의 재생 대기 발화를 버린다(F-07-R13).

### 4.5 발언권 명령 (`floor/cmd`, 참여자만 보냄)

```json
{"v":1,"type":"floor_request","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000}
{"v":1,"type":"floor_cancel", "msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000}
{"v":1,"type":"floor_release","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,"turn":7,"reason":"timeout"}
```

- `floor_release`의 `reason`은 `self` / `timeout`. `turn`은 반납하는 발언 번호다. 진행자는 `turn`이 지금 발언 번호와 다르면 늦게 온 반납으로 보고 상태만 다시 알린다(처리표 #13).
- 진행자는 같은 명령을 두 번 받아도 결과가 같게 처리한다(처리표 #2a·#4·#13). 그래서 명령에는 따로 중복 제거를 두지 않는다.
- 세션이 없을 때 온 명령은 무시한다(처리표 #1).

### 4.6 `utterance` (발화 원문)

```json
{"v":1,"type":"utterance","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,
 "session_id":"s-7f3a9c21-1","turn":7,"index":2,"lang":"en","text":"Where is the exit?"}
```

| 필드 | 뜻 |
|---|---|
| `session_id` | 보낼 때의 세션 |
| `turn` | 보낼 때 받은 `floor_state.turn` (발언 번호) |
| `index` | 발언 안 발화 번호. 1부터 |
| `lang` | 원문 언어(발신 단말 설정 언어) |
| `text` | 원문. 최대 500자 ⚠️. 빈 문자열이나 할루시네이션 필터에 걸린 것은 보내지 않는다(F-01) |

오디오는 절대 싣지 않는다(F-04-R2, 멘토 "텍스트로만").
발신 단말은 `speaker`가 자기일 때만 보낸다(F-04-R4). 회수된 뒤 늦게 끝난 ASR 결과는 보내지 않는다.

## 5. 끊김 감지와 재접속

| 항목 | 값 | 비고 |
|---|---|---|
| Keep Alive | **6초** ⚠️ | 브로커는 1.5배(9초) 동안 아무것도 못 받으면 끊는다. 끊긴 순간부터 감지까지 3~9초 |
| Will Delay | **3초** ⚠️ | 잠깐 끊겼다 3초 안에 돌아오면 `offline`이 나가지 않는다(헛경보 방지). 감지까지 합치면 약 6~12초 |
| Session Expiry | **60초** ⚠️ | Will Delay 이상이어야 Will Delay가 의미 있다. 60초 안에 돌아오면 구독과 그사이 QoS 1 메시지가 남아 있다 |
| 재접속 간격 | 1초부터 두 배씩, 최대 8초 ⚠️ | paho `reconnect_delay_set(1, 8)`. 첫 연결 실패에도 재시도한다(진행자 무선망이 늦게 뜰 수 있음) |

- 멘토 기준 "10초 이상, 재시도 3회"를 Keep Alive와 Will Delay로 맞춘 것이다. Keep Alive에는 "재시도 횟수" 개념이 없어서 정확히 3회와 대응하지는 않는다. 실측(T-NET-03)에서 감지 시간이 너무 들쭉날쭉하면 앱 하트비트(예: 3초마다, 3회 연속 못 받으면 끊김)로 바꾼다.
- **진행자 단말**: 참여자의 `offline`을 받으면 발언 중이면 회수(`revoke`/`disconnect`), 대기열에 있으면 빼고(`dequeue`) 알린다(처리표 #9·#10). 이탈 경고(F-12)를 띄운다.
- **참여자 단말**: 브로커와의 연결이 끊기면(paho `on_disconnect`) 즉시 마이크를 닫고 "연결 끊김" 상태로 간다. 진행자 단말의 `offline`을 받아도 같다. 재접속하면 retained `floor_state`를 받아 로컬 상태를 덮어쓴다(처리표 #14).
- 참여자가 브로커 끊김을 알아채기까지 걸리는 시간(PINGRESP를 못 받은 뒤 paho가 끊는 시점)은 확인하지 않았다 ❓ → T-NET-03에서 함께 잰다.
- 재접속 직후 브로커가 그사이 쌓인 발화를 한꺼번에 보낼 수 있다(Session Expiry 60초). 이 발화를 음성으로 재생할지 화면에만 보일지는 **D-09 멘토 확인 대기**. 팀 안: 화면에만("놓친 발화 N건"), 음성은 지금 발화만.

## 6. 수신 검증 (백엔드 A-9)

발화 원문을 받으면 아래 순서로 거른다. 통과한 것만 재생 지시로 백엔드 B에 넘긴다.

| # | 검사 | 실패하면 | 근거 |
|---|---|---|---|
| 1 | 스키마가 맞는가 | 버리고 로그 | §4.1 |
| 2 | `session_id`가 지금 세션인가 | 버림 | F-04-R9 |
| 3 | (`session_id`, `turn`, `sender`, `index`)를 이미 받았는가 | 버림 (QoS 1 중복) | F-04-R5 |
| 4 | `sender`가 그 `turn`의 발언자였나 | 버리고 로그 | D-08 |
| 5 | 그 `turn`이 끼어들기(`barge_in`)로 끝났나 | 버림. 화면 원문은 남긴다 | F-07-R13 |
| 6 | `sender`가 나인가 | 재생하지 않음. 화면 표시는 D-10 | F-05-R1 |
| 7 | `lang`이 내 언어와 다른가 | 다르면 "번역 필요", 같으면 "번역 없이 재생" | F-02, F-04-R7 |

- 4·5를 하려면 단말마다 최근 발언 몇 개의 (발언 번호 → 발언자, 끝난 이유)를 기억한다. `floor_state`의 `grant`·`release`·`revoke`로 채운다.
- 발화와 `floor_state`는 토픽도 발행자도 달라서 도착 순서가 보장되지 않는다(MQTT 5.0 §4.6). 그래서 "발화가 먼저 오고 그 발언의 `grant`가 나중에 오는" 경우가 생길 수 있다. 이때 발화를 잠깐(예: 1초) 들고 기다릴지, 4를 건너뛸지는 실측 뒤에 정한다 ⚠️ D-08.
- 같은 발언 안에서 `index`가 건너뛰면(2 다음 4) 기다리지 않고 4를 처리한다 ⚠️ D-08.
- 3의 기억은 세션이 바뀌면 비운다.

## 7. 브로커 설정 (손정민님께 넘길 값)

무선망과 mosquitto 설정 자동화는 인프라 담당이다. 백엔드 A가 필요로 하는 값만 적는다.

```conf
# /etc/mosquitto/conf.d/e111.conf  (진행자 역할로 부팅했을 때만 켠다, ADR-0005)
listener 1883 0.0.0.0
allow_anonymous true
persistence false
max_keepalive 10
```

| 줄 | 이유 |
|---|---|
| `listener 1883 0.0.0.0` | mosquitto 2.x는 listener가 없으면 localhost만 받는다. 다른 Pi에서 안 붙는 1순위 원인. 특정 IP에 묶으면 무선망보다 먼저 뜰 때 실패한다 |
| `allow_anonymous true` | listener를 두면 기본이 false가 된다. 인터넷 없는 닫힌 무선망(WPA2)이라 인증은 v1에서 생략 ⚠️ |
| `persistence false` | 진행자 앱이 시작할 때 `floor_state`를 새로 보내므로 브로커가 디스크에 남길 필요가 없다 |
| `max_keepalive 10` | 클라이언트가 Keep Alive를 길게 잡아도 10초 안으로 강제한다(MQTT 5 클라이언트만 적용) |

## 8. 구현 메모 (백엔드 A-7)

- `will_set()`은 `connect()` 전에 부른다. 구독은 `on_connect`에서 한다(재접속 때 다시 구독되도록).
- paho 콜백은 paho 네트워크 스레드에서 돈다. 받은 메시지는 `loop.call_soon_threadsafe(queue.put_nowait, …)`로 이벤트 루프에 넘기고, 상태는 루프 안에서만 바꾼다(python-backend.md §3).
- 토픽 문자열은 MQTT 클라이언트 모듈 안에서만 쓴다. 나머지 코드는 "발화를 보내라", "발언권 상태가 왔다" 같은 이벤트만 안다. 그래야 링크를 LoRa로 바꿀 때 이 모듈만 갈아 끼운다(O-05, A·B 문서 A-7).

## 9. 시험

| 시험 | 무엇을 본다 | 요구사항 |
|---|---|---|
| T-NET-01 | 발화 1개가 다른 단말마다 정확히 1번 처리 | F-04-AC1 |
| T-NET-02 | 자기 발화 재생 안 함 | F-05-AC1 |
| T-NET-03 | 전원 차단 → 진행자 화면 끊김 표시까지 걸린 시간. Keep Alive·Will Delay 값 확정 | F-12 |
| T-NET-06 | 실기기 3 + 가상 7, 발화 100개: 유실·중복·순서 뒤바뀜 0 | F-04-AC2, N-03 |
| T-NET-07 (신규) | 브로커 로그로 단말 간 트래픽에 오디오 없음 | F-04-AC3 |
| T-FLOOR-01~10 | 처리표 #1~#15, 동시 발언 0회 | F-07 |
| (신규) 진행자 앱 재시작 | 새 `epoch`의 `floor_state`가 지난 retained를 덮어쓰고 모든 단말이 따라옴 | F-07-R4 |

## 10. 아직 정하지 않은 것

| # | 질문 | 지금 안 | 누가 |
|---|---|---|---|
| D-06 | 진행자 화면 조작을 MQTT로 보낼까, 백엔드에 바로 넣을까 | 바로 넣는다(§3) | 팀 |
| D-07 | 승인·회수를 별도 메시지로 둘까 / 발언 번호는 누가 매기나 | `floor_state` 하나 / 진행자가 매김(§2, §4.4) | 이 문서로 제안, 리뷰 후 확정 |
| D-08 | 발화가 그 발언의 `grant`보다 먼저 오면 / 번호가 건너뛰면 | 실측 뒤 / 기다리지 않음 | 팀(실측) |
| D-09 | 재접속 단말의 놓친 발화 | 화면에만, 음성은 지금 것만 | 멘토 |
| D-16 | 무선망 방식(브로커 주소에 영향) | NetworkManager 핫스팟 `10.42.0.1` | 인프라 |
| V-4 | 단말 번호 형식 (`ssafy-0N` vs `tr-01`) | 클라이언트 ID·`sender`에 그대로 씀 | 팀 |
| — | Keep Alive 6초·Will Delay 3초·Session Expiry 60초 | §5 값 | T-NET-03 실측 |
| — | paho 2.x가 Python 3.13에서 동작하는가 | 확인 전 | 백엔드 A |
| — | 발화 `text` 최대 길이 | 500자 | ASR 트랙과 확인 |
