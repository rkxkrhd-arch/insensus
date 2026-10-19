# 전송 계층 추상화와 LoRa 확장 (선택 과제)

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 1차/주요 출처
> - Semtech SX1276/77/78/79 데이터시트 (Time-on-air 공식, "LoRa Modem" 장) — 공식 PDF는 semtech.com에서 제공
> - The Things Network, Regional Parameters (KR920 포함): https://www.thethingsnetwork.org/docs/lorawan/regional-parameters/other/
> - LoRa Alliance RP002 Regional Parameters (KR920-923 표의 원문) — ❓ 본 문서 작성 시 원문 표 미확인
> - Meshtastic Radio Settings: https://meshtastic.org/docs/overview/radio-settings/
>
> 이 문서는 **"지금은 Wi-Fi/MQTT로 만들되, 나중에 LoRa로 바꿀 수 있게"** 하기 위한 최소 지식이다. 짧게 유지한다.

---

## 1. 왜 전송을 추상화하는가

- 요구사항에 "향후 LoRa로 교체" 확장이 있다. Wi-Fi(수십 Mbps, TCP, 브로커 있음)와 LoRa(수백 bps~수 kbps, 브로커 없음, 패킷 수백 바이트 이하)는 **성격이 완전히 다르다**.
- 앱 로직(발언권 상태머신, 발화 처리)이 `paho.publish("room/v1/...")` 를 직접 부르면, 교체 시 모든 곳을 고쳐야 한다.
- 또한 추상화는 **테스트**에도 이득이다: 인메모리 가짜 전송(`LoopbackTransport`)으로 네트워크 없이 floor control 경쟁 조건을 단위 테스트할 수 있다.

```
 ┌───────────────────────────────────────────┐
 │ App: FloorController, UtteranceService     │  ← 전송을 모름. "메시지 타입 + 페이로드"만 앎
 ├───────────────────────────────────────────┤
 │ Protocol: encode/decode, msg_id, seq, dedup │  ← 메시지 스키마, 버전, 멱등 처리
 ├───────────────────────────────────────────┤
 │ Transport (interface)                      │
 │   ├ MqttTransport   (Wi-Fi, 지금)           │
 │   ├ LoRaTransport   (SX126x/127x, 나중)      │
 │   └ LoopbackTransport (테스트)               │
 └───────────────────────────────────────────┘
```

### 1.1 인터페이스 스케치 (Python 의사코드, 확정안 아님)

```python
from typing import Protocol, Callable, Awaitable
from dataclasses import dataclass
from enum import Enum

class Channel(Enum):          # MQTT 토픽 "범주"를 추상화 (토픽 문자열은 MqttTransport 안에서만)
    UTTERANCE = 1
    FLOOR_CMD = 2             # participant -> moderator
    FLOOR_STATE = 3           # moderator -> all (상태 스냅샷)
    PRESENCE = 4

@dataclass(frozen=True)
class Envelope:
    channel: Channel
    sender_id: str
    msg_id: int               # 발신자별 단조 증가 카운터 등
    payload: bytes            # 이미 직렬화된 바이트 (JSON이든 CBOR든 상위 계층 책임)
    target: str | None = None # None = broadcast

@dataclass(frozen=True)
class LinkInfo:
    connected: bool
    rssi_dbm: float | None    # Wi-Fi: iw link / LoRa: 패킷 RSSI
    mtu: int                  # 한 번에 보낼 수 있는 최대 payload (Wi-Fi≫, LoRa≈200)

class Transport(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def send(self, env: Envelope, *, reliable: bool, retain_as_state: bool = False) -> None: ...
    def on_receive(self, cb: Callable[[Envelope], Awaitable[None]]) -> None: ...
    def on_link_change(self, cb: Callable[[LinkInfo], Awaitable[None]]) -> None: ...
    def link_info(self) -> LinkInfo: ...
```

설계 포인트:
- **`reliable`, `retain_as_state` 같은 "의도"** 를 노출하고, MQTT에선 QoS/retain으로, LoRa에선 ack+재전송/주기적 상태 재방송으로 각각 구현.
- **`mtu`를 노출**해 상위 계층이 긴 발화를 분할하거나 거부할 수 있게.
- presence/끊김 감지를 MQTT Will에만 의존하지 말고, **`on_link_change` + 앱 heartbeat** 로 일반화(LoRa엔 Will이 없다).
- self-filtering은 `sender_id`로 상위 계층에서도 수행(MQTT5 No Local은 보너스).

---

## 2. LoRa 기초

LoRa = Semtech의 CSS(Chirp Spread Spectrum) 변조 **물리 계층**. LoRaWAN은 그 위의 MAC/네트워크 규격(게이트웨이·네트워크 서버 필요)이며 우리 용도(로컬 P2P/스타)에는 보통 **raw LoRa P2P**를 쓴다.

| 파라미터 | 값 범위 | 영향 |
|---|---|---|
| **BW** (Bandwidth) | 125 / 250 / 500 kHz (일반) | 넓을수록 빠르고 감도↓ |
| **SF** (Spreading Factor) | 7–12 | SF 1 증가 ≈ 심볼 시간 2배 → airtime 약 2배, 도달거리·감도↑ |
| **CR** (Coding Rate) | 4/5 – 4/8 | 오류정정 증가 시 airtime↑ |
| 심볼 시간 | `T_sym = 2^SF / BW` | SF12/125k = 32.8 ms |
| PHY 최대 payload | 255 bytes (SX127x FIFO/길이 필드 8bit) | 실제 앱 payload는 헤더 제외 더 작음 |

### 2.1 Time-on-Air (airtime)
SX1276 데이터시트 공식:
```
T_preamble = (n_preamble + 4.25) · T_sym
n_payload  = 8 + max( ceil( (8PL − 4SF + 28 + 16·CRC − 20·IH) / (4·(SF − 2·DE)) ) · (CR + 4), 0 )
T_packet   = T_preamble + n_payload · T_sym
  (PL=payload bytes, CRC=1, IH=0(explicit header), DE=1 if T_sym > 16ms, CR=1(4/5), preamble 8)
```
계산값 (위 공식, preamble 8, CR 4/5, CRC on, explicit header):

| 설정 | 20 B | 50 B | 100 B | 200 B |
|---|---|---|---|---|
| SF7 / 125 kHz | 57 ms | 98 ms | 174 ms | 318 ms |
| SF9 / 125 kHz | 185 ms | 329 ms | 554 ms | 1.0 s |
| SF11 / 250 kHz (≈Meshtastic LongFast) | 330 ms | 576 ms | 944 ms | 1.68 s |
| SF12 / 125 kHz | 1.32 s | 2.30 s | 3.94 s | 7.22 s |

### 2.2 규제: duty cycle / LBT
- EU868은 서브밴드별 duty cycle(대부분 1%, 일부 10%) 제한이 대표적 (Meshtastic 문서: 869.40–869.65 MHz는 10%).
- **한국 KR920-923**: TTN 지역 파라미터 표 기준 **duty cycle 대신 LBT(Listen Before Talk)**, 최대 EIRP +14 dBm, dwell time 제한 없음으로 정리되어 있다 (https://www.thethingsnetwork.org/docs/lorawan/regional-parameters/other/). 국내 전파법 고시 원문 확인은 ❓ (실제 하드웨어 사용 시 반드시 확인).
- 공유 채널이므로 **동시 송신 = 충돌**. Wi-Fi처럼 AP가 조율해 주지 않는다 → 여러 참가자가 동시에 request를 보내면 서로 깨질 수 있음.

### 2.3 우리 메시지에 주는 함의
- 한글은 UTF-8에서 **글자당 3바이트**. "안녕하세요, 오늘 회의를 시작하겠습니다." ≈ 20자 → 약 55바이트. JSON 래핑(`{"type":"utt","sender":"p03","msg_id":123,"text":"…"}`)을 하면 +50바이트 이상.
- SF9/125k에서 100B ≈ 0.55s. 참가자 10명 상태 브로드캐스트 + 발화 + ack가 겹치면 **채널이 쉽게 포화**된다.
- 따라서 LoRa 고려 시:
  1. **바이너리 직렬화**(CBOR, MessagePack, protobuf) + 짧은 필드 코드. 토픽 문자열 대신 1바이트 메시지 타입.
  2. 짧은 텍스트에 범용 압축(zlib 등)은 헤더 오버헤드로 이득이 작음. 문자열 특화 압축(예: Meshtastic이 사용하는 Unishox 계열)은 선택지 ❓(효과는 실험 필요).
  3. 긴 발화는 **분할(fragment) 또는 최대 길이 제한** 필요 (BFCP RFC 8855도 UDP용 단편화를 도입).
  4. 상태 스냅샷은 **변경 시 + 저주기 재방송**(retained 대체).
  5. 기기 ID는 문자열 대신 1바이트 번호(최대 ~10대).
  6. ack/재전송은 꼭 필요한 메시지(floor 명령)에만.

---

## 3. 참고 구현: Meshtastic (짧게)
- 오픈소스 LoRa 메시 텍스트 메신저. ESP32/nRF52 + SX126x/127x 보드에서 동작, 스마트폰/Python API 연동. https://meshtastic.org
- **모뎀 프리셋** (공식 Radio Settings 문서): 예) Short Fast = SF7/250 kHz/4/5 (10.94 kbps), Medium Fast = SF9/250 kHz (3.52 kbps), **Long Fast = SF11/250 kHz/4/5 (1.07 kbps)**, Long Moderate = SF11/125 kHz/4/8 (0.34 kbps). 문서 스스로 "헤더·홉·재전송 미포함 이론치"라고 명시.
- 앱 payload 한도: LoRa 패킷 최대 256바이트, 헤더 16바이트, 프로토버프 Data payload **약 233바이트**(`DATA_PAYLOAD_LEN`)라는 커뮤니티/소스 인용이 있음. 문서마다 233/237/240이 혼재 ❓ → "**~200바이트대**"로 기억하면 충분.
- 배울 점: 메시지 타입별 portnum, 패킷 ID 기반 중복 제거, hop limit 기반 flooding 메시, 제한된 airtime에 맞춘 프리셋 선택.
- 우리에게 직접 쓸 수 있는가? Pi + LoRa HAT/USB 모듈 + Meshtastic(Linux native 지원 여부·버전 ❓) 조합이 가능하다는 보고가 있으나, **프로젝트 범위상 "참고 설계"로만** 다루는 것이 적절.

---

## 설계 시 결정해야 할 질문
1. Transport 인터페이스를 1주차에 확정할 것인가? (MQTT만 구현하더라도 인터페이스 경계는 처음부터)
2. 페이로드 직렬화: JSON(디버깅 쉬움) vs CBOR/MessagePack(LoRa 대비)? 처음엔 JSON + 스키마 버전, 나중에 교체?
3. 발화 텍스트 최대 길이(바이트) 상한을 프로토콜에 명시할 것인가?
4. 기기 ID를 문자열로 할지, 소수 정수(0–15)로 할지?
5. MQTT 5.0 전용 기능(No Local, Will, Message Expiry)을 Transport 내부 최적화로 숨기고, 의미는 Protocol 계층에서 보장할 것인가?
6. LoRa 확장을 데모할 계획이 실제로 있는가? 있다면 하드웨어(모듈) 확보와 국내 규제 확인 담당은?
