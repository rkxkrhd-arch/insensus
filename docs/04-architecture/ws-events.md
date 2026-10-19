# 백엔드 ↔ 화면 앱 WebSocket 이벤트 계약 v1

| 항목 | 내용 |
|---|---|
| 작성일 | 2026-10-19 |
| 담당 | 백엔드 (이정범) · 사용 측 프론트엔드 (이승현) |
| Jira | S15P31E111-30 |
| 근거 | [floor-control.md](floor-control.md), SRS F-07·F-09·F-10·F-11, [GLOSSARY](../GLOSSARY.md), 프론트 `frontend/src/types/protocol.ts` 초안 |
| 위치 | 단말 **안**의 계약. 단말 **사이**는 [mqtt-protocol.md](mqtt-protocol.md) |

> **상태: 제안 v1.** 프론트 리뷰를 받아 합의하면 확정으로 바꾼다. 확정되면 프론트가 `protocol.ts`를 이 문서 기준으로 교체한다.

## 1. 범위

한 단말 안에서 파이썬 백엔드와 화면 앱(Chromium 키오스크)이 주고받는 메시지를 정한다.

```
단말 하나:
  파이썬 백엔드  ←─ WebSocket ─→  화면 앱 (React)     ← 이 문서
         ↑
      MQTT (단말 사이)                                 ← mqtt-protocol.md
```

- **화면 앱은 MQTT를 모른다.** 백엔드가 받은 것 중 화면에 필요한 값만 추려 내린다.
- **화면 앱은 LED와 마이크를 제어하지 않는다.** 둘 다 백엔드가 GPIO·오디오 장치로 직접 한다. 화면은 상태를 받아 표시만 한다.
- React 번들 서빙과 설정 저장(REST)은 이 문서 밖이다. 설정은 §6에서 접점만 정한다.

## 2. 연결

| 항목 | 값 |
|---|---|
| 주소 | `ws://localhost:<포트>/ws` (단말 안. 외부 노출 없음 — SRS N-01) |
| 인증 | 없음. 같은 기기 안의 루프백이다 |
| 재연결 | 화면 앱이 끊기면 1초 간격으로 다시 붙는다 |
| 접속 직후 | 백엔드가 **현재 상태 전체**를 즉시 보낸다 (§4 전부 한 번씩) |

접속 직후 전체 상태를 보내는 이유는 화면 앱이 새로고침되거나 Chromium이 재시작돼도 "지금이 어떤 상태인지"를 묻지 않고 바로 그릴 수 있어야 하기 때문이다. 발언권은 진행자 단말이 정하므로(ADR-0004) 화면 앱은 자기 상태를 기억할 필요가 없다.

## 3. 메시지 형태

```json
{ "type": "floor.state.participant", "v": 1, "payload": { } }
```

- `type` 은 점으로 구분한다. `v` 는 이 계약의 판 번호다.
- 양쪽이 같은 이미지에 함께 실리므로 판이 어긋날 일은 드물다. 그래도 넣는 이유는 화면 앱만 먼저 갱신하는 경우를 로그로 잡기 위해서다.
- 모르는 `type` 은 **조용히 버린다.** 양쪽 다 그렇게 한다.

### 용어와 값

[GLOSSARY](../GLOSSARY.md)를 따른다. 코드 식별자는 다음으로 고정한다.

| 뜻 | 값 |
|---|---|
| 진행자 / 참여자 | `moderator` / `participant` |
| 언어 | `ko` / `en` |
| 단말 번호 | 문자열. 예 `tr-01` |

> 프론트 초안의 `host` / `guest` 를 바꾼다. `host` 는 이 시스템에서 **진행자 단말이 Wi-Fi SoftAP 호스트**라는 뜻으로도 쓰여 두 가지를 가리키게 된다. `guest` 는 용어집에 없는 말이다.

## 4. 백엔드 → 화면

### 4-1. `device.info` — 이 단말이 무엇인가

접속 직후와 설정이 바뀔 때 보낸다.

| 필드 | 값 | 비고 |
|---|---|---|
| `deviceNo` | `"tr-01"` | 단말 번호 |
| `role` | `moderator` \| `participant` | 부팅 설정 |
| `lang` | `ko` \| `en` | 부팅 설정 |
| `configured` | `true` \| `false` | `false` 면 화면 앱은 설정 화면을 띄운다 (F-10) |

### 4-2. `floor.state.participant` — 참여자 화면용

참여자 역할일 때만 보낸다.

| 필드 | 값 | 비고 |
|---|---|---|
| `status` | `session_idle` \| `idle` \| `requesting` \| `speaking` \| `disconnected` | [floor-control.md](floor-control.md) §3의 5상태 |
| `currentSpeaker` | `{ deviceNo, role, lang }` \| `null` | 지금 말하는 사람. 나일 수도 있다 |
| `silenceSec` | 숫자 \| 생략 | `speaking` 일 때만. 무음 경과. 10초에 시간 초과 |
| `lastEndReason` | §5 값 \| 생략 | 직전 발언이 어떻게 끝났는지 |

**대기열은 넣지 않는다.** 용어집이 "대기열은 진행자에게만 보인다"로 정했고, 프론트 초안도 순번을 의도적으로 뺐다. 참여자는 자기 순번을 모른다.

### 4-3. `floor.state.moderator` — 진행자 화면용

진행자 역할일 때만 보낸다.

| 필드 | 값 | 비고 |
|---|---|---|
| `session` | `none` \| `running` | |
| `currentSpeaker` | `{ deviceNo, role, lang, silenceSec }` \| `null` | `role: moderator` 면 진행자 본인 발언 |
| `queue` | `[{ deviceNo, lang, waitingSec }]` | 진행자 단말에 **도착한 순서** |
| `devices` | `[{ deviceNo, lang, connection }]` | 접속 현황. 승인 가능 여부 판단용 |
| `sessionElapsedSec` | 숫자 \| 생략 | `session: running` 일 때 |
| `lastEndReason` | §5 값 \| 생략 | |

`devices[].connection` 은 §4-5의 `status` 와 같은 값이다. 연결이 끊긴 참여자는 승인할 수 없다([floor-control.md](floor-control.md) §5 #7).

### 4-4. `utterance` — 들어온 발화

| 필드 | 값 | 비고 |
|---|---|---|
| `seq` | 숫자 | **백엔드가 매기는 수신 순번.** 화면의 정렬 기준 |
| `fromDeviceNo` | `"tr-02"` | 발신 단말 번호 |
| `fromRole` | `moderator` \| `participant` | |
| `srcLang` | `ko` \| `en` | 원문 언어 |
| `original` | 문자열 | 원문 |
| `translated` | 문자열 \| 생략 | 내 언어와 같으면 생략 (F-02) |

**시각을 넣지 않는다.** 단말끼리 시계가 맞지 않는다(SRS A-05, 오프라인이라 NTP 없음). 순서가 필요하면 `seq` 를 쓴다.

**자기 발화도 화면에 올린다**(2026-10-19 프론트 결정, SRS F-05-R4 · D-10). 재생만 하지 않는다.

자기 발화는 **MQTT를 돌아오지 않고 이 단말의 ASR 결과를 그대로 올린다.** 텍스트가 이미 이 단말 안에 있으므로 더 빨리 뜨고, 발언권 쪽 계약은 바뀌지 않는다.

그래서 화면에 뜬 자기 발화는 "내가 말한 것"이지 "실제로 나간 것"이 아니다. 둘이 갈리는 경우(망이 끊겨 전송에 실패했거나, 말하는 도중 회수되어 보내지 않은 경우)는 `connection.status`(§4-5)와 `floor.state`(§4-2)가 따로 알리므로 화면이 혼자 착각하게 두지 않는다.

### 4-5. `connection.status` — 진행자 단말과의 연결

| 필드 | 값 | 비고 |
|---|---|---|
| `status` | `ok` \| `weak` \| `reconnecting` \| `lost` | |
| `retries` | 숫자 | 재시도 횟수 |
| `lastSeenSec` | 숫자 | 마지막 수신 후 경과 |

끊김 기준은 **10초 이상, 재시도 3회**다(멘토, F-12). `weak` 는 RSSI 보조 판정이며 기준값은 ❓ 미정.

### 4-6. `session` — 세션 시작·종료

| 필드 | 값 |
|---|---|
| `state` | `started` \| `ended` |
| `sessionId` | 문자열 |

화면 전환과 로그 구분에 쓴다. 발언권 상태는 §4-2·§4-3이 따로 알린다.

### 보내는 시점

- 값이 바뀔 때 즉시 보낸다.
- `speaking` 인 동안에는 `silenceSec` 표시를 위해 **1초마다** `floor.state.*` 를 다시 보낸다. 그 외에는 주기 전송이 없다.
- 접속 직후에는 §4 전부를 한 번씩 보낸다.

## 5. 끝난 사유

SRS F-07-R17이 정한 여섯 가지다. 모든 단말이 화면에 표시할 수 있어야 한다.

| 값 | 뜻 | 종류 |
|---|---|---|
| `self_release` | 본인 반납 | 반납 |
| `timeout` | 시간 초과 (무음 10초) | 반납 |
| `moderator_revoke` | 진행자 회수 | 회수 |
| `moderator_interrupt` | 진행자 끼어들기 ⚠️ | 회수 |
| `disconnected` | 연결 끊김 | 회수 |
| `session_end` | 세션 종료 | 회수 |

`moderator_interrupt` 일 때만 수신 단말이 그 단말의 **재생 대기 발화를 버린다**(F-07-R13). 화면의 원문은 지우지 않는다. 나머지 사유에서는 남은 발화를 끝까지 재생한다. 이 판단은 백엔드가 하고 화면은 사유만 표시한다.

## 6. 화면 → 백엔드

백엔드는 받은 명령을 **그대로 발언권 쪽으로 넘긴다.** 무슨 뜻인지 판단하지 않는다.

### 참여자 화면

| `type` | payload | 비고 |
|---|---|---|
| `floor.request` | 없음 | 발언권 요청 |
| `floor.cancel` | 없음 | 요청 취소 |
| `floor.release` | 없음 | 본인 반납 |

버튼으로도 같은 일이 일어난다(F-08). 화면 터치는 **보조**이고, 참여자가 실제로 쓰는 것은 물리 버튼 하나다(SRS A-06).

### 진행자 화면

| `type` | payload | 비고 |
|---|---|---|
| `floor.approve` | `{ deviceNo }` | 대기열에서 하나 승인 |
| `floor.revoke` | 없음 | 현재 발언자 회수 |
| `session.start` | 없음 | |
| `session.end` | 없음 | 대기열을 비우고 발언 중이면 회수 |

**거부는 조용히 하지 않는다.** 누군가 발언 중일 때의 `floor.approve` 는 거부되는데([floor-control.md](floor-control.md) §5 #7·§7 Q4), 그러면 백엔드는 바뀌지 않은 `floor.state.moderator` 를 다시 보낸다. 화면은 그것으로 되돌아간다. 별도 오류 메시지를 두지 않는 이유는, 상태를 다시 받는 것이 항상 옳은 복구이기 때문이다.

### 설정

설정 저장은 **WebSocket이 아니라 REST**로 한다.

```
PUT /api/settings   { role, lang }   → 200 / 400
```

WebSocket에는 요청-응답 짝이 없어서 "저장에 실패했다"를 화면에 돌려줄 방법이 마땅치 않다. 저장이 끝나면 백엔드가 WS로 `device.info` 를 다시 보낸다.

> 단말 번호까지 화면에서 고칠 수 있게 할지는 ❓ 열린 질문 1. 단말 번호는 기기 물리 라벨과 같아야 하고(용어집), 세션 안에서 유일해야 한다(F-05-R3).

## 7. 상태 ↔ 화면

[floor-control.md](floor-control.md) §3 표를 화면 관점으로 옮긴 것이다. LED와 마이크 열은 **백엔드가 하는 일**이고 화면이 하는 일이 아니다. 어긋나지 않게 같이 적는다.

| `status` | 화면 | (백엔드) LED | (백엔드) 마이크 |
|---|---|---|---|
| `session_idle` | "세션 시작 전" | 소등 | 닫힘 |
| `idle` | 현재 발언자 · 원문 · 번역문 | 소등 | 닫힘 |
| `requesting` | "요청 중" | 주황 점멸 | 닫힘 |
| `speaking` | "발언 중" + 무음 경과 | 초록 점등 | **열림** |
| `disconnected` | "진행자와 연결 끊김" | 빨강 점멸 ⚠️ | 닫힘 |

마이크는 `speaking` 을 받은 뒤에만 열린다(SRS F-07-R5). 화면이 먼저 "발언 중"을 그려도 마이크가 열리는 것은 아니다. 반대로 `requesting` 의 주황 점멸은 버튼을 누른 즉시 로컬에서 바뀐다(ADR-0004 낙관적 표시) — **화면과 LED가 잠깐 어긋날 수 있다.**

## 8. 열린 질문

| # | 질문 | 누가 |
|---|---|---|
| 1 | 단말 번호를 설정 화면에서 고칠 수 있게 하는가 | 백엔드 · 인프라 (`backend-split.md` §9 ④와 겹침) |
| 2 | `weak` 판정의 RSSI 기준값 | 백엔드 · 인프라 |
| 3 | 진행자 단말의 LED 패턴 (`backend-split.md` §9 ⑤) | 멘토 |
| 4 | 무음 10초 타이머를 백엔드 어느 쪽이 쥐는가. `silenceSec` 를 누가 채우는가 (`backend-split.md` §9 ①) | 백엔드 · AI 트랙 |

> 닫힌 질문 — 자기 발화를 자기 화면에 표시하는가(SRS D-10): **표시한다.** 2026-10-19 프론트 결정, §4-4 참고.
