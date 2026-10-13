# Floor Control — 발언권 제어의 이론과 우리 설계의 연결

> 작성일: 2026-10-12 · 대상 트랙: 네트워크·프로토콜
> 1차 출처
> - RFC 8855 The Binary Floor Control Protocol (BFCP), 2021-01 (RFC 4582를 obsolete): https://www.rfc-editor.org/rfc/rfc8855.html
> - RFC 4582 BFCP (2006-11, 원판): https://www.rfc-editor.org/rfc/rfc4582.html
> - RFC 4376 Requirements for Floor Control Protocols: https://www.rfc-editor.org/rfc/rfc4376.html
> - L. Lamport, "Time, Clocks, and the Ordering of Events in a Distributed System", CACM 21(7), 1978
> - N. Hayashibara et al., "The φ Accrual Failure Detector", IEEE SRDS 2004
> - T. D. Chandra, S. Toueg, "Unreliable Failure Detectors for Reliable Distributed Systems", JACM 43(2), 1996
>
> 이 문서는 **개념과 판단 기준**을 다룬다. 최종 상태머신·메시지 스키마는 아키텍처 문서에서 확정한다.

---

## 1. 문제 정의

"한 번에 한 명만 말한다"는 **상호 배제(mutual exclusion)** 문제다. 우리 요구사항을 정리하면:

| 요구 | 해석 |
|---|---|
| 동시 발언자 1명 | 공유 자원 "floor" 1개, 상호 배제 |
| 사회자 우선, 사회자가 권한자 | **중앙집중형**: 사회자 = 결정권자 |
| request / cancel / grant / revoke / release / timeout | 요청 수명주기 상태 전이 |
| 빈 floor 자동 부여 금지 | 요청이 와도 **사회자의 명시적 grant** 없이는 발언 불가 (자동 승인 없음) |
| 무입력 10초 = timeout | 발언자 측 혹은 사회자 측 타이머로 floor 회수 |
| 사회자 수동 이양만, 자동 승계 없음 | 사회자 부재 시 floor 결정 주체가 사라짐 → 의도적으로 "멈춤"을 택함 |

분산 상호 배제 알고리즘(토큰 링, Ricart–Agrawala 등)은 **권한자가 없는** 환경을 위한 것이다. 우리는 권한자(사회자)가 명시적으로 있으므로 **중앙 서버형**이 가장 단순하고 정확하다. 비용은 "사회자가 단일 장애점(SPOF)"이라는 것인데, 멘토 지침(수동 이양만)이 이를 받아들인 것이다(§8).

---

## 2. 중앙집중형 floor server / token 모델

```
         ┌──────────────── Floor Control Server (상태의 유일한 원본) ───────────────┐
 P1 ──req──▶│  queue: [P3, P1]     holder: P2     seq: 41                          │
 P2 ◀─grant─│  정책: 사회자(Chair)가 승인해야 grant                                  │──event──▶ 모두
 P3 ──req──▶│                                                                       │
         └──────────────────────────────────────────────────────────────────────┘
                            ▲ ChairAction(accept/deny/revoke)
                         Chair(사회자)
```
- **token 관점**: floor = 토큰 1개. 서버가 토큰을 들고 있다가 한 명에게 빌려주고(grant) 돌려받는다(release/revoke/timeout).
- 핵심 불변식(invariant): **어느 시점에도 holder는 최대 1명**. 모든 상태 변경은 서버에서 **직렬화**된다(한 스레드/한 큐에서 처리).
- 클라이언트(참가자)의 화면 상태는 서버 상태의 **사본(cache)** 일 뿐이며, 의심스러우면 서버 스냅샷으로 덮어쓴다.

---

## 3. IETF BFCP (RFC 4582 → RFC 8855)

BFCP는 화상회의에서 "누가 발언/화면공유 권한을 갖는가"를 다루는 표준이다. RFC 8855(2021)가 RFC 4582(2006)를 대체했고, 주된 변화는 **UDP 같은 비신뢰 전송 지원**(재전송 타이머, 단편화, Hello/HelloAck, 각종 Ack 메시지)이다 (RFC 8855 §5.1, §6, §8.3).

### 3.1 용어 (RFC 8855 §2)
| BFCP 용어 | 정의(요약) | 우리 설계 매핑 |
|---|---|---|
| **Floor** | 공유 자원에 접근할 일시적 권한 | "말할 권리" (마이크 열림) |
| **Floor Control Server** | floor 상태(누가 가졌는지, chair가 누구인지 등)를 유지하는 논리적 개체 | 사회자 Pi의 **사회자 앱 로직** (브로커가 아님! 브로커는 단순 중계) |
| **Floor Chair** | floor를 grant/deny/revoke하는 논리적 개체 | 사회자(사람 + UI) |
| **Floor Participant** | floor를 요청하는 개체 | 참가자 기기 (사회자 자신도 participant가 될 수 있음) |
| **Floor Request ID** | 서버가 요청마다 부여하는 ID (§4.1) | 요청 식별자 → 멱등성·취소 대상 지정에 사용 |
| **Beneficiary** | 제3자를 위해 요청 (BENEFICIARY-ID) | 사회자가 특정 참가자에게 발언권을 "지명"하는 경우와 유사 |
| **Priority** | 요청 우선순위 (PRIORITY 속성) | 사회자 우선권 |

### 3.2 Request Status (RFC 8855 §5.2.5 REQUEST-STATUS)
| 값 | 상태 | 의미 | 우리 이벤트 |
|---|---|---|---|
| 1 | **Pending** | 서버가 chair의 결정을 기다리는 중 | request 접수 |
| 2 | **Accepted** | chair가 수락, 대기열에 있음 (Queue Position 제공 가능) | (선택) 대기열 진입 |
| 3 | **Granted** | floor 획득 | grant |
| 4 | **Denied** | 거절 | (선택) deny |
| 5 | **Cancelled** | 획득 전 참가자가 철회 | cancel |
| 6 | **Released** | 획득 후 참가자가 반납 | release |
| 7 | **Revoked** | 서버/chair가 회수 | revoke, timeout(사유 코드로 구분) |

- **Queue Position**(8bit): Accepted 상태일 때만 의미, 그 외에는 0 (§5.2.5).
- 주요 프리미티브 (§5.1 Table 1): `FloorRequest`(P→S), `FloorRelease`(P→S, **획득 전 취소에도 사용**), `FloorRequestStatus`(S→P), `ChairAction`(Chair→S), `Hello/HelloAck`(생존 확인·기능 협상), `FloorStatus`(상태 통지).
- 서버는 ChairAction을 그대로 따르지 않을 수도 있다 (§4.2) — 즉 **최종 결정은 서버 로직**. 우리 경우 서버와 chair가 같은 기기라 단순해진다.
- UDP 모드에서는 요청마다 트랜잭션을 만들고 ack를 기대하며, 서버발 통지에도 ack(`FloorStatusAck`, `FloorRequestStatusAck`)가 있고, **피어당 미완료 요청 트랜잭션은 1개**로 제한된다 (§6.2). → "비신뢰 링크 위의 floor control" 설계 참고점 (LoRa 확장 시 유용).

### 3.3 BFCP에서 가져올 아이디어
1. **요청 단위 ID**(Floor Request ID)로 상태를 추적 → "어떤 요청을 취소/거절하는지" 모호성 제거.
2. **상태를 이벤트가 아닌 '요청 상태' 통지로 전달** (FloorRequestStatus에 현재 상태를 통째로 실음) → 중복 수신에 강함(멱등).
3. **Cancel과 Release를 같은 프리미티브로**: "내가 낸 요청을 끝낸다"는 의미로 통일, 서버가 현재 상태에 따라 Cancelled/Released로 해석. → 경쟁 조건(§5.2)을 줄인다.
4. Chair와 Server 역할을 **논리적으로 분리**해 두면, 나중에 사회자 UI와 결정 로직을 테스트하기 쉽다.

---

## 4. 상태머신으로 생각하기

### 4.1 요청(request) 단위 상태 — BFCP를 단순화한 예시
```mermaid
stateDiagram-v2
    [*] --> Pending: request
    Pending --> Granted: chair grant (floor 비어 있음)
    Pending --> Cancelled: participant cancel
    Pending --> Denied: chair deny / 참가자 이탈
    Granted --> Released: participant release
    Granted --> Revoked: chair revoke / 무입력 timeout / 참가자 이탈
    Cancelled --> [*]
    Denied --> [*]
    Released --> [*]
    Revoked --> [*]
```
### 4.2 floor(전역) 단위 상태
```
 IDLE ──grant(X)──▶ HELD(X) ──release/revoke/timeout──▶ IDLE
   ▲                                                     │
   └──────────── 자동으로 다음 사람에게 넘기지 않음 ──────┘   (요구: 빈 floor 자동 부여 금지)
```
### 4.3 상태머신 설계 체크리스트
- 모든 (상태, 이벤트) 쌍에 대해 동작이 정의되어 있는가? 특히 **"그 상태에서 오면 안 되는 이벤트"** 를 무시할지/에러 응답할지.
- 종료 상태(Cancelled/Denied/Released/Revoked)에서 같은 요청 ID로 이벤트가 또 오면? → **무시(멱등)**.
- 타이머(10초 무입력)는 누가 소유하는가? 서버? 발언자 기기? 둘 다? (§7)
- 서버 재시작 시 상태는? (휘발이 기본이면 모두 IDLE로 시작 + 참가자들에게 리셋 통지)

---

## 5. 경쟁 조건(race)과 처리 원칙

### 5.1 두 참가자가 동시에 request
- MQTT는 서로 다른 발행자 간 전역 순서를 보장하지 않는다(`mqtt-deep-dive.md` §8). 서버가 **받은 순서**가 곧 공식 순서다. "실제로 누가 먼저 눌렀나"는 각 기기의 시계가 동기화되어 있지 않으므로(오프라인, NTP 없음) 판별 불가능하며, 판별할 필요도 없다.
- 어차피 **사회자 승인 필요**이므로 둘 다 Pending으로 두고 사회자 UI에 순서대로 보여 주면 된다.

### 5.2 cancel과 grant가 엇갈림
```
P3: cancel ───────────────▶ (전송 중)
S : ◀── chair grant P3 ──  holder=P3, "grant P3" 발행
S : cancel 도착 → 이미 Granted 상태
```
- 해결 원칙: 서버는 **현재 상태 기준으로 해석**한다. 이미 Granted이면 cancel을 release로 처리(BFCP의 FloorRelease 통합 아이디어)하거나, 무시하고 참가자가 release를 따로 보내게 한다. 어느 쪽이든 **명시적 규칙**이 있어야 한다.

### 5.3 요청자가 끊긴 상태에서 grant
- 참가자가 범위를 벗어났지만 서버는 아직 감지 못한 상태(keepalive 1.5K 이전)에서 사회자가 grant → 아무도 말하지 않는 floor 점유.
- 완화책: ① grant 직후 **발언자 측 ack(혹은 마이크 열림 신호)** 를 일정 시간 내 기대하고 없으면 revoke, ② 무입력 10초 timeout이 결국 회수, ③ 사회자 UI에 해당 참가자의 presence/RSSI 경고를 함께 보여 주어 grant 전에 판단.

### 5.4 발언자 끊김
- Will/heartbeat 만료로 이탈 확정 → 서버가 Revoked(사유: disconnected) 처리 → floor IDLE. 다음 발언자는 **자동 지정하지 않음**.
- 끊겼던 발언자가 재접속해서 "나 아직 말하는 중"이라고 착각하지 않도록, 재접속 시 **retained 상태 스냅샷**을 받아 자신의 로컬 상태를 덮어써야 한다.

### 5.5 사회자 끊김
- **사회자 Pi 전체 다운** = AP·브로커·서버 모두 소멸 → 참가자 모두 연결 끊김. 복구 방법은 사회자 Pi 재기동뿐. 참가자 UI는 "사회자 연결 끊김 — 대기" 표시.
- **사회자 앱만 다운** (브로커 생존) = 결정 주체 부재. 사회자 앱 Will로 참가자들이 인지 가능 → floor 상태는? 선택지: (a) 현재 발언자는 계속 말하게 둠(timeout까지), (b) 즉시 모두 정지. 자동 승계는 없음.
- 사회자 앱 재시작 시 floor 상태를 복원할지(디스크 저장/retained 읽기) 리셋할지 결정 필요.

---

## 6. 멱등성, 메시지 ID, 시퀀스 번호

### 6.1 at-least-once + dedup = "사실상 exactly-once 처리"
- QoS 1은 중복 가능, QoS 2도 "앱 처리 완료"까지 보장하지 않음. 재접속 재전송, 사용자의 버튼 연타, 앱 재시도까지 고려하면 **중복은 반드시 온다**고 가정한다.
- 따라서 수신 측 처리는 **멱등(idempotent)** 해야 한다: 같은 메시지를 두 번 처리해도 결과가 같아야 한다.

| 기법 | 방법 | 비고 |
|---|---|---|
| 메시지 ID dedup | 발신자가 `msg_id`(UUID 또는 `{device}-{counter}`)를 붙임, 수신자는 최근 N개/T초의 ID를 기억하고 중복 무시 | 메모리 제한 필요 (LRU) |
| 상태 기반 멱등 | "P3에게 grant하라" 대신 "현재 holder=P3, seq=42" 를 전달 → 몇 번 받아도 같은 상태 | 상태 통지형(BFCP 방식) |
| 요청 ID | request마다 ID → cancel/release는 그 ID를 참조 | "어떤 요청을" 명확히 |

### 6.2 시퀀스 번호와 Lamport 시계 기초
- **물리 시계는 믿지 않는다**: 오프라인 Pi들은 RTC가 없어(Pi 5는 RTC 탑재, 배터리는 별도) 시간이 어긋날 수 있고, NTP도 없다.
- **Lamport 논리 시계(1978)**: 각 프로세스가 카운터 C를 갖고, 이벤트마다 C+=1, 메시지에 C를 실어 보내며, 수신 시 `C = max(C, C_msg) + 1`. → "happened-before(→)" 관계와 일관된 순서를 준다. 단 동시 사건의 실제 선후는 알려주지 않는다.
- 우리 경우 **권한자가 1명**이라 더 단순하다: 사회자 서버가 상태를 바꿀 때마다 **단조 증가 `seq`** 를 붙이면 된다(일종의 단일 노드 버전 번호/epoch).
  - 참가자 규칙: `seq <= 내가 아는 최신 seq` 인 상태 통지는 무시 → 재정렬·중복·오래된 retained 문제를 한 번에 해결.
  - 사회자 앱 재시작 시 seq가 0으로 돌아가면 위 규칙이 깨진다 → **epoch(세션 시작 ID) + seq** 쌍으로 비교하거나 seq를 영속화.

---

## 7. 장애 감지 (Failure Detection)

### 7.1 근본적 한계
- 비동기 네트워크에서는 "느린 것"과 "죽은 것"을 확실히 구분할 수 없다 → 완벽한 장애 감지기는 불가능하고, **정확성(오탐 없음)과 속도(빨리 감지)는 트레이드오프** (Chandra & Toueg 1996의 unreliable failure detector 개념).
- 멘토의 "**느려도 OK, ~10초+, 3회 재시도**"는 **정확성 쪽을 택하라**는 뜻으로 해석할 수 있다. 오탐(멀쩡한 발언자 revoke)이 늦은 감지보다 사용자 경험상 훨씬 나쁘다.

### 7.2 방법
| 방법 | 설명 | 우리 적용 |
|---|---|---|
| **Heartbeat + timeout** | 주기 T로 신호, k회 연속 누락 시 장애 | 앱 레벨 heartbeat (전송 무관) |
| **MQTT Keep Alive** | 1.5K 무수신 시 브로커가 끊고 Will 발행 | 별도 코드 없이 사용 가능 (Wi-Fi/MQTT 한정) |
| **Lease** | "T초 동안 floor 유효", 갱신 없으면 자동 만료 | 무입력 10초 timeout은 사실상 lease |
| **φ accrual (Hayashibara 2004)** | 이진 판정 대신 heartbeat 도착 간격 분포로 "의심도 φ" 를 연속값으로 계산, 임계값 이상이면 의심 | Akka·Cassandra 등에서 사용. 우리 규모에는 과함 — 언급만 |

### 7.3 무입력 10초 timeout의 소유자
- **발언자 기기**: VAD(음성 활동 감지) 결과를 가장 먼저 앎 → 로컬에서 10초 무입력 시 release 전송. 단 기기가 죽으면 release가 안 감.
- **서버**: 발언자로부터 오는 발화/활동 신호가 10초 없으면 revoke. 네트워크 지연·끊김도 함께 포괄.
- 일반적 답: **양쪽 모두**(기기가 먼저 release, 서버는 여유를 둔 백업 타이머 예: 10s + 감지 지연). 두 타이머가 동시에 동작해도 멱등 처리로 안전.

---

## 8. 왜 "수동 이양, 자동 승계 없음"이 맞는가

1. **Split-brain 방지**: 사회자가 "죽었다"고 판단해 참가자 중 하나가 사회자가 되었는데, 실제로는 사회자가 잠시 범위 밖이었을 뿐이라면 **권한자가 둘** 이 된다. 이를 안전하게 막으려면 합의(quorum, Raft/Paxos 수준)가 필요하고 6주 프로젝트 범위를 크게 넘는다.
2. **물리적 현실**: 사회자 Pi가 AP·브로커를 겸하므로 사회자 Pi가 죽으면 **네트워크 자체가 사라진다**. 승계자가 생겨도 새 AP를 띄우고 모두 재접속해야 함 → 자동화 가치 대비 복잡도 과다.
3. **장애 감지가 느리고 부정확(§7)** 한 조건에서 자동 승계는 오탐 시 피해가 크다.
4. **사회적 맥락**: 회의 진행 권한은 사람이 넘기는 것이 자연스럽고 책임 소재가 명확하다.
5. 같은 논리로 **빈 floor 자동 부여 금지**도 정당화된다: 의도치 않은 마이크 열림(프라이버시·혼선)을 막고, 권한자 결정 원칙을 일관되게 유지.

수동 이양 자체도 프로토콜 이벤트다: "현 사회자 → 새 사회자" 이양은 **현 사회자가 살아 있을 때만** 가능하고, 이양 후 이전 사회자 기기는 권한 메시지를 보내도 무시되어야 한다(epoch 변경과 결합하면 깔끔). 단 사회자 Pi=AP/브로커 구조에서 "역할 이양"이 네트워크 호스트까지 옮기는 것인지, 결정 권한만 옮기는 것인지 명확히 해야 한다.

---

## 9. 요약 다이어그램 — 정상 흐름 예시
```mermaid
sequenceDiagram
    participant P3 as 참가자 P3
    participant B as Broker
    participant S as 사회자 앱(Server+Chair)
    participant All as 모든 참가자
    P3->>B: floor request (req_id=r7, msg_id=…)
    B->>S: 전달
    S->>B: state: queue=[r7 Pending], seq=41 (retained)
    B->>All: 전달
    Note over S: 사회자가 UI에서 승인
    S->>B: state: holder=P3(r7 Granted), seq=42 (retained)
    B->>All: 전달 (P3 마이크 열림)
    P3->>B: utterance(text, sender=P3)
    B->>All: 전달 (각자 번역/TTS, P3는 self-filter)
    Note over P3: 10초 무입력
    P3->>B: release(r7)
    S->>B: state: holder=none, seq=43 (retained)
```

---

## 설계 시 결정해야 할 질문
1. 상태 전달 방식: 이벤트형(grant/revoke 메시지) vs 상태 스냅샷형(holder+queue+seq) vs 혼합?
2. 대기열(queue)을 둘 것인가? 둔다면 Accepted 상태와 대기 순번을 참가자에게 보여 줄 것인가?
3. Deny를 별도 상태로 둘 것인가, 사회자가 그냥 요청을 무시/삭제하는 것으로 충분한가?
4. cancel이 grant와 엇갈렸을 때의 규칙은? (release로 간주 / 무시)
5. 무입력 10초 timeout의 소유자(기기/서버/둘 다)와 서버 백업 타이머 값은?
6. grant 후 발언자 ack를 요구할 것인가? 몇 초 안에?
7. 사회자 앱만 다운된 경우 현재 발언자 처리 방침은? 사회자 앱 재시작 시 상태 복원 vs 리셋?
8. msg_id 형식과 dedup 창(개수/시간), seq/epoch 규칙은?
9. 사회자 우선권의 구체적 의미: 사회자가 말하려 하면 현재 발언자를 즉시 revoke하는가?
10. 수동 사회자 이양은 "결정 권한"만 옮기는가, AP/브로커 호스트까지 옮기는가?
