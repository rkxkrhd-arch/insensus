# MQTT Deep Dive — 3.1.1 vs 5.0, 그리고 우리 프로젝트

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 선수지식: MQTT pub/sub 사용 경험 (토픽, QoS 단어 정도)
> 1차 출처
> - MQTT 3.1.1 (OASIS Standard): https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html
> - MQTT 5.0 (OASIS Standard): https://docs.oasis-open.org/mqtt/mqtt/v5.0/os/mqtt-v5.0-os.html
> - mosquitto.conf(5): https://mosquitto.org/man/mosquitto-conf-5.html
> - mosquitto(8) ($SYS): https://mosquitto.org/man/mosquitto-8.html
> - paho-mqtt Python 2.x: https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html , 마이그레이션 https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html
>
> 아래 `§x.y.z`는 별도 표기가 없으면 두 스펙에서 같은 번호다. 다를 경우 `3.1.1 §…` / `5.0 §…`로 구분.

---

## 0. 한눈에 보는 3.1.1 vs 5.0

| 기능 | 3.1.1 | 5.0 | 우리에게 의미 |
|---|---|---|---|
| 세션 시작 | Clean Session 플래그 (§3.1.2.4) | **Clean Start** (§3.1.2.4) + **Session Expiry Interval** (§3.1.2.11.2) 로 분리 | 재접속 시 세션 유지 시간을 명시 가능 |
| Will | 비정상 종료 시 즉시 발행 (3.1.1 §3.1.2.5) | **Will Delay Interval** (§3.1.3.2.2), DISCONNECT reason 0x04 "Disconnect with Will Message" (§3.14.2.1) | 순간 끊김(Wi-Fi 로밍·잡음)에 대해 "이탈" 알림을 늦출 수 있음 |
| 메시지 만료 | 없음 | **Message Expiry Interval** (§3.3.2.3.3) | 오래된 발화/발언권 이벤트를 늦게 받는 문제 방지 |
| 자기 메시지 수신 차단 | 없음 (앱에서 필터) | **No Local** 구독 옵션 (§3.8.3.1) | 발화 브로드캐스트에서 self-filtering을 브로커가 대신 |
| retained 수신 제어 | 없음 | **Retain Handling / Retain As Published** (§3.8.3.1) | 재구독 시 retained 중복 수신 제어 |
| 공유 구독 | 비표준 (브로커 확장) | **Shared Subscriptions** `$share/{ShareName}/{filter}` (5.0 §4.8.2) | 우리 규모에서는 거의 불필요 |
| 오류 표현 | CONNACK return code 정도 | 모든 ACK에 **Reason Code**, Reason String | 디버깅 용이 |
| 흐름 제어 | 없음 | **Receive Maximum** (§3.1.2.11.3, 기본 65,535) | 거의 영향 없음 |
| 서버 지정 Keep Alive | 없음 | **Server Keep Alive** (CONNACK 속성, §3.1.2.10에서 언급) | 브로커가 keepalive를 강제 가능 |
| 요청/응답 | 없음 | **Response Topic**(§3.3.2.3.5), **Correlation Data**(§3.3.2.3.6) | 발언권 요청→응답 매칭에 응용 가능 |
| 메타데이터 | 없음 | **User Properties** (§3.1.2.11.8 등) | 페이로드 밖에 버전/메시지 ID를 둘 수 있음 (LoRa 이식성은 낮아짐) |
| 토픽 별칭 | 없음 | **Topic Alias** (§3.3.2.3.4, 연결 단위로만 유효) | 대역폭 절약, Wi-Fi에선 불필요 |

> **우리 프로젝트에서는?**
> mosquitto 2.x와 paho-mqtt 2.x 모두 5.0을 지원한다. 5.0의 No Local·Will Delay·Message Expiry는 요구사항(self-filtering, 느린 감지 허용, 오래된 이벤트 무시)과 정확히 맞물린다. 다만 **LoRa 확장 시 MQTT 자체가 없어질 수 있으므로**, 5.0 전용 기능에 "프로토콜 의미"를 의존시키면 이식성이 떨어진다. → "편의 기능으로 쓰되, 페이로드에도 같은 정보(sender_id, msg_id, timestamp)를 둔다"가 안전한 절충. (결정은 아키텍처 문서에서)

---

## 1. QoS 0/1/2 — 무엇을 보장하고, 무엇을 보장하지 않는가

스펙: §4.3 "Quality of Service levels and protocol flows" — 4.3.1 QoS 0 *At most once*, 4.3.2 QoS 1 *At least once*, 4.3.3 QoS 2 *Exactly once*.

```
QoS 0:  Sender ──PUBLISH──▶ Receiver                         (확인 없음, 재전송 없음)

QoS 1:  Sender ──PUBLISH(id)──▶ Receiver
        Sender ◀──PUBACK(id)─── Receiver                      (ACK 못 받으면 재접속 후 DUP=1로 재전송 → 중복 가능)

QoS 2:  Sender ──PUBLISH(id)──▶ Receiver   (Receiver: id 저장)
        Sender ◀──PUBREC(id)─── Receiver
        Sender ──PUBREL(id)───▶ Receiver   (Receiver: 이 시점에 앱으로 전달/ id 해제)
        Sender ◀──PUBCOMP(id)── Receiver                      (4-way, 중복 제거됨)
```

### 반드시 이해할 3가지 함정

1. **Hop-by-hop 보장이다.** QoS는 "클라이언트↔브로커" 한 구간의 약속이다. 발행자→브로커 QoS 2, 브로커→구독자 QoS 2라도 "구독자 **앱**이 처리했다"는 뜻은 아니다. 구독자가 받기 직전 브로커가 죽거나(persistence 없음) 세션이 없으면 사라진다.
2. **실효 QoS = min(발행 QoS, 구독 QoS).** 구독자가 QoS 0으로 구독하면 발행자가 QoS 2로 보내도 그 구독자에게는 QoS 0이다 (3.1.1 §3.8.4, 5.0 §3.8.4 SUBSCRIBE Actions / Subscription Options의 Maximum QoS).
3. **재전송은 타이머가 아니라 재접속 시점이다.** 5.0 §4.4는 클라이언트가 Clean Start=0으로 재접속했을 때 미확인 PUBLISH/PUBREL을 재전송하라고 하며, 그 외 시점의 재전송은 하지 않도록 되어 있다(3.1.1 §4.4도 재접속 시 재전송을 규정). 즉 **TCP가 살아 있는 동안 QoS 1 재전송은 일어나지 않는다**(TCP가 이미 신뢰성 제공). QoS의 진짜 의미는 "연결이 끊겼다 다시 붙을 때 세션 상태로 이어서 보내기"다.
   - 그래서 **Clean Session=1(3.1.1)/Clean Start=1 + Session Expiry=0(5.0)** 이면 끊긴 순간 세션이 사라져서 QoS 1/2의 이점이 크게 줄어든다.

> **우리 프로젝트에서는?**
> - 같은 Wi-Fi·10 m·TCP 위에서는 끊김이 없을 때 QoS 0도 사실상 손실이 거의 없다. 문제는 **끊김–재접속 사이**에 발생한 메시지다.
> - 발화 텍스트: 늦게 도착한 번역은 가치가 떨어짐 → QoS 0 또는 QoS 1 + Message Expiry가 후보.
> - 발언권 이벤트(grant/revoke 등): 놓치면 상태 불일치 → QoS 1 + **앱 레벨 멱등 처리(msg_id dedup)** + 상태 스냅샷(retained)으로 복구가 일반적 패턴. 자세한 건 `floor-control.md` §5.
> - QoS 2는 Pi 10대 규모에서 성능 문제는 없지만, "앱 레벨 처리 완료"까지 보장하지 않으므로 dedup을 어차피 해야 한다면 이득이 작다.

---

## 2. Retained 메시지 (§3.3.1.3)

- PUBLISH의 RETAIN=1 → 서버는 그 메시지와 QoS를 저장해 **이후 구독자에게** 전달해야 한다 [MQTT-3.3.1-5].
- **토픽당 1개**만 저장된다(새 retained가 오면 교체).
- **0바이트 페이로드 + RETAIN=1** 로 발행하면 해당 토픽의 retained가 삭제된다 (§3.3.1.3).
- 5.0: 구독 옵션 Retain Handling(0: 구독 시 항상 전송 / 1: 새 구독일 때만 / 2: 보내지 않음), Retain As Published(전달 시 RETAIN 플래그 유지) — §3.8.3.1.
- 5.0: 공유 구독에는 retained가 전달되지 않는다 (§3.8.4).

**용도: "현재 상태(state)"** 를 나타내는 토픽에 쓴다. "사건(event)" 토픽에 쓰면, 나중에 들어온 기기가 과거 사건을 현재처럼 재생하는 버그가 생긴다.

```
좋은 예:  room/floor/state   (retained)  {"holder":"p03","seq":42}
나쁜 예:  room/floor/grant   (retained)  ← 새 기기가 접속하자마자 "p03에게 grant!"를 또 처리
```

> **우리 프로젝트에서는?**
> 늦게 합류하거나 재접속한 참가자가 "지금 누가 말하는 중인가"를 즉시 알 수 있게 **발언권 상태 스냅샷을 retained로** 두는 패턴이 유력하다. 단 브로커는 retained를 persistence 없이 메모리에만 두므로(mosquitto `persistence false` 기본) 사회자 Pi 재부팅 시 사라진다 → 사회자 앱이 시작할 때 상태를 다시 발행해야 한다. 또한 **유령 상태**(사회자 앱이 죽었는데 retained에는 "p03 발언 중"이 남음)를 Will로 정리하는 방법을 고민할 것.

---

## 3. 세션: Clean Session / Clean Start / Session Expiry

### 3.1.1
- §3.1.2.4 Clean Session: 1이면 "이전 세션을 버리고 새로 시작" [MQTT-3.1.2-6], 연결이 끊기면 세션도 삭제. 0이면 끊겨도 세션(구독 목록, 미전달 QoS 1/2 메시지, 진행 중 QoS 2 상태)을 유지.
- 세션 유지 기간을 표준으로 정할 방법이 없어서 mosquitto는 비표준 옵션 `persistent_client_expiration`을 제공 (mosquitto.conf(5), 기본: 만료 없음).

### 5.0
- §3.1.2.4 Clean Start: 1이면 기존 세션 폐기 후 새 세션. **연결 종료 후 세션을 얼마나 둘지는 별도**로
- §3.1.2.11.2 Session Expiry Interval: 없으면 0 → **연결이 끊기는 즉시 세션 종료**. `0xFFFFFFFF`이면 만료 없음.
- 즉 3.1.1의 `CleanSession=1` ≈ 5.0의 `CleanStart=1, SessionExpiry=0`, 3.1.1의 `CleanSession=0` ≈ `CleanStart=0, SessionExpiry=큰 값`.

```
5.0 세션 수명 타임라인
 connect(CleanStart=0, SEI=60) ───── 연결 ───── ✕끊김 ── 0~60s 안에 재접속 → 세션 이어감(큐잉된 QoS1 수신)
                                                     └── 60s 지나면 → 세션 폐기
```

- paho-mqtt 2.x `connect(clean_start=MQTT_CLEAN_START_FIRST_ONLY)` 가 기본: 첫 연결에만 Clean Start=1, 자동 재접속 때는 0 (paho client 문서).

> **우리 프로젝트에서는?**
> 참가자가 잠깐 범위를 벗어났다 돌아오는 경우 놓친 메시지를 받을지 결정해야 한다. 발화는 "놓친 건 놓친 것"이 자연스러울 수 있고(실시간 통역), 발언권 상태는 retained 스냅샷으로 복구하면 세션 유지 없이도 충분할 수 있다. **client_id를 기기마다 고정**(예: 기기 시리얼 기반)해야 세션·Will·$SYS 집계가 의미 있다. 같은 client_id로 두 연결이 오면 브로커는 기존 연결을 끊는다(§3.1.4 CONNECT Actions의 takeover) — 실수로 두 프로세스가 같은 ID를 쓰면 서로 끊어대는 "flapping"이 생긴다.

---

## 4. Keep Alive & PINGREQ — 1.5배 규칙과 감지 시간 계산

### 스펙
- §3.1.2.10 Keep Alive (초 단위 16bit, 최대 65,535s = 18h 12m 15s):
  - 클라이언트는 Keep Alive 시간 안에 **아무 Control Packet이라도** 보내야 하며, 보낼 게 없으면 **PINGREQ** 를 보낸다.
  - 서버는 Keep Alive의 **1.5배** 동안 클라이언트로부터 아무 패킷도 못 받으면 네트워크 연결을 끊어야 한다 ("within one and a half times the Keep Alive time period").
  - Keep Alive = 0 이면 이 메커니즘 비활성.
  - 3.1.1: PINGREQ를 보낸 뒤 "합리적인 시간" 안에 PINGRESP가 없으면 클라이언트도 연결을 끊어야 한다(SHOULD).
- 5.0: CONNACK의 **Server Keep Alive**가 있으면 클라이언트는 자기 값 대신 그 값을 써야 한다(§3.1.2.10). mosquitto는 `max_keepalive`(기본 0=무제한, 5.0 클라이언트에만 적용)로 이를 사용 (mosquitto.conf(5)).

### 감지 시간 계산 (서버 측)

```
K = Keep Alive (s)

  클라이언트가 마지막으로 패킷을 보낸 시각 = t_last
  링크가 끊긴 시각 = t_fail   (t_last ≤ t_fail < t_last + K,  K마다 최소 1회는 보내므로)
  서버가 끊김 판정 = t_last + 1.5K

  ⇒ 끊긴 뒤 감지까지 걸리는 시간 D = t_last + 1.5K − t_fail ∈ (0.5K, 1.5K]
  ⇒ 최악 1.5K, 최선 0.5K  (+ Will Delay(5.0) + 브로커 내부 타이머 해상도)
```

| K | 감지 범위 (0.5K ~ 1.5K) | 비고 |
|---|---|---|
| 60s (paho 기본) | 30–90s | 멘토 기준(≈10s+)보다 너무 느림 |
| 10s | 5–15s | |
| 6s | 3–9s | "10초 안팎" 목표에 근접 |
| 4s | 2–6s | 오탐 증가 가능성 (Wi-Fi 일시 정체) |

멘토 기준 "**약 10초+ / 3회 재시도, 느려도 OK**"를 그대로 옮기면 두 가지 구현이 가능하다:
- (A) **MQTT Keep Alive만 사용**: K≈6–7s → 최악 9–10.5s에 서버가 끊고 Will 발행. PINGREQ 자체는 재시도가 아니라 "주기적 생존 신호"이므로 "3회 재시도"와 1:1 대응은 아니다.
- (B) **앱 레벨 heartbeat**: 예) 3s 주기 heartbeat, 3회 연속 미수신 → 이탈 판정 (9–12s). 전송 계층(LoRa 포함)과 무관하게 동작한다는 장점. 대신 MQTT keepalive와 이중 구조.
- 실제 숫자는 1주차 실측으로 정하자(README 실습 체크리스트).

> **주의: 클라이언트 측 감지는 별개다.** 참가자 Pi 입장에서 "브로커(사회자)가 사라졌다"를 아는 것은 PINGRESP 미수신 또는 TCP 오류에 의존한다. TCP는 상대가 조용히 사라지면 송신 데이터가 없을 때 오랫동안 모를 수 있으므로 Keep Alive가 클라이언트 쪽 감지에도 중요하다. paho가 PINGRESP를 얼마나 기다리는지는 버전별 구현 세부라 ❓ 확인불가 → 실측 권장.

> **우리 프로젝트에서는?**
> "범위 이탈 경고"는 **두 단계**로 나누면 자연스럽다. ① 참가자 기기 자체가 RSSI 하락을 감지해 *사전 경고*(`wifi-softap.md` §7), ② 사회자 측이 keepalive/heartbeat 만료로 *이탈 확정*. Wi-Fi 계층(hostapd `ap_max_inactivity` 기본 300s)은 너무 느려서 이탈 판정 근거로 쓰지 않는다.

---

## 5. Last Will and Testament

### 스펙 (3.1.1 §3.1.2.5, 5.0 §3.1.2.5 / §3.1.3.2)
- CONNECT 때 Will Topic/Payload/QoS/Retain을 등록.
- **발행되는 경우**(비정상 종료): I/O 오류, Keep Alive 1.5배 초과, 클라이언트가 DISCONNECT 없이 연결을 닫음, 프로토콜 오류로 서버가 끊음 등 (3.1.1 §3.1.2.5에 비완전 목록).
- **발행되지 않는 경우**: 클라이언트가 정상 DISCONNECT를 보냄 → Will 삭제. 5.0에서는 DISCONNECT reason code **0x04 "Disconnect with Will Message"** 로 보내면 정상 종료여도 Will 발행 (§3.14.2.1).
- 5.0 **Will Delay Interval** (§3.1.3.2.2): 연결이 끊긴 뒤 이 시간 동안 기다렸다가 발행. 그 사이 같은 client의 세션이 재연결되면 발행하지 않음. 그리고 "Will Delay가 지나거나 **세션이 끝나거나, 둘 중 먼저** 일어나는 시점"에 발행 → **Session Expiry가 0이면 Will Delay는 사실상 무의미**(세션이 즉시 끝나므로). 함께 설정해야 한다.
- 5.0 Will에도 Message Expiry Interval 설정 가능(§3.1.3.2.4).

### Presence 패턴 (가장 흔한 실무 패턴)

```
CONNECT  will: topic=room/presence/p03, payload="offline", retain=1, qos=1
CONNACK 직후: PUBLISH room/presence/p03 "online" retain=1, qos=1
정상 종료:   PUBLISH room/presence/p03 "offline" retain=1 → DISCONNECT
비정상 종료: 브로커가 Will 발행 → retained "offline"으로 교체
```
→ 아무 때나 `room/presence/+`를 구독하면 retained로 전체 접속 현황을 즉시 받는다.

> **우리 프로젝트에서는?**
> - 참가자 Will → 사회자 앱이 "p03 이탈"을 인지 → p03이 발언권 보유 중이면 *revoke/timeout 처리* (자동 승계 없음).
> - **사회자 앱도 Will을 등록**해야 한다. 브로커는 사회자 Pi에 있으므로 "사회자 Pi 전체 다운"은 Will로 알 수 없다(브로커도 같이 죽음) — 이 경우는 참가자 측 연결 끊김으로만 감지된다. 반면 "브로커는 살아 있고 사회자 **앱 프로세스만** 죽은" 경우는 Will로 알 수 있다. 두 경우를 구분해 UX를 설계할 것.
> - Wi-Fi 순간 끊김에 의한 오탐을 줄이려면 5.0 Will Delay(예: 3–5s) + Session Expiry(> Will Delay) 조합을 고려.

---

## 6. Message Expiry Interval (5.0 §3.3.2.3.3)

- PUBLISH 속성. 값 = 메시지 수명(초). 서버는 구독자에게 전달 시작 전 만료되면 그 구독자 몫의 사본을 삭제해야 한다.
- 서버가 전달할 때는 **남은 시간(받은 값 − 서버 대기 시간)** 으로 줄여서 보낸다.
- 없으면 만료 없음. retained 메시지에도 적용된다(만료되면 retained도 사라짐).

> **우리 프로젝트에서는?** 재접속한 참가자가 30초 전 발화를 뒤늦게 TTS로 읽는 것은 혼란스럽다. 발화 메시지에 짧은 만료(예: 수 초~수십 초)를 거는 것이 자연스럽다. 단 MQTT 5.0 전용이므로 페이로드에 timestamp를 넣고 앱이 버리는 방식과 비교해 결정.

---

## 7. Shared Subscriptions (5.0 §4.8.2)

- 형식: `$share/{ShareName}/{TopicFilter}`. 같은 ShareName 그룹 중 **한 세션에게만** 메시지가 전달된다(로드밸런싱). 정의는 §1.2 용어 절에도 있음.
- 공유 구독에는 retained가 전달되지 않고(§3.8.4), No Local 설정은 프로토콜 오류(§3.8.3.1).
- 그룹 내 메시지 분배·순서 보장은 서버 구현에 따름 ❓ (스펙 본문 순서 관련 규정은 본 문서 작성 시 원문 확인 못함 — 필요 시 §4.8.2 직접 확인).

> **우리 프로젝트에서는?** 워커 여러 개가 작업을 나눠 받는 구조가 아니므로 **사용하지 않는다**. 면접용 개념으로만 알아 두자.

---

## 8. 메시지 순서 보장 (§4.6)

- 3.1.1 §4.6: 서버는 기본적으로 각 토픽을 **"Ordered Topic"** 으로 취급해야 하며 [MQTT-4.6.0-5], Ordered Topic에 대해서는 **같은 토픽·같은 QoS** 의 PUBLISH를 받은 순서대로 소비자에게 보내야 한다 [MQTT-4.6.0-6].
- 즉 **보장 범위는 "한 발행자 → 같은 토픽 → 같은 QoS"** 이다. 다음은 보장되지 않는다:
  - 서로 다른 토픽 간 순서 (예: `floor/grant` vs `utterance/...`)
  - 서로 다른 발행자 간의 "전역" 순서 (두 참가자가 동시에 request → 누가 먼저인지는 **브로커 도착 순서**일 뿐 실제 버튼 누른 순서가 아님)
  - QoS가 다른 메시지 간 순서
  - 재접속·세션 복구가 끼면 체감 순서가 꼬일 수 있음

> **우리 프로젝트에서는?** 발언권은 **사회자 앱(권한자)이 단일 직렬화 지점**이 되어 순서를 정한다. 사회자가 결정마다 `seq`(단조 증가)를 붙이면 참가자는 "내가 가진 seq보다 작은 이벤트는 무시"로 순서 문제를 대부분 해결할 수 있다. `floor-control.md` §6 참고. 한 종류의 상태 변경은 **같은 토픽·같은 QoS**로 보내는 것이 순서 보장 측면에서 유리하다.

---

## 9. 토픽 설계 Best Practice

스펙 규칙 (§4.7):
- 와일드카드 `+`(한 레벨), `#`(여러 레벨, 맨 끝)은 **Topic Filter에서만** 사용, Topic Name에는 금지 [MQTT-4.7.1-1].
- `$`로 시작하는 토픽은 `#`/`+`로 시작하는 필터에 매칭되지 않는다 [MQTT-4.7.2-1] → `#` 구독해도 `$SYS`는 안 보임.
- 대소문자 구분, 빈 레벨 허용(`a//b`), 선행 `/`는 빈 레벨을 하나 만든다.

실무 권장 (일반론 — 단일 표준은 없음):
1. **선행 `/` 쓰지 않기**: `/room/x` 대신 `room/x`.
2. **넓은 것 → 좁은 것** 순서: `{app}/{version}/{room}/{kind}/{deviceId}`.
3. **버전 레벨 포함**: 프로토콜 변경 시 공존 가능 (`…/v1/…`).
4. **명령(command)과 이벤트(event)와 상태(state)를 토픽으로 구분**: 상태만 retained.
5. **발신자 ID를 토픽에 넣을지, 페이로드에 넣을지**: 토픽에 넣으면 ACL·필터링이 쉽고, 페이로드에 넣으면 LoRa 등 비-MQTT 전송으로 옮기기 쉽다. 둘 다 넣는 것도 흔하다.
6. 토픽은 짧게, 그러나 의미 있게. (LoRa로 가면 토픽 문자열 자체가 비싸다 → 메시지 타입 코드로 대체할 수 있게 설계)

> **우리 프로젝트에서는?** 토픽 트리 예시는 의도적으로 생략한다(아키텍처 문서에서 확정). 다만 최소한 *발화 이벤트 / 발언권 명령(참가자→사회자) / 발언권 이벤트(사회자→전체) / 발언권 상태(retained) / presence(retained+Will)* 다섯 가지 범주가 필요해 보인다.

---

## 10. mosquitto 설정 노트 (mosquitto.conf(5))

```conf
# /etc/mosquitto/conf.d/orca.conf  (예시 — 값은 설계 시 결정)
per_listener_settings false        # 기본 false. true면 인증/ACL을 리스너별로

listener 1883 0.0.0.0              # 'listener <port> [bind address]'
# listener 1883 10.42.0.1          # AP 인터페이스에만 바인딩하는 선택지
allow_anonymous true               # ⚠ 리스너를 정의하면 기본 false가 된다

# listener 9001                     # 브라우저에서 MQTT 직접 쓰고 싶을 때만
# protocol websockets

persistence false                  # 기본 false (메모리만). true면 retained/세션을 디스크에
# persistence_location /var/lib/mosquitto/
# autosave_interval 1800           # 기본 1800s

max_inflight_messages 20           # 기본 20, 클라이언트별 전송 중 QoS1/2 최대
max_queued_messages 1000           # 기본 1000, 오프라인/inflight 초과분 큐
# persistent_client_expiration 1h  # 3.1.1 비표준: 끊긴 영속 세션 정리
# max_keepalive 10                 # 5.0 클라이언트에 Server Keep Alive 강제 (기본 0=무제한)
sys_interval 10                    # 기본 10s, $SYS 갱신 주기 (0=비활성)
```

핵심 포인트:
- **mosquitto 2.x는 리스너 없이 실행하면 localhost만 허용**, `allow_anonymous`는 기본 false(리스너 미정의 시만 true+로컬 전용). 1.6.x 이하와 동작이 다르다 (mosquitto.conf(5)). "다른 Pi에서 접속이 안 돼요"의 1순위 원인.
- **websockets 리스너**: `protocol websockets` 로 MQTT-over-WebSocket 제공. React가 브로커에 직접 붙는 구조를 원할 때만 필요. 우리 구조(React ↔ Python backend ↔ MQTT)에서는 필요 없음 → `websocket-local.md`.
- **persistence**: 꺼져 있으면 사회자 Pi 재부팅 시 retained·세션 소멸. 짧은 회의 단위 서비스라면 오히려 깨끗한 시작이 유리할 수 있음. (최신 mosquitto 문서는 내장 persistence 대신 플러그인 방식 권장 문구가 있음 — 버전 확인 필요)
- **$SYS 토픽** (mosquitto(8)), `sys_interval`마다 갱신:
  - `$SYS/broker/clients/connected` — 현재 연결된 클라이언트 수 (구 `…/active`는 deprecated)
  - `$SYS/broker/clients/disconnected` — 등록됐지만 끊긴 영속(clean session=false) 클라이언트 수
  - `$SYS/broker/clients/total`, `…/maximum`, `…/expired`
  - `$SYS/broker/connections/socket/count` — MQTT 연결 성공 여부 무관 소켓 수
  - ⚠ **수(count)만 주고 "누가" 연결됐는지는 안 준다** → 개별 presence는 Will 패턴으로.

> **우리 프로젝트에서는?** 사회자 UI의 "접속 인원" 표시는 `$SYS/broker/clients/connected`로 쉽게 만들 수 있지만, 사회자 앱 자신과 디버그용 클라이언트도 카운트된다는 점과 최대 10초 지연(sys_interval)을 감안할 것. 정확한 목록은 presence 토픽이 낫다.

---

## 11. paho-mqtt v2 (Python) API 차이

출처: 마이그레이션 가이드 https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html

- **`CallbackAPIVersion`이 첫 번째 인자**. `mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=..., protocol=mqtt.MQTTv5)`. VERSION1은 deprecated(2.x에서 동작은 함).
- 지원 Python 3.7–3.12 (마이그레이션 문서 기준). Python 2.x는 1.x에 머물러야 함.
- 콜백 시그니처 (VERSION2) — **MQTT 3.1.1이든 5.0이든 동일한 시그니처**가 장점:

```python
import paho.mqtt.client as mqtt

def on_connect(client, userdata, flags, reason_code, properties):
    # flags.session_present  (v1에선 flags["session present"])
    # reason_code: ReasonCode 객체. 실패 여부는 reason_code.is_failure
    if reason_code.is_failure:
        return
    client.subscribe("room/v1/#", qos=1)

def on_disconnect(client, userdata, flags, reason_code, properties): ...
def on_subscribe(client, userdata, mid, reason_codes, properties): ...   # granted_qos → reason_codes 리스트 (>=128 실패)
def on_publish(client, userdata, mid, reason_code, properties): ...
def on_message(client, userdata, msg): ...                              # 변경 없음

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="p03", protocol=mqtt.MQTTv5)
c.will_set("room/v1/presence/p03", b"offline", qos=1, retain=True)       # connect() 전에 호출
c.reconnect_delay_set(min_delay=1, max_delay=8)                          # 기본 1~120s 지수 증가
c.connect("10.42.0.1", 1883, keepalive=6)                               # keepalive 기본 60
c.loop_start()                                                           # 백그라운드 스레드
```

- 기타 변경: `ReasonCodes`→`ReasonCode`, `msg.dup`가 bool, `loop()`의 `max_packets` 제거, `message_retry_set()` 제거(→ 위 §1의 "타이머 재전송 없음"과 일치), `publish()`는 `MQTTMessageInfo` 반환 (`wait_for_publish()` 가능), `max_inflight_messages_set()` 기본 20.
- `connect(clean_start=MQTT_CLEAN_START_FIRST_ONLY)` 기본 (5.0 전용 인자).
- 자동 재접속: `loop_forever()`/`loop_start()`가 `reconnect_on_failure=True`일 때 수행. `loop_forever(retry_first_connection=False)`가 기본이라 **첫 연결 실패는 예외**로 나옴 → 부팅 직후 AP·브로커가 아직 안 떴을 때 대비 필요.
- **asyncio 주의**: paho 콜백은 paho 네트워크 스레드에서 호출된다. FastAPI/asyncio 백엔드에 이벤트를 넘길 때는 `loop.call_soon_threadsafe(...)` 또는 `asyncio.run_coroutine_threadsafe(...)`를 써야 한다 (`websocket-local.md` §3). 대안으로 asyncio 네이티브 래퍼(aiomqtt)도 있다.

> **우리 프로젝트에서는?** 팀 전원이 같은 콜백 버전을 쓰도록 **VERSION2 + MQTTv5**로 통일하고, 인터넷 예제 코드(대부분 1.x 시그니처) 복붙 시 `TypeError: on_connect() takes 4 positional arguments` 류 오류가 난다는 것을 공유하자.

---

## 12. 요약 카드 (면접용 30초 답변)

- "QoS는 클라이언트–브로커 구간 보장이고, 재전송은 재접속 시 세션 기반이라, 앱 레벨 처리 보장을 위해 메시지 ID로 멱등 처리를 따로 했습니다."
- "서버는 Keep Alive의 1.5배 무수신 시 연결을 끊으므로 감지 시간은 0.5K~1.5K입니다. 멘토 기준 10초 내외를 맞추려고 K=…로 정하고 실측으로 검증했습니다."
- "Will + retained로 presence를 구현했고, MQTT5 Will Delay로 순간 끊김 오탐을 줄였습니다."
- "MQTT 순서 보장은 같은 토픽·같은 QoS·같은 발행자 범위라서, 발언권 순서는 사회자가 seq를 붙여 직렬화했습니다."

---

## 설계 시 결정해야 할 질문
1. MQTT 3.1.1과 5.0 중 무엇으로 고정할 것인가? 5.0 전용 기능(No Local, Will Delay, Message Expiry)에 프로토콜 의미를 의존시킬 것인가, 페이로드에 중복 표현할 것인가?
2. 메시지 종류별 QoS(발화 / 발언권 명령 / 발언권 이벤트 / 상태 / presence)는?
3. Keep Alive 값과 앱 레벨 heartbeat 사용 여부 — "≈10초+, 3회 재시도"를 어떤 구조로 구현할 것인가? (실측 후 확정)
4. client_id 규칙(고정 ID, 기기 시리얼?), Clean Start/Session Expiry 값은?
5. 어떤 토픽을 retained로 둘 것인가? 사회자 앱 재시작 시 retained 정리/재발행 절차는?
6. Will Delay를 쓸 경우 몇 초? (Session Expiry와 함께)
7. 발화 메시지의 만료(Message Expiry 또는 timestamp 기반 폐기) 기준 시간은?
8. mosquitto: 인증(익명 허용?), 바인딩 인터페이스, persistence on/off, `$SYS` 사용 여부.
9. 사회자 Pi 전체 다운(브로커 포함)과 사회자 앱만 다운을 UI에서 어떻게 구분해 보여 줄 것인가?
