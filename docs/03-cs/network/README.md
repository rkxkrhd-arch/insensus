# 네트워크 트랙 학습 로드맵

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 프로젝트: 오프라인 한↔영 통역 무전기(사회자 Pi 1대 + 참가자 Pi 최대 ~10대, Pi 5 내장 Wi-Fi, MQTT 텍스트 전송)
> 마감: 2026-11 말 (6주)

이 폴더는 "MQTT를 써 본 사람"이 **왜 그렇게 동작하는지**를 설명할 수 있는 수준까지 가는 것을 목표로 한다.
최종 프로토콜 명세(토픽·페이로드 스키마·상태머신 확정)는 `docs/04-architecture/` 의 별도 문서에서 다룬다. 여기서는 **판단 근거가 되는 CS 지식**과 **설계 시 결정해야 할 질문**만 정리한다.

---

## 1. 전체 그림

```
                 (Wi-Fi SoftAP, 2.4 or 5 GHz, 반경 ~10 m)
 ┌───────────────────────────────┐
 │ 사회자 Pi 5                    │        ┌──────────────────────┐
 │  - AP (NM hotspot 또는 hostapd)│◀──────▶│ 참가자 Pi 5  (STA) ×N │
 │  - DHCP (dnsmasq)              │  TCP   │  - MQTT client        │
 │  - mosquitto broker :1883      │  1883  │  - ASR/번역/TTS 로컬  │
 │  - MQTT client (사회자 앱)      │        │  - Python backend     │
 │  - Python backend ◀─WS─▶ React │        │      ◀─HTTP/WS─▶ React│
 └───────────────────────────────┘        └──────────────────────┘
   계층:  802.11(L1/L2) → IPv4+DHCP(L3) → TCP(L4) → MQTT(L7) → 우리 앱 프로토콜(발화·발언권)
```

- 링크 계층: [wifi-softap.md](./wifi-softap.md)
- 메시지 계층: [mqtt-deep-dive.md](./mqtt-deep-dive.md)
- 애플리케이션 프로토콜(발언권): [floor-control.md](./floor-control.md)
- 확장(LoRa)과 전송 추상화: [transport-abstraction-lora.md](./transport-abstraction-lora.md)
- 디바이스 내부 UI 연결: [websocket-local.md](./websocket-local.md)

---

## 2. 학습 순서와 시간 예산 (총 ~22–26시간)

| 순서 | 문서 | 예상 시간 | 언제까지 (권장) | 왜 이 순서인가 |
|---|---|---|---|---|
| 1 | `mqtt-deep-dive.md` | 6–7h | 1주차 | 이미 써 봤으므로 "스펙 수준"으로 끌어올리는 것이 가장 빠른 성과. Keep Alive/Will/QoS가 이후 모든 설계의 전제 |
| 2 | `wifi-softap.md` | 5–6h | 1주차 | AP 클라이언트 한계·RSSI 측정 방법이 요구사항(10대, 범위 이탈 경고)의 실현 가능성을 좌우. **실기 검증을 1주차에 시작해야 함** |
| 3 | `floor-control.md` | 5–6h | 2주차 초 | MQTT 지식 위에서 경쟁 조건·멱등성을 다룸. 아키텍처 문서 작성 직전에 읽기 |
| 4 | `websocket-local.md` | 1.5h | 2주차 | 프론트 담당과 인터페이스 합의용. 짧음 |
| 5 | `transport-abstraction-lora.md` | 2h | 2주차 | 인터페이스를 처음부터 추상화해 두기 위한 근거. LoRa 구현은 선택 |
| 6 | 실습 (아래 체크리스트) | 4h+ | 1–2주차 병행 | 문서만 읽으면 숫자가 안 남는다 |

### 병행 실습 체크리스트
- [ ] Pi 5 한 대로 `nmcli device wifi hotspot` 띄우고 노트북·폰·다른 Pi 접속 → `iw dev wlan0 station dump`로 각 STA의 signal 확인
- [ ] mosquitto 설치, `mosquitto_sub -v -t '$SYS/broker/clients/#'`로 접속 수 관찰
- [ ] 참가자 Pi의 Wi-Fi를 갑자기 끄고(`nmcli radio wifi off`) Will 메시지가 **몇 초 후** 도착하는지 스톱워치로 측정 (keepalive 값 바꿔 가며)
- [ ] 같은 실험을 "전원 뽑기", "10 m 밖으로 걸어가기"로 반복 → 실측 표 작성 (발표 자료로 그대로 사용 가능)
- [ ] 동시 접속 클라이언트 수 늘려 보기 (Pi 여러 대 또는 노트북에서 가상 클라이언트는 **Wi-Fi STA 수가 아니므로 주의**)

---

## 3. 면접·발표에서 설명할 수 있어야 하는 것

**MQTT**
1. QoS 0/1/2가 각각 "무엇을" 보장하는지, 그리고 **end-to-end(발행자→구독자) 보장이 아니라 hop-by-hop(클라이언트↔브로커)** 이라는 점
2. Keep Alive 1.5배 규칙과 그로부터 계산한 "끊김 감지 최대 시간"
3. Last Will이 언제 발행되고 언제 발행되지 않는지 (정상 DISCONNECT vs 비정상 종료), retained Will로 presence 구현하는 패턴
4. retained 메시지·persistent session을 상태 동기화에 쓰는 법과 함정(유령 상태)
5. 3.1.1 대비 5.0에서 추가된 것 중 우리에게 의미 있는 것 (Session Expiry, Will Delay, Message Expiry, No Local, reason code)

**Wi-Fi / IP**
6. AP/STA, 비콘, 연결(association) 과정, DHCP DORA
7. Pi 5 내장 Wi-Fi(CYW43455)로 AP를 하면 클라이언트 수가 제한적인 이유(모바일급 칩, 펌웨어 메모리)와 우리가 어떻게 검증했는지
8. Wi-Fi 브로드캐스트/멀티캐스트가 왜 신뢰성이 낮은지 → 왜 UDP 브로드캐스트 대신 TCP 위 MQTT인지
9. RSSI 기반 범위 이탈 경고의 한계(노이즈, 히스테리시스 필요)

**분산 시스템**
10. 중앙집중형 floor control(BFCP 모델)과 우리 설계 매핑, 사회자 = floor chair + floor control server
11. at-least-once + 멱등 처리(메시지 ID dedup)로 사실상 exactly-once 효과 내기
12. 장애 감지는 "정확성 vs 속도"의 트레이드오프, 멘토가 "느려도 OK"라 한 이유
13. 자동 승계를 하지 않는 이유 (split-brain 위험, 단일 권한자 원칙)

**확장성**
14. 전송 계층 추상화와 LoRa로 바꿀 때 무엇이 깨지는가 (페이로드 크기, airtime, 브로커 부재)

---

## 4. 우리 설계에 직접 영향을 주는 핵심 수치 (요약)

| 항목 | 값 | 출처/상태 |
|---|---|---|
| MQTT 서버 측 끊김 판정 | 마지막 패킷 이후 Keep Alive × **1.5** 이내 무수신 | OASIS MQTT 3.1.1 §3.1.2.10, 5.0 §3.1.2.10 |
| Pi 4/5 내장 Wi-Fi(43455) AP 클라이언트 수 | **공식 수치 없음.** 메인테이너 코멘트에서 "14", minimal 펌웨어 "최대 19", 사용자 보고 5–7대에서 문제 사례도 있음 | raspberrypi/linux#3010 — ❓ Pi 5 공식 확인불가 → **실측 필수** |
| Pi 5 무선 | Dual-band 802.11ac, BT 5.0 | raspberrypi.com 제품 페이지 |
| Bookworm 네트워크 기본 | NetworkManager (dhcpcd 대체) | Raspberry Pi Bookworm 발표 |
| NM shared 모드 | 인터페이스에 10.42.x.1/24 할당, DHCP+DNS forwarder 기동, 기본 리스 3600s | NetworkManager nmcli settings 문서 |
| mosquitto `max_inflight_messages` | 기본 20 | mosquitto.conf(5) |
| mosquitto `$SYS` 갱신 주기 | `sys_interval` 기본 10s | mosquitto.conf(5) |
| hostapd `ap_max_inactivity` | 기본 300s (5분) — Wi-Fi 연결 유지만으로는 이탈을 빨리 알 수 없음 | hostapd 패치 메일링 |
| LoRa 50B 전송 airtime | SF7/125kHz ≈ 98ms, SF12/125kHz ≈ 2.3s (계산값) | Semtech SX1276 공식 기반 계산 |

---

## 5. 다른 트랙과의 접점

- **오디오/AI 트랙**: ASR 결과(부분/최종) 중 무엇을 언제 publish할지 → 메시지 크기·빈도 결정
- **시스템 트랙**: systemd 서비스 순서(AP 뜬 뒤 broker, broker 뜬 뒤 앱), 부팅 시간
- **프론트 트랙**: WebSocket 이벤트 스키마, 재연결 UX, "범위 이탈" 경고 표시

---

## 설계 시 결정해야 할 질문
1. 네트워크 트랙 산출물의 마감: 아키텍처 문서의 "통신 프로토콜" 절은 몇 주차까지 확정할 것인가?
2. 1주차 실측(클라이언트 수, Will 도착 시간, RSSI-거리 관계)을 누가, 몇 대의 Pi로 할 것인가? Pi가 10대 미만이면 어떻게 대체 측정할 것인가?
3. 시연 환경(강의실·발표장)에 다른 Wi-Fi가 많을 때를 대비해 2.4 GHz/5 GHz 중 무엇을 기본으로 할 것인가?
4. 프로토콜 버전 필드를 처음부터 넣을 것인가(LoRa 확장·호환성)?
5. 측정 결과를 발표 자료에 넣을 지표는 무엇인가 (끊김 감지 시간, 발언권 전환 지연, 텍스트 전달 지연)?
