# 요구사항 명세서 (SRS) — 오프라인 한↔영 1:N 통역 시스템

| 항목 | 내용 |
|---|---|
| 버전 | v1 전체 초안 (2026-10-19, 팀 회의 확인 전) |
| 스토리 | S15P31E111-18 |
| 근거 우선순위 | ① 명세서 원문 [spec-original.pdf](spec-original.pdf) → ② 멘토링 기록 → ③ 팀 결정(ADR, 결정 기록) → ④ 조사 문서 |
| 함께 보는 문서 | [spec-summary.md](spec-summary.md)(명세 구조화 요약) · [traceability.md](traceability.md)(요구사항 ↔ 테스트 ↔ 진행 상태) · [../GLOSSARY.md](../GLOSSARY.md)(용어) |

> 이 문서 하나만 읽고 **무엇을 만들지, 언제 끝난 것인지, 무엇을 먼저 공부할지, 아직 무엇을 정해야 하는지** 알 수 있게 쓴다. 회의에서만 오간 내용이 있으면 이 문서에 옮겨 적는다.

---

## 0. 이 문서를 읽는 법

### 0.1 표기

| 표기 | 뜻 |
|---|---|
| **해야 한다** | 필수. 지키지 않으면 요구사항 위반이다 |
| **할 수 있다** | 허용. 해도 되고 안 해도 된다 |
| `[명세 p.1]` | 명세서 원문 쪽 번호 (PDF 3쪽) |
| `[멘토 #1]` | [멘토링 #1](../meetings/2026-10-mentoring-01.md) 답변 |
| `[ADR-0004]` | [../adr/](../adr/)의 설계 결정 기록 |
| `[멘토 #2]` | [멘토링 #2](../meetings/2026-10-16-mentoring-02.md)(10/16) 답변 |
| `[결정 10/13]` | 설계 세션에서 팀이 정한 것 ([scenarios.md](../04-architecture/scenarios.md), [floor-control.md](../04-architecture/floor-control.md)) |
| `[결정 MM/DD 회의]` | 팀 회의에서 정한 것 |
| `[조사]` | `02-research`, `03-cs`의 조사 결과. 실측이 아니다 |
| `[계산]` | 조사값으로 문서 안에서 계산한 추정값 |
| `[실측 MM/DD]` | 우리 단말에서 직접 잰 값 (`infra/` 문서) |
| ⚠️ | 명세·멘토 근거 없이 **팀이 해석한 것**이거나 멘토 확인이 남은 것 |
| ❓ `D-xx` | **아직 정하지 않은 것.** [§10 결정 필요 목록](#10-결정-필요-목록)에 선택지·추천안·결정 주체·기한이 있다 |

**출처 약어** — 일부 카드는 조사 문서를 약어로 적었다. 경로는 `docs/` 기준이다.

| 약어 | 문서 | 약어 | 문서 |
|---|---|---|---|
| AF | `02-research/tech/audio-frontend.md` | UI | `03-cs/system/frontend-kiosk-ui.md` |
| GP | `03-cs/system/gpio-gpiozero.md` | WF | `03-cs/network/wifi-softap.md` |
| PB | `03-cs/backend/python-backend.md` | WS | `03-cs/network/websocket-local.md` |
| PW | `03-cs/system/raspberry-pi5-power-thermal.md` | SD | `03-cs/system/linux-systemd-deploy.md` |

**다이어그램 색** — 모든 그림에서 같은 뜻으로 쓴다.

| 색 | 뜻 | 색 | 뜻 |
|---|---|---|---|
| 남색 | 진행자 | 초록 / 하늘 | 참여자 A / 참여자 B, 발언 중(초록 LED) |
| 호박색 | 무선망·브로커·네트워크 | 파랑 / 청록 | 백엔드 A / 백엔드 B |
| 자홍 / 보라 / 장미 | ASR / MT / TTS 워커 | 시안 | 화면 앱 |
| 주황 | 하드웨어, 요청 중(주황 LED) | 빨강 | 경고·버림·연결 끊김 |
| 노랑 점선 | 분기·미정(⚠️, D-xx) | 회색 | 시스템·세션 없음 |

### 0.2 ID 체계

| 접두 | 뜻 | 예 |
|---|---|---|
| `F-xx` | 기능 요구사항 (명세 필수 기능) | F-07 발언권 제어 |
| `N-xx` | 비기능 요구사항 (성능·환경·운영) | N-02 번역 지연 |
| `O-xx` | 선택 기능 (명세 추가 구현기능) | O-02 대화 로그 |
| `F-xx-Rn` | 요구사항 카드 안의 개별 문장 | F-07-R3 |
| `F-xx-ACn` | 완료 기준 (Given/When/Then) | F-07-AC2 |
| `IF-Mnn` | 단말 간 MQTT 메시지 (§5.1) | IF-M03 발언권 상태 |
| `IF-Wnn` | 화면 앱 ↔ 백엔드 (§5.2) | IF-W01 |
| `IF-Ann` | 백엔드 ↔ 모델 래퍼 (§5.3) | IF-A02 `translate()` |
| `IF-Hnn` | 하드웨어 (§5.4) | IF-H01 버튼 |
| `IF-Cnn` | 단말 안 백엔드 A ↔ B 계약 (§5.5) | IF-C08 재생 지시 |
| `C-xx` / `A-xx` | 제약 / 가정 (§8) | C-01 완전 오프라인 |
| `D-xx` | 결정 필요 (§10) | D-05 발화를 자르는 쉼 길이 |
| `T-xxx-nn` | 테스트 ([test-plan.md](../05-plan/test-plan.md)) | T-FLOOR-04 |
| `WP-xx` | 작업 (§12). Jira 스토리 한 개 크기 | WP-01 |
| `A-n` / `B-n` (0 없음) | 백엔드 A·B 구현 항목 (§2.3, backend-split). 가정 `A-xx`(두 자리)와 다르다 | A-12 가상 단말, B-6 재생 큐 |
| `R-nn` | 리스크 ([risk-register.md](../05-plan/risk-register.md)). 요구사항 문장 `-Rn`과 다르다 | R-07 핫스팟 접속 한도 |
| `V-n` | 버전 고정표의 결정 질문 (§7.3) | V-2 골든 이미지 |

> 다른 프로젝트의 `FR-01`(기능), `NFR-01`(비기능)과 같은 뜻이다. 우리 문서·ADR·Jira에 이미 `F-`, `N-`, `O-`가 쓰이고 있어 그대로 둔다.

### 0.3 요구사항 카드 읽는 법

기능 요구사항(§3)은 카드 하나에 아래 순서로 적는다.

1. **원문**: 명세서 문장 그대로
2. **멘토 결정 / 팀 결정**: 원문을 구체화한 수치와 규칙
3. **요구사항**: "[조건]이면 [누가] [무엇을] 해야 한다" 형태의 문장(`-Rn`)
4. **동작**: 정상 흐름
5. **예외·경계**: 끊김, 중복, 경쟁, 한도
6. **완료 기준**: Given/When/Then(`-ACn`)과 테스트 ID
7. **인터페이스**: 주고받는 메시지·이벤트·설정 (§5로 연결)
8. **구현 참고**: 라이브러리, 업스트림 코드, 수치
9. **먼저 알아야 할 것**: 학습 문서 (부록 A로 연결)
10. **미정**: `D-xx`
11. **담당·일정**: 트랙, 마일스톤, Jira 에픽

### 0.4 처음 읽는 사람의 순서

| 누구 | 읽을 곳 |
|---|---|
| 모두 (30분) | §1 개요 → §2 시스템 개요 → §13 역할과 책임 → §10 결정 필요 목록 → §12에서 내 작업 |
| 네트워크·발언권 | F-04, F-05, F-07, F-08, F-09, F-12, F-14, §5.1, §5.5 |
| 단말 백엔드 | §2.3 단말 내부 구성, F-06, F-08, F-10, §5.2·5.3·5.4·5.5, §6, §7 |
| MT | F-02, F-13, N-02, N-08, §5.3, §6.2 |
| ASR·TTS·오디오 | F-01, F-03, F-06, N-02, N-04, §5.3·5.4 |
| 화면 앱 | F-09, F-10, F-11, F-12, §5.2, §5.4(화면) |
| 인프라 | F-14, N-01, N-03, N-05, N-07, N-08, §5.4, §6.1, §7 |

### 0.5 문서 구성

| 절 | 내용 |
|---|---|
| §1 개요 | 무엇을, 왜, 어디까지. 용어. 산출물 대응표 |
| §2 시스템 개요 | 전체 그림, 한 발화의 흐름, 단말 내부 구성, 기술 스택, 하드웨어 |
| §3 기능 F-01~F-14 / §4 비기능 N-01~N-08 | 요구사항 카드 |
| §5 인터페이스 / §6 데이터 / §7 운영·배포 | 트랙 사이 계약, 파일 형식, 이미지·부팅·교체 |
| §8 제약·가정 / §9 선택 기능 | 바꿀 수 없는 것, 기대고 있는 전제, O-01~O-05 |
| §10 결정 필요 목록 | **우리가 정해야 할 것** 전부 |
| §11 검증 순서 / §12 작업 목록 | 언제 무엇으로 확인하나, **우리가 해야 할 것** 전부 |
| §13 역할과 책임 | 누가 무엇을 맡나, 겹치거나 비는 곳 |
| 부록 A~D | 학습 지도, 출처, 문서 간 불일치, 변경 이력 |

---

## 1. 개요

### 1.1 한 줄 정의

**인터넷 없이 단말끼리 자체 무선망을 만들고, 진행자 1명과 참여자 N명이 무전기처럼 버튼을 눌러 발언권을 받아 말하면, 모든 단말이 각자 자기 언어로 번역해 이어폰으로 들려주는 온디바이스 한↔영 통역 시스템.** [명세 p.1]

### 1.2 배경과 목표 (원문)

- **배경**: 서버 의존형 AI 통역은 인터넷이 끊긴 음영지역(산악, 공사장, 선박)에서 쓸 수 없다. 인터넷 없이 자체 무선망으로 동작하며 여러 사람이 양방향으로 질의응답할 수 있는 온디바이스 통역이 필요하다. [명세 p.1]
- **목표** [명세 p.1]
  1. 인터넷·외부 API 없이 완전 오프라인으로 동작하는 한↔영 양방향 실시간 통역
  2. 진행자 1명, 참여자 최대 N명이 동시에 참여하는 그룹 통역
  3. 접속 방식: 진행자와 참여자 간 1:N 무전기 방식
  4. 발언권 제어로 동시 발화를 막고 진행자가 진행을 통제

### 1.3 범위

| 범위 안 (v1) | 범위 밖 |
|---|---|
| 필수 기능 F-01~F-14 전부 [명세 p.1~2] | 3명 이상 동시 발화, 동시 통역(말하는 도중 번역) |
| 비기능 N-01~N-08 | 인터넷 연결 기능 (초기 셋업 때 모델 다운로드만 예외) [명세 p.3] |
| 선택 기능 O-01~O-05는 여유가 있을 때 우선순위대로 (§9) | 진행자 자동 승계(백로그) [멘토 #1] |
| 근거리 약 10m, 30분 내외 시연 [명세 p.3] | 광역 통신 실구현 (O-05는 설계 문서만이라도) |
| 단말 10대 내외, 실기기 최소 3~4대 [멘토 #1] | 한·영 외 언어 (O-03) |

### 1.4 사용 장면

명세의 사용 대상은 "인터넷 음영지역에 놓인 외국인과 한국인의 소통"이다. [명세 p.1]

| 장면 | 진행자 | 참여자 | 환경 |
|---|---|---|---|
| 공사현장 작업 지시·안전 교육 | 한국인 감독관 | 외국인 근로자(영어), 한국인 근로자 | 소음(장비·바람)이 가장 큰 문제 [멘토 #1], 야외, 장갑 낀 손 ⚠️ |
| 산악지역 도슨트 설명 | 도슨트 | 외국인 관광객 | 야외, 바람, 대열 이동 (대열이 길어지면 O-05 LoRa) |

**운용 특성**

- 한 번에 한 사람만 말한다(발언권). 그래서 단말마다 번역은 항상 1건씩만 처리한다. [명세 p.3]
- 같은 언어끼리는 번역 없이 원문을 TTS로만 들려준다. [명세 p.3]
- 이어폰은 한쪽 귀만 막는다. 양쪽 귀를 다 막으면 안전상 금지다(주변 경고음을 들어야 함). [명세 p.2]
- 멘토: 현장의 가장 큰 문제는 **소음**이고, 잡음이 들어가면 ASR이 없는 말을 지어낸다(할루시네이션). 배터리·거리는 크게 신경 쓰지 않아도 된다. [멘토 #1]

### 1.5 성공 기준

| 시점 | 기업이 보는 것 [멘토 #1] | 이 문서에서 |
|---|---|---|
| 중간 점검 | gemma-translator가 Pi에서 동작 | F-02, N-08 완료 기준 통과 |
| 최종 점검 | 진행자가 대기열을 관리하고, 다른 단말에서 번역해 TTS로 들림 = **요구사항 전부** | F-01~F-14, N-01~N-08 완료 기준 통과 |

❓ 중간 점검 날짜는 아직 모른다 → D-01

### 1.6 핵심 용어

전체 정의는 [GLOSSARY.md](../GLOSSARY.md)에 있다. 문서와 코드는 이 용어를 따른다. 아래는 요구사항을 읽는 데 꼭 필요한 것만 추렸다.

| 용어 | 뜻 | 쓰지 않는 말 |
|---|---|---|
| 진행자 | 발언권을 승인·회수하는 사람. 세션마다 1명 | 관리자, 사회자, Host |
| 참여자 | 진행자가 아닌 나머지. 말하려면 발언권을 요청 | 청취자, 사용자, Guest |
| 단말 | 한 사람이 쓰는 Raspberry Pi 한 대. 모두 같은 소프트웨어 | 디바이스, 노드, 클라이언트 |
| 단말 번호 | 단말 고유 번호(예: `ssafy-01`, 형식은 D-11 ⚠️). 기기의 물리 라벨과 같은 값. D-11 추천이면 호스트 이름과도 같다 | 닉네임, device_id |
| 화면 앱 | 단말 소형 디스플레이에 떠 있는 화면 프로그램 | 브라우저, 웹페이지, 프론트 |
| 발언권 | 지금 말할 수 있는 자격. 동시에 한 사람만 | 토큰, floor |
| 대기열 | 승인되지 않은 발언권 요청 목록. 진행자에게만 보임 | 큐 |
| 반납 | 발언 중인 사람이 스스로 내놓음 (본인 반납, 시간 초과) | release |
| 회수 | 진행자 쪽에서 거둠 (진행자 회수, 끼어들기, 연결 끊김, 세션 종료) | revoke, 강제 종료 |
| 발언 | 발언권을 받은 순간부터 반납·회수까지 한 번의 차례 | 턴 |
| 발화 | 발언 안에서 짧은 쉼으로 잘라 낸 말 한 덩어리. 전송·번역 단위 | 세그먼트, 청크 |
| 원문 / 번역문 | 말한 사람 언어로 받아 적은 텍스트 / 받은 단말이 자기 언어로 옮긴 텍스트 | 소스 / 타깃 |
| 세션 | 진행자가 시작하고 끝내는 한 번의 운용. 로그 저장 단위 | 회의, 방 |
| 이탈 | 범위를 벗어나거나 꺼져서 연결이 끊긴 상태 | 접속 해제 |
| 진행자 교체 | 진행자 단말 고장 시 예비 단말을 진행자 역할로 부팅해 사람이 바꾸는 것 | 자동 승계, 페일오버 |

**약어**

| 약어 | 풀이 | 이 문서에서 |
|---|---|---|
| ASR | Automatic Speech Recognition, 자동 음성 인식. 말소리 → 텍스트(원문) | F-01, Moonshine |
| MT | Machine Translation, 기계 번역. 원문 → 번역문 | F-02, Gemma 4 E2B + LiteRT-LM |
| TTS | Text-to-Speech, 음성 합성. 텍스트 → 말소리(이어폰) | F-03, Moonshine-voice·Kokoro |
| VAD | Voice Activity Detection, 말소리 구간 감지. 쉼을 찾아 발화를 자르고 무음 10초를 잰다 | F-01, F-07-R10 |
| LLM | Large Language Model. 번역 모델(Gemma) | F-02, N-02 |
| MQTT | 단말 사이 메시지 전달 규약(pub/sub). 브로커는 mosquitto | F-04, §5.1 |
| AP / STA | 무선망을 여는 쪽(진행자 단말 핫스팟) / 붙는 쪽(참여자 단말) | F-14 |
| GPIO | Pi의 입출력 핀. 버튼·LED를 단다 | F-08, §5.4 |
| TTFT | Time To First Token. 번역 요청 뒤 첫 LLM 토큰까지 시간 | N-02 |
| CER / WER | 글자 / 단어 오류율. ASR 정확도 지표 | F-01, N-04 |

**이 문서에서 새로 쓰는 말** (GLOSSARY에 더할 것을 제안 ⚠️, §12 작업)

| 용어 | 뜻 | 쓰지 않는 말 |
|---|---|---|
| 번역문 조각 | TTS에 한 번에 넣는 번역문 단위. 쉼표·구 경계로 자른다 | 청크, 세그먼트 |
| TTS 재생 큐 | 받은 발화를 재생 순서대로 들고 있는 단말 안 목록 (명세 "TTS 순차 재생 큐") | 대기열(발언권 요청 목록 전용), 재생 대기열 |
| 재생 대기 / 재생 중 | 재생 지시를 받았지만 첫 소리가 아직 안 나온 발화(번역 중 포함) / 첫 소리가 나온 뒤 마지막 조각이 끝나기 전 | — |
| LLM 토큰 | 번역 모델이 내는 글자 조각. "토큰"만 쓰면 발언권과 헷갈린다 | 토큰(단독) |

**"오케스트레이션"은 두 층으로 나눠 쓴다.**

| 층 | 누가 | 하는 일 |
|---|---|---|
| 단말 간 | 진행자 단말 | 발언권 결정(요청·승인·회수)과 그 결과 알림 |
| 단말 안 | 각 단말의 Python 백엔드 | 마이크 → ASR → 전송, 수신 → 번역 → TTS → 재생, 버튼·LED·화면 앱 연결 |

### 1.7 산출물 ↔ 요구사항

최종 점검 때 "산출물을 다 냈나"를 이 표 하나로 본다. 산출물 원문은 [명세 「산출물」]이다.

| 명세 산출물 | 이 문서의 요구사항 | 트랙 |
|---|---|---|
| 통합 단말 소프트웨어 (전 단말 공통 — ASR·MT·TTS 온디바이스 파이프라인, 발화·수신 처리, 역할·언어 설정) | F-01~F-06, F-10, N-02, N-08 | ②③④⑥ |
| 진행자 모드 UI (발언권 대기열, 승인·회수 제어, **세션 관리**) | F-07, F-09, F-11 | ①⑤ |
| 오프라인 무선망 구성 (SoftAP 설정, MQTT 브로커, 발화 배포 및 발언권 프로토콜, 통신 두절 감지) | F-04, F-07, F-12, F-14, N-01. 프로토콜 문서는 `04-architecture/mqtt-protocol.md` | ①·인프라 |
| 물리 버튼·LED 연동 GPIO 모듈 | F-08 | ⑥ |
| 고유명사 용어집 모듈 | F-13 | ② |
| 단말 자동 배포 스크립트 및 운용 가이드 | N-05, N-07, §7(이미지 §7.1, 배포 §7.7, 운용 가이드 §7.5) | 인프라 |

---

## 2. 시스템 개요

### 2.1 전체 구성

단말은 모두 같은 소프트웨어를 쓴다. 부팅 때 고른 역할에 따라 진행자 단말만 무선망과 MQTT 브로커를 연다. [명세 p.2], [ADR-0005]

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart LR
    subgraph P["진행자 단말 (역할 = 진행자)"]
        AP["무선망<br/>Wi-Fi 핫스팟"]
        BR["MQTT 브로커<br/>mosquitto"]
        PB["백엔드<br/>(발언권 결정)"]
        PS["화면 앱<br/>대기열·세션 관리"]
        PB <--> PS
        PB <-->|localhost| BR
    end
    subgraph A["참여자 단말 A (영어)"]
        AB["백엔드"] <--> AS["화면 앱"]
    end
    subgraph B["참여자 단말 B (한국어)"]
        BB["백엔드"] <--> BS["화면 앱"]
    end
    AB <-->|"MQTT (텍스트만)"| BR
    BB <-->|"MQTT (텍스트만)"| BR
    AB -.-|Wi-Fi| AP
    BB -.-|Wi-Fi| AP

    classDef net fill:#FFFBEB,stroke:#F59E0B,stroke-width:1.5px,color:#78350F
    classDef mod fill:#EEF2FF,stroke:#6366F1,stroke-width:1.5px,color:#312E81
    classDef partA fill:#ECFDF5,stroke:#10B981,stroke-width:1.5px,color:#064E3B
    classDef partB fill:#F0F9FF,stroke:#0EA5E9,stroke-width:1.5px,color:#0C4A6E
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    class AP,BR net
    class PB mod
    class AB partA
    class BB partB
    class PS,AS,BS ui
    style P fill:#F5F7FF,stroke:#A5B4FC,stroke-width:1.5px,color:#312E81
    style A fill:#F3FDF8,stroke:#6EE7B7,stroke-width:1.5px,color:#064E3B
    style B fill:#F3FAFF,stroke:#7DD3FC,stroke-width:1.5px,color:#0C4A6E
    linkStyle 1,4,5 stroke:#F59E0B,stroke-width:2px
    linkStyle 6,7 stroke:#94A3B8,stroke-width:1.5px,stroke-dasharray:4 3
```

| 구성 | 어디에 | 하는 일 | 요구사항 |
|---|---|---|---|
| 무선망 | 진행자 단말 내장 Wi-Fi | 인터넷 없는 핫스팟. 참여자 단말이 붙는다 | F-14, N-01 |
| MQTT 브로커 | 진행자 단말 | 발화 원문 배포, 발언권 메시지 중계, 끊김 알림(Will) | F-04, F-07, F-12, §5.1 |
| 백엔드 | 모든 단말 | 마이크 → ASR → 전송, 수신 → 번역 → TTS → 이어폰, 버튼·LED, 화면 앱 연결. 진행자 단말에서는 발언권 결정까지 | F-01~F-13 |
| 화면 앱 | 모든 단말(Chromium 키오스크) | 역할·언어 설정, 원문·번역문·발언권 상태 표시, 진행자는 대기열·세션 관리 | F-09, F-10, F-11 |
| 모델 | 모든 단말(CPU) | ASR(Moonshine), MT(Gemma 4 E2B on LiteRT-LM), TTS(Moonshine-voice·Kokoro) | F-01~F-03, C-02, C-04, C-05 |

- 단말 밖으로 나가는 말 데이터는 **텍스트뿐**이다. 음성은 단말 안에서만 다룬다. [멘토 #1], F-04-R2
- 번역은 **받는 단말**이 자기 언어로 한다. 말한 단말은 상대 언어를 신경 쓰지 않는다. [명세 p.1], F-04-R7
- 진행자 단말도 백엔드·화면 앱·모델이 같다. 진행자 기능(발언권 결정, 대기열·세션 관리 화면, 무선망·브로커)만 더 켜진다. N-05-R2

### 2.2 한 발화의 끝에서 끝까지

참여자 A(영어)가 발언권을 받아 한 문장을 말하고, 진행자 P(한국어)와 참여자 B(영어)가 듣는 경우.

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    actor UA as A 사용자
    box rgb(236,253,245) 참여자 단말 A
        participant A as A 단말 (en)
    end
    box rgb(238,242,255) 진행자 단말 P
        participant BR as 브로커
        participant P as P 백엔드 (ko)
    end
    box rgb(240,249,255) 참여자 단말 B
        participant B as B 단말 (en)
    end
    rect rgb(255,251,235)
        Note over UA,B: ① 발언권 요청 → 진행자 승인
        UA->>A: 버튼
        A->>BR: floor_request
        BR->>P: floor_request
        P->>P: 대기열에 A (화면 앱에 표시)
        Note over P: 진행자가 화면 앱에서 A 승인
        P->>BR: floor_state (speaker=A, turn=7)
        BR->>A: floor_state
        BR->>B: floor_state
        A->>A: 마이크 열기, 초록 LED
    end
    rect rgb(240,253,244)
        Note over UA,B: ② 발화 → 원문 배포 → 받는 단말이 각자 번역·재생
        UA->>A: "Where is the exit?" (쉼)
        A->>A: VAD 쉼 감지 → 발화 → ASR(en)
        A->>BR: utterance (turn 7, index 1, en)
        BR->>P: utterance
        BR->>B: utterance
        P->>P: 수신 검증 → en≠ko → MT → TTS → 이어폰, 화면에 원문·번역문
        B->>B: 수신 검증 → en=en → TTS → 이어폰, 화면에 원문
    end
    rect rgb(254,242,242)
        Note over UA,B: ③ 본인 반납
        UA->>A: 버튼 (본인 반납)
        A->>BR: floor_release (turn 7, self)
        BR->>P: floor_release
        P->>BR: floor_state (speaker=없음)
    end
```

| 단계 | 어디서 | 무엇 | 요구사항 | 지연 구간 (N-02) |
|---|---|---|---|---|
| 1 | 발언 단말 | 버튼 → 요청 → 진행자 승인 → 발언권 상태 수신 → 마이크 개방 | F-07, F-08, F-09 | 지연 측정 밖 |
| 2 | 발언 단말 | 말소리 → VAD가 쉼을 잡아 발화를 끊음 | F-01, D-05 | ① 쉼 대기 |
| 3 | 발언 단말 | 발화 오디오 → ASR → 원문. 빈 결과·할루시네이션은 버림 | F-01 | ② ASR |
| 4 | 발언 → 브로커 → 수신 | 발화 원문 메시지(텍스트) | F-04, IF-M07 | ③ 전송 |
| 5 | 수신 단말 | 수신 검증 7단계(중복·세션·발언권·끼어들기·자기 발화·언어) | F-04, F-05, §5.1 | — |
| 6 | 수신 단말 | 언어가 다르면 MT, 같으면 건너뜀 | F-02, F-13 | ④ MT 첫 조각 |
| 7 | 수신 단말 | TTS 재생 큐 → 스트리밍 합성 → 이어폰 | F-03, F-06 | ⑤ TTS 첫 소리 |
| 8 | 수신 단말 | 화면 앱에 발화자·원문·번역문 | F-11 | — |

한 발언 안에서 2~3단계를 쉼마다 되풀이한다. 발언이 끝나는 방법은 반납(본인 반납·시간 초과)과 회수(진행자 회수·끼어들기·연결 끊김·세션 종료)뿐이다(F-07).

### 2.3 단말 내부 구성

> ⚠️ 백엔드를 A(단말 간 조정)와 B(단말 안 입출력)로 나누는 안은 [backend-split.md](../04-architecture/backend-split.md)(브랜치 -12, 10/15)의 **제안이고 합의 전**이다. 합의되면 ⚠️를 지운다(§13.3).

**프로세스**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart TB
    subgraph PI["단말 한 대"]
        subgraph BE["백엔드 프로세스 (Python, asyncio 루프 하나)"]
            CTRL["control/ (백엔드 A)<br/>발언권 상태 머신 · 수신 판정 · 세션<br/>MQTT 클라이언트 · 끊김 감지"]
            CON["contract/<br/>A↔B 계약 (IF-C01~C13)"]
            DEV["device/ (백엔드 B)<br/>GPIO · 오디오 · 재생 큐<br/>HTTP·WS 서버 · 설정·로그 · 워커 관리"]
            CTRL <--> CON <--> DEV
        end
        PAHO["paho 스레드"] -->|call_soon_threadsafe| CTRL
        GPIOT["gpiozero 콜백 스레드"] -->|call_soon_threadsafe| DEV
        ASR["ASR 워커 프로세스"]
        MT["MT 워커 프로세스"]
        TTS["TTS 워커 프로세스"]
        DEV <-->|IF-A01| ASR
        DEV <-->|IF-A02| MT
        DEV <-->|IF-A03| TTS
        UI["화면 앱<br/>Chromium 키오스크"] <-->|"127.0.0.1 HTTP + WS (§5.2)"| DEV
        MOSQ["mosquitto<br/>(진행자 역할일 때만)"]
        NM["NetworkManager 핫스팟<br/>(진행자 역할일 때만)"]
    end
    PAHO <-->|MQTT| MOSQ

    classDef ctrl fill:#EFF6FF,stroke:#3B82F6,stroke-width:1.5px,color:#1E3A8A
    classDef dev fill:#F0FDFA,stroke:#14B8A6,stroke-width:1.5px,color:#134E4A
    classDef contract fill:#FFFFFF,stroke:#64748B,stroke-width:1.5px,stroke-dasharray:5 3,color:#1E293B
    classDef thread fill:#FAFAF9,stroke:#A8A29E,stroke-width:1px,stroke-dasharray:3 3,color:#44403C
    classDef asr fill:#FDF4FF,stroke:#D946EF,stroke-width:1.5px,color:#701A75
    classDef mt fill:#F5F3FF,stroke:#8B5CF6,stroke-width:1.5px,color:#4C1D95
    classDef tts fill:#FFF5F7,stroke:#FB7185,stroke-width:1.5px,color:#9F1239
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    classDef net fill:#FFFBEB,stroke:#F59E0B,stroke-width:1.5px,color:#78350F
    class CTRL ctrl
    class DEV dev
    class CON contract
    class PAHO,GPIOT thread
    class ASR asr
    class MT mt
    class TTS tts
    class UI ui
    class MOSQ,NM net
    style PI fill:#FCFCFD,stroke:#CBD5E1,stroke-width:1.5px,color:#1E293B
    style BE fill:#F5F9FF,stroke:#93C5FD,stroke-width:1.5px,color:#1E3A8A
    linkStyle 8 stroke:#F59E0B,stroke-width:2px
```

| 요소 | 내용 | 근거 |
|---|---|---|
| 백엔드 프로세스 | 모든 이벤트(MQTT 수신, 버튼, 화면 조작, 타이머, 모델 결과)를 asyncio 루프 하나로 모으고, 상태는 그 루프 안에서만 바꾼다. 다른 스레드에서는 `loop.call_soon_threadsafe`로 넘긴다 | [조사] python-backend §3, backend-split A-11 |
| 모델 워커 | ASR·MT·TTS를 각각 별도 프로세스로 띄운다. 루프 안에서 추론하면 MQTT·화면·타이머가 멈춘다. 워커가 죽으면 백엔드가 다시 띄운다 ⚠️ (자식 프로세스 vs systemd 유닛 → D-68) | [조사] python-backend §4·§6, backend-split B-11, N-06-R4 |
| 화면 앱 | React + Vite 정적 빌드(`dist/`)를 백엔드가 HTTP로 서빙. Chromium 키오스크가 `127.0.0.1`에 붙는다. Pi에는 Node.js가 필요 없다 | C-10, C-11, [조사] frontend-kiosk-ui |
| mosquitto·핫스팟 | 진행자 역할로 부팅했을 때만 켠다. 진행자 단말 백엔드도 `localhost`로 같은 브로커에 붙는다 | ADR-0005, mqtt-protocol §1 |

**오케스트레이션 두 층** (§1.6)

| 층 | 누가 | 코드 위치 (제안 ⚠️) |
|---|---|---|
| 단말 간 | 진행자 단말이 발언권을 결정하고 결과를 알린다. 모든 단말이 수신 판정을 한다 | `control/` (백엔드 A) |
| 단말 안 | 각 단말이 마이크·ASR·MT·TTS·재생·버튼·LED·화면을 잇는다 | `device/` (백엔드 B) |

**백엔드 A·B 경계** (제안 ⚠️)

| | 백엔드 A — 단말 간 조정 | 백엔드 B — 단말 안 입출력 |
|---|---|---|
| 감추는 결정 | 단말들이 어떻게 합의하는가 | 이 단말이 바깥과 어떻게 주고받는가 |
| 맡는 것 | A-1 발언권 상태 머신, A-2 발언권 1개 보장, A-3 대기열, A-4 진행자 권한, A-5 LED 패턴 결정, A-6 MQTT 프로토콜, A-7 MQTT 클라이언트(전송 계층 감싸기), A-8 두절 감지·단말 번호 중복 경고, A-9 수신 판정, A-10 세션 관리, A-11 단말 안 뼈대, A-12 가상 단말 | B-1 GPIO, B-2 오디오 입출력(마이크 개방·차단, VAD·무입력 감지 연결, 이어폰 출력), B-3 ASR 호출, B-4 MT 호출, B-5 TTS 호출, B-6 TTS 재생 큐, B-7 HTTP 서버, B-8 WebSocket, B-9 REST(설정·로그), B-10 SQLite, B-11 모델 워커 관리 |
| 쓰지 않는 것 | 오디오, 모델, 하드웨어 라이브러리 | MQTT, 발언권 규칙 |
| Pi 필요 | 없음(노트북에서 개발·검증) | GPIO·오디오(GPIO는 MockFactory로 대신) |
| 담당 (제안) | 상해 | 이정범 |

- 둘이 주고받는 것은 `contract/`의 13가지뿐이다(§5.5 IF-C01~C13. C12·C13은 콜드 리드에서 더함 ⚠️).
- 경계 확인: A 폴더는 `gpiozero`·`sounddevice`·`moonshine`·`litert` 등을 import하지 않고, B 폴더는 `control`을 import하지 않는다(backend-split §8의 검사 명령).
- 착수 전에 정할 것: D-30(무음 타이머 주체), D-31(끼어들기 때 재생 중 발화), D-32(반납 직전 마지막 발화), D-33(설정 저장 위치), D-34(진행자 단말 LED), D-35(재생 큐 한도).

### 2.4 기술 스택

| 영역 | 명세가 고정한 것 [명세 p.2] | 팀 선택·현재 상태 | 미정 |
|---|---|---|---|
| OS | Raspberry Pi OS 64-bit, 전 단말 동일 이미지 | 2026-10-06 이미지(Debian 13 trixie, 커널 6.18.50, Python 3.13.5) [실측 10/15] | 골든 이미지·업데이트 금지 시점(§7) |
| 배포 | systemd 자동 등록, Shell Script | — | 부팅 순서·워커 유닛 방식 D-68 |
| 무선망 | 진행자 단말 Wi-Fi SoftAP(hostapd + dnsmasq), 내장 Wi-Fi만 | NetworkManager 대체 허용 [멘토 #1], `network-manager` 1.52.1 설치됨 | D-16 |
| 단말 간 통신 | MQTT(mosquitto) pub/sub | MQTT 5.0, paho-mqtt 2.x, JSON ([mqtt-protocol v1](../04-architecture/mqtt-protocol.md)) | paho 2.x × Python 3.13 확인(-20), D-07·D-08 |
| ASR | Moonshine ASR | 영어 Moonshine, 한국어 미정 | D-12, D-36 |
| MT | LiteRT-LM(XNNPACK CPU) + Gemma 4 E2B `.litertlm`, 기반 `gemma-translator` 포크 | `litert-lm` 0.13.1 고정(업스트림) | D-14, F-02 미정 |
| TTS | Moonshine-voice, Kokoro TTS(스트리밍 합성) | 영어 Kokoro, 한국어 미정 | D-13, D-44 |
| GPIO | gpiozero | `python3-gpiozero` 2.0.1 + `python3-lgpio`(Pi 5) 설치됨 | 핀 배정(§5.4) |
| 백엔드 | Python(HTTP + WebSocket, MQTT 클라이언트, GPIO 제어) | asyncio 단일 루프 | 웹 프레임워크 D-69 |
| 화면 앱 | TypeScript, React + Vite, 소형 디스플레이, Chromium 키오스크 | 480x320 고정 시안(브랜치 -15), `chromium` 155, `labwc`(Wayland) | 해상도 D-59 |
| DB | 팀 선정(SQLite 등) | — | D-24 |
| 저장소 | SSAFY GitLab | `develop` 기준, 스토리 브랜치 → MR | 화면 앱 통합 브랜치 `dev-front` D-79 |

### 2.5 하드웨어 구성과 보유 현황

**단말 한 대의 구성** [명세 p.2]

| 부품 | 명세 | 우리 것 | 상태 (10/19) |
|---|---|---|---|
| 본체 | Raspberry Pi 5 (8GB), 3대 이상 | Pi 5 Model B Rev 1.1 8GB, `ssafy-01~03` | ✅ 3대 수령(10/13), OS 설치(10/15), SSAFY_202 접속·SSH 확인(10/19) |
| 저장장치 | — | microSD 64GB | ✅ (R-16 해소) |
| 화면 | 480x320 터치 디스플레이 | Waveshare 3.5" HDMI LCD, 저항막 터치(ADS7846) | ✅ 터치 동작(10/15). HDMI가 800x480으로 잡힘 → D-59 |
| 버튼 | 물리 버튼 | 미정 | 🟨 구매 요청(10/13). 핀은 27~40번 구간(§5.4) |
| LED | RGB LED | 공통 음극형이어야 함(3.3V 핀이 덮임) | 🟨 구매 요청 |
| 마이크 | 윈드스크린 장착 핀마이크(풍절음) | 클립 마이크 달린 유선 이어폰 3 (윈드스크린 없음) | 🟨 지향성·윈드스크린 마이크 미확보(N-04) |
| 오디오 입출력 | — (Pi 5에 아날로그 입력·3.5mm 잭 없음, R-13) | USB 오디오 인터페이스 | 🟨 구매 요청 |
| 이어폰 | 단일 이어폰 또는 골전도. 양쪽 귀 차폐 금지 | 받은 이어폰이 한쪽형인지 미확인 | ❓ (C-16) |
| 전원 | 리튬이온 배터리 팩 + 5V 5A 이상 부스트 | 개발용 27W PD 어댑터 3 | ⛔ 배터리·부스트 미확보 → N-07 시험 막힘 |
| 냉각 | — | 액티브 쿨러 | 🟨 구매 요청 (R-09) |

**보드 대장** ([infra/devices.md](../../infra/devices.md), 브랜치 -16)

| 라벨 | 호스트 이름 | 부트로더 | 비고 |
|---|---|---|---|
| 1번 | `ssafy-01` | 2026-05-11 | 버전 고정표 기준 보드. 라벨은 단말 번호가 정해지면(D-11) 같은 값으로 바꾼다 |
| 2번 | `ssafy-02` | 2026-05-11 (10/19) | |
| 3번 | `ssafy-03` | 2026-05-11 (10/19) | |

- 실기기는 3대뿐이다. 4번째 이후 단말은 노트북에서 띄우는 가상 단말(A-12)로 대신하고, 6명이 3대를 나눠 쓴다(R-17 기기 배분표).
- 버튼·LED·배터리 연결과 케이스 가공은 실습코치 확인 뒤에 한다. 납땜 없이 스태킹 헤더·브레드보드로 연결한다(C-18, R-18).

---

## 3. 기능 요구사항 (F-01 ~ F-14)

카드 형식은 §0.3. 요구사항 문장은 `-Rn`, 완료 기준은 `-ACn`이다.

### F-01 음성 인식(ASR)

> 발언 중인 단말은 마이크 소리를 단말 설정 언어로 받아 적어, 쉼으로 자른 발화마다 원문 하나를 만든다. 빈 결과나 지어낸 말은 내보내지 않는다.

**원문**
- "ASR(자동 음성인식): 발화자 음성을 단말에서 실시간 텍스트로 변환 (단말 설정 언어 기준)" [명세 p.1]
- "음성인식: Moonshine ASR" [명세 p.2]
- "윈드스크린 장착 핀마이크(풍절음 대응)" [명세 p.2]
- "모든 AI 처리는 온디바이스(CPU)에서 동작" [명세 p.3]

**멘토 결정**
- 현장의 가장 큰 문제는 소음이다. 잡음이 들어가면 ASR이 없는 말을 지어낸다(할루시네이션). 지향성 마이크로 입 소리만 받는다. [멘토 #1] → N-04
- 시간 초과 = 마이크에 입력 없이 **10초**. 무음은 이 카드의 VAD가 잰다. [멘토 #1] → F-07-R10, ADR-0003
- 단말끼리는 **텍스트로만** 통신한다. [멘토 #1]
- 오픈소스의 상업적 사용 제한(Moonshine 한국어 모델의 비상업 라이선스)은 관련 서류를 이메일로 보내면 멘토가 검토해 MM으로 알려 준다. **라이선스 때문에 사용이 제한되면 다른 모델로 대체해도 된다.** [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 전송 단위는 발화다. 발언 하나를 짧은 쉼으로 잘라 발화마다 인식하고 바로 보낸다 | ADR-0001 | accepted. 쉼 길이·최대 길이는 ❓ D-05 (#02 답 없음 ⚠️) |
| 버튼은 누를 때마다 상태가 바뀐다(누르는 동안만 말하는 방식이 아니다). 발언 안의 발화 경계는 **VAD로만** 정한다 | 명세 F-08, ADR-0001, backend-split §2 | 확정. ⚠️ 조사 문서 여러 곳이 "버튼으로 발화 종료" 전제 → 부록 C.3 |
| 인식 언어는 단말 설정 언어 하나로 고정. 자동 언어 감지는 하지 않는다 | 명세 "단말 설정 언어 기준" | 확정 |
| 한국어 1순위 Moonshine `tiny-ko`(비스트리밍), 백업 sherpa-onnx 스트리밍 zipformer 한국어 | [조사] asr-moonshine §6 | ⚠️ D-12. 라이선스 때문이면 대체 허용 [멘토 #2], 품질 때문의 대체는 #02 답 없음 |
| 영어는 Moonshine 스트리밍 모델(MIT). 크기는 실측으로 고른다 | [조사] asr-moonshine §3 | ❓ D-37 |
| 할루시네이션 4중 방어: ① VAD 게이트 ② 최소 길이·에너지 ③ 디코딩 토큰률 상한 ④ 반복 제거 + 블랙리스트 | [조사] audio-frontend §4, Barański 2025 | ⚠️ 제안. 값은 D-38 |
| 빈 결과·필터에 걸린 발화는 백엔드 A에 넘기지 않는다 | backend-split B-3, mqtt-protocol §4.6 | 제안(backend-split 합의 전) |
| 원문 최대 500자 | mqtt-protocol §4.6 | ⚠️ ③과 확인 |
| 무음 10초 타이머: B가 "무음 한도 도달"을 한 번 보내고, 한도 값은 A가 마이크 열기 지시에 싣는다 | 안건 1-B | ❓ D-30 (추천) |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-01-R1 | 단말은 단말 설정 언어(§6.1)의 ASR 모델 하나로만 인식해야 한다. 자동 언어 감지를 하면 안 된다. 발화 원문의 언어 값은 이 설정값이어야 한다. |
| F-01-R2 | 단말은 백엔드 A의 마이크 지시(IF-C07)가 `OPEN`인 동안에만 마이크 소리를 인식에 넣어야 한다(F-07-R5). `CLOSE`를 받으면 D-04 시간 안에 새 소리를 받지 않아야 한다. |
| F-01-R3 | 마이크가 열려 있는 동안 말소리 뒤에 D-05의 쉼 길이 이상 무음이 이어지면 그때까지의 말을 **발화 하나로 확정**해야 한다. 발화 경계는 VAD로만 정한다(버튼으로 발화를 끝내지 않는다) [ADR-0001]. |
| F-01-R4 | 발화 길이가 D-05의 최대 길이(잠정 15초 ⚠️ = Moonshine `vad_max_segment_duration` 기본값)를 넘으면 쉼이 없어도 그 자리에서 확정하고, 이어지는 말은 다음 발화로 받아야 한다. |
| F-01-R5 | 확정된 발화만 내보내야 한다. 인식 도중의 잠정 텍스트는 다른 단말에 보내면 안 된다 ⚠️ [ADR-0001 "발화가 끝날 때마다"]. |
| F-01-R6 | 발화 하나의 인식이 끝나면 원문·언어·계측 시각(R17)을 백엔드 A에 **발화 텍스트**(IF-C03) 하나로 넘겨야 한다. 발언 번호·발화 번호는 A가 붙인다(IF-M07). |
| F-01-R7 | 원문이 비었거나(공백·문장부호만 남음) 할루시네이션 필터(R8~R11)에 걸린 발화는 **A에 넘기지 않아야 한다**(→ F-04가 참조). 버린 발화는 사유·길이·텍스트를 디버그 로그에 남겨야 한다. |
| F-01-R8 | (VAD 게이트) VAD가 말소리로 판정하지 않은 구간은 인식 모델에 넣지 않아야 한다. |
| F-01-R9 | (최소 길이·에너지) 발화 길이가 최소 길이(잠정 0.3~0.5초 ⚠️) 미만이거나 평균 에너지가 임계(잠정 -45 dBFS ⚠️) 미만이면 버려야 한다. 값은 D-38. |
| F-01-R10 | (토큰률 상한) 인식 디코딩에 초당 출력 ASR 디코더 토큰 상한을 걸어야 한다. 출발값: 한국어 13.0, 영어 6.5(라이브러리 기본) [조사]. |
| F-01-R11 | (반복·블랙리스트) 같은 어구가 3번 넘게 반복되면 반복분을 지우고 ⚠️, 언어별 블랙리스트 문장과 완전히 같은 원문은 버려야 한다. 블랙리스트는 **우리 녹음에서 실제로 나온 문장으로만** 만든다(추측으로 채우지 않는다). |
| F-01-R12 | 원문은 500자 이하여야 한다 ⚠️(IF-M07). 넘으면 500자에서 자르고 로그를 남긴다 ⚠️. R4 최대 길이로 넘지 않는지 T-ASR-05에서 확인한다. |
| F-01-R13 | 마이크가 열려 있는 동안 **VAD 기준** 말소리가 없는 시간을 재고, 한도(10초 [멘토 #1])에 이르면 **무음 신호**(IF-C04)를 한 번 보내야 한다. 소리 크기(에너지)만으로 말소리를 판정하면 안 된다(공사장 소음이면 타이머가 끝없이 다시 시작된다 [조사]). 발화가 진행 중(말소리 시작~확정)일 때는 무음 시간을 세지 않는다. 신호 형식·주체는 D-30. |
| F-01-R14 | 마이크 닫기 지시를 받으면 진행 중이던 발화를 그 자리에서 확정해 A에 넘겨야 한다. 보낼지 말지는 A가 정한다(본인 반납 D-32, 회수는 보내지 않음 F-04-R4). |
| F-01-R15 | ASR 모델은 이미지에 미리 넣고 부팅 때 로컬 경로에서 읽어 상주시켜야 한다. 실행 중 다운로드를 시도하면 안 된다(N-01-R2). |
| F-01-R16 | Moonshine 비영어 모델(한국어 `tiny-ko` 등, Moonshine Community License 비상업)을 쓰려면 라이선스 서류를 멘토에게 보내 검토 답을 받아야 한다 [멘토 #2]. 쓰게 되면 라이선스 사본과 "Powered by Moonshine AI" 표기를 저장소·운용 가이드·발표 자료에 넣어야 하고, 사용이 제한된다는 답이면 대체 모델로 바꾼다(D-12). |
| F-01-R17 | 발화마다 말소리 시작·끝(VAD 판정), 발화 확정, 인식 완료 시각을 monotonic 시계로 재서 N-02 계측 로그에 남겨야 한다. |

**동작 — 마이크에서 발화 텍스트까지**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart LR
    MIC["핀마이크 + 윈드스크린<br/>IF-H03"] --> CAP["USB 오디오 캡처<br/>(백엔드 B)"]
    CAP --> NS{"잡음 억제<br/>D-54"}
    NS --> RS["16kHz mono float32"]
    RS --> VAD["VAD<br/>(Moonshine 내장 Silero)"]
    VAD -- 말소리 --> ASR["Moonshine 인식<br/>ko / en"]
    VAD -- "말소리 없음 10초" --> SIL["무음 신호<br/>IF-C04 → A"]
    ASR --> FLT["할루시네이션 필터<br/>길이·에너지·반복·블랙리스트"]
    FLT -- 통과 --> OUT["발화 텍스트 IF-C03<br/>→ A → IF-M07"]
    FLT -- "빈 결과·걸림" --> LOG["디버그 로그만"]

    classDef hw fill:#FFF7ED,stroke:#FB923C,stroke-width:1.5px,color:#7C2D12
    classDef dev fill:#F0FDFA,stroke:#14B8A6,stroke-width:1.5px,color:#134E4A
    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef asr fill:#FDF4FF,stroke:#D946EF,stroke-width:1.5px,color:#701A75
    classDef ctrl fill:#EFF6FF,stroke:#3B82F6,stroke-width:1.5px,color:#1E3A8A
    classDef ok fill:#F0FDF4,stroke:#22C55E,stroke-width:1.5px,color:#14532D
    classDef warn fill:#FEE2E2,stroke:#DC2626,stroke-width:2px,color:#7F1D1D
    class MIC hw
    class CAP,RS dev
    class NS decide
    class VAD,ASR,FLT asr
    class SIL ctrl
    class OUT ok
    class LOG warn
    linkStyle 7 stroke:#22C55E,stroke-width:2px
    linkStyle 8 stroke:#EF4444,stroke-width:1.5px,stroke-dasharray:4 3
```

ASR 쪽(백엔드 B의 오디오 어댑터 + ASR 워커)의 상태

| 상태 | 들어가는 때 | 하는 일 | 나가는 때 |
|---|---|---|---|
| 닫힘 | 부팅, 마이크 닫기 지시 | 들어온 소리를 버린다 | 마이크 열기 지시 → 열림·무음 |
| 열림·무음 | 마이크 열기 지시, 발화 확정 직후 | 무음 시간을 센다. 한도에 이르면 무음 신호 1회(상태는 그대로, 마이크는 A가 닫는다) | 말소리 시작 → 발화 중 / 닫기 지시 → 닫힘 |
| 발화 중 | VAD가 말소리 시작 판정 | 소리를 인식 모델에 넣는다. 무음 시간은 세지 않는다 | 쉼 D-05 · 최대 길이 → 확정 후 열림·무음 / 닫기 지시 → 확정 후 닫힘 |

Moonshine 이벤트와 우리 처리 (0.1.5 문서 기준 ⚠️ 0.0.65에 있는지는 D-36)

| Moonshine | 우리 처리 |
|---|---|
| `LineStarted` | 발화 중으로. 무음 시간 멈춤, `speech_start` 기록 |
| `LineUpdated` / `LineTextChanged` | (영어 스트리밍만) 잠정 텍스트. 내보내지 않는다(R5). 무음 시간을 다시 0으로 |
| `LineCompleted` | `seg_final`·`asr_done` 기록 → 필터 → 발화 텍스트 또는 버림 |
| `transcriber.stop()` | 진행 중 라인을 `LineCompleted`로 확정(R14, 시간 초과 직전 마지막 발화) |

❓ 한국어 비스트리밍 모델에서 말이 시작될 때 `LineStarted`가 바로 오는지는 확인 전이다(오지 않으면 무음 시간 판정에 별도 VAD가 필요) → T-ASR-06.

예: 영어 단말 A가 "Where is the exit? (0.6초 쉼) Turn left at gate three."라고 말하고 D-05 쉼 길이가 0.5초면 발화 2개(index 1, 2)가 나간다. 쉼 길이가 0.8초면 발화 1개다.

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 쉼 없이 최대 길이를 넘게 말함 | 최대 길이에서 강제 확정하고 이어서 다음 발화로 받는다. 경계에서 단어가 잘릴 수 있다 | R4, D-05 |
| 한 문장 안에서 D-05보다 긴 쉼 | 한 문장이 두 발화로 갈린다. 받는 단말은 따로 번역하므로 뜻이 바뀔 수 있다 | ADR-0001 결과 |
| 말하는 도중 회수됨 | 확정해서 A에 넘김 → A가 보내지 않음 | R14, F-04-R4 |
| 본인 반납 직전 마지막 발화 | 확정해서 넘김 → 보낼지는 D-32 (추천: 보낸 뒤 반납) | R14, D-32 |
| 승인 뒤 10초 동안 말하지 않음 | 무음 신호 1회 → A가 시간 초과 반납 | R13, F-07-R10, D-30 |
| 현장 소음이 VAD에 말소리로 잡힘 | 무음 시간이 계속 다시 시작돼 시간 초과가 나지 않고, 소음이 인식되어 할루시네이션 위험. `vad_threshold` 상향·필터로 막고, 마지막 방어는 진행자 회수 | N-04, D-38 |
| 설정 언어와 다른 언어로 말함 | 설정 언어 모델로 인식해 엉뚱한 원문이 나간다. 막지 않는다. 자기 화면에 원문을 보이면(D-10) 본인이 알아챈다 ⚠️ | R1 |
| 앞사람 발화가 자기 이어폰에서 아직 재생 중일 때 발언 시작 | 이어폰 소리가 자기 마이크로 새어 들어 인식될 수 있다. CPU도 ASR·MT·TTS가 나눠 쓴다 | ❓ D-40 |
| 입력 클리핑 | 설치 때 캡처 게인을 단말마다 같은 값으로 고정(정상 발화 피크 ≤ -6 dBFS ⚠️) | N-04-R2 |
| 원문 500자 초과 | 500자에서 자르고 로그 ⚠️ | R12 |
| ASR 워커가 죽음 | 백엔드 B가 다시 띄운다(B-11). 그 사이 말은 잃는다. 화면 앱에 오류 표시 ⚠️ | N-06-R4, §5.3 |
| 모델 로드가 끝나기 전에 발언권을 받음 | ❓ D-39 (추천: 준비 전에는 "준비 중" 표시, 버튼 무시) | §5.3 |
| USB 오디오 장치가 없거나 빠짐 | 마이크를 열 수 없음 → 오류 로그·화면 표시. 장치가 돌아오면 다시 연다 ⚠️ | IF-H03 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-01-AC1 | 조용한 실내, 한국어 설정 단말(Pi 5), 발언 중 | 한국어 문장 30개 녹음을 재생 | 발화별 원문 저장, CER 측정·기록(정규화 규칙 고정). 합격선은 D-50 | T-ASR-01 |
| F-01-AC2 | 조용한 실내, 영어 설정 단말, 발언 중 | 영어 문장 30개 녹음을 재생 | WER 측정·기록. 합격선은 D-50 | T-ASR-02 |
| F-01-AC3 | 발언 중, 아무도 말하지 않음 | 무음·바람·공사장 소음을 각 5분 재생 | A로 넘어간 발화 **0건**(5분당 0회) | T-ASR-03 |
| F-01-AC4 | 발언 중 | "문장 + 쉼 + 문장" 녹음을 쉼 200/400/600/800ms로 재생 | 쉼 길이 설정마다 발화 개수, 잘못 잘린 문장 수, 말 끝 → 발화 확정 시간 기록. D-05 추천값 도출 | 신규 T-ASR-04 |
| F-01-AC5 | 발언 중 | 쉼 없이 20초 넘게 낭독 | 최대 길이에서 강제 확정, 경계에서 빠진 단어 수 기록, 원문 최대 길이 기록(500자 이하인지) | 신규 T-ASR-05 |
| F-01-AC6 | 마이크 열림 | (a) 조용히 10초 (b) 공사장 소음만 10초 (c) 8초 간격으로 짧게 말하기 1분 | (a)(b) 무음 신호 1회, 마이크를 연 뒤 10초 ± 잠정 0.5초 ⚠️ (c) 무음 신호 0회 | 신규 T-ASR-06, T-FLOOR-04 |
| F-01-AC7 | 발언 중 | 블랙리스트 문장 재생, 0.2초 기침, 말소리 없이 확정되는 구간 | A로 넘어간 발화 0건, 디버그 로그에 사유 3종 | 신규 T-ASR-07 |
| F-01-AC8 | Pi 5, 화면 앱·MT·TTS 워커 상주 | 한·영 20문장씩 | 발화 확정 → 원문 지연 p50/p90, RTF, 메모리, CPU% 기록(한국어 `tiny-ko`·대안, 영어 크기별) | 신규 T-ASR-08 |
| F-01-AC9 | 유선·외부 Wi-Fi를 끊은 단말 | 부팅 | ASR 모델 로드 성공, 외부 접속 시도 0건 | T-OPS-02 |

**인터페이스**: 모델 래퍼 `asr.stream()` → §5.3 IF-A01 / 발화 텍스트 IF-C03, 무음 신호 IF-C04, 마이크 지시 IF-C07 / 마이크 입력 IF-H03 / A가 보내는 발화 원문 메시지 IF-M07

**구현 참고**
- **moonshine-voice 버전이 API를 가른다** (D-36)
  - 업스트림 고정 0.0.65: `get_model_for_language(lang)` + `Transcriber(...).transcribe_without_streaming(audio_np, 16000)`(비스트리밍, gemma-translator `server.py` L227~261). 내부 매핑 `ko` → `base-ko`(arch `TINY`, URL `tiny-ko`), `en` → `medium-streaming-en` [조사, wheel `download.py` L81~89]. 비영어 모델을 고르면 라이선스 경고를 출력한다(L417~421).
  - 문서 기준 0.1.5: `Transcriber(model_path, model_arch).add_audio(chunk, sample_rate)`(mono만, 블록 길이 자유), 이벤트 `LineStarted → LineUpdated/LineTextChanged → LineCompleted`(Started·Completed는 발화마다 정확히 1회), `stop()`이 진행 중 라인을 확정, `models_from()`으로 로컬 경로. "메서드 형태는 실측 시 확인" [조사 asr-moonshine §4].
- VAD 옵션 [조사]: `vad_threshold` 0.5(0이면 끔, 현장은 0.6~0.7부터 실측), `vad_window_duration` 0.5s, `vad_look_behind_sample_count` 8192, `vad_max_segment_duration` 15s, `update_interval` 0.5s, `skip_transcription`(VAD만), `max_tokens_per_second` 기본 6.5 / 한국어 13.0 권고.
- ⚠️ Moonshine 옵션에는 "쉼을 몇 ms 기다릴지"(Silero의 min_silence 같은 값)가 직접 없다. `vad_window_duration`·`vad_threshold`로 간접 조절하고, 안 되면 Silero VAD 단독(`silero-vad[onnx-cpu]`, 30ms 블록 1ms 미만 [조사])으로 분절해 발화 단위로 인식한다(D-05).
- 캡처: `sounddevice`(PortAudio). 이미지에 `libportaudio2`가 아직 없다 [실측 10/15] → 설치하고 버전 고정표에 적는다(N-08). 콜백에서는 복사해서 버퍼에 넣기만 한다. `blocksize`를 명시한다(16kHz 512 = 32ms, 조사 문서 권장 20~30ms). int16은 `/32768.0`으로 float32로 바꾼다.
- 오디오 스택: 이미지가 데스크톱(stage4)이고 PipeWire 1.4.2가 돈다 [실측 10/15]. 백엔드는 사용자 서비스로 돌리고 `XDG_RUNTIME_DIR`을 넘긴다. 장치는 번호가 아니라 카드 이름으로 고른다.
- 리샘플: USB 마이크가 48kHz면 16kHz로 바꾼다(`soxr` 스트리밍 리샘플러 또는 `scipy.signal.resample_poly(x, 1, 3)`). 잡음 억제(RNNoise)를 쓰면 48kHz에서 억제한 뒤 바꾼다.
- 무음 감지 예시: `IdleWatchdog`(0.2초마다 `time.monotonic()` 확인, `IDLE_TIMEOUT=10.0`, 보조 `ENERGY_DBFS_MIN=-45.0`) [조사 audio-frontend §6]. asyncio라면 `loop.call_later` + `TimerHandle.cancel()`.
- 블랙리스트 파일: `hallucination_blacklist.ko.txt` / `.en.txt` [조사 audio-frontend §4]. 무음·바람·기계음 각 5분을 넣어 나온 문장을 모은다.
- 측정: Moonshine 코어 `benchmark --model-arch <arch> --wav-path <wav>`.
- 수치 [조사, 깨끗한 낭독 음성]: 한국어 `tiny-ko`(26~27M) CER CV17 14.94 / FLEURS 8.9 / Zeroth 5.72, 같은 표 Whisper small 12.32 / 8.47 / 8.82(논문 Table 9). 잡음 강건 구간은 SNR 20dB까지. 영어 Pi 5 지연(VAD 종료 → 최종 텍스트, 빌드 최적화 전): Tiny Streaming 237ms, Small Streaming 527ms, Medium Streaming 802ms. **한국어 `tiny-ko`의 Pi 5 지연·RTF·메모리는 공개값 없음.**
- 대안 [조사]: sherpa-onnx `streaming-zipformer-korean-2024-06-16`(스트리밍, int8, KsponSpeech 데이터 이용 조건 ❓), `zipformer-korean-2024-06-24`(비스트리밍), SenseVoice-Small(FunASR 커스텀 라이선스), whisper.cpp(Pi 5 지연 수 초 → 제외).

**먼저 알아야 할 것**: 샘플레이트·PCM·리샘플·콜백과 버퍼 → [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §1~4·§6~8 / VAD 대기가 곧 지연 → [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) §2, [noise-silero-vad.md](../02-research/papers/noise-silero-vad.md) / Moonshine API·옵션·라이선스 → [asr-moonshine.md](../02-research/tech/asr-moonshine.md) / 4중 방어·무음 10초 → [audio-frontend.md](../02-research/tech/audio-frontend.md) §2·§4·§6 / 한국어 tiny 근거 → [asr-flavors-of-moonshine.md](../02-research/papers/asr-flavors-of-moonshine.md), [asr-moonshine.md(논문)](../02-research/papers/asr-moonshine.md) / 환각 근거 → [noise-whisper-nonspeech-hallucination.md](../02-research/papers/noise-whisper-nonspeech-hallucination.md) / CER 정규화 → [eval-wer-cer-normalization.md](../02-research/papers/eval-wer-cer-normalization.md) / 원본 STT 코드 → [gemma-translator-walkthrough.md](../03-cs/backend/gemma-translator-walkthrough.md)

**미정**: D-04 마이크 닫힘 허용 시간 · D-05 쉼 길이·최대 길이 · D-12 한국어 ASR 모델 · D-29 평가 데이터 · D-30 무음 타이머 주체 · D-32 반납 직전 발화 · D-36 · D-37 · D-38 · D-40 · D-39 · D-50

**담당·일정**: ③④ 차서영(모델·VAD·필터·무음 감지·IF-A01) · 오디오 어댑터와 호출(B-2·B-3)은 이정범 ⚠️(backend-split 합의 전) · M1 (~10/30, 가정 ⚠️ D-01) · 에픽 S15P31E111-1 온디바이스 통역 파이프라인

---

### F-02 기계 번역(MT)

> 받은 원문의 언어가 내 언어와 다를 때만 단말 안의 Gemma 4 E2B로 번역하고, 번역문을 조각으로 흘려 바로 TTS에 넘긴다. 같으면 번역하지 않고 원문을 TTS로 보낸다.

**원문**
- "MT(기계번역): 수신 원문이 자신의 언어와 다를 경우에만 번역 수행 (한→영, 영→한)" [명세 p.1]
- "번역 부하는 각 단말에 분산되며 동시 발화가 1명이므로 단말당 항상 1건만 처리, 동일 언어 간에는 번역 없이 TTS만 수행" [명세 p.3]
- "기반 오픈소스: google-gemma/gemma-translator (Apache-2.0) 포크 및 확장" / "온디바이스 LLM 추론 런타임: LiteRT-LM (XNNPACK CPU 가속)" / "번역 모델: Gemma 4 E2B (유효 2.3B 파라미터, .litertlm 포맷, 피크 메모리 약 1.4GB)" [명세 p.2]
- 산출물 "통합 단말 소프트웨어 (전 단말 공통 — ASR·MT·TTS 온디바이스 파이프라인, 발화·수신 처리, 역할·언어 설정)" [명세 p.3]

**멘토 결정**
- 번역 지연 **1~2초**. 목표 시간을 먼저 맞추고 품질을 개선한다. [멘토 #1] → N-02 (해석은 #02 답 없음 ⚠️ D-49)
- 중간 점검에서 보는 것: **gemma-translator가 Pi에서 동작**. [멘토 #1] → F-02-AC1
- 팀들이 가장 많이 막히는 곳은 이식이다. 버전이 조금만 달라도 안 된다. [멘토 #1] → N-08
- AI 가속 HAT·양자화는 오히려 환영. [멘토 #1] / 사양이 부족하면 멘토에게 알려 달라(추가 지원 가능성). [멘토 #2] → D-15

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 번역은 받는 단말이 한다(단말 사이에는 원문만) | F-04, [멘토 #1] 텍스트로만 | 확정 |
| 번역문만 출력한다(원본의 JSON 래핑 제거). 스트리밍으로 받는다 | [조사] gemma-translator §7, litert-lm §6 (JSON 래핑만 약 1초) | ⚠️ 제안(지연 때문에 사실상 필수) |
| 프롬프트는 화면 앱이 아니라 백엔드 쪽 템플릿 한 곳. 언어는 변수 | [조사] gemma-translator §7 | 제안 |
| 모델은 부팅 때 한 번 로드해 상주. MT 워커 프로세스 1개, 한 번에 1건 | 명세 p.3, A-01, [조사] speech-pipeline-latency §4.3 | 제안(B-11) |
| `litert-lm` 0.13.1(업스트림 고정)로 재현하고, 실측 이득이 있을 때만 올린다 | [조사] gemma-translator §8 #3 | ⚠️ 조사 문서의 "멘토 지침대로 0.13.1"은 근거 없음(멘토는 버전을 지정하지 않음) → 부록 C.3 |
| 호출 방식: 1~2주차 `litert-lm serve` + SSE로 재현, 3주차 이후 Python API 검토 | [조사] litert-lm §2.2 | ❓ D-41 |
| 이식 실패 시 llama.cpp + GGUF(같은 Gemma 4 E2B) | porting-checklist §5 | ❓ D-14 (#02 답 없음 ⚠️). 공개값상 decode 절반·메모리 약 3배라 1순위 대안인지 재검토 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-02-R1 | 수신 단말은 재생 지시(IF-C08)의 "번역 필요"가 참일 때만 번역해야 한다. "원문 언어 ≠ 내 언어" 판정은 백엔드 A가 한다(F-04-R7, mqtt-protocol §6 #7). |
| F-02-R2 | 원문 언어가 내 언어와 같으면 MT 모델을 부르지 않고 원문을 그대로 TTS에 넘겨야 한다(A-07). |
| F-02-R3 | 번역은 단말 안의 Gemma 4 E2B(`.litertlm`)와 LiteRT-LM CPU 백엔드(XNNPACK)로 해야 한다(C-02, C-04). GPU 백엔드는 쓰지 않는다(Pi 5 GPU가 CPU보다 느림 [조사]). 다른 런타임·모델은 D-14 승인 뒤에만 쓴다. |
| F-02-R4 | 번역 출력은 **번역문만**이어야 한다. JSON 래핑, 머리말("Here is the translation:" 같은 것), 설명, 감싸는 따옴표, 원문 반복을 넣으면 안 된다. 섞여 나오면 TTS에 넘기기 전에 지워야 한다. |
| F-02-R5 | 번역문은 LLM 토큰이 나오는 대로 흘려 받아야 하고, **번역문 조각** 경계(F-03-R3)가 생길 때마다 그 조각을 바로 TTS로 넘겨야 한다. 번역이 끝날 때까지 기다리면 안 된다. |
| F-02-R6 | **언어 코드를 코드에 하드코딩하면 안 된다.** 지원 언어 목록, 언어 코드 ↔ 프롬프트용 언어 이름, 언어별 ASR·TTS 모델 이름은 설정값(§6.1)에서 읽어야 하고, 프롬프트의 원문·목표 언어는 변수여야 한다(→ §9 O-03이 참조). |
| F-02-R7 | 단말은 번역을 **한 번에 1건만** 해야 한다(A-01). 번역 중에 다음 재생 지시가 오면 받은 순서대로 기다리게 해야 한다. 기다리는 발화를 언제 버리는지는 F-06. |
| F-02-R8 | MT 모델은 부팅 때 한 번 로드해 상주시켜야 한다. 발화마다 로드하면 안 되고, 실행 중 다운로드를 시도하면 안 된다(N-01-R2). |
| F-02-R9 | 프롬프트는 템플릿 파일 한 곳에서 관리하고, 쓰인 프롬프트 ID(버전)를 계측 로그에 남겨야 한다. 화면 앱 코드에 프롬프트를 두면 안 된다. |
| F-02-R10 | 번역 중인 발화에 중단 지시(IF-C09, 끼어들기 회수)가 오면 LLM 토큰 생성을 멈추고(잠정 0.5초 안 ⚠️ 근거 없음) 남은 조각을 TTS로 넘기지 않아야 한다. 이미 첫 소리가 나온 발화는 D-31을 따른다. |
| F-02-R11 | 번역이 실패하면(빈 출력, 시간 제한 초과, 원문을 그대로 되풀이(공백·문장부호를 지운 뒤 원문과 같으면 ⚠️, T-MT-07에서 조정), MT 워커 죽음) 그 발화는 음성 재생을 건너뛰고 화면 앱에는 원문을 남겨야 한다 ⚠️. 다음 발화는 정상으로 처리해야 한다. 시간 제한 값과 화면 표시는 D-43. |
| F-02-R12 | 번역 출력 길이에 상한을 걸어야 한다(원문 길이에 비례한 최대 출력 LLM 토큰 수). 상한에 닿으면 생성을 멈추고 로그를 남긴다. 값은 D-42. |
| F-02-R13 | 발화마다 MT 요청·첫 LLM 토큰·첫 조각·완료 시각, 입력·출력 LLM 토큰 수, 프롬프트 ID를 N-02 계측 로그에 남겨야 한다. |
| F-02-R14 | 용어집 항목이 원문에 있으면 F-13 방식으로 프롬프트에 넣어야 한다. |

**동작 — 재생 지시에서 번역문 조각까지**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(239,246,255) 백엔드
        participant A as 백엔드 A
        participant B as 백엔드 B (TTS 재생 큐)
    end
    box rgb(245,243,255) 모델 워커
        participant MT as MT 워커
        participant TTS as TTS 워커
    end
    box rgb(255,247,237) 하드웨어
        participant E as 이어폰
    end
    A->>B: 재생 지시 (원문 en, 번역 필요, ssafy-02, 발언 7, 발화 2)
    B->>B: 적체 판정 (F-06)
    B->>MT: translate(text, en, ko, glossary, utt)
    rect rgb(255,241,242)
        Note over B,E: 첫 조각이 나오자마자 합성·재생 (첫 음성 지연을 줄임)
        MT-->>B: 조각 1 "출구가 어디입니까?"
        B->>TTS: 조각 1
        TTS-->>E: 첫 음성
    end
    MT-->>B: 조각 2 "3번 게이트에서 왼쪽으로 도세요."
    B->>TTS: 조각 2
    MT-->>B: 완료 (출력 LLM 토큰 수, 프롬프트 ID)
```

| 원문 언어 | 내 언어 | 처리 |
|---|---|---|
| `en` | `ko` | 번역 → 번역문 조각 → TTS(한국어) |
| `ko` | `en` | 번역 → 번역문 조각 → TTS(영어) |
| `ko` / `en` | `ko` / `en`(같은 언어) | 번역 없음 → 원문을 조각으로 나눠 TTS |
| 설정 목록에 없는 언어 | — | 번역·재생하지 않고 화면에 원문만 ⚠️ |

프롬프트 초안 ⚠️ (D-42로 확정. TranslateGemma 템플릿을 줄인 형태)

```text
[system]
Translate the following {src_name} text into {tgt_name}.
Output only the {tgt_name} translation. Do not explain. Do not add quotes.
{glossary_line}          ← F-13: 원문에서 찾은 항목만. 없으면 이 줄 없음
[user]
{text}
```

- `{src_name}`·`{tgt_name}`은 §6.1 언어 목록의 표시 이름(예: `ko` → Korean)에서 채운다(R6).
- thinking은 켜지 않는다(시스템 프롬프트에 `<|think|>`를 넣지 않음). E2B는 이때 빈 태그도 내지 않는다 [조사].

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 원문 언어 = 내 언어 | MT 호출 없이 원문을 TTS로 | R2 |
| 원문 언어가 설정 목록에 없음(예: 다른 버전 단말이 `ja`를 보냄) | 번역·재생하지 않고 화면에 원문만, 로그 ⚠️ | R6, O-03 |
| 번역 중에 다음 원문 도착 | 받은 순서대로 기다림(한 번에 1건). 오래 기다린 것은 F-06이 버림 | R7, F-06 |
| 번역 중에 그 발신 단말이 끼어들기로 회수됨 | 생성 중단, 남은 조각 버림. 이미 재생 중이면 D-31 | R10, F-07-R13 |
| 머리말·따옴표가 섞여 나옴 | TTS 전에 지움 | R4 |
| 빈 출력 / 원문을 그대로 되풀이 / 시간 제한 초과 | 재생 건너뜀, 화면에 원문 ⚠️ | R11, D-43 |
| 출력이 끝없이 길어짐(반복) | 출력 상한에서 멈춤, 로그 | R12 |
| MT 워커가 죽음 | B-11이 다시 띄움. 그동안 온 발화는 실패 처리 | R11, N-06-R4 |
| 아주 짧은 원문("네.") | 그대로 번역(출력 1~2 LLM 토큰) | — |
| 발언 중인 단말 | 자기 발화는 재생하지 않으므로(F-05) 번역할 것이 없다. 단 앞사람 발화가 남아 있을 수 있다 | D-40 |
| 열 스로틀링으로 decode가 느려짐 | 계측 로그에 `get_throttled`를 같이 남긴다 | N-06-R3 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-02-AC1 | **M1 중간 점검.** Pi 5 8GB, 유선·외부 Wi-Fi를 끊음 | 포크한 gemma-translator로 한→영, 영→한 각 5문장 | 10/10 번역 성공, 버전·모델 파일 기록, 데모 영상 [멘토 #1] | 신규 T-MT-03 |
| F-02-AC2 | 한국어 단말 | (a) `en` 원문 재생 지시 (b) `ko` 원문 재생 지시 | (a) 번역문을 한국어 TTS로 (b) MT 호출 0회, 원문을 TTS로 | 신규 T-MT-04 |
| F-02-AC3 | Pi 5, 단독 실행 | 현장 문장 50개 한→영, 영→한 | COMET·chrF·사람 평가 점수, TTFT·decode·완료 시간 p50/p90 기록(방향별) | T-MT-01 |
| F-02-AC4 | Pi 5 | 같은 50문장 | 출력에 JSON·머리말·따옴표·원문 반복 0건. 조각이 2개 이상인 문장에서 첫 조각을 TTS에 넘긴 시각 < 번역 완료 시각 | 신규 T-MT-05 |
| F-02-AC5 | 설정 파일에 언어 하나 추가(`ja`, Japanese) | 코드 수정 없이 재시작 | 프롬프트의 언어 이름이 설정값으로 바뀜. 코드(설정·테스트 제외)에서 `"ko"`·`"en"` 리터럴 검색 0건 | 신규 T-MT-06 |
| F-02-AC6 | 긴 문장 번역 중 | (a) 중단 지시 (b) MT 워커 kill (c) 빈 출력을 내는 가짜 모델 | (a) 생성 멈춤까지 시간 기록(잠정 ≤ 0.5초 ⚠️), 이후 조각 0건 (b)(c) 그 발화 재생 건너뜀, 화면 원문 유지, 워커 재시작 뒤 다음 발화 정상 | 신규 T-MT-07 |
| F-02-AC7 | 1단말 파이프라인 | 단계별 타임스탬프 로깅 | MT 구간(요청 → 첫 LLM 토큰 → 첫 조각 → 완료) 지연표 | T-LAT-01 |

**인터페이스**: 모델 래퍼 `translate()` → §5.3 IF-A02 / 재생 지시 IF-C08, 중단 지시 IF-C09 / 언어 목록 §6.1 / 용어집 §6.2

**구현 참고**
- 모델: `gemma-4-E2B-it.litertlm` 2583MB(범용 CPU 빌드), HF `litert-community/gemma-4-E2B-it-litert-lm`(Apache-2.0). 등록 `litert-lm import --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm gemma4-e2b` → `~/.litert-lm/models/`(`LITERT_LM_DIR`). 디스크 여유 6GB 이상(HF 캐시 + 사본). HF revision을 버전 고정표에 적는다. 2/4/8bit 혼합 QAT 단일 빌드라 우리가 더 양자화할 여지는 거의 없다 [조사].
- 공개 벤치 [조사]: Pi 5 **16GB** prefill 133 / decode 7.6 tok/s / TTFT 7.8s(1024 prefill) / 1546MB(HF 모델 카드), Pi 5 **8GB** prefill 99 / decode 9 / 1432MB(Google 블로그 2026-08-11), llama.cpp Q4_0 Pi 5 8GB prefill 24 / decode 4 / 4406MB(같은 블로그).
- (a) `litert-lm serve`: `--port 9379`, `/v1/chat/completions`, `"stream": true`면 SSE. body로 `temperature`·`top_p`·`top_k`·`seed`. **0.13.1 `serve`에는 `--max-num-tokens`가 없다.** SSE 조각 하나가 LLM 토큰 하나라는 보장은 없다(필드 구조 ❓ `format_delta`).
- (b) Python API `litert-lm-api`: `litert_lm.Engine(path, backend=litert_lm.Backend.CPU())` → `engine.create_conversation(messages=[litert_lm.Message.system(...)])` → `conv.send_message_async(text)`, 조각의 `chunk["content"]` 중 `type == "text"`. Engine 필드 `max_num_tokens`, `cache_dir`, `enable_speculative_decoding`. **CPU 스레드 수를 정하는 인자는 찾지 못했다** ❓(공식 벤치는 XNNPACK 4스레드).
- `max_num_tokens`를 늘리면 decode가 느려진다는 보고(#2568, open) → 512~1024로 작게 시작.
- 샘플링: 범용 권장 `temperature=1.0, top_p=0.95, top_k=64`. 번역은 낮춰 비교(30문장) ⚠️.
- MTP(speculative decoding): CPU + E2B 효과 ❓. 2026-05-05 이전에 받은 모델은 다시 받아야 한다.
- 업스트림에서 고칠 것: `"stream": true`, JSON 래핑 제거, 프롬프트를 JSX에서 백엔드로, `/proxy` 제거, 같은 언어면 MT 건너뜀, 부팅 때 로드, `start.sh`의 `ping 8.8.8.8` 대기(최대 15초)와 `server.py`의 `8.8.8.8` UDP 접속 제거, `setup.sh`의 `--require-hashes`(해시 없음) 수정 [조사 porting-checklist §0].
- Pi 4/CM4에서는 LiteRT-LM이 illegal instruction으로 실패한다 → 예비 단말도 Pi 5만 [조사].
- 후처리: 앞 군더더기 제거, 출력 길이 비율(번역문/원문) 1.2 초과면 과생성으로 표시 [조사 eval-laal].
- 품질 평가: 주 COMET(`wmt22-comet-da`), 보조 chrF(signature 기록), BLEU 비권장, paired bootstrap p<0.05일 때만 "개선", 사람 평가 1~4점 + 누락/추가/고유명사/문법, 방향별 보고, 프롬프트 ID로 버전 관리 [조사 README-mt].
- 지연 계산값 [조사, 계산값]: 프롬프트 145 + 출력 30 LLM 토큰이면 prefill ≈1.1s + decode ≈3.9s + JSON 래핑 ≈1.0s → 원본 방식 MT ≈6초, 스트리밍 첫 LLM 토큰 ≈1.2초, 첫 절(8 LLM 토큰) ≈2.2초. 머리말 5 LLM 토큰만으로 ≈0.6초 손해.
- 대화(conversation)를 발화마다 새로 만들지, 이어 쓸지(시스템 프롬프트 재사용 vs 이력 누적으로 prefill 증가) → D-42. 프리픽스 캐시 API ❓.

**먼저 알아야 할 것**: prefill·decode·대역폭·KV cache·양자화·스레드·스로틀링·지연 손계산 → [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md) §2~8 / LiteRT-LM 사용법·벤치·fallback → [litert-lm-gemma4.md](../02-research/tech/litert-lm-gemma4.md) / 업스트림 구조와 고칠 곳 → [gemma-translator.md](../02-research/tech/gemma-translator.md), [gemma-translator-walkthrough.md](../03-cs/backend/gemma-translator-walkthrough.md) / 설치 함정과 측정 → [porting-checklist.md](../02-research/tech/porting-checklist.md) / 워커 프로세스·취소 → [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) §4, [python-backend.md](../03-cs/backend/python-backend.md) §6 / 번역 프롬프트 → [mt-translategemma.md](../02-research/papers/mt-translategemma.md), [mt-vilar2023-prompting-palm.md](../02-research/papers/mt-vilar2023-prompting-palm.md) / 평가 → [README-mt.md](../02-research/papers/README-mt.md) 1~9번

**미정**: D-01 중간 점검 날짜 · D-14 llama.cpp 대체 · D-15 AI 가속 HAT · D-41 · D-42 · D-43 · D-50 · D-49

**담당·일정**: ② 권준선 · 재생 지시를 받아 부르는 쪽(B-4)과 워커 관리(B-11)는 이정범 ⚠️ · 언어 판정(A-9)은 상해 · **M1 (~10/30, 가정 ⚠️ D-01) 중간 점검의 핵심** · Jira에 이미 있음: S15P31E111-21 `[ai] gemma-translator Pi 5 설치·실행 확인`(담당 상해) · 에픽 S15P31E111-1

---

### F-03 스트리밍 TTS → 이어폰

> 번역문(또는 같은 언어 원문)을 조각이 오는 대로 바로 합성해, 한쪽 귀 이어폰으로 들려준다.

**원문**
- "TTS(음성합성): 번역문 또는 동일 언어 원문을 스트리밍 합성하여 이어폰 출력" [명세 p.1]
- "음성합성: Moonshine-voice, Kokoro TTS (스트리밍 합성)" [명세 p.2]
- "단일 이어폰 또는 골전도 헤드셋(안전상 양이 차폐 금지)" [명세 p.2]

**멘토 결정**
- TTS를 직접 정한 것은 없다. "번역 지연 1~2초"가 첫 음성 시각에 걸린다. [멘토 #1] → N-02
- 라이선스 때문에 사용이 제한되면 대체해도 된다(서류를 보내면 검토해 MM으로 답). [멘토 #2] → D-13

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| **Kokoro는 한국어가 없다.** 영어 출력은 Moonshine-voice에 들어 있는 Kokoro(`kokoro_af_heart` 등) | [조사] tts-options §2·§5 (VOICES.md) | 제안. voice는 미정 |
| 한국어 출력 1순위 Moonshine-voice `ko-kr`(`ko_KR-melotts-medium`, Piper VITS), 2순위 Supertonic 3, 3순위 Piper `ko_KR-kss-medium` | [조사] tts-options §5 | ⚠️ D-13. 라이선스 때문이면 대체 허용 [멘토 #2], 품질 때문은 #02 답 없음 |
| 단말당 TTS는 **자기 언어 하나만** 로드한다(출력은 항상 자기 언어) | ⚠️ 팀 해석 | 제안. 조사 문서 "단말당 2개"와 다름 → 부록 C.3 |
| 출력은 한쪽 귀 | C-16 | 명세 |
| 누가 소리를 내나(moonshine `say_stream` 직접 재생 vs PCM을 받아 B가 재생) | F-06 폐기·중단(D-31)이 여기에 달림 | ❓ D-44 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-03-R1 | 단말은 **자기 언어(§6.1)의 TTS 하나**로만 합성해야 한다. 입력은 번역문 조각(F-02) 또는 같은 언어 원문이다. |
| F-03-R2 | 번역문 조각이 들어오는 대로 합성을 시작해야 한다. 발화 전체 번역이 끝날 때까지 기다리면 안 된다(스트리밍 합성). |
| F-03-R3 | 번역문 조각 경계는 문장부호(`. ! ? 。 ！ ？`) 또는 쉼표·세미콜론·콜론 뒤 공백이어야 하고, 조각이 최소 길이(잠정 12자 ⚠️)보다 짧으면 더 모으고, 최대 길이(잠정 80자 ⚠️)를 넘도록 경계가 없으면 공백에서 강제로 나눠야 한다 [조사 on-device-llm-inference §8]. 같은 언어 원문도 같은 규칙으로 나눈다 ⚠️. 값은 D-45. |
| F-03-R4 | 한 발화의 조각은 순서대로 이어서 재생해야 하고, 조각 사이에 출력 장치를 다시 열면 안 된다(끊김·클릭 방지). 조각 사이 무음 길이를 계측해야 한다. |
| F-03-R5 | 출력은 USB 오디오 인터페이스의 이어폰 출력이어야 한다(Pi 5에는 3.5mm 잭이 없음). 장치는 번호가 아니라 카드 이름으로 지정해야 한다. |
| F-03-R6 | 이어폰은 한쪽 귀형 또는 골전도여야 하고, 양쪽 귀를 막는 출력 장치를 쓰면 안 된다 [명세 p.2, C-16]. 음성은 mono로 이어폰이 걸린 채널에 나가야 한다 ⚠️. |
| F-03-R7 | 중단 지시(IF-C09)를 받으면 그 발화의 남은 조각을 합성하지 않고, 이미 나오고 있던 소리는 잠정 0.5초 안 ⚠️(근거 없음) 멈출 수 있어야 한다. 재생 중인 발화까지 끊을지는 D-31(추천: 끊음). |
| F-03-R8 | 출력 음량은 설정값(§6.1)으로 정하고 부팅할 때 그 값으로 맞춰야 한다 ⚠️. 조절 방법은 D-46. |
| F-03-R9 | TTS 모델은 이미지에 미리 넣고 부팅 때 로드해 상주시켜야 하며, 부팅 뒤 한 번 미리 합성(프리웜)해서 첫 발화가 느려지지 않게 해야 한다. 실행 중 다운로드를 시도하면 안 된다(N-01-R2). |
| F-03-R10 | 합성이 실패하면(예외, 워커 죽음) 그 발화를 건너뛰고 다음 발화를 재생해야 하며, 로그를 남겨야 한다. |
| F-03-R11 | 발화마다 첫 조각이 TTS에 들어간 시각, **첫 샘플을 출력 장치에 넘긴 시각**, 재생이 끝난 시각을 N-02 계측 로그에 남겨야 한다. |
| F-03-R12 | 쓰는 TTS 가중치의 라이선스를 확인해 저장소에 사본·표기를 넣어야 한다(Moonshine 한국어 음성 가중치 ❓, Supertonic OpenRAIL-M 사본 동봉, Piper kss는 비상업 CC BY-NC-SA, espeak-ng(GPL) 폴백을 쓰는지). 제한이 있으면 서류를 멘토에게 보내 검토받는다 [멘토 #2]. |

**동작 — 번역문 조각에서 이어폰까지**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart LR
    MT["번역문 조각<br/>(F-02) 또는 원문 조각"] --> TQ["TTS 재생 큐<br/>(F-06)"]
    TQ --> W["TTS 워커<br/>IF-A03"]
    W -- "② PCM 방식" --> OUT["B의 출력 스트림 하나<br/>(sd.OutputStream)"]
    W -- "① say_stream 방식" --> DEV2["워커가 직접 장치 출력"]
    OUT --> EAR["한쪽 귀 이어폰<br/>IF-H04"]
    DEV2 --> EAR

    classDef mt fill:#F5F3FF,stroke:#8B5CF6,stroke-width:1.5px,color:#4C1D95
    classDef dev fill:#F0FDFA,stroke:#14B8A6,stroke-width:1.5px,color:#134E4A
    classDef tts fill:#FFF5F7,stroke:#FB7185,stroke-width:1.5px,color:#9F1239
    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef hw fill:#FFF7ED,stroke:#FB923C,stroke-width:1.5px,color:#7C2D12
    class MT mt
    class TQ,OUT dev
    class W tts
    class DEV2 decide
    class EAR hw
    linkStyle 2,4 stroke:#14B8A6,stroke-width:2px
    linkStyle 3,5 stroke:#EAB308,stroke-width:1.5px,stroke-dasharray:4 3
```

재생 주체 두 안 (D-44)

| | ① moonshine `say_stream` 직접 재생 | ② TTS는 PCM만, 백엔드 B가 재생 |
|---|---|---|
| 코드 | 짧다(`push_text` → `end_input` → `wait`) | 조각마다 PCM을 받아 출력 스트림 하나에 이어 씀 |
| 장치를 쥐는 쪽 | TTS 워커 | 백엔드 B(backend-split B-2 "이어폰 출력"과 맞음) |
| 폐기·중단(F-06, D-31) | `cancel_stream()`에 의존(0.1.5 문서 기준, 0.0.65에 있는지 ❓) | B가 버퍼를 비우면 끝. 항목 단위로 다루기 쉬움 |
| 첫 음성 시각 계측 | 엔진 안이라 정확한 시각을 얻기 어려움 ❓ | B가 장치에 넘기는 순간을 기록 |
| 추천 | | **② ⚠️** — `stream()`/`synthesize()`로 조각별 PCM이 충분히 빨리 나오는지 T-TTS-03에서 확인 |

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 조각이 너무 짧아 억양이 어색함 | 최소 길이로 모은다. 기존 TTS를 잘게 쪼개면 명료도가 크게 떨어진다(WER 3.28 → 68.18 [조사 SpeakStream]) | R3 |
| 문장부호 없이 긴 번역문 | 최대 길이에서 공백 기준 강제 분할 | R3 |
| 한국어 숫자·단위·현장 용어("비계", "크레인", "3번 게이트") 발음 | 청취 평가로 확인. Moonshine 한국어는 숫자 읽기 모듈이 있음 [조사] | T-TTS-04 |
| 재생 중 끼어들기 회수 | D-31(추천: 끊음) | F-07-R13 |
| 재생 중 진행자 회수·시간 초과·세션 종료 | 끝까지 재생 | F-07-R13 |
| TTS 워커가 죽음 | B-11이 다시 띄움. 그 발화는 건너뜀 | R10, N-06-R4 |
| USB 오디오가 빠짐 | 오류 로그·화면 표시, 돌아오면 다시 연다 ⚠️ | IF-H04 |
| 소음 속에서 안 들림 | 음량 설정(D-46), N-04에서 가청 확인 | R8 |
| 출력 샘플레이트 차이(Piper 22.05kHz, Kokoro 24kHz, 장치 48kHz) | PipeWire 자동 변환 또는 `soxr` | 구현 참고 |
| 영어 TTS가 한국어 고유명사(로마자)를 이상하게 읽음 | 용어집 대상어 표기를 청취로 확인 | F-13 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-03-AC1 | Pi 5, 후보 엔진별(영어 Kokoro, 한국어 후보 3종) | 5·20·50자 문장 합성 | 첫 음성 지연, RTF, 피크 메모리 p50 기록 | T-TTS-01 |
| F-03-AC2 | 1단말 | 번역문 조각 3개가 0.5초 간격으로 도착 | 첫 조각 재생 시작이 셋째 조각 도착보다 앞섬. 조각 사이 무음 길이 기록 | 신규 T-TTS-03 |
| F-03-AC3 | 한국어 TTS 후보 | 숫자·단위·현장 용어가 든 20문장 | 팀원 3명 청취 1~4점, 합성 → ASR 되돌림 CER 기록(D-13 결정 근거) | 신규 T-TTS-04 |
| F-03-AC4 | 긴 발화 재생 중 | 중단 지시 | 소리가 멈출 때까지 시간 ≤ 잠정 0.5초 ⚠️, 남은 조각 합성 0건 | 신규 T-TTS-05 |
| F-03-AC5 | 유선·외부 Wi-Fi를 끊고 부팅 | 첫 발화와 10번째 발화 재생 | 다운로드 시도 0건, 첫 발화의 첫 음성 지연이 10번째와 비슷함(차이 기록) | 신규 T-TTS-06 |
| F-03-AC6 | 실제 이어폰(한쪽형)·USB 오디오 | 소음(N-04 녹음) 재생 속 20문장 | 소리가 한쪽 귀에만, 다른 귀는 열림. 청취자가 알아들은 비율과 음량 값 기록 | 신규 T-TTS-07 |

**인터페이스**: 모델 래퍼 `tts.stream()` → §5.3 IF-A03 / 재생 지시 IF-C08, 중단 지시 IF-C09 / 이어폰 출력 IF-H04 / 언어·음량 설정 §6.1

**구현 참고**
- moonshine-voice TTS(0.1.5 문서 기준 ⚠️): `tts = TextToSpeech().language("ko-kr"); tts.load()` → `with tts.say_stream() as speech:` 안에서 `tts.push_text(t)` 반복 → `tts.end_input()` → `speech.wait()`. 그 밖에 `flush()`, `cancel_stream()`, `stream()`, `synthesize()`(PCM만). 연달아 `say()`해도 장치를 열어 둔다(0.1.5). 업스트림 0.0.65 코드는 `TextToSpeech(moon_lang[, voice])` + `synthesize(text)`(문장 전체 WAV, 비스트리밍), float × 32767 → `'<i2'`, 화면 앱이 180자 단위로 잘라 요청 [조사 gemma-translator §4].
- 한국어 음성 `ko_KR-melotts-medium`: MeloTTS 합성 데이터로 학습한 Piper VITS, 22.05kHz, int8 `.ort`, 1화자. 자체 MIT G2P(`ipa-dict` + `KoreanRuleG2p`, `korean-numbers.cpp`). 명료도 CER ko 25.0%(기준 18.6%), en 12.6%(9.8%). **가중치 라이선스 ❓** [조사 tts-options §1].
- Kokoro(Moonshine 번들, int8 83MB): Pi **4** 4스레드에서 입력 7토큰 문장 4.0배·130토큰 문장 2.1배 빨라짐, WER 2.2%, 피크 506MB. 출력 24kHz, Apache-2.0. **Pi 5 RTF·첫 음성은 모든 엔진 공개값 없음** [조사].
- 한국어 대안 [조사]: Supertonic 3(약 99M, 24kHz, 10화자, sherpa-onnx int8 약 129MB, 스트리밍 ❓, OpenRAIL-M), Piper `ko_KR-kss-medium`(약 63MB, GPL-3.0 엔진 + CC BY-NC-SA 데이터). MeloTTS-Korean(PyTorch)은 무거워 제외.
- 조각 분할기는 §5.3.4의 `split_fragments(text_iter, lang, rule)`(예시 값 `min_chars=12, max_chars=80`), 경계 정규식 `([.!?。！？]|[,;:]\s)` [조사 on-device-llm-inference §8]. 한국어는 "~요", "~다" 뒤 공백 경계를 따로 맞춘다. 분할기는 F-02(번역 경로)와 같은 언어 경로가 함께 쓰는 공용 함수로 둔다 ⚠️.
- 재생: `sd.OutputStream` 하나를 계속 열어 두고 PCM을 이어 쓴다. 워커 → 백엔드 PCM은 int16 또는 `shared_memory`(24kHz float32 1초 = 96KB) [조사].
- 장치·스택: PipeWire 1.4.2(이미지 기본 [실측 10/15]), 사용자 서비스 + `XDG_RUNTIME_DIR`. 음량은 업스트림 `server.py`의 `wpctl` → `pactl` → `amixer` 폴백(L290~360)을 재사용할 수 있다.
- 사전 다운로드: 이미지를 만들 때 `TextToSpeech('ko-kr')`, `TextToSpeech('en-us')`(0.0.65 형태)로 캐시를 채우고 캐시 경로를 고정표에 적는다.

**먼저 알아야 할 것**: 출력 샘플레이트·버퍼·재생 → [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §1·§3~5·§7 / 문장 단위 스트리밍·조각 분할 → [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md) §8 / 엔진 후보·라이선스 → [tts-options.md](../02-research/tech/tts-options.md) / Kokoro 기반 → [tts-styletts2.md](../02-research/papers/tts-styletts2.md) / 조각 크기 경고 → [tts-speakstream.md](../02-research/papers/tts-speakstream.md) / 원본 TTS 코드 → [gemma-translator-walkthrough.md](../03-cs/backend/gemma-translator-walkthrough.md)

**미정**: D-13 한국어 TTS · D-31 끼어들기 때 재생 중 발화 · D-36 · D-44 · D-45 · D-46 · D-50

**담당·일정**: ③④ 차서영(엔진·조각·합성·IF-A03) · 재생·장치(B-2·B-5)는 이정범 ⚠️ · M1 (~10/30, ⚠️ D-01) · 에픽 S15P31E111-1

---

### F-04 1:N 브로드캐스트

> 말한 단말은 원문 텍스트만 모든 단말에 보내고, 받은 단말이 각자 번역·재생을 정한다.

**원문**
- "1:N 브로드캐스트: 발화 원문 텍스트를 전 단말에 배포, 각 단말이 자체 판단하여 번역·재생" [명세 p.1]
- "단말 간 통신: MQTT(mosquitto) 기반 pub/sub — 발화 원문 배포, 발언권 요청·승인·회수" [명세 p.2]
- "번역 부하는 각 단말에 분산되며 동시 발화가 1명이므로 단말당 항상 1건만 처리" [명세 p.3]

**멘토 결정**: 통신은 **텍스트로만** 한다. [멘토 #1 명세 핵심]

**팀 결정**
- 전송 단위는 발언이 아니라 **발화**다. 발언 하나를 짧은 쉼 기준으로 잘라 발화가 끝날 때마다 바로 보낸다. [ADR-0001 accepted]
- 메시지 종류별 전달 방식 (MQTT 5.0 명세 학습 결과, [reading-list.md](../03-cs/backend/reading-list.md) 「읽은 뒤 산출물」, 10/14)
  - 발화 원문: QoS 1 + (세션 ID, 발언 번호, 발신 단말 번호, 발화 번호)로 중복 제거, **retained 아님**(사건이지 상태가 아님). 메시지 ID(`msg_id`)는 로그 추적용이다 [mqtt-protocol §4.1·§6]
  - QoS는 발행 구간과 구독 구간에 따로 적용되므로 발행 QoS와 구독 QoS를 둘 다 1로 맞춘다
  - MQTT는 같은 발신자·같은 토픽·같은 QoS일 때만 순서를 보장한다(§4.6). 동시 발화가 1명이므로 한 발언 안의 발화 순서는 이 조건으로 지켜진다 ⚠️ (§4.6 학습 마무리 후 확정 → D-08)

**요구사항**

| ID | 요구사항 |
|---|---|
| F-04-R1 | 발언 중인 단말은 발화 하나의 ASR이 끝날 때마다 그 원문을 **발화 원문 메시지 하나**로 모든 단말에 보내야 한다. |
| F-04-R2 | 단말 밖으로 나가는 말 데이터는 **텍스트뿐**이어야 한다. 음성(오디오)을 단말 사이에서 주고받으면 안 된다. [멘토] |
| F-04-R3 | 발화 원문 메시지에는 최소한 다음이 들어 있어야 한다: 프로토콜 버전, 메시지 ID, 세션 ID, 발신 단말 번호, 원문 언어(`ko`/`en`), 원문, 발언 번호, 발언 안 발화 번호, 보낸 시각(발신 단말 시계). 세부 스키마 → IF-M07 |
| F-04-R4 | 발언권이 없는 단말은 발화 원문을 보내면 안 된다(마이크가 닫혀 있으므로 보낼 것도 없어야 한다). |
| F-04-R5 | 수신 단말은 같은 발화(세션 ID·발언 번호·발신 단말 번호·발화 번호가 모두 같은 메시지)를 두 번 이상 받으면 **한 번만** 처리해야 한다. |
| F-04-R6 | 수신 단말은 한 발언 안의 발화를 발화 번호 순서대로 번역·재생 큐에 넣어야 한다. |
| F-04-R7 | 수신 단말은 원문 언어와 자기 언어를 비교해 번역 여부를 정해야 한다(→ F-02). 발신 단말은 받는 단말의 언어를 신경 쓰지 않는다. |
| F-04-R8 | 진행자 단말도 발화 원문을 다른 단말과 똑같이 받아 번역·재생해야 한다. 진행자 단말만 다르게 처리하지 않는다. |
| F-04-R9 | 세션 밖(세션 ID가 현재 세션과 다름)의 발화 원문은 버려야 한다 ⚠️. |

**동작 — 한 발화의 흐름**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(236,253,245) 발언 단말
        participant A as 발언 단말 A (영어)
    end
    box rgb(238,242,255) 진행자 단말
        participant BR as 브로커
        participant P as 진행자 단말 P (한국어)
    end
    box rgb(240,249,255) 참여자
        participant B as 참여자 B (영어)
    end
    A->>A: VAD가 쉼 감지 → 발화 종료 → ASR(en)
    A->>BR: 발화 원문 (QoS 1, 발언 7, 발화 2, "Where is the exit?")
    BR->>P: 발화 원문
    BR->>B: 발화 원문
    Note over BR,A: A에는 돌려보내지 않는다 (No Local). 받더라도 F-05로 무시
    rect rgb(245,243,255)
        P->>P: en ≠ ko → 번역 → TTS 큐 → 재생, 화면에 원문·번역문
    end
    rect rgb(240,253,244)
        B->>B: en = en → 번역 없이 TTS 큐 → 재생, 화면에 원문
    end
```

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| QoS 1 재전송으로 같은 발화가 두 번 도착 | (세션, 발언, 발신, 발화) 키로 두 번째를 버림 | F-04-R5 |
| 발화 번호가 건너뜀(2 다음 4) | 4를 처리한다. 3을 기다리지 않는다 ⚠️ (기다리면 지연이 늘어남) | D-08 |
| 수신 단말이 잠깐 끊겼다가 재접속 | 놓친 발화를 어떻게 할지 미정. 팀 안: 놓친 것은 화면에 텍스트로만, 음성은 지금 것만 재생 | ❓ D-09 (멘토 질문) |
| 회수된 발언의 발화가 늦게 도착 | 끼어들기 회수면 버리고, 다른 종료면 재생 | F-07-R13 |
| 발언권을 받은 적 없는 단말의 발화 도착 | 버리고 로그를 남긴다 ⚠️ | D-08 |
| 원문이 빈 문자열이거나 할루시네이션 필터에 걸림 | 보내지 않는다 | F-01 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-04-AC1 | 세션 중 단말 3대(A 발언 중) | A가 발화 1개 | 나머지 2대가 각각 **정확히 1회** 처리. A는 No Local로 받지 않거나, 받아도 F-05로 재생하지 않음 | T-NET-01 |
| F-04-AC2 | 실기기 3대 + 가상 단말 7대 | A가 발화 100개를 연달아 보냄 | 모든 수신 단말에서 유실 0, 중복 처리 0, 순서 뒤바뀜 0, 수신 지연 기록 | T-NET-06 |
| F-04-AC3 | 세션 중 | 진행자 단말에서 `mosquitto_sub -v -t 'e111/#'`로 모든 메시지를 받아 확인 ⚠️ | 오디오 페이로드 없음, 발화 원문 메시지 크기 기록 | 신규 T-NET-07 |

**인터페이스**: 발화 원문 메시지 → §5.1 IF-M07

**구현 참고**
- 메시지 ID(`msg_id`)는 uuid4이고 로그 추적용이다. 중복 제거는 (세션, 발언 번호, 발신 단말 번호, 발화 번호) 키로 한다(§5.1.6, D-08).
- 발언 번호는 진행자 단말이 발언권을 줄 때 매기는 번호를 쓰면 모든 단말이 같은 값을 갖는다 ⚠️ (D-07).
- 브로커는 진행자 단말의 mosquitto 하나다. 진행자 단말 자신도 `localhost`로 같은 브로커에 붙는다.

**먼저 알아야 할 것**: MQTT pub/sub, QoS 0/1/2, 메시지 순서(§4.6), retained → [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md), [reading-list.md](../03-cs/backend/reading-list.md) A-1

**미정**: D-07 발언·발화 번호를 누가 매기는가 · D-08 순서·중복·발언권 검증 규칙 · D-09 재접속 단말의 놓친 발화

**담당·일정**: ① 상해 · M2 (11/4) · 에픽 S15P31E111-2 1:N 브로드캐스트

---

### F-05 자기 발화 필터링

> 내가 보낸 발화가 브로커를 거쳐 나에게 돌아와도 다시 번역·재생하지 않는다.

**원문**: "자기 발화 필터링(발신자 ID 기반)" [명세 p.1]

**요구사항**

| ID | 요구사항 |
|---|---|
| F-05-R1 | 단말은 발화 원문 메시지의 **발신 단말 번호가 자기 단말 번호와 같으면** 번역·TTS 재생을 하면 안 된다. |
| F-05-R2 | 판단 기준은 메시지 안의 발신 단말 번호여야 한다(명세 "발신자 ID 기반"). MQTT 연결 정보나 토픽 이름만으로 판단하지 않는다. |
| F-05-R3 | 단말 번호는 세션 안에서 유일해야 한다(→ F-10-R5). |
| F-05-R4 | 자기 발화의 원문은 자기 화면 앱에 표시할 수 있다. 표시 여부는 D-10. |

**구현 참고**
- MQTT 5.0 구독 옵션 **No Local**을 켜면 브로커가 자기 클라이언트가 발행한 메시지를 돌려보내지 않는다(MQTT 5.0 §3.8.3.1). 트래픽은 줄지만, 명세가 "발신자 ID 기반"을 요구하므로 F-05-R1 검사는 그대로 둔다 ⚠️.
- MQTT는 같은 Client ID로 두 번째 클라이언트가 접속하면 먼저 접속한 클라이언트를 끊는다(MQTT 5.0 §3.1.4). 단말 번호를 Client ID로 쓰면 번호가 겹친 두 단말이 서로를 계속 끊어 낸다. 그래서 단말 번호 중복은 설정 단계에서 막아야 한다(F-10).

**예외·경계**: 같은 단말 번호를 가진 단말이 두 대 → 서로의 발화를 자기 발화로 보고 무시한다. 설정 실수이므로 진행자 화면에 경고해야 한다 ⚠️ (F-09-R7).

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-05-AC1 | A 발언 중 | A가 발화 | A 이어폰에서 자기 발화 TTS가 나오지 않음, 다른 단말은 재생 | T-NET-02 |

**미정**: D-10 자기 발화를 자기 화면에 표시하는가

**담당·일정**: ① 상해 (자기 발화 필터·언어 판단은 백엔드 뼈대) · M2 · 에픽 S15P31E111-2

---

### F-06 TTS 순차 재생 큐

> 받은 발화를 받은 순서대로 하나씩 재생하고, 밀리면 오래 기다린 것부터 버린다. 버린 발화도 화면에는 원문이 남는다.

**원문**
- "자기 발화 필터링(발신자 ID 기반) 및 TTS 순차 재생 큐(적체 시 오래된 항목 폐기)" [명세 p.1]
- "동시 발화가 1명이므로 단말당 항상 1건만 처리" [명세 p.3]

**멘토 결정**: 없음

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 버린 발화도 화면 앱에는 원문을 표시한다 | [결정 10/13] scenarios S-08 | 확정 |
| 끼어들기로 회수되면 그 단말의 **재생 대기** 발화를 버린다. 본인 반납·시간 초과·진행자 회수·연결 끊김·세션 종료는 끝까지 재생 | [결정 10/13] scenarios 열린 질문 1, F-07-R13 | 확정(끼어들기 자체는 ⚠️ D-02, #02 답 없음) |
| 끼어들기 때 **재생 중인** 발화도 끊는가 | 안건 1-B | ❓ D-31 (추천: 끊음) |
| 적체 판정은 백엔드 B가 재생 지시를 **받은 시각(자기 시계)**으로 한다. 보낸 단말의 시각과 비교하지 않는다 | backend-split §5, A-05 | 제안(합의 전) |
| 적체 한도는 기다린 시간 기준, 후보 5초 | 안건 1-B, [조사] "5초 전 말을 지금 듣는 것은 쓸모가 없다"(digital-audio-basics §7) | ❓ D-35 |
| TTS 재생 큐에 넣는 단위(발화 텍스트 / 번역문 조각 / PCM) | — | ❓ D-47 (추천: 발화) |
| 카드·구현 담당 | backend-split B-6·로드맵 역할표·scenarios S-08 = 이정범 / traceability·로드맵 W2 = ④ 차서영 | ⚠️ 어긋남 → **회의에서 확정** D-48 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-06-R1 | 수신 단말은 재생 지시(IF-C08)로 받은 발화를 **받은 순서대로 하나씩** 재생해야 한다(같은 발언 안에서는 발화 번호 순서, F-04-R6). 앞 발화가 끝나기 전에 다음 발화를 겹쳐 재생하면 안 된다. |
| F-06-R2 | 한 발화의 번역문 조각은 다른 발화의 조각과 섞이지 않고 이어서 재생해야 한다. |
| F-06-R3 | 재생 대기 발화가 재생 지시를 받은 시각(자기 monotonic 시계)부터 D-35 한도(추천: 기다린 시간, 후보 5초 ⚠️) 넘게 기다렸으면 재생하지 않고 버려야 한다. 그래서 가장 오래 기다린 것부터 버려진다. 보낸 단말의 시각을 쓰면 안 된다(A-05). |
| F-06-R4 | 적체 판정은 **번역을 시작하기 전**과 **재생을 시작하기 전**에 해야 한다. 이미 한도를 넘은 발화를 번역하면 안 된다(MT 낭비) ⚠️ D-47. |
| F-06-R5 | 첫 소리가 나온 발화(재생 중)는 적체 때문에 중간에 끊지 않아야 한다 ⚠️. 재생 중인 발화를 끊는 것은 중단 지시뿐이다(R9). |
| F-06-R6 | 버린 발화도 화면 앱에는 원문(번역문이 있으면 함께)을 표시해야 한다 [결정 10/13]. 재생하지 않았다는 표시를 할지는 F-11 ⚠️. |
| F-06-R7 | 발화를 버릴 때마다 사유(적체·끼어들기(중단 지시)·실패), 발신 단말 번호, 발언 번호, 발화 번호, 기다린 시간을 로그에 남기고 버린 개수를 세어야 한다. |
| F-06-R8 | 중단 지시(IF-C09, 끼어들기 회수)를 받으면 그 발신 단말의 **재생 대기** 발화(번역 중인 것 포함)를 모두 버려야 한다(F-07-R13). 다른 발신 단말(진행자)의 발화는 남겨야 한다. |
| F-06-R9 | 그 발신 단말의 **재생 중** 발화는 D-31에 따른다(추천: 끊음). 끊는다면 F-03-R7 시간 안에 소리가 멈춰야 한다. |
| F-06-R10 | 끼어들기가 아닌 반납·회수(본인 반납, 시간 초과, 진행자 회수, 연결 끊김, 세션 종료)에서는 남은 발화를 끝까지 재생해야 한다(F-07-R13). 적체 한도(R3)는 그대로 적용된다. |

**동작 — 발화 하나의 상태** (추천안 D-47: 항목 = 발화 하나)

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','edgeLabelBackground':'#FFFFFF','transitionColor':'#64748B','transitionLabelColor':'#334155'}}}%%
stateDiagram-v2
    [*] --> 재생대기: 재생 지시 받음 (받은 시각 기록)
    재생대기 --> 번역중: 차례 + 번역 필요 + 한도 안
    재생대기 --> 재생중: 차례 + 번역 불필요 + 한도 안 (첫 소리)
    번역중 --> 재생중: 첫 번역문 조각 첫 소리
    재생중 --> 끝: 마지막 조각 재생 끝
    재생대기 --> 버림: 한도 초과(적체) / 중단 지시
    번역중 --> 버림: 중단 지시 / 번역 실패
    번역중 --> 버림: 첫 조각이 나왔을 때 한도 초과 (재생 시작 전 판정, F-06-R4)
    재생중 --> 버림: 중단 지시 (D-31 끊을 때만)
    끝 --> [*]
    버림 --> [*]

    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef mt fill:#F5F3FF,stroke:#8B5CF6,stroke-width:1.5px,color:#4C1D95
    classDef tts fill:#FFF5F7,stroke:#FB7185,stroke-width:1.5px,color:#9F1239
    classDef ok fill:#F0FDF4,stroke:#22C55E,stroke-width:1.5px,color:#14532D
    classDef warn fill:#FEE2E2,stroke:#DC2626,stroke-width:2px,color:#7F1D1D
    재생대기:::decide
    번역중:::mt
    재생중:::tts
    끝:::ok
    버림:::warn
```

- 항목은 발화 하나다. 항목 안에 상태, 받은 시각, 번역문 조각 버퍼를 둔다. 적체·중단 판정은 항목 단위로 한다.
- 한 번에 번역하는 발화는 1건(F-02-R7), 한 번에 재생하는 발화도 1건이다. 앞 발화가 재생 중일 때 다음 발화의 번역을 미리 시작할지(파이프라인)는 CPU 경합 실측(T-LAT-05) 뒤에 정한다 ⚠️.
- 단말마다 재생은 독립이다. 같은 발화라도 단말마다 들리는 시각이 다를 수 있다.

예: 한도 5초. 진행자가 짧은 발화 4개를 1초 간격으로 보내고 참여자 단말 B의 번역 + 재생이 발화당 3초 걸리면, 발화 1은 바로, 2는 2초, 3은 4초 기다린 뒤 재생, 4는 6초째에 차례가 오므로 버린다(화면에는 원문 표시).

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 짧은 발화가 연달아 도착 | 순서대로. 한도를 넘게 기다린 것은 버림 | R1, R3, S-08 |
| 끼어들기 회수(A 회수, 진행자 발언) | A의 재생 대기 발화 버림, A의 재생 중 발화는 D-31, 진행자 발화는 이어서 재생 | R8, R9, F-07-R13 |
| 진행자 회수·시간 초과·연결 끊김·세션 종료 | 남은 발화를 끝까지(단, 적체 한도는 적용) | R10 |
| 번역 실패한 발화 | 버림(사유 실패), 화면에 원문 | F-02-R11 |
| 발화 번호가 건너뜀(2 다음 4) | 기다리지 않고 4를 넣는다 | D-08, F-04 |
| 발언권을 받은 단말에 앞사람 발화가 남아 있음 | ❓ D-40 | F-01 예외 |
| 재생 중 TTS 워커가 죽음 | 그 발화 버림(사유 실패), 다음 발화로 | F-03-R10 |
| 적체가 계속됨(30분 운용) | 버린 개수를 로그로 남기고 N-06에서 확인 | R7 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-06-AC1 | 1단말(가짜 재생 지시) | 짧은 간격으로 재생 지시 10개 | 받은 순서대로 재생, 겹침 0. 한도를 넘게 기다린 항목은 버려짐(한도 D-35 값) | T-TTS-02 |
| F-06-AC2 | 1단말, 한도 D-35 값, 발화당 처리 약 3초가 되게 만든 가짜 MT·TTS | 1초 간격으로 재생 지시 10개 | 기다린 시간 > 한도인 항목의 재생 0건, 버린 항목의 MT 호출 0건, 버린 항목도 화면 앱에 원문 표시 10/10, 로그 사유 "적체" | 신규 T-TTS-08 |
| F-06-AC3 | 1단말, A의 발화 1개 재생 중 + 2개 재생 대기, 진행자 발화 1개 대기 | A에 대한 중단 지시 | A의 대기 2개 버림, A의 재생 중 1개는 D-31대로, 진행자 발화는 재생. 다른 사유 회수로 바꿔 돌리면 A 발화 3개 모두 끝까지 재생 | 신규 T-TTS-09 |
| F-06-AC4 | 3단말, A 발언 중, A 발화 2개가 B 단말 재생 대기 | 진행자 버튼(끼어들기) | B가 A의 대기 발화를 버리고 진행자 발화를 재생 | T-FLOOR-07 |
| F-06-AC5 | 30분 연속 시연 | — | 버린 개수·최대 기다린 시간 기록, 메모리 증가 없음 | T-E2E-02 |

**인터페이스**: 재생 지시 IF-C08, 중단 지시 IF-C09 / 모델 래퍼 IF-A02·A03(§5.3) / 화면 앱 발화 표시 IF-W(⑥ 정의, ⑤ 사용)

**구현 참고**
- 항목 구조 초안 ⚠️

```python
@dataclass
class PlayItem:
    key: tuple[str, int, str, int]   # (세션 ID, 발언 번호, 발신 단말 번호, 발화 번호)
    text: str
    src_lang: str
    need_mt: bool
    received_ns: int                 # 재생 지시를 받은 시각 time.monotonic_ns() — 적체 판정 기준
    state: str                       # waiting / translating / playing / done / dropped
    fragments: list[str]             # 번역문 조각 버퍼
```

- TTS 재생 큐: `collections.deque` + `asyncio.Event`(또는 `threading.Condition`) + 버린 개수 카운터 [조사 digital-audio-basics §7, python-backend §7]. 개수 기준 `deque(maxlen=N)`은 넣을 때 자동으로 버리지만, 우리는 시간 기준이라 꺼낼 때 `now - received_ns > limit`로 판정한다.
- 중단: MT·TTS 워커에 요청별 취소 플래그(`multiprocessing.Event`)를 보내고, 워커는 LLM 토큰·조각마다 확인한다 [조사 speech-pipeline-latency §4.4]. PCM 방식(D-44 ②)이면 출력 버퍼를 비운다. `say_stream` 방식이면 `cancel_stream()`.
- MQTT 5 Message Expiry로 오래된 발화를 브로커에서 버리는 안이 있지만, 단말 안 적체(MT·TTS가 느림)는 막지 못하므로 쓰지 않는다 ⚠️.
- 업스트림은 STT·TTS를 전역 Lock으로 직렬 처리한다 → TTS 재생 큐와 워커로 다시 짠다.
- 적체가 실제로 생기는 조건: 발화 도착 간격 < 발화 하나의 (MT + TTS + 재생) 시간. 진행자의 짧은 발화가 연달아 올 때(S-08). 정량 근거는 아직 없다 → T-TTS-08로 잰다.

**먼저 알아야 할 것**: 재생 큐와 오래된 것 버리기 → [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §7, [python-backend.md](../03-cs/backend/python-backend.md) §3·§7 / 워커 취소 → [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) §4·§5 / 끼어들기 규칙 → [floor-control.md](../04-architecture/floor-control.md), ADR-0002

**미정**: D-02 끼어들기(멘토, #02 답 없음 ⚠️) · D-31 재생 중 발화도 끊나 · D-35 적체 한도 · D-47 · D-48 · D-44 · D-40

**담당·일정**: ❓ D-48 — backend-split B-6·로드맵 역할표·scenarios S-08은 ⑥ 이정범, traceability·로드맵 W2는 ④ 차서영 ⚠️ 회의에서 확정(추천: TTS 재생 큐의 순서·폐기·중단 로직 이정범, 합성·조각·중단 API 차서영) · M1 단말 안(명세 검증 ①, 가짜 재생 지시) → M2 다단말 · 에픽 S15P31E111-2 1:N 브로드캐스트(git-jira-convention 에픽 표)

---

### F-07 발언권 제어

> 세션 안에서 동시에 한 사람만 말하게 하고, 누가 말할지는 진행자가 정한다.

**원문**
- "발언권 제어: 동시 1명만 발화 가능하도록 토큰 관리, 진행자가 승인·회수 및 우선권 보유" [명세 p.1]
- "발언권 제어로 동시 발화를 방지하고 진행자가 진행을 통제하는 구조 구현" [명세 p.1 목표]
- "단말 간 통신: MQTT(mosquitto) 기반 pub/sub — 발화 원문 배포, 발언권 요청·승인·회수" [명세 p.2]
- 산출물 "진행자 모드 UI (발언권 대기열, 승인·회수 제어, 세션 관리)", "발언권 프로토콜" [명세 p.3]

**멘토 결정** [멘토 #1]
- 빈 발언권을 대기열 앞사람에게 자동으로 주지 않는다. 웬만하면 관리자(진행자)가 부여한다.
- 시간 초과 = 마이크에 입력 없이 **10초**.
- 끊김 판단 = **10초 이상, 재시도 3회**. 감지가 느려도 괜찮다.
- 진행자 교체는 수동으로 충분하다(자동 승계는 백로그).

**팀 결정** — 근거는 [ADR-0002~0005](../adr/), [floor-control.md](../04-architecture/floor-control.md) §7, [scenarios.md](../04-architecture/scenarios.md) 열린 질문

| 결정 | 상태 |
|---|---|
| 발언권은 진행자 단말 하나만 결정하고, 다른 단말은 그 결과를 따른다 | ADR-0004 accepted |
| 진행자 단말은 **받은 순서**대로 처리한다. "누가 먼저 눌렀나"는 따지지 않는다(단말 시계가 맞지 않음) | ADR-0004 |
| 시간 초과는 발언 중인 단말이 자기 마이크로 판정해 스스로 반납한다. 반납을 못 보내면 진행자 단말이 연결 끊김으로 회수한다 | ADR-0003 accepted |
| 진행자 우선권 = 진행자가 버튼을 누르면 현재 발언을 즉시 회수하고 끼어든다 | ⚠️ ADR-0002 **proposed**, 멘토 확인 → D-02 |
| 취소·승인이 엇갈리면 진행자 단말이 먼저 처리한 쪽이 정답. 승인 뒤 도착한 취소는 반납(본인 반납)으로 처리 | ADR-0004 |
| 끼어들기로 끊긴 참여자를 대기열에 다시 넣지 않는다 | ADR-0004 |
| 대기열에 있던 단말이 끊기면 대기열에서 뺀다. 재접속하면 처음부터 요청 | ADR-0004 |
| 진행자 교체 시 새 세션, 대기열 비움 | ADR-0005 accepted |
| 진행자가 발언 중에 버튼을 다시 누르면 반납 | 결정 10/13 Q1 |
| 진행자 발언에도 무음 10초 시간 초과 적용 | ⚠️ 결정 10/13 Q2, 멘토 확인 → D-03 |
| 승인 후 참여자 단말은 "마이크 열었음" 확인 응답을 보내지 않는다 | 결정 10/13 Q3 ⚠️ |
| 누군가 발언 중이면 진행자가 다른 참여자를 승인할 수 없다. 먼저 회수한 뒤 승인 | ⚠️ 결정 10/13 Q4 |
| 대기열 길이 제한 없음 (최대 9명) | 결정 10/13 Q5 |
| 발언 최대 시간 없음. 길면 진행자가 회수 | ⚠️ 결정 10/13 Q7 |
| 세션 시작 전에는 발언권 요청을 받지 않는다(버튼 무시, LED 소등) | ⚠️ 결정 10/13 (명세 근거 없음) |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-07-R1 | 세션 안에서 발언권을 가진 단말은 **언제나 0개 또는 1개**여야 한다. |
| F-07-R2 | 발언권 상태(세션 여부, 현재 발언자, 대기열)는 **진행자 단말만** 바꿔야 한다. 참여자 단말은 자기 판단으로 발언권을 바꾸면 안 된다. |
| F-07-R3 | 진행자 단말은 발언권 이벤트(요청·취소·반납·연결 끊김·화면 앱 조작·진행자 버튼)를 **도착한 순서대로 하나씩** 처리해야 한다. |
| F-07-R4 | 진행자 단말은 발언권 상태가 바뀔 때마다 그 결과를 **모든 단말**에 알려야 한다. 새로 접속하거나 재접속한 단말도 기다리지 않고 현재 상태를 받아야 한다(→ IF-M03). |
| F-07-R5 | 참여자 단말은 발언권 상태에서 "현재 발언자 = 나"를 받은 뒤에만 마이크를 열고 초록 LED를 켜야 한다. 그 외 상태를 받으면 즉시 마이크를 닫아야 한다. |
| F-07-R6 | 진행자 단말은 대기열에 없는 참여자의 요청을 대기열 끝에 넣어야 한다. 이미 대기열에 있는 참여자의 요청은 무시해야 한다(중복 1회). |
| F-07-R7 | 진행자 단말은 "발언자 없음"이고 대상이 대기열에 있으며 연결된 상태일 때만 승인해야 한다. 승인한 참여자는 대기열에서 빼야 한다. |
| F-07-R8 | 누군가 발언 중일 때 진행자 단말은 다른 참여자 승인을 거부해야 한다. ⚠️ |
| F-07-R9 | 발언이 끝나면(반납·회수) 진행자 단말은 발언권을 **비워 두어야 한다.** 대기열 다음 사람에게 자동으로 주면 안 된다. [멘토] |
| F-07-R10 | 발언 중인 단말은 VAD 기준 마이크 무입력이 **10초** 이어지면 사유 "시간 초과"로 스스로 반납해야 한다. 진행자 발언에도 같다 ⚠️ D-03. |
| F-07-R11 | 진행자 단말은 발언 중인 단말의 연결 끊김을 감지하면 사유 "연결 끊김"으로 회수해야 한다. 대기열에 있던 단말의 연결 끊김을 감지하면 대기열에서 빼야 한다. 끊김 기준은 N-03·F-12를 따른다. |
| F-07-R12 | 진행자 버튼은 상태에 따라 다음과 같이 동작해야 한다: 발언자 없음 → 진행자 발언 시작 / 참여자 발언 중 → 그 참여자를 사유 "진행자 끼어들기"로 회수하고 진행자 발언 시작 ⚠️ D-02 / 진행자 발언 중 → 반납. |
| F-07-R13 | 사유 "진행자 끼어들기"로 회수되면 모든 수신 단말은 회수된 단말이 보낸 발화 중 **재생 대기 중인 것을 버려야** 한다. 화면의 원문은 지우지 않는다. 그 밖의 반납·회수 사유에서는 남은 발화를 끝까지 재생해야 한다. |
| F-07-R14 | 같은 발언권 메시지를 두 번 받아도 결과가 한 번 받았을 때와 같아야 한다(멱등). |
| F-07-R15 | 세션이 없으면 진행자 단말은 요청·취소·반납을 무시하고, 참여자 단말은 버튼 입력을 무시해야 한다. ⚠️ |
| F-07-R16 | 세션을 종료하면 진행자 단말은 대기열을 비우고, 발언 중이던 단말을 사유 "세션 종료"로 회수해야 한다. |
| F-07-R17 | 반납 사유는 `본인 반납`, `시간 초과` 두 가지, 회수 사유는 `진행자 회수`, `진행자 끼어들기`⚠️, `연결 끊김`, `세션 종료` 네 가지여야 한다. 모든 단말은 사유를 화면 앱에 표시할 수 있어야 한다. |

**동작 — 진행자 단말의 전역 상태**

진행자 단말은 세 값을 들고 있다. 다른 단말에 알리는 "발언권 상태"는 이 세 값의 묶음이다.

| 값 | 가능한 값 |
|---|---|
| 세션 | 없음 / 진행 중 (세션 ID 포함) |
| 현재 발언자 | 없음 / 참여자 단말 번호 / 진행자 |
| 대기열 | 요청한 참여자 단말 번호 목록 (도착 순서) |

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','edgeLabelBackground':'#FFFFFF','transitionColor':'#64748B','transitionLabelColor':'#334155'}}}%%
stateDiagram-v2
    [*] --> 세션없음
    세션없음 --> 발언자없음: 세션 시작 [진행자]
    발언자없음 --> 참여자발언중: 승인(X) [X가 대기열에 있고 연결됨]
    발언자없음 --> 진행자발언중: 진행자 버튼
    참여자발언중 --> 발언자없음: 반납(X) [본인 반납 또는 시간 초과]
    참여자발언중 --> 발언자없음: 회수(X) [진행자 회수 또는 연결 끊김]
    참여자발언중 --> 진행자발언중: 끼어들기 = 회수(X) 후 진행자 발언 ⚠️
    진행자발언중 --> 발언자없음: 진행자 버튼(반납) 또는 시간 초과
    발언자없음 --> 세션없음: 세션 종료
    참여자발언중 --> 세션없음: 세션 종료 (회수, 사유 세션 종료)
    진행자발언중 --> 세션없음: 세션 종료

    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    classDef partA fill:#ECFDF5,stroke:#10B981,stroke-width:1.5px,color:#064E3B
    classDef mod fill:#EEF2FF,stroke:#6366F1,stroke-width:1.5px,color:#312E81
    세션없음:::sys
    발언자없음:::ui
    참여자발언중:::partA
    진행자발언중:::mod
```

- 요청·취소는 현재 발언자를 바꾸지 않고 대기열만 바꾼다. 발언 중에도 요청은 받는다.
- 반납·회수된 참여자는 대기열에 다시 들어가지 않는다.

**동작 — 진행자 단말 이벤트 처리표** (구현은 이 표를 그대로 따른다. "알림" = 발언권 상태를 모든 단말에 알림)

| # | 현재 상태 | 이벤트 | 다음 상태 | 알림 | 비고 |
|---|---|---|---|---|---|
| 0 | 세션 없음 | 화면 앱 세션 시작 | 세션 진행 중(새 세션 ID), 발언자 없음, 대기열 빔 | ✅ 세션 시작 | |
| 0a | 세션 없음 | 진행자 버튼 | 그대로 | — | 무시 ⚠️ (F-08) |
| 1 | 세션 없음 | 요청·취소·반납 수신 | 그대로 | — | 무시 |
| 2 | 세션 중, X 대기열에 없음, X 발언 중 아님 | 요청(X) | 대기열 끝에 X | ✅ | |
| 2a | X 대기열에 있음 | 요청(X) | 그대로 | ✅ | 중복 요청. 상태만 다시 알림 |
| 2b | 발언자 = X | 요청(X) | 그대로 | ✅ | 늦게 온 요청. 상태만 다시 알림 ⚠️ |
| 3 | X 대기열에 있음 | 취소(X) | 대기열에서 X 제거 | ✅ | |
| 4 | X 대기열에 없음, X 발언 중 아님 | 취소(X) | 그대로 | ✅ | 늦게 온 취소. X 단말이 상태를 맞추게 함 |
| 5 | 발언자 = X | 취소(X) | 발언자 없음 | ✅ 반납(본인 반납) | 취소·승인 엇갈림 (ADR-0004) |
| 6 | 발언자 없음, X 대기열에 있고 연결됨 | 화면 앱 승인(X) | 발언자 = X, 대기열에서 X 제거 | ✅ | |
| 7 | X 연결 끊김 | 화면 앱 승인(X) | 그대로 | — | 거부, 화면 앱에 "연결 끊김" |
| 7a | 누군가 발언 중 | 화면 앱 승인(Y) | 그대로 | — | 거부 ⚠️ (F-07-R8) |
| 8 | 발언자 = X | 반납(X, 본인 반납/시간 초과) | 발언자 없음 | ✅ 사유 그대로 | 자동 승계 없음 |
| 9 | 발언자 = X | X 연결 끊김 감지 | 발언자 없음 | ✅ 회수(연결 끊김) | F-12 경고 |
| 10 | X 대기열에 있음 | X 연결 끊김 감지 | 대기열에서 X 제거 | ✅ | |
| 11 | 발언자 = X | 화면 앱 회수 | 발언자 없음 | ✅ 회수(진행자 회수) | 남은 발화 끝까지 재생 |
| 11a | 발언자 = 진행자 | 화면 앱 회수 | 그대로 | — | 거부 `moderator_speaking` ⚠️. 진행자는 버튼으로 반납 |
| 12 | 발언자 = X | 진행자 버튼 | 발언자 = 진행자 | ✅ 회수(진행자 끼어들기) | ⚠️ ADR-0002. 남은 발화 버림 |
| 12a | 발언자 없음 | 진행자 버튼 | 발언자 = 진행자 | ✅ | 요청·승인 없음 |
| 12b | 발언자 = 진행자 | 진행자 버튼 또는 진행자 무음 10초 | 발언자 없음 | ✅ 반납 | |
| 13 | 발언자 ≠ X | 반납(X) | 그대로 | ✅ | 늦게 온 반납. 상태만 다시 알림 |
| 14 | 아무 상태 | X 재연결 | 그대로 | ✅ 전체 상태 | X가 로컬 상태를 덮어씀 |
| 15 | 세션 중 | 화면 앱 세션 종료 | 세션 없음, 대기열 비움 | ✅ 세션 종료 (+발언 중이면 회수, 사유 세션 종료) | |

**동작 — 참여자 단말 (자기 관점)**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','edgeLabelBackground':'#FFFFFF','transitionColor':'#64748B','transitionLabelColor':'#334155'}}}%%
stateDiagram-v2
    [*] --> 세션대기
    세션대기 --> 대기: 세션 시작 수신
    대기 --> 요청중: 버튼 [로컬 즉시]
    요청중 --> 대기: 버튼(취소) [로컬 즉시]
    요청중 --> 발언중: 발언권 상태 "발언자 = 나"
    요청중 --> 대기: 발언권 상태 "대기열에 나 없음"
    발언중 --> 대기: 버튼(반납) 또는 무음 10초(시간 초과)
    발언중 --> 대기: 발언권 상태 "발언자 ≠ 나" (회수)
    대기 --> 연결끊김: 진행자 단말과 연결 끊김
    요청중 --> 연결끊김: 연결 끊김
    발언중 --> 연결끊김: 연결 끊김 (마이크 즉시 닫음)
    연결끊김 --> 대기: 재연결 후 발언권 상태 수신 (세션 중, 나는 대기열·발언자 아님)
    연결끊김 --> 요청중: 재연결 후 "대기열에 나 있음" (판정 전 복귀) ⚠️ D-89
    연결끊김 --> 세션대기: 재연결 후 "세션 없음" (진행자 앱 재시작·진행자 교체)
    세션대기 --> 연결끊김: 연결 끊김
    대기 --> 세션대기: 세션 종료 수신
    요청중 --> 세션대기: 세션 종료 수신
    발언중 --> 세션대기: 세션 종료 수신 (회수, 사유 세션 종료)

    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef led_orange fill:#FFF7ED,stroke:#F97316,stroke-width:2px,color:#7C2D12
    classDef led_green fill:#ECFDF5,stroke:#10B981,stroke-width:2px,color:#064E3B
    classDef led_red fill:#FEF2F2,stroke:#EF4444,stroke-width:2px,color:#991B1B
    classDef idle fill:#FFFFFF,stroke:#94A3B8,stroke-width:1.5px,color:#1E293B
    세션대기:::sys
    대기:::idle
    요청중:::led_orange
    발언중:::led_green
    연결끊김:::led_red
```

- **낙관적 표시**: 주황 점멸(요청 중)과 소등(취소·반납)은 버튼을 누르는 즉시 로컬에서 바꾼다. 틀려도 해가 없다.
- **확정 표시**: 초록 점등과 마이크 개방은 진행자 단말이 "발언자 = 나"를 알린 뒤에만 한다.
- 로컬 표시와 진행자 단말이 알린 상태가 다르면 **진행자 단말 쪽으로 덮어쓴다.** 재연결 직후에도 같다. 단, 내가 보낸 반납·취소가 아직 반영되지 않은 상태가 늦게 오면 마이크를 다시 열지 않는다 ⚠️ → D-88. 끊김 판정 전에 "발언자 = 나"로 돌아온 경우 → D-89
- 버튼·LED·마이크·화면 앱의 상태별 대응은 F-08 표를 따른다.

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 여러 명이 거의 동시에 요청 | 진행자 단말 도착 순서대로 대기열. 참여자에게 순번은 안 보임 | 처리표 #2, S-06 |
| 취소를 보냈는데 진행자가 그사이 승인 | 진행자 단말이 승인을 먼저 처리했으면 승인 확정 → 늦게 온 취소는 반납으로 처리 | #5, ADR-0004 |
| 반납을 두 번 보냄(재전송) | 두 번째는 #13으로 무시 | F-07-R14 |
| 승인했는데 참여자가 말을 안 함 | 무음 10초로 반납 | F-07-R10 |
| 승인 직후 참여자 단말이 꺼짐 | 연결 끊김 감지 후 회수(#9). 감지 전 잠정 최대 약 12초 발언권이 묶일 수 있음(느린 감지 허용 [멘토], F-12, D-17) | ADR-0003 |
| 진행자 단말이 꺼짐 | 발언권도 멈춘다. 모든 참여자 단말은 연결 끊김 상태로 가고 마이크를 닫는다. 수동 진행자 교체 후 새 세션 | ADR-0005, F-12 |
| 참여자가 쉬지 않고 계속 말함 | 시간 초과가 오지 않는다. 진행자가 회수 ⚠️ | 결정 Q7 |
| 진행자 화면 앱이 멈춤 | 진행자 버튼(끼어들기·반납)은 GPIO로 동작해야 한다 ⚠️ | F-08 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-07-AC1 | 세션 중, 발언자 없음, 참여자 A 대기 | A가 버튼 → 진행자가 A 승인 → A가 발화 → A가 버튼 | 모든 단말의 발언권 상태·LED·화면이 요청 중 → 발언 중(A) → 발언자 없음으로 일치. 대기열 다음 사람에게 넘어가지 않음 | T-FLOOR-01 |
| F-07-AC2 | A 요청 중 | A가 버튼을 다시 누름 | A LED 소등, 진행자 대기열에서 A 제거 | T-FLOOR-02 |
| F-07-AC3 | A 발언 중 | 진행자가 화면 앱에서 회수 | A 마이크 즉시 닫힘(1초 이내 ⚠️ D-04), 사유 "진행자 회수", A의 남은 발화는 끝까지 재생 | T-FLOOR-03 |
| F-07-AC4 | A 발언 중 | A가 10초 동안 말하지 않음 | A가 사유 "시간 초과"로 반납, 모든 단말 발언자 없음 | T-FLOOR-04 |
| F-07-AC5 | 발언자 없음 | A와 B가 1초 안에 요청 | 대기열에 진행자 단말 도착 순서대로 둘 다 표시, 발언자는 0명 | T-FLOOR-05 |
| F-07-AC6 | A 발언 중, B 대기열 | A 단말 전원 차단 | 연결 끊김 감지 후 A 회수(사유 연결 끊김), B에게 자동 부여 안 함 | T-FLOOR-06 |
| F-07-AC7 ⚠️ | A 발언 중, A 발화 2개가 B 단말 재생 대기 | 진행자가 버튼 | A 회수(진행자 끼어들기), 진행자 발언 시작, B는 A의 대기 발화를 버리고 진행자 발화를 재생 | 신규 T-FLOOR-07 |
| F-07-AC8 | B 요청 중 | B 취소와 진행자의 B 승인이 엇갈림 | 진행자 단말 기준 결과 하나로 모든 단말이 수렴. 승인이 먼저면 B 반납으로 끝남 | 신규 T-FLOOR-08 |
| F-07-AC9 | A 요청 중 | A 단말 Wi-Fi 끊었다가 다시 연결 | 재연결 후 A의 로컬 상태가 진행자 단말 상태(대기열에서 빠짐)로 덮어써짐 | 신규 T-FLOOR-09 |
| F-07-AC10 | 실기기 3대(진행자 1 + 참여자 2) + 가상 단말 7대, 30분 | 요청·승인·반납을 무작위로 반복 | 어느 시점에도 발언 중인 단말이 2대 이상인 순간이 없음(로그 검사) | 신규 T-FLOOR-10 |

**인터페이스**: 발언권 요청·취소·반납(참여자 → 진행자), 발언권 상태(진행자 → 모두, 새 접속자도 즉시 수신), 세션 시작·종료 → §5.1 IF-M02~IF-M06. 화면 앱 승인·회수·세션 조작 → §5.2.

**구현 참고**
- 진행자 단말의 발언권 로직은 **이벤트 큐 하나 + 상태 객체 하나**로 만들면 R3(도착 순서 처리)이 저절로 지켜진다. MQTT 콜백 스레드, 화면 앱 WebSocket, GPIO 콜백이 모두 같은 큐에 넣는다 ⚠️.
- 발언권 로직은 순수 함수 `(상태, 이벤트) → (새 상태, 알릴 메시지)`로 두면 MQTT 없이 처리표 #1~#15를 단위 테스트할 수 있다 ⚠️.
- 진행자 단말 자신도 MQTT 클라이언트로 브로커에 붙는다(같은 단말의 mosquitto). 진행자 화면 앱 조작은 MQTT를 거치지 않고 백엔드에 바로 들어가도 된다 ⚠️ D-06.

**먼저 알아야 할 것**: 분산 상태의 단일 결정자, 멱등성, 경쟁 조건 → [03-cs/network/floor-control.md](../03-cs/network/floor-control.md) / MQTT QoS·retained·LWT → [03-cs/network/mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md), [03-cs/backend/mqtt-review-01.md](../03-cs/backend/mqtt-review-01.md)

**미정**: D-02 진행자 우선권 해석 · D-03 진행자 발언에도 시간 초과 · D-04 회수 후 마이크가 닫히기까지 허용 시간 · D-06 진행자 화면 앱 조작 경로 · D-07 발언권 메시지 설계(승인·회수를 별도 메시지로 둘지)

**담당·일정**: ① 상해 · M3 (11/10) · 에픽 S15P31E111-3 발언권 제어

---

### F-08 물리 버튼 + LED 상태 표시

> 단말마다 버튼 하나와 RGB LED 하나로 발언권을 요청·취소·반납하고, 지금 상태를 불빛으로 보인다. 화면을 보지 않아도 쓸 수 있어야 한다.

**원문**
- "물리 버튼 + LED 상태 표시: 대기(소등) → 발언 요청(주황 점멸, 재입력 시 취소) → 발언 중(초록 점등, 마이크 개방) → 종료(본인 반납/진행자 회수/시간 초과)" [명세 p.1]
- "GPIO 제어: gpiozero (물리 버튼 입력, RGB LED 출력)" [명세 p.2]
- "하드웨어(공통): Raspberry Pi 5 (8GB) 3대 이상, 480x320 터치 디스플레이, 물리 버튼, RGB LED" [명세 p.2]
- 산출물 "물리 버튼·LED 연동 GPIO 모듈" [명세 p.3]

**멘토 결정** [멘토 #1]
- 시간 초과 = 마이크에 입력 없이 **10초**.
- 교보재는 마이크와 충전기만 바꿀 수 있고, 고장 나면 바로 구매한다(→ C-18. 버튼·LED 배선은 실습코치 확인 후).

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 버튼은 **누를 때마다 상태가 바뀐다.** 누르고 있는 동안만 말하는 방식(PTT)이 아니다 | 명세 문언 "재입력 시 취소", backend-split §2 | 명세 해석 (반대 근거 없음) |
| 발언 중에 버튼을 누르면 **본인 반납** | 명세 "본인 반납", floor-control §3 | 결정 10/13 |
| 진행자 버튼: 발언자 없음 → 진행자 발언 / 참여자 발언 중 → 끼어들기 / 진행자 발언 중 → 반납 | F-07-R12, floor-control §4·§7 Q1 | ⚠️ 끼어들기는 ADR-0002 proposed → D-02 |
| 세션 전에는 버튼을 무시하고 LED는 소등 | F-07-R15, scenarios 열린 질문 7 | ⚠️ 명세 근거 없음 |
| 주황 점멸·소등은 버튼을 누른 단말이 **로컬에서 바로**(낙관적 표시), 초록 점등·마이크 개방은 진행자 단말이 "발언자 = 나"를 알린 **뒤에만**(확정 표시) | ADR-0004, floor-control §3 | 결정 10/13 |
| 연결 끊김 LED = **빨강 점멸** | floor-control §7 Q6 | ⚠️ 멘토링 #02에서 답 없음 → #03 |
| 진행자 단말 LED = 발언 중 초록 + 대기열에 요청이 있으면 파랑 점등 | 안건 1-B | ⚠️ 추천안 → D-34 |
| 시간 초과는 발언 중인 단말이 자기 마이크(VAD)로 판정해 스스로 반납 | ADR-0003 | accepted. 타이머 주체(A·B) → D-30 |
| 버튼·LED는 헤더 **27~40번 핀**에서 고른다(화면 커넥터가 1~26번을 덮고 터치가 GPIO 7~11·25를 씀) | [실측 10/15] os-install §7 | 사실. 핀 배정은 ⑥이 정한다 → D-56 |
| LED 패턴을 **정하는** 쪽은 백엔드 A(A-5), 버튼·LED를 **다루는** 쪽은 백엔드 B(B-1). 둘 사이는 `Event`·`LedPattern`만 오간다 | backend-split §3·§4·§5 | ⚠️ 제안(합의 전) |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-08-R1 | 모든 단말(진행자 포함)은 버튼 1개와 RGB LED 1개를 **같은 핀 배정**으로 가져야 한다(N-05 동일 이미지). 소프트웨어는 gpiozero로 다루고, Pi 5에서는 lgpio 핀 팩토리를 써야 한다. |
| F-08-R2 | 참여자 단말은 버튼 누름을 자기 상태에 따라 아래 「상태별 대응 표」대로 해석해야 한다: 세션 대기·연결 끊김 → 무시 / 대기 → 요청 / 요청 중 → 취소 / 발언 중 → 반납(사유 본인 반납). |
| F-08-R3 | (낙관적 표시) 참여자 단말은 요청·취소·반납 버튼을 누르면 진행자 단말의 답을 기다리지 않고 LED를 주황 점멸(요청) 또는 소등(취소·반납)으로 바꿔야 한다. 버튼 눌림부터 LED 변화까지 잠정 **0.3초 ⚠️** 이내 (D-58). |
| F-08-R4 | (확정 표시) 단말은 진행자 단말이 알린 발언권 상태에서 "발언자 = 나"를 받은 뒤에만 초록을 켜고 마이크를 열어야 한다(F-07-R5). 버튼 누름만으로 초록을 켜거나 마이크를 열면 안 된다. |
| F-08-R5 | 로컬 표시와 진행자 단말이 알린 상태가 다르면 단말은 LED·마이크·화면 앱을 **진행자 단말 쪽으로 덮어써야** 한다. 회수·연결 끊김·세션 종료로 "발언자 ≠ 나"가 되면 마이크를 D-04 시간(추천 1초) 안에 닫고 LED를 그 상태 패턴으로 바꿔야 한다. |
| F-08-R6 | 진행자 단말의 버튼은 F-07-R12대로 동작해야 하고, 버튼 입력은 **화면 앱을 거치지 않고** 백엔드의 GPIO 경로로 진행자 단말 이벤트 큐에 들어가야 한다. 화면 앱(Chromium)이 멈추거나 꺼져도 끼어들기·반납이 되어야 한다. |
| F-08-R7 | LED 패턴은 아래 「상태별 대응 표」 하나를 따라야 한다. 서로 다른 상태는 **(색, 점등/점멸) 조합이 달라야** 하고, 같은 조합을 두 상태에 쓰면 안 된다. |
| F-08-R8 | 한 번 누름은 **정확히 한 번**의 버튼 이벤트가 되어야 한다(채터링으로 "요청 → 즉시 취소"가 나면 안 된다). 소프트웨어 디바운스(`bounce_time`)와 상태 전이 직후 최소 입력 간격을 둔다. 값 → D-58 (조사 시작값 50ms / 300ms). |
| F-08-R9 | 발언 중인 단말은 VAD 기준 마이크 무입력이 10초 이어지면 사유 "시간 초과"로 반납하고 LED를 소등해야 한다(F-07-R10). 진행자 발언 적용은 D-03. |
| F-08-R10 | 화면 앱의 발언권 상태 표시와 LED는 **백엔드의 같은 상태 값**에서 나와야 한다. 화면 앱이 LED 상태를 따로 계산하면 안 된다(→ F-11-R12). |
| F-08-R11 | 백엔드는 정상 종료할 때 LED를 끄고 버튼·LED 핀을 해제(`close()`)해야 한다. systemd가 백엔드를 다시 띄웠을 때 핀 점유 오류 없이 다시 잡혀야 한다. |
| F-08-R12 | 버튼·LED를 여는 데 실패하면(배선 없음, 핀 점유) 백엔드는 멈추지 말고 수신·번역·재생과 화면 앱 표시는 계속해야 한다. 실패는 로그와 화면 앱 경고로 보여야 한다 ⚠️. |
| F-08-R13 | 화면 터치로도 요청·취소·반납을 받기로 하면(D-61), 그 입력은 물리 버튼과 **같은 이벤트**(IF-C01 `Event`)로 상태 머신에 들어가야 한다. 터치 전용 처리 경로를 따로 두면 안 된다. |

**동작 — 버튼·LED·마이크·화면 앱의 상태별 대응 표** (F-07이 이 표를 참조한다. 구현은 이 표를 그대로 따른다)

참여자 단말 (상태 이름은 F-07 참여자 상태도)

| 상태 | LED | 마이크 | 화면 앱 (F-11) | 버튼을 누르면 | 표시 종류 |
|---|---|---|---|---|---|
| 세션 대기 | 소등 | 닫힘 | "세션 시작 전" | 무시 | — |
| 대기 | 소등 | 닫힘 | 현재 발언자, 최근 원문·번역문 | `floor_request` 전송 → 요청 중 | 주황 점멸은 낙관적 |
| 요청 중 | **주황 점멸** | 닫힘 | "요청 중 · 버튼을 다시 누르면 취소" (순번 없음, S-06) | `floor_cancel` 전송 → 대기 | 소등은 낙관적 |
| 발언 중 | **초록 점등** | **열림** | "발언 중", 무음 경과 n/10초, 내 원문(D-10) | `floor_release`(본인 반납) → 대기 | 초록·마이크는 확정 |
| 연결 끊김 | **빨강 점멸** ⚠️ (멘토 #2 답 없음) | 닫힘(즉시) | "진행자와 연결 끊김", 재연결 시도 | 무시 | 진행자 단말과 끊긴 걸 단말이 직접 앎 |

진행자 단말 (D-34 추천안 ② 기준 ⚠️. ①로 정하면 "파랑" 칸이 소등이 된다)

| 상태 | LED | 마이크 | 화면 앱 (F-09) | 버튼을 누르면 |
|---|---|---|---|---|
| 세션 없음 | 소등 | 닫힘 | 단말 목록, "세션 시작" | 무시 ⚠️ (F-07 상태도에 세션 없음 → 진행자 발언 전이가 없음) |
| 세션 중, 발언자 없음, 대기열 비어 있음 | 소등 | 닫힘 | 대기열 비어 있음 | 진행자 발언 시작 (처리표 #12a) |
| 세션 중, 발언자 없음, 대기열 ≥ 1 | **파랑 점등** ⚠️ D-34 | 닫힘 | 대기열, 승인 버튼 | 진행자 발언 시작 (#12a) |
| 참여자 X 발언 중 | 대기열 ≥ 1이면 파랑, 아니면 소등 ⚠️ D-34 | 닫힘 | X 발언 중, "회수", 승인 막힘 | 끼어들기: X 회수(진행자 끼어들기) → 진행자 발언 ⚠️ D-02 (#12) |
| 진행자 발언 중 | **초록 점등** | **열림** | "진행자 발언 중", 무음 경과 ⚠️ D-03 | 반납 → 발언자 없음 (#12b) |
| 백엔드 ↔ 자기 브로커 끊김 | 빨강 점멸 ⚠️ | 닫힘 | "브로커 연결 끊김" | 무시 ⚠️ |

단말 공통 (역할과 무관한 시스템 상태. 통합 LED 패턴 → D-57)

| 상태 | LED | 비고 |
|---|---|---|
| 전원 켬 ~ 백엔드 시작 전 | 제어 없음(소등) | 백엔드가 핀을 잡기 전 |
| 설정 화면(역할·언어 고르는 중) | 소등 ⚠️ | 버튼 무시 |
| 설정 오류(단말 설정 파일 없음·형식 오류, 단말 번호 중복으로 입장 거부) | **빨강 점등** ⚠️ | SD §6 "설정 누락 시 LED 빨강". 연결 끊김(빨강 **점멸**)과 점멸 여부로만 구분된다 → D-57 |
| 저전압·스로틀링 이력 | LED로 표시하지 않음 ⚠️ | 화면 앱·로그에만(F-11, N-07). 위 패턴과 겹치지 않게 |

- 발언권 상태가 바뀌어 LED가 바뀔 때 진행 중인 점멸은 멈추고 새 패턴으로 바꾼다(gpiozero `blink(background=True)`는 `.color=`·`.off()`로 멈춘다 [조사 GP §5]).
- "낙관적"은 **단말 ↔ 진행자 단말** 층의 말이다. 화면 앱 ↔ 백엔드 층에서는 화면 앱이 스스로 상태를 바꾸지 않는다(F-11-R12). 버튼을 누르면 백엔드가 로컬 상태를 바로 바꾸고, 그 결과를 LED와 화면 앱에 함께 보낸다.

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(255,247,237) 하드웨어
        participant BTN as 버튼(GPIO)
    end
    box rgb(240,253,250) 참여자 단말 안
        participant B as 백엔드 B (GPIO 어댑터)
        participant A as 백엔드 A (상태 머신)
        participant UI as 화면 앱
    end
    box rgb(238,242,255) 진행자
        participant P as 진행자 단말
    end
    BTN->>B: 눌림 (bounce 50ms ⚠️)
    B->>A: Event (IF-C01)
    rect rgb(255,247,237)
        Note over B,UI: 낙관적 표시 — 진행자 응답을 기다리지 않는다
        A->>B: LedPattern 주황 점멸 (IF-C06) — 낙관적
        A->>UI: 내 상태 = 요청 중 (IF-C10 → IF-W03)
    end
    A->>P: floor_request (IF-M04)
    P-->>A: floor_state speaker = 나 (IF-M03)
    rect rgb(236,253,245)
        Note over B,UI: 확정 표시 — 진행자 단말이 알린 뒤에만
        A->>B: 마이크 OPEN (IF-C07) + LedPattern 초록 점등 — 확정
        A->>UI: 내 상태 = 발언 중
    end
```

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 채터링으로 눌림이 두 번 들어옴 | `bounce_time` + 상태 전이 직후 최소 간격 안의 입력은 무시 | F-08-R8 |
| 요청을 보내자마자 취소(연타) | 둘 다 진행자 단말로 간다. 처리표 #2 → #3으로 끝나 결과가 같다 | F-07-R14 |
| 취소를 보냈는데 진행자가 그사이 승인 | 진행자 단말 기준으로 덮어쓴다. 승인이 먼저면 "발언자 = 나"를 받아 잠깐 초록이 켜졌다가, 늦게 도착한 취소가 반납으로 처리되어 소등 | 처리표 #5, ADR-0004 |
| 요청 중(주황 점멸) 상태에서 진행자 단말과 끊김 | 빨강 점멸. 진행자가 끊김을 판정한 뒤 재연결하면 대기열에서 빠져 있으므로(#10) 소등, 다시 눌러야 한다. 판정 전(Will Delay 안)에 돌아오면 대기열에 남아 있어 주황 점멸로 돌아간다(F-12-R2) ⚠️ D-89 | ADR-0004 |
| 발언 중 끊김 | 마이크를 즉시 닫고 빨강 점멸. 진행자 단말은 연결 끊김으로 회수(#9) | F-07-R11 |
| 진행자 화면 앱이 멈춤 | 진행자 버튼(끼어들기·반납)은 GPIO 경로로 계속 동작. 승인·회수·세션 조작만 못 한다 | F-08-R6 |
| 백엔드가 죽음(systemd 재시작 중) | LED는 마지막 상태로 남을 수 있다 ⚠️ (프로세스가 죽으면 핀 출력이 그대로 남는지 ❓ 실측). 재시작 후 진행자 단말 상태로 덮어쓴다 | F-08-R11 |
| 버튼을 길게 누름 | 한 번 누름으로 처리. 길게 누르기 기능은 v1에서 쓰지 않는다 ⚠️ | D-58 |
| 버튼·LED 부품 미도착·배선 전 | 백엔드는 GPIO 없이 동작(F-08-R12). 시험은 MockFactory | — |
| 공통 양극(common anode) LED가 도착 | 27~40번 핀 구간에 3.3V가 없어 그대로는 못 단다 → 공통 음극형으로 교체하거나 다른 배선(실습코치 확인) | §5.4 IF-H02, C-18 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-08-AC1 | 세션 중, 참여자 A 대기 | A 버튼 → 진행자 승인 → A 발화 → A 버튼 | A LED 소등 → 주황 점멸 → 초록 → 소등. 각 단계의 화면 앱 표시가 같은 상태 | T-HW-01, T-FLOOR-01 |
| F-08-AC2 | A 발언 중 | A가 10초 동안 말하지 않음 | A 사유 "시간 초과"로 반납, A LED 소등, 마이크 닫힘 | T-FLOOR-04 |
| F-08-AC3 | 상태별 대응 표의 모든 행(참여자 5 + 진행자 6 + 설정 오류) | 각 상태를 만든다(mock 상태 주입 + 실물) | 표의 LED·마이크·화면 앱·버튼 반응이 행마다 일치 | 신규 T-HW-05 |
| F-08-AC4 | 대기 상태 | 버튼을 100회 누른다(사람, 1초 간격 ⚠️) | 상태 전환이 정확히 100회, 누름 1회당 이벤트 1개(로그 검사) | 신규 T-HW-06 |
| F-08-AC5 | 세션 중, 참여자 A 발언 중, 진행자 단말의 Chromium 종료 | 진행자 버튼 → 다시 진행자 버튼 | 끼어들기(A 회수) → 진행자 발언 → 반납이 화면 앱 없이 동작 | 신규 T-HW-07 |
| F-08-AC6 | 화면 터치 켠 단말(ads7846) | 백엔드를 10회 재시작하며 버튼·LED·터치를 함께 쓴다 | GPIO 점유 오류 0회, 터치 정상 | 신규 T-HW-08 |
| F-08-AC7 | B 요청 중 | B 취소와 진행자의 B 승인이 엇갈림 | B의 LED가 진행자 단말 결과로 수렴(최종 소등) | T-FLOOR-08 |

**인터페이스**: IF-H01 버튼, IF-H02 RGB LED (§5.4) · IF-C01 `Event`, IF-C04 무음 신호, IF-C06 `LedPattern`, IF-C07 마이크 지시 (단말 안 A ↔ B) · IF-M04~M06 요청·취소·반납, IF-M03 발언권 상태 (§5.1) · IF-W03 화면 앱으로 가는 내 상태 (§5.2)

**구현 참고**
- 버전: `python3-gpiozero` 2.0.1, `python3-lgpio` 0.2.2 (apt, 이미지에 설치됨) [실측 version-pin]. venv는 `python3 -m venv --system-site-packages`로 만들어 apt 패키지를 쓴다 [조사 GP §4]. systemd 유닛에 `Environment=GPIOZERO_PIN_FACTORY=lgpio` [조사].
- Pi 5는 GPIO가 RP1에 붙어 RPi.GPIO가 동작하지 않는다. gpiozero 공식 문서 "Only lgpio works on the Pi 5." [조사 GP §4]
- 시작값(모두 예시 ⚠️, 실물 보고 조정 → D-57·D-58): `Button(pin, pull_up=True, bounce_time=0.05)`, `RGBLED(r, g, b, active_high=True, pwm=True)`(공통 음극), 주황 `(1.0, 0.35, 0.0)`, 초록 `(0, 1, 0)`, 점멸 `blink(on_time=0.4, off_time=0.4, on_color=…)`, 상태 전이 후 300ms 입력 무시 [조사 GP §3·§6]. lgpio에서 PWM으로 주황이 고르게 나오는지는 ❓ 실측.
- gpiozero 콜백(`when_pressed`)은 gpiozero 스레드에서 돈다 → `loop.call_soon_threadsafe`로 asyncio 루프에 넘긴다 [조사 PB §3].
- 시험: `GPIOZERO_PIN_FACTORY=mock`, `MockFactory(pin_class=MockPWMPin)`, `pin(n).drive_low()` = 누름 [조사 GP §7]. 노트북에서 상태별 대응 표 전체를 단위 시험한다.
- 백엔드 B 폴더 이름을 `io/`로 하지 않는다(표준 모듈과 충돌) [backend-split §7].
- CS 문서 `gpio-gpiozero.md` §6의 `END` 상태와 "취소 직후 온 승인은 무시"는 쓰지 않는다. 이 카드와 F-07의 5상태·덮어쓰기 원칙이 정본이다.

**먼저 알아야 할 것**: GPIO·풀업·디바운스·lgpio·RGBLED → [gpio-gpiozero.md](../03-cs/system/gpio-gpiozero.md) / 스레드 콜백을 asyncio로 넘기기 → [python-backend.md](../03-cs/backend/python-backend.md) §3 / 참여자 상태도·낙관적 표시 → [floor-control.md](../04-architecture/floor-control.md) §3 / 핀 점유 사실 → `infra/os-install.md` §7 (브랜치 -16)

**미정**: D-02 끼어들기 · D-03 진행자 무음 10초 · D-04 마이크 닫힘 허용 시간 · D-30 무음 타이머 주체 · D-34 진행자 단말 LED · D-56 · D-57(빨강 점멸/점등, 점멸 주기, 주황 색값) · D-58(bounce, 최소 간격, 반응 시간, 길게 누르기) · D-61

**담당·일정**: ⑥ 이정범(B-1 GPIO 어댑터, 배선) + ① 상해(A-5 LED 패턴 결정) ⚠️ A·B 분담 합의 전 · 단위 시험(mock) M3 (11/10), 실물 M4 (11/13) · 에픽 S15P31E111-5 버튼·LED

---

### F-09 진행자 대기열·세션 관리 화면

> 진행자는 진행자 단말의 화면 앱에서 세션을 시작·종료하고, 대기열을 보고 한 명을 골라 승인하고, 발언 중인 사람을 회수한다. 단말 목록과 경고도 이 화면에서 본다.

**원문**
- "진행자용 대기열 UI(요청자 목록·승인·회수)" [명세 p.1]
- 산출물 "진행자 모드 UI (발언권 대기열, 승인·회수 제어, **세션 관리**)" [명세 p.3]
- 목표 "발언권 제어로 동시 발화를 방지하고 진행자가 진행을 통제하는 구조 구현" [명세 p.1]
- "480x320 터치 디스플레이" [명세 p.2]

**멘토 결정**
- 빈 발언권은 대기열 앞사람에게 자동으로 주지 않는다. 웬만하면 관리자(진행자)가 부여한다. [멘토 #1]
- 최종 점검 기대치: "관리자가 큐를 관리하고 다른 기기에서 번역해 TTS로 들림" [멘토 #1]
- 진행자 교체는 수동으로 충분하다. [멘토 #1]
- 화면은 **가로형**으로 개발한다(Gemma Translator UI가 가로형). [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 대기열은 진행자 단말 **도착 순서**. 길이 제한 없음(단말 10대 내외라 최대 9명) | floor-control §7 Q5, ADR-0004 | 결정 10/13 |
| 승인 조건: 발언자 없음 + 대상이 대기열에 있음 + 연결됨 | 처리표 #6 | 결정 10/13 |
| 누군가 발언 중이면 승인을 막는다. 먼저 회수한 뒤 승인(두 번 누름) | floor-control §7 Q4 | ⚠️ 근거 없음, 팀 확인 대기(안건 1-C) |
| 연결 끊긴 단말 승인은 거부하고 "연결 끊김"을 보인다 | 처리표 #7 | 결정 10/13 |
| 참여자 화면에는 대기열 순번을 보이지 않는다(진행자 화면에만) | scenarios S-06 | 결정 10/13 |
| 단말 목록은 **단말 번호**(물리 라벨과 같은 값)로 표시한다. 이름 입력은 없다 | scenarios 열린 질문 8 | 결정 10/13 |
| 세션 시작·종료는 진행자가 화면에서 한다. 종료하면 대기열을 비우고 발언 중이면 회수(세션 종료) | scenarios S-01·S-10, F-07-R16 | 결정 10/13 |
| 진행자 화면 조작(승인·회수·세션 시작·종료)은 MQTT를 거치지 않고 진행자 단말 백엔드의 이벤트 큐로 바로 들어간다 | mqtt-protocol §3 | ⚠️ 추천안 → D-06 |
| 진행자 앱(백엔드) 재시작 = 새 세션 | mqtt-protocol §4.4 | ⚠️ 팀 확인 대기 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-09-R1 | 진행자 단말의 화면 앱은 세션 중 대기열을 **진행자 단말 도착 순서**대로 보여야 한다. 항목마다 단말 번호, 언어, 연결 상태, 대기 시간(진행자 단말 시계 기준)을 보여야 한다. |
| F-09-R2 | 대기열 최대 9명 모두에 대해 승인 조작이 가능해야 한다. 480x320 가로 화면에 다 들어가지 않으면 스크롤을 쓰되, 스크롤해도 현재 발언자와 회수 버튼은 화면에 남아 있어야 한다 ⚠️ (D-63). |
| F-09-R3 | 승인을 누르면 화면 앱은 **승인 의도(대상 단말 번호)만** 백엔드에 보내야 한다. 대기열·현재 발언자 표시는 백엔드가 알린 결과로만 바꿔야 한다(화면 앱 ↔ 백엔드 층에서 화면 앱이 먼저 바꾸지 않는다). |
| F-09-R4 | 누군가 발언 중이면 화면 앱은 모든 승인 버튼을 비활성으로 두고, 참여자 발언 중이면 "먼저 회수", 진행자 본인 발언 중이면 "진행자 버튼으로 반납한 뒤 승인"이라고 보여야 한다(F-07-R8 ⚠️). 화면 앱이 막는 것과 별개로 **백엔드도 거부**해야 한다(처리표 #7a). |
| F-09-R5 | 승인이 거부되면(누군가 발언 중 / 대상 연결 끊김 / 대상이 이미 대기열에 없음 / 세션 없음) 화면 앱은 **거부 사유**를 대상 단말 번호와 함께 잠정 3초 ⚠️ 이상 보여야 한다. |
| F-09-R6 | 화면 앱은 현재 발언자(단말 번호, 언어, 진행자 본인인지)를 보여야 하고(참여자 발언의 무음 경과 표시는 D-85 ⚠️), 참여자가 발언 중이면 **회수** 버튼을 보여야 한다. 회수는 사유 "진행자 회수"로 처리된다(처리표 #11). 진행자 본인이 발언 중일 때 반납은 진행자 버튼으로 한다(F-08-R6). |
| F-09-R7 | **같은 단말 번호를 쓰는 단말이 둘 이상이거나, 진행자 역할 단말이 둘 이상이면** 진행자 단말의 화면 앱은 해당 단말 번호와 함께 **경고**를 보여야 한다. 경고는 원인이 사라질 때까지 남아 있어야 한다. 감지 방법 → D-21 (F-05가 이 번호를 참조한다). |
| F-09-R8 | 세션 관리: 세션이 없으면 "세션 시작"을, 세션 중이면 "세션 종료"와 세션 경과 시간을 보여야 한다. 세션 시작 전에는 대기열·승인 버튼을 보이지 않거나 비활성으로 둔다. 세션 종료는 한 번 더 확인받아야 한다 ⚠️ (D-63). |
| F-09-R9 | 화면 앱은 **단말 목록**을 보여야 한다: 접속한 모든 단말(진행자 포함)의 단말 번호, 역할, 언어, 연결 상태(online/offline), 앱 버전이 다르면 표시. 출처는 `device_info`·`device_presence`(IF-M01·IF-M08)다. 세션 전에도 보인다. |
| F-09-R10 | 단말이 연결 끊김(F-12 기준)이 되면 화면 앱은 단말 번호와 함께 **이탈 경고**를 보여야 한다. 발언 중이던 단말이면 "회수(연결 끊김)", 대기열에 있던 단말이면 "대기열에서 뺌"을 함께 보인다. 경고는 진행자가 확인하거나 그 단말이 재접속할 때까지 남는다 ⚠️. |
| F-09-R11 | 발언이 끝날 때마다 화면 앱은 반납·회수 사유(F-07-R17의 6가지)를 단말 번호와 함께 보여야 한다. |
| F-09-R12 | 진행자 단말도 발화를 받아 번역·재생하므로(F-04-R8) 진행자 화면에도 최근 발화(발화자·원문·번역문)가 최소 1개 보여야 한다 ⚠️ (F-11). |
| F-09-R13 | 진행자 화면의 모든 조작 버튼은 480x320 가로 실물 패널에서 터치 타깃이 D-65 값(조사 시작값 약 10mm) 이상이어야 한다. |
| F-09-R14 | 화면 앱이 새로 열리거나 백엔드와 다시 연결되면, 화면 앱은 백엔드의 전체 상태(snapshot)로 대기열·발언자·세션·단말 목록·경고를 다시 그려야 한다. 화면 앱은 발언권 상태를 따로 보관하지 않는다. |

**동작 — 진행자 화면의 흐름**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','edgeLabelBackground':'#FFFFFF','transitionColor':'#64748B','transitionLabelColor':'#334155'}}}%%
stateDiagram-v2
    [*] --> 세션없음: 진행자로 입장(F-10)
    세션없음 --> 세션중_발언자없음: "세션 시작"
    세션중_발언자없음 --> 세션중_참여자발언: 대기열 항목 "승인"
    세션중_발언자없음 --> 세션중_진행자발언: 진행자 버튼
    세션중_참여자발언 --> 세션중_발언자없음: "회수" / 반납 / 연결 끊김
    세션중_참여자발언 --> 세션중_진행자발언: 진행자 버튼(끼어들기 ⚠️)
    세션중_진행자발언 --> 세션중_발언자없음: 진행자 버튼(반납)
    세션중_발언자없음 --> 세션없음: "세션 종료" + 확인
    세션중_참여자발언 --> 세션없음: "세션 종료" + 확인(회수, 세션 종료)
    세션중_진행자발언 --> 세션없음: "세션 종료" + 확인

    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    classDef partA fill:#ECFDF5,stroke:#10B981,stroke-width:1.5px,color:#064E3B
    classDef mod fill:#EEF2FF,stroke:#6366F1,stroke-width:1.5px,color:#312E81
    세션없음:::sys
    세션중_발언자없음:::ui
    세션중_참여자발언:::partA
    세션중_진행자발언:::mod
```

| 화면 상태 | 보이는 것 | 누를 수 있는 것 |
|---|---|---|
| 세션 없음 | 단말 목록, 경고 | 세션 시작 |
| 세션 중, 발언자 없음 | 대기열(도착 순), 단말 목록 요약, 최근 발화, 경고, 세션 경과 | 대기열 항목 승인, 세션 종료 |
| 세션 중, 참여자 X 발언 중 | X(단말 번호·언어·무음 경과), 대기열(승인 막힘 "먼저 회수"), 최근 발화 | 회수, 세션 종료 |
| 세션 중, 진행자 발언 중 | "진행자 발언 중", 무음 경과 ⚠️ D-03, 대기열(승인 막힘) | 세션 종료 (반납은 진행자 버튼) |

- 이 화면의 조작은 진행자 단말 이벤트 큐에서 MQTT 요청·반납, GPIO 진행자 버튼과 **같은 큐**에 들어가 F-07 처리표 순서대로 처리된다(F-07-R3).
- 시안: 브랜치 -15에 V1(`screens/HostScreen.tsx`, 다크 상단 배너)과 V2(`v2/screens/HostScreen.tsx`, 왼쪽 현재 발언자 + 오른쪽 대기열)가 있다. 둘 다 대기열·승인·회수·"먼저 회수"는 있고, **세션 시작·종료, 단말 목록, 경고, 진행자 발언 상태는 없다.**

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 승인을 누른 순간 대상이 취소를 보냄 | 진행자 단말에 먼저 도착한 쪽이 정답. 취소가 먼저면 승인은 "대기열에 없음"으로 거부, 승인이 먼저면 늦은 취소가 반납 | 처리표 #3·#5 |
| 승인을 두 번 빠르게 누름 | 두 번째는 "누군가 발언 중"으로 거부(#7a). 화면에는 첫 결과만 남기고 거부는 짧게 표시 | F-09-R5 |
| 대상이 끊겼는데 아직 감지 전(최대 약 12초 ⚠️) | 승인은 된다. 그 뒤 연결 끊김 감지로 회수(#9) | ADR-0003, mqtt-protocol §5 |
| 대기열에 10명 이상(가상 단말 시험) | 목록은 모두 보이고(스크롤) 동작은 같다 ⚠️ | N-03 |
| 진행자 화면 앱(Chromium)이 멈춤 | 진행자 버튼은 동작(F-08-R6). Chromium은 kiosk.sh가 다시 띄우고 snapshot으로 복원 | F-09-R14 |
| 진행자 단말 백엔드가 재시작 | 새 `epoch`의 `floor_state`(세션 없음)를 보낸다 → 진행자 화면은 세션 없음으로 돌아가고 "세션이 끝났습니다(재시작)" 경고 ⚠️ | mqtt-protocol §4.4 |
| 같은 단말 번호 두 대 | 같은 MQTT Client ID라 서로 끊어 내며(재접속 1~8초 간격) `device_presence`가 online/offline을 반복한다. 진행자 화면에 F-09-R7 경고 | F-05 구현 참고, D-21 |
| 진행자 역할 단말이 둘 | 두 단말이 각자 같은 SSID로 무선망을 연다(ADR-0005). 서로 다른 브로커라 `device_info`로는 서로 보이지 않을 수 있다 → 설정 단계에서 막는 것이 먼저다(F-10-R8). 같은 브로커에 다른 진행자의 `device_info`가 보이면 F-09-R7 경고 | ⚠️ D-21 |
| 세션 종료 중 발언자가 있음 | 회수(세션 종료) 후 세션 없음. 확인 창에서 "발언 중인 단말이 있습니다"를 함께 보인다 ⚠️ | 처리표 #15 |
| 앱 버전이 다른 단말이 섞임 | 단말 목록에 표시만 한다(입장은 막지 않는다) ⚠️ | mqtt-protocol §4.2 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-09-AC1 | 세션 중, 발언자 없음, A → B 순으로 요청 도착 | 진행자가 B를 승인 | B 발언 중, 대기열 [A], 모든 단말 화면·LED가 같은 상태. A에게 자동으로 넘어가지 않음 | T-UI-01, T-FLOOR-01 |
| F-09-AC2 | A 발언 중, B 대기열 | 진행자 화면에서 B 승인 시도 / 같은 명령을 IF-W04로 직접 보냄 | 화면 승인 버튼 비활성("먼저 회수"), 직접 보낸 명령도 백엔드가 거부하고 사유를 보임 | 신규 T-UI-05 |
| F-09-AC3 | 대기열의 B가 연결 끊김으로 표시됨 | 승인 시도 | 거부, 사유 "연결 끊김" 표시 | 신규 T-UI-05 |
| F-09-AC4 | 세션 없음, 참여자 3대 접속 | 세션 시작 → A 요청·승인 → 세션 종료(확인) | 모든 참여자 세션 대기 → 대기, 종료 때 A 회수(세션 종료), 대기열 비움, 모든 단말 세션 대기 | 신규 T-UI-06 |
| F-09-AC5 | 같은 단말 번호로 설정한 단말 두 대 | 둘 다 부팅·접속 시도 | 진행자 화면에 해당 단말 번호의 중복 경고, 걸린 시간 기록 | 신규 T-UI-05 |
| F-09-AC6 | 실물 3대 + 가상 단말 7대, 대기열 9명 | 9명을 차례로 승인·반납 | 480x320 가로 실물에서 9명 모두 승인 가능, 오탭 0 | T-UI-01 |
| F-09-AC7 | A 발언 중 | A 단말 전원 차단 | 진행자 화면에 A 이탈 경고 + "회수(연결 끊김)", 감지 시간 기록 | T-NET-03 |
| F-09-AC8 | 세션 중, 대기열 2명 | 진행자 단말 Chromium을 종료 → 자동 재시작 | 재시작한 화면이 snapshot으로 같은 대기열·발언자를 보임 | 신규 T-UI-04 |

**인터페이스**: 화면 → 백엔드 승인·회수·세션 시작·종료 → §5.2 IF-W04 / 백엔드 → 화면 대기열·발언자·단말 목록·경고 → IF-W02·IF-W03 / 백엔드 B → A 화면 조작 IF-C02, A → B 화면용 발언권 정보 IF-C10 / 단말 목록 출처 IF-M01·IF-M08, 세션 IF-M02, 발언권 상태 IF-M03

**구현 참고**
- 현재 `protocol.ts`의 `HostFloorState`는 `currentSpeaker`가 `QueueEntry`(참여자)라서 **진행자 발언 중**을 나타낼 수 없고, 세션 없음·단말 목록·경고·마지막 변경 사유가 없다 → §5.2 대응표대로 고친다.
- 대기열 항목 이름은 "참여자 3" 같은 라벨이 아니라 단말 번호(`ssafy-03`, D-11)로 보인다(scenarios 결정).
- 시안의 대기 시간 표시 `대기 0:${초}`는 60초를 넘으면 `0:75`가 된다. 분:초로 바꾼다.
- 승인 거부 사유는 백엔드가 보낸다(IF-W07). 화면 앱이 스스로 판단한 비활성(발언 중이면 승인 막기)은 표시 편의일 뿐이다.
- 480x320 화면 한계: "상태 1개 + 주요 액션 1~2개 + 최근 텍스트 1~2줄" [조사 UI §1]. 대기열 9명 + 현재 발언자 + 최근 발화 + 세션 버튼을 한 화면에 다 넣기 어렵다 → 탭 또는 접는 목록 ⚠️ (D-63).

**먼저 알아야 할 것**: 진행자 단말 상태·처리표 → [floor-control.md](../04-architecture/floor-control.md) §2·§4·§5 / snapshot·재연결 → [websocket-local.md](../03-cs/network/websocket-local.md) §2·§4, [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) §4 / 480x320 레이아웃 → [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) §1·§2 / `device_info`·`device_presence` → `../04-architecture/mqtt-protocol.md` §4.2·§4.3 (브랜치 -12)

**미정**: D-02 끼어들기 · D-03 진행자 무음 10초 · D-06 화면 조작 경로 · D-63(배치, 스크롤, V1/V2, 확인 창) · D-21 · D-23 · D-65(터치 타깃·글자 크기)

**담당·일정**: ⑤ 이승현(화면) + ① 상해(A-3 대기열, A-4 진행자 권한, A-8 중복 경고, A-10 세션 관리) + ⑥ 이정범(B-8 화면 조작 전달) ⚠️ A·B 분담 합의 전 · M3 (11/10) · 에픽 S15P31E111-3 발언권 제어 (git-jira-convention 에픽 표. 화면 공통 요소는 -6)

---

### F-10 부팅 후 역할·언어 설정

> 같은 이미지로 만든 단말이 부팅 뒤 화면에서 역할(진행자/참여자)과 언어(한/영)를 고르면, 진행자면 무선망·브로커를 열고 참여자면 그 무선망에 붙는다. 단말 번호는 고르지 않고 단말 설정 파일에서 읽는다.

**원문**
- "부팅 후 역할(진행자/참여자)·언어(한/영) 설정" [명세 p.1]
- 산출물 "통합 단말 소프트웨어 (전 단말 공통 — ASR·MT·TTS 온디바이스 파이프라인, 발화·수신 처리, 역할·언어 설정)" [명세 p.3]
- "OS: Raspberry Pi OS (64-bit) 전 단말 동일 이미지 / 배포: systemd 자동 등록" [명세 p.2], "전 단말 동일 구성으로 고장 시 예비 단말 즉시 대체 가능" [명세 p.3]
- 검증 순서 ② "1인 1디바이스 구조 전환" [명세 p.3]

**멘토 결정**
- 진행자 교체는 수동으로 충분하다. [멘토 #1]
- 화면은 가로형으로 개발한다. [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| SSID·비밀번호는 모든 이미지에 같은 값. **진행자 역할로 부팅한 단말만** 무선망을 연다 | ADR-0005 | accepted |
| 참여자는 설정 뒤 `device_info`(단말 번호·역할·언어)를 알린다 | scenarios S-01, mqtt-protocol §4.2 | 결정 |
| 단말 번호 = 물리 라벨 = 호스트 이름 = MQTT Client ID = 메시지 `sender`. 형식 추천 `ssafy-NN` | 안건 1-A D-11, mqtt-protocol §1 | ⚠️ 추천안 → D-11 |
| 설정은 단말 설정 파일 하나(§6.1). 단말 번호는 이미지를 구운 뒤 한 번, 역할·언어는 화면에서 고르면 백엔드가 쓴다 | 안건 1-B D-33 | ⚠️ 추천안 → D-33 |
| 무선망은 NetworkManager 핫스팟, 브로커 주소 `10.42.0.1` | 안건 1-A D-16 | ⚠️ 추천안 → D-16 |
| 언어 값은 **하나**(`ko`/`en`): 말하는 언어 = 듣는 언어 | mqtt-protocol §4.2 `lang` 하나 | ⚠️ SD §6의 `LANG_IN`/`LANG_OUT` 두 개 안과 어긋남 |
| 설정 화면에서 단말 번호를 입력받지 않는다 | 안건 2 ⑤ F-10 질문 2 추천 | ⚠️ 팀 확인 대기 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-10-R1 | 단말은 부팅해 백엔드가 준비되면 화면 앱에 **설정 화면**을 띄워야 한다. 설정 화면에서 역할(진행자/참여자)과 언어를 터치로 고르고 "입장"을 누르면 끝나야 한다. 언어 선택지는 설정값의 언어 목록에서 만든다(F-02-R6). |
| F-10-R2 | 설정 화면은 이 단말의 **단말 번호**와 준비 상태(모델 로딩 중/준비됨)를 보여야 한다. 단말 번호는 화면에서 입력·수정할 수 없어야 한다 ⚠️. |
| F-10-R3 | 마지막으로 고른 역할·언어는 단말 설정 파일에 남아야 하고, 다음 부팅 때 설정 화면에 **미리 선택**되어 있어야 한다 ⚠️ (D-62: 미리 선택 + 입장 한 번 누름 / 자동 입장). |
| F-10-R4 | 단말 번호는 D-11 형식(추천 `ssafy-NN`)이어야 한다. 단말 설정 파일이 없거나, 단말 번호가 없거나 형식이 틀리면 단말은 입장을 막고 설정 화면에 오류를 보이며 LED를 설정 오류 패턴으로 바꿔야 한다(F-08 표). 백엔드는 재시작 루프에 빠지면 안 된다. |
| F-10-R5 | **단말 번호는 세션 안에서 유일해야 하고, 중복은 설정 단계에서 막는다.** ① 이미지 복제 절차에서 단말 번호를 물리 라벨과 맞춰 한 번 쓰고(§7), ② 참여자 단말은 자기 단말 번호로 MQTT에 붙기 **전에** 같은 단말 번호가 이미 online인지 확인해 그렇다면 입장을 막고 경고해야 한다 ⚠️ (방법 → D-21). 그래도 겹치면 진행자 화면이 경고한다(F-09-R7). (F-05-R3가 이 번호를 참조한다) |
| F-10-R6 | 진행자를 고르고 입장하면 백엔드는 무선망(핫스팟)과 브로커(mosquitto)를 켜고, 자기 브로커(`localhost`)에 붙은 뒤 새 `epoch`의 `floor_state`(세션 없음)를 보내야 한다. 그동안 화면 앱은 단계(무선망 → 브로커 → 연결)와 실패 단계를 보여야 한다. 입장부터 진행자 화면(세션 없음)까지 걸린 시간을 기록하고, 이 시간은 D-28(진행자 교체 목표) 안에 들어가야 한다. |
| F-10-R7 | 참여자를 고르고 입장하면 단말은 고정 SSID 접속을 확인하고(STA 접속 시점은 D-92 ⚠️) 브로커에 붙을 때까지 "진행자 단말 찾는 중"을 보여야 한다. 진행자 단말이 없어도 재시도를 멈추면 안 된다(간격 1초부터 최대 8초 ⚠️, mqtt-protocol §5). 붙으면 `device_info`를 알리고 세션 대기 화면으로 간다. |
| F-10-R8 | 진행자를 골랐을 때 핫스팟을 켜기 **전에** 같은 SSID가 이미 보이면(다른 진행자 단말이 있음) 단말은 무선망을 열지 않고 입장을 거부해야 하며, 화면 앱은 "이미 진행자 단말이 있음 — 진행자 교체라면 기존 진행자 단말을 끄고 다시 시도"를 보여야 한다 ⚠️ (F-14-R13과 같은 규칙, IF-W07 `moderator_exists`). |
| F-10-R9 | 역할·언어 저장은 **백엔드가** 단말 설정 파일에 써야 한다. 화면 앱은 값을 백엔드에 보내기만 하고(IF-W05), 화면 앱의 로컬 저장소(localStorage)에 두면 안 된다. |
| F-10-R10 | 역할 전환(핫스팟·브로커 켜고 끄기)은 사람이 sudo 비밀번호를 넣지 않고 되어야 한다(sudo가 비밀번호를 묻는다 [실측 10/15]). 방법 → D-72. |
| F-10-R11 | 설정 화면과 이후 모든 화면은 **글자 입력 없이** 터치 선택만으로 쓸 수 있어야 하고, 화면 키보드(squeekboard)가 뜨면 안 된다 ⚠️ (D-60). |
| F-10-R12 | 세션 중에는 역할·언어를 바꿀 수 없어야 한다. 바꾸는 방법(재부팅만 / 설정 화면 재진입)은 D-86 ⚠️. v1 추천은 재부팅이다. |
| F-10-R13 | 진행자 기능(핫스팟 프로필, mosquitto와 설정)은 **모든 이미지에** 들어 있어야 하고, 참여자로 입장하면 켜지지 않아야 한다(N-05-R2, ADR-0005). |

**동작 — 부팅에서 입장까지**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(243,244,246) 단말
        participant SYS as systemd·labwc
        participant BE as 백엔드
        participant UI as 화면 앱(Chromium 키오스크)
    end
    box rgb(255,251,235) 네트워크
        participant NET as NetworkManager·mosquitto
    end
    SYS->>BE: 백엔드 시작 (user service)
    BE->>BE: 단말 설정 파일 읽기·검증 (단말 번호, 마지막 역할·언어)
    SYS->>UI: kiosk.sh가 /healthz를 기다린 뒤 Chromium 실행
    UI->>BE: WS 접속 → snapshot (설정 전, 단말 번호, 모델 준비 상태)
    UI->>BE: 입장 {역할, 언어} (IF-W05)
    BE->>BE: 단말 설정 파일에 저장
    alt 진행자
        rect rgb(238,242,255)
            BE->>NET: 같은 SSID 있는지 확인 → 핫스팟 켜기 → mosquitto 켜기 (D-72)
            BE->>NET: localhost 브로커 접속, floor_state(새 epoch, 세션 없음)
            BE-->>UI: 진행자 화면(세션 없음)
        end
    else 참여자
        rect rgb(236,253,245)
            BE->>NET: 고정 SSID 접속 → 10.42.0.1 브로커 접속(재시도)
            BE->>NET: device_info, device_presence online
            BE-->>UI: 세션 대기 화면
        end
    end
```

| 단계 | 화면 앱 문구(예) | 실패하면 |
|---|---|---|
| 설정 파일 검증 | — | "단말 설정 오류: 단말 번호 없음" + LED 설정 오류, 입장 막음 |
| 모델 로딩 | "모델 준비 중" | 로딩 실패 단계 표시 ⚠️ (입장은 허용, 번역·TTS 불가 표시) |
| (진행자) SSID 검사 | "주변에 진행자 단말이 있는지 확인 중" | 같은 SSID 발견 → 입장 거부·안내(F-10-R8) |
| (진행자) 핫스팟·브로커 | "무선망 여는 중" → "브로커 시작 중" | 실패 단계와 재시도 버튼 ⚠️ |
| (참여자) 접속 | "진행자 단말 찾는 중 · n회" | 계속 재시도 |
| (참여자) 중복 확인 | — | "같은 단말 번호가 이미 접속 중" + LED 설정 오류, 입장 막음 |

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 처음 부팅(기억된 값 없음) | 아무것도 미리 선택하지 않는다. 고르기 전에는 "입장"이 비활성 | F-10-R3 |
| 기억된 역할이 진행자인데 이미 다른 진행자가 있음 | F-10-R8 경고. 사람이 참여자로 바꾸거나 확인 | ADR-0005 |
| 진행자 단말이 고장 → 예비 단말을 진행자로 입장 | 새 세션(ADR-0005). 참여자는 같은 SSID로 자동 재접속(N-05-R4) | D-28 |
| 진행자를 골랐는데 핫스팟 실패(Wi-Fi 국가 미설정, rfkill 등) | 실패 단계 표시, 설정 화면으로 돌아갈 수 있음 ⚠️ | F-10-R6 |
| 참여자가 SSAFY Wi-Fi 같은 다른 저장된 무선망에 붙음 | 참여자 단말에는 우리 SSID만 저장하거나 우선순위를 최상위로 둔다 [조사 WF §6] | §7 |
| 설정 파일을 쓰는 중 전원이 꺼짐 | 임시 파일에 쓰고 이름을 바꿔(원자적 교체) 깨진 파일이 남지 않게 ⚠️ | §6.1 |
| 같은 단말 번호를 가진 단말이 먼저 접속해 있음 | 나중 단말이 입장 거부(F-10-R5). 먼저 단말은 그대로 | MQTT Client ID 겹침 |
| 언어를 3개 이상으로 늘림(O-03) | 언어 목록 설정값만 바꾸면 설정 화면 선택지가 늘어나야 한다 | F-02-R6 |
| 화면 터치가 안 됨(R-14류 고장) | 기억된 값으로 입장할 수 있어야 한다 ⚠️ (D-62의 자동 입장 안) | A-06 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-10-AC1 | 새로 구운 단말(단말 번호만 씀) | 부팅 → 참여자·English → 입장 | 세션 대기 화면, 진행자 단말 목록에 그 단말 번호·`en`·online | T-UI-02 |
| F-10-AC2 | 무선망이 없는 상태 | 한 단말에서 진행자·한국어 → 입장 | 핫스팟·브로커가 켜지고 다른 단말이 붙음. 입장부터 진행자 화면까지 걸린 시간 기록, sudo 비밀번호 입력 0회 | 신규 T-UI-07 |
| F-10-AC3 | 참여자·영어로 입장했던 단말 | 재부팅 | 설정 화면에 참여자·영어가 미리 선택됨(또는 D-62 결과대로) | 신규 T-UI-07 |
| F-10-AC4 | `ssafy-02`가 접속 중 | 단말 번호를 `ssafy-02`로 잘못 쓴 다른 단말이 참여자로 입장 | 나중 단말 입장 거부·경고·LED 설정 오류, 먼저 단말은 끊기지 않음 | 신규 T-UI-07 |
| F-10-AC5 | 진행자 단말 A 운용 중 | 단말 B에서 진행자 선택 | B는 핫스팟을 켜지 않고 입장을 거부, 안내 문구 표시 | 신규 T-UI-07 |
| F-10-AC6 | 단말 설정 파일 삭제 | 부팅 | 화면 오류 + LED 설정 오류, 백엔드 재시작 반복 없음(`journalctl`로 확인) | 신규 T-UI-07 |
| F-10-AC7 | 터치를 켠 단말 | 설정 화면과 모든 화면을 차례로 띄움 | 화면 키보드가 한 번도 뜨지 않음 | 신규 T-UI-09 |

**인터페이스**: 설정 조회·저장 → §5.2 IF-W05, snapshot의 설정 부분 IF-W02 / 단말 설정 파일 → §6.1 / 백엔드 B → A 설정 IF-C05 / `device_info` IF-M01, `device_presence` IF-M08 / 화면·터치 IF-H05

**구현 참고**
- 시안(-15)의 설정 화면: 역할 "진행자 Host / 참여자 Guest", 언어 "한국어 / English", "입장 · Join". `deviceId`는 `DEV-03`(→ D-11 형식으로), "진행자 단말 CH-01 감지됨", "SoftAP 연결 대기" 문구가 있다. **"입장" 버튼이 `hostDetected`가 아니면 비활성이라 진행자를 골랐을 때도 막힌다** → 진행자는 감지 조건 없이 입장하게 고친다. 새로고침하면 선택이 사라진다(저장 연동 전, README).
- 역할 전환 권한 후보(D-72, §10.4와 같은 번호): ① 역할을 저장하고 재부팅, 부팅 때 root oneshot이 역할을 읽어 켬 ② systemd `.path` 유닛이 설정 파일 변경을 보고 root 서비스 실행 ③ polkit 규칙 하나로 이 사용자가 진행자 유닛(`e111-moderator`, 핫스팟 + mosquitto ⚠️ 이름 미정)만 켜고 끄게 함 ④ sudoers에 정확한 명령 몇 개만 NOPASSWD. 어느 것이든 이미지를 만들 때 한 번 sudo로 설치한다. 데스크톱 활성 세션 사용자가 `nmcli`로 핫스팟을 켤 수 있는지(NetworkManager 기본 polkit)는 ❓ 실측.
- mosquitto는 아직 이미지에 없다 [실측 version-pin §4]. 모든 이미지에 설치하되 기본 비활성으로 둔다(F-10-R13).
- NetworkManager 핫스팟 예: `nmcli connection add type wifi ... 802-11-wireless.mode ap ipv4.method shared ipv4.addresses 10.42.0.1/24` [조사 WF §3.3]. Wi-Fi 국가 `KR` 필수(설정됨 [실측]).
- 화면 키보드 끄기: `sudo raspi-config nonint do_squeekboard S3` [실측 os-install §7]. 끄기로 정하면(D-60 추천) 이미지에 넣는다.
- 설정 화면 V2 시안은 2x2 큰 버튼이라 터치 타깃이 크다. 가로형 [멘토 #2]과 맞다.

**먼저 알아야 할 것**: 장치별 설정 분리·systemd → [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §2·§6 / NetworkManager 핫스팟 → [wifi-softap.md](../03-cs/network/wifi-softap.md) §3·§6·§8 / 같은 Client ID 끊김 → [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md) §3 / 진행자 교체 → [ADR-0005](../adr/0005-진행자-교체-시-새-세션.md) / 이미지·sudo 사실 → `infra/os-install.md`, `infra/version-pin.md` (브랜치 -16)

**미정**: D-11 단말 번호 형식 · D-16 무선망 방식 · D-28 진행자 교체 목표 시간 · D-33 설정 저장 위치 · D-62 · D-72 · D-21 · D-60

**담당·일정**: ⑤ 이승현(설정 화면) + ⑥ 이정범(B-9 설정 API·저장) + 인프라 손정민(권한, 핫스팟·mosquitto 유닛, 단말 번호 쓰기 절차) + ① 상해(중복 감지 A-8) · 설정 화면·파일 M1 (~10/30, §11.1 검증 ② "1인 1디바이스") ⚠️ traceability는 M2, 진행자 무선망 기동 M2 (11/4) · 에픽 S15P31E111-6 단말 화면·설정 (무선망은 -4)

---

### F-11 화면 표시 (발화자·원문·번역문·발언권 상태)

> 모든 단말의 3.5인치 가로 화면에 지금 누가 말하는지, 그 원문과 내 언어 번역문, 내 발언권 상태와 연결 상태를 보인다. 인터넷 없이 단말 안 파일만으로 그린다.

**원문**
- "화면 표시(현재 발화자·원문·번역문·발언권 상태)" [명세 p.2]
- "하드웨어(공통): … 480x320 터치 디스플레이" [명세 p.2]
- "Frontend: React + Vite, 소형 디스플레이 대응 UI, Chromium 키오스크 모드" [명세 p.2]
- "인터넷·외부 API 없이 완전 오프라인" [명세 p.1]

**멘토 결정**: 화면은 **가로형**으로 개발한다. Gemma Translator UI가 가로형에 맞춰져 있어 세로보다 가로가 좋다. [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 상태의 주인은 백엔드. 화면 앱은 표시와 의도 전달만 한다 | [조사 UI §4], backend-split §5 | 설계 원칙 ⚠️ |
| 끼어들기로 재생을 버린 발화도 화면 원문은 남긴다 | scenarios S-04, F-07-R13 | 결정 10/13 |
| TTS 적체로 버린 발화도 원문은 표시한다 | scenarios S-08 | 결정 10/13 |
| 참여자 화면에는 대기열 순번을 보이지 않는다 | scenarios S-06 | 결정 10/13 |
| 참여자 문구: "세션 시작 전 / 요청 중 / 발언 중 / 진행자와 연결 끊김" | floor-control §3 | 결정 10/13 |
| 자기 발화 원문을 자기 화면에 보인다 | 안건 1-A D-10 | ⚠️ 추천안 → D-10 |
| 재접속한 단말은 놓친 발화를 "놓친 발화 N건"으로만 보이고 음성은 지금 것만 | mqtt-protocol §5 | ⚠️ 멘토 #2 답 없음 → D-09 |
| 화면 앱 레이아웃 기준은 가로 480x320 | [멘토 #2], 브랜치 -15 | 결정. 실제 HDMI 출력은 800x480 [실측 10/15] → D-59 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-11-R1 | 세션 중 모든 단말의 화면 앱은 **현재 발언자**(단말 번호, 진행자인지, 언어)를 보여야 한다. 발언자가 없으면 "발언자 없음"을 보여야 한다. |
| F-11-R2 | 발화를 받으면 화면 앱은 **발화자(발신 단말 번호)·원문**을 보이고, 번역했으면 **번역문**을 함께 보여야 한다. 원문 언어가 내 언어와 같으면 원문만 보인다(번역문 없음). |
| F-11-R3 | 화면 앱은 원문을 **번역을 기다리지 않고 먼저** 보여야 하고, 번역문은 도착하는 대로(번역문 조각 단위 가능) 채워야 한다. 번역 중이면 "번역 중"을 보인다. 화면 갱신은 100~200ms 단위로 묶어도 된다 [조사 UI §6]. |
| F-11-R4 | 화면 앱은 **내 발언권 상태**를 이 카드의 「참여자 화면」 표 문구로 보여야 한다(상태 구분은 F-08 「상태별 대응 표」를 따른다). 상태는 LED와 같은 색을 쓰되 **색만으로 구분하지 않고 텍스트 라벨을 함께** 보여야 한다. |
| F-11-R5 | 내 발언이 끝나면(반납·회수) 화면 앱은 사유(본인 반납 / 시간 초과 / 진행자 회수 / 진행자 끼어들기 ⚠️ / 연결 끊김 / 세션 종료)를 잠정 3초 ⚠️ 이상 보여야 한다(F-07-R17). |
| F-11-R6 | 발언 중인 단말의 화면 앱은 **무음 경과**(n/10초)를 보여야 한다. 값은 백엔드가 준다(D-30). |
| F-11-R7 | 자기 발화는 "내 발화"로 구분해 보이고, 재생하지 않는다(F-05). 표시 여부는 D-10(추천 표시). |
| F-11-R8 | 재생하지 못한 발화(TTS 적체로 버림 F-06, 끼어들기로 버림 F-07-R13)도 원문은 보이고 "재생 안 됨"을 표시해야 한다 ⚠️. |
| F-11-R9 | 재연결한 단말은 끊긴 동안 놓친 발화를 처리 방식 D-09대로 보여야 한다(팀 안: "놓친 발화 N건", 음성 재생 없음 ⚠️). |
| F-11-R10 | 화면 앱은 연결 문제 세 가지를 **구분해** 보여야 한다: ① 화면 앱 ↔ 백엔드 끊김("연결 중…" 덮개, 화면 앱이 스스로 앎) ② 백엔드 ↔ 진행자 단말 끊김("진행자와 연결 끊김", F-12. 본인 단말 표시는 멘토 확인 전 ⚠️ D-18) ③ 신호 약함(RSSI 보조 경고, F-12 ⚠️). ②를 "통신 범위 이탈"로만 표시하면 안 된다(진행자 단말이 꺼진 경우와 구분이 안 됨). |
| F-11-R11 | 화면 앱은 **단말 안 파일만** 불러와야 한다. 한글 폰트를 포함한 모든 글꼴·아이콘·스크립트가 단말 안에 있어야 하고, 실행 중 외부 요청이 0건이어야 한다(N-01-R3). 한글이 실물에서 깨지지 않아야 한다(D-64). |
| F-11-R12 | 화면 앱은 발언권·진행자 연결(F-11-R10 ②③)·자막 상태를 **스스로 바꾸지 않고** 백엔드 이벤트로만 바꿔야 한다(화면 앱 ↔ 백엔드 층). 화면 앱이 스스로 아는 것은 화면 앱 ↔ 백엔드 연결(①)뿐이다. 단말 ↔ 진행자 단말 층의 낙관적 표시(F-07)는 백엔드가 정하고 화면 앱은 그 결과를 그린다. |
| F-11-R13 | 화면 앱은 가로 480x320 레이아웃으로 **패널 전체**를 채워야 한다. 실제 HDMI 출력 해상도와 맞추는 방법은 D-59를 따른다. 화면의 일부(예: 800x480 중 480x320)만 쓰면 안 된다. |
| F-11-R14 | 주 텍스트(내 언어 문장: 번역문, 같은 언어면 원문)와 상태 라벨은 실물 패널에서 1m ⚠️ 거리에서 읽혀야 한다. 시작값: 주 텍스트 18~20px 이상, 상태 표시 28px 이상 [조사 UI §1] (패널 픽셀 기준. 값 확정 → D-65). |
| F-11-R15 | 긴 문장은 스크롤 없이 마지막 2줄 + 말줄임으로 보여야 한다 [조사 UI §2] ⚠️. 최근 발화는 1~2개만 보인다. |
| F-11-R16 | 화면 앱은 Chromium 키오스크 모드(주소창·오류 대화상자·첫 실행 안내 없음, 핀치 확대·스와이프 뒤로가기 없음)로 전원만 켜면 떠야 하고, Chromium이 죽으면 다시 떠야 한다. 화면 자동 꺼짐은 꺼야 한다(C-11, N-05-R3). |
| F-11-R17 | 화면 문구는 단말 설정 언어로 보여야 한다(한국어 단말은 한국어, 영어 단말은 영어) ⚠️. |
| F-11-R18 | 30분 연속 운용(N-06) 동안 화면 앱의 메모리 사용량이 계속 늘면 안 된다. 자막 목록은 화면 표시용 최근 N개 ⚠️만 들고 있는다(로그는 백엔드 §6.3). |

**동작 — 참여자 화면 (가로 480x320)**

| 상태 | 위쪽 띠(상태) | 가운데(주 영역) | 아래 띠 |
|---|---|---|---|
| 세션 대기 | "세션 시작 전" | 단말 번호·언어 | 연결 상태 |
| 대기 | "대기 · 발언자: ssafy-01(진행자, ko)" | 최근 발화: 내 언어 문장(크게) + 원문(작게) | "버튼을 누르면 발언 요청" |
| 요청 중 | "요청 중"(주황) | 최근 발화 계속 표시 ⚠️ (시안은 대기 애니메이션만) | "버튼을 다시 누르면 취소" |
| 발언 중 | "발언 중 · 마이크 열림"(초록) | 내 원문(D-10), 무음 n/10초 | "버튼을 누르면 반납" |
| 연결 끊김 | "진행자와 연결 끊김"(빨강) | 재연결 시도 횟수, 마지막 수신 경과 | — |

- 진행자 단말의 화면은 F-09가 정한다. 진행자 화면에도 최근 발화 1개 이상(F-09-R12).
- 발화 한 줄의 표시 단위는 발화 키(세션, 발언 번호, 발신 단말, 발화 번호)다. 같은 키가 두 번 오면 한 번만 그린다(F-04-R5).

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(236,253,245) 발언 단말
        participant A as 발언 단말 (en)
    end
    box rgb(240,249,255) 수신 단말
        participant BE as 수신 단말 백엔드 (ko)
        participant UI as 수신 단말 화면 앱
    end
    A->>BE: utterance "Where is the exit?" (IF-M07)
    BE->>UI: 자막 추가: 발화자 A, 원문, 번역 중 (IF-W03)
    rect rgb(245,243,255)
        BE->>BE: 번역(F-02)
        BE->>UI: 번역문 채움 "출구가 어디예요?"
    end
    rect rgb(255,241,242)
        BE->>BE: TTS 재생 큐(F-06)
        BE->>UI: 재생 상태: 재생 중 → 끝 (또는 버림)
    end
```

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 끼어들기로 회수된 A의 대기 발화 | 원문은 남기고 "재생 안 됨" | F-07-R13, S-04 |
| TTS 적체로 오래된 발화 버림 | 원문은 남기고 "재생 안 됨" | F-06, S-08 |
| 번역이 실패하거나 너무 늦음 | 원문만 남기고 "번역 실패" ⚠️ | F-02 |
| 백엔드 재시작 | "연결 중…" 덮개 → 재연결 → snapshot으로 다시 그림 | F-11-R10·R12 |
| 진행자 단말이 꺼짐 | "진행자와 연결 끊김". 이탈(내가 멀어짐)과 구분이 안 되면 문구를 "진행자와 연결 끊김"으로 통일 ⚠️ | F-12 |
| 한 발언에 발화가 빠르게 여러 개 | 최근 1~2개만 보이고 나머지는 밀어낸다 | F-11-R15 |
| 원문 500자(최대 ⚠️) | 마지막 2줄 + 말줄임 | mqtt-protocol §4.6 |
| 화면 터치로 요청하는 버튼을 둘지 | D-61. 두지 않으면 참여자 화면에 터치 버튼을 그리지 않는다(시안의 "요청 취소"·"발언 종료" 버튼) | A-06 |
| 저전압·스로틀링 이력 | 상태 띠에 작은 경고 ⚠️ (LED는 쓰지 않음) | N-07, [조사 PW §6] |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-11-AC1 | 세션 중, P(ko 진행자), A(en 발언 중), B(en) | A가 "Where is the exit?" | P 화면: 발화자 A·원문·한국어 번역문 / B 화면: 발화자 A·원문만 / A 화면: 내 발화(D-10) | T-UI-03 |
| F-11-AC2 | 위와 같음 | 화면 녹화로 순서 확인 | 원문이 번역문보다 먼저 나타남 | T-UI-03 |
| F-11-AC3 | A 발언 중, A 발화 2개가 B 재생 대기 | 진행자 끼어들기 | B 화면에 A 원문 2개가 남고 "재생 안 됨" | T-FLOOR-07 |
| F-11-AC4 | 세션 중 | 백엔드를 `systemctl --user restart` | "연결 중…" 덮개 → 재연결 뒤 발언권·자막 상태가 백엔드와 같음 | 신규 T-UI-04 |
| F-11-AC5 | 모든 외부 망 차단, Wi-Fi 끈 채 재부팅 | 화면 앱의 모든 화면을 띄움 | 한글 정상, Chromium 네트워크 기록에 외부 요청 0건 | 신규 T-UI-08 |
| F-11-AC6 | 실물 패널(D-59 반영) | 1m ⚠️ 거리에서 3명이 읽음, 모든 버튼 10회씩 누름 | 주 텍스트·상태 라벨 판독, 오탭 0, 화면 전체 사용 | 신규 T-UI-09 |
| F-11-AC7 | 참여자 A 대기 | 진행자 단말 전원 차단 | A 화면 "진행자와 연결 끊김"(F-12 기준 시간 안), LED 빨강 점멸 ⚠️ | T-NET-04 |
| F-11-AC8 | 30분 연속 시연 | 화면 앱(Chromium) 메모리를 시작·끝에 기록 | 증가량 기록, 화면 멈춤 0 | T-E2E-02 |

**인터페이스**: 백엔드 → 화면 자막·발언권·연결 이벤트 → §5.2 IF-W02·IF-W03·IF-W06 / A → B 화면용 발언권 정보 IF-C10, 재생 지시 IF-C08 / 화면·터치 IF-H05 / 발화 원문 IF-M07

**구현 참고**
- 시안(-15) 참여자 화면: V1 `ParticipantScreen`(수신 중/요청/발언 3개 본문 + `OutOfRangeScreen`), V2 `ListeningScreen`·`RequestingScreen`·`SpeakingScreen`·`OutOfRangeScreen`(상태색 전면). V2 `ListeningScreen`은 번역문을 크게, 원문을 작게 그린다(이 카드와 같음).
- 시안의 글자 크기는 대부분 11~13px이고 번역문만 19~23px다. 조사 권장(본문 18~20px, 상태 28px)보다 작다 → 실물 판독 후 키운다(T-UI-09).
- 시안은 글꼴을 `system-ui, "Malgun Gothic", "Apple SD Gothic Neo"`로 둔다. 앞의 둘은 Windows·macOS 글꼴이라 Pi에는 없다. Pi 이미지에 한글 글꼴 패키지가 있는지 ❓ 확인 → 없으면 woff2 번들(Pretendard·Noto Sans KR 등, 라이선스 확인, 굵기 1~2개, 서브셋 [조사 UI §5]).
- 시안의 발언 중 화면 "번역 미리보기"(내 원문을 상대 언어로 번역)는 명세·F-04-R7(발신 단말은 받는 쪽 언어를 신경 쓰지 않음)에 없는 기능이고, 발언 중에 MT를 돌려 CPU를 더 쓴다(R-08) → 빼는 것을 추천 ⚠️ (D-66).
- 시안의 "PTT" 문구는 누르고 있는 동안 말하는 방식을 뜻해 우리 버튼(누를 때마다 전환)과 다르다 → "버튼"으로.
- 키오스크: labwc `~/.config/labwc/autostart` → `kiosk.sh`(`/healthz` 기다림 → `chromium --kiosk --noerrdialogs --disable-infobars --no-first-run …`) [조사 SD §4.2]. Chromium 155, 실행 파일 이름 `chromium` [실측 version-pin]. `--disable-pinch`, `--overscroll-history-navigation=0`은 버전별 동작 확인 ❓.
- 화면 자동 꺼짐은 `do_blanking 1`로 껐지만 10분 뒤 실제로 안 꺼지는지 확인 필요 [실측 version-pin §5].
- 빌드: 개발 PC에서 `npm run build` → `dist/`만 단말에 넣고 백엔드가 서빙한다. 단말에 Node.js가 필요 없다 [조사 UI §3]. React·Vite 버전은 `package.json`이 `^`로 열려 있으니 lockfile과 버전 고정표에 적는다(N-08).

**먼저 알아야 할 것**: 480x320 키오스크 UI·오프라인 자산·성능 → [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) / 키오스크 자동 실행 → [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §4 / WS 재연결·연결 상태 3종 → [websocket-local.md](../03-cs/network/websocket-local.md) §4 / 화면 해상도·터치 사실 → `infra/os-install.md` §7 (브랜치 -16)

**미정**: D-09 놓친 발화 · D-10 자기 발화 표시 · D-30 무음 경과 값 · D-59 · D-64 · D-65(글자 크기·터치 타깃·보일 항목) · D-61 · D-66

**담당·일정**: ⑤ 이승현 (+ ⑥ 이정범 화면 이벤트, 인프라 손정민 키오스크·해상도) · M3 (11/10) · 에픽 S15P31E111-6 단말 화면·설정

---

### F-12 통신 범위 이탈 경고

> 단말이 범위를 벗어나거나 꺼지면 진행자 단말이 정해진 시간 안에 알아채 경고하고, 끊긴 단말 자신도 마이크를 닫고 알린다. 돌아오면 사람 손 없이 다시 붙는다.

**원문**
- "화면 표시(현재 발화자·원문·번역문·발언권 상태), **통신 범위 이탈 경고**, 고유명사 용어집으로 번역 일관성 확보" [명세 p.2]
- 산출물 "오프라인 무선망 구성 (SoftAP 설정, MQTT 브로커, 발화 배포 및 발언권 프로토콜, **통신 두절 감지**)" [명세 p.3]
- "현 구현 범위는 근거리(약 10m) 그룹 운용" [명세 p.3]
- 누구에게 경고하는지, 몇 초 안에 알아채야 하는지, 어떻게 표시하는지는 원문에 없다.

**멘토 결정** [멘토 #1]
- 끊김 판단 = **10초 이상, 재시도 3회**. 감지가 느려도 괜찮다.
- RSSI(신호 세기) 사전 경고는 **보조**다.
- 끊김 감지 6~12초(mqtt-protocol v1)가 "10초 이상"을 만족하는지 #2에서 물었으나 답을 받지 못했다 ⚠️. [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 끊김 판정은 MQTT Keep Alive **6초** + Will Delay **3초**로 한다. 끊긴 뒤 약 6~12초에 브로커가 그 단말의 `offline`을 대신 발행한다 | [mqtt-protocol](../04-architecture/mqtt-protocol.md) §2·§5 | ⚠️ 잠정. "10초 이상"의 해석과 값은 T-NET-03 실측 + 멘토 리뷰로 확정(MQTT v1 리뷰를 #2에서 요청했으나 답 없음) → D-17 |
| 진행자 단말은 참여자의 `device_presence` = `offline`(브로커가 Will로 대신 보낸 것 포함)을 받았을 때 그 단말을 연결 끊김으로 판정한다 | mqtt-protocol §4.3·§5 | v1 제안 |
| 발언 중인 단말이 끊기면 회수(사유 연결 끊김), 대기열에 있던 단말이 끊기면 대기열에서 뺀다. 재접속하면 처음부터 요청 | [ADR-0004](../adr/), [floor-control](../04-architecture/floor-control.md) 처리표 #9·#10 | accepted |
| 참여자 단말은 브로커와의 연결이 끊기거나 진행자 단말의 `offline`을 받으면 즉시 마이크를 닫고 "연결 끊김" 상태로 간다 | floor-control §3, mqtt-protocol §5 | 결정 10/13 |
| 연결 끊김 상태의 참여자 LED = **빨강 점멸** | floor-control §7 Q6 | ⚠️ 멘토 확인 남음(#2에서 답 없음) |
| 이탈 경고를 진행자 화면과 끊긴 본인 단말 **양쪽**에 표시 | scenarios 열린 질문 9 | ⚠️ 멘토 확인 남음(#2에서 답 없음) → D-18 |
| 재접속하면 retained `floor_state`를 받아 로컬 상태를 진행자 단말 쪽으로 덮어쓴다 | floor-control §3, 처리표 #14 | 결정 10/13 |
| Wi-Fi 연결 목록(AP의 station 목록)은 끊김 판정 근거로 쓰지 않는다. hostapd `ap_max_inactivity` 기본값이 300초라 너무 느리다 | [조사] [wifi-softap](../03-cs/network/wifi-softap.md) §3.2, [mqtt-deep-dive](../03-cs/network/mqtt-deep-dive.md) §4 | 조사 |
| 진행자 Pi 전체가 꺼지면 브로커도 꺼져 진행자의 Will이 나가지 않는다. 참여자는 자기 연결 끊김으로 안다. 진행자 앱만 죽으면 브로커가 진행자의 Will(`offline`)을 발행한다 | mqtt-protocol §4.3 | v1 |

**끊김 판정 시간 — "10초 이상, 재시도 3회"를 어떻게 맞추나** (→ D-17)

| 방식 | 끊긴 뒤 판정까지 | "대략 10초 수준"으로 읽으면 | "적어도 10초는 지나야 판정"으로 읽으면 | 비고 |
|---|---|---|---|---|
| ① Keep Alive 6초 + Will Delay 3초 (mqtt-protocol v1) | 약 6~12초 (브로커 3~9초 + 3초) [계산] | 맞음 | 맞지 않음(6초에 판정될 수 있음) | Keep Alive에는 "재시도 횟수" 개념이 없다 |
| ② 앱 하트비트 3초 주기, 3회 연속 못 받으면 끊김 | 9~12초 [조사 mqtt-deep-dive §4 계산] | 맞음 | 맞지 않음 | "3회"와 바로 대응한다. LoRa(O-05)에서도 동작. MQTT Keep Alive와 이중 구조 |
| ③ Keep Alive 8초 + Will Delay 6초 | 약 10~18초 [계산] | 느림 | 맞음 | 값은 예시 ⚠️ |

- 브로커 쪽 감지: Keep Alive가 K초면 브로커는 마지막 패킷 뒤 1.5K초에 끊는다. 그래서 끊긴 순간부터 0.5K~1.5K초 뒤에 감지하고, 여기에 Will Delay와 브로커 타이머 해상도(❓)가 더해진다. [조사 mqtt-deep-dive §4, MQTT 5.0 §3.1.2.10]
- 멘토가 "느려도 된다"고 했으므로 헛경보(잠깐 끊긴 것에 경고)를 줄이는 쪽을 먼저 본다 ⚠️.
- **잠정 기준** (D-17이 정해질 때까지 완료 기준에 쓴다): 끊긴 순간부터 진행자 단말의 판정까지 **12초 이내** ⚠️, 3초 미만의 끊김에는 경고하지 않는다 ⚠️.
- 참여자 쪽에서 브로커(진행자 단말)가 사라진 것을 알아채는 시간은 paho가 PINGRESP를 얼마나 기다리는지에 달렸고, 확인하지 않았다 ❓ → 신규 T-NET-08에서 잰다. [mqtt-protocol §5]

**요구사항**

| ID | 요구사항 |
|---|---|
| F-12-R1 | 진행자 단말은 참여자 단말과 브로커의 연결이 끊긴 뒤 **D-17 안에**(잠정 12초 이내 ⚠️) 그 단말을 "연결 끊김"으로 판정해야 한다. 판정 근거는 그 단말의 `device_presence` = `offline`(IF-M08, 브로커가 Will로 대신 보낸 것 포함)이다. **이 판정이 F-07-R11의 "연결 끊김 감지"다.** |
| F-12-R2 | 끊긴 뒤 Will Delay(잠정 3초 ⚠️) 안에 다시 접속한 단말은 연결 끊김으로 판정하지 않아야 한다(헛경보 방지). |
| F-12-R3 | 진행자 단말은 Wi-Fi 연결 목록(AP의 station 목록, DHCP 리스)이나 RSSI만으로 연결 끊김을 판정하면 안 된다. 이 값들은 보조 표시에만 쓸 수 있다. |
| F-12-R4 | 진행자 단말은 참여자를 연결 끊김으로 판정하면 진행자 화면 앱의 단말 목록에서 그 단말을 "연결 끊김"으로 바꾸고, 단말 번호가 보이는 이탈 경고를 띄워야 한다. 그 단말이 `online`으로 돌아오면 "연결됨"으로 되돌려야 한다. |
| F-12-R5 | 진행자 단말은 연결 끊김을 판정하면 F-07-R11대로 발언권을 정리해야 한다(발언 중 → 회수, 사유 연결 끊김 / 대기열 → 제거). |
| F-12-R6 | 참여자 단말은 브로커와의 연결이 끊긴 것을 알거나(paho `on_disconnect`) 진행자 단말의 `offline`을 받으면 **즉시**(D-04 허용 시간 안) 마이크를 닫고 "진행자와 연결 끊김" 상태로 가야 한다. |
| F-12-R7 | 연결 끊김 상태의 참여자 단말은 자기 화면 앱에 이탈 경고를 띄우고 LED를 빨강 점멸 ⚠️로 바꿔야 한다(F-08 표·F-11 표의 본인 쪽 표시는 모두 이 ⚠️를 따른다). 경고를 진행자 쪽과 본인 쪽 양쪽에 띄우는 것은 멘토 확인 전이다 → D-18. |
| F-12-R8 | 연결 끊김 상태의 참여자 단말은 버튼 입력을 무시해야 한다. 끊긴 동안 누른 버튼을 기억했다가 재접속 뒤 요청으로 보내면 안 된다 ⚠️(재접속하면 처음부터 요청, ADR-0004). |
| F-12-R9 | 참여자 단말은 사람 조작 없이 재접속을 계속 시도해야 한다. 간격은 1초부터 두 배씩, 최대 8초 ⚠️이고 횟수 상한을 두지 않는다. 부팅 직후 무선망·브로커가 아직 없어 첫 접속이 실패해도 같다. 화면 앱에 재시도 횟수를 보일 수 있다. |
| F-12-R10 | 참여자 단말은 재접속하면 `device_info`와 `online`을 다시 알리고, retained `floor_state`를 받아 로컬 발언권 상태·LED·화면을 덮어쓴 뒤 이탈 경고를 내려야 한다(F-07 처리표 #14). |
| F-12-R11 | 참여자 단말은 진행자 Pi 전체가 꺼진 경우(자기와 브로커의 연결 끊김)와 진행자 앱만 멈춘 경우(브로커는 살아 있고 진행자 단말의 `offline` 수신)를 구분해 로그에 남겨야 한다. 두 경우 모두 마이크를 닫는다. 화면에서 구분해 보일지는 D-20. |
| F-12-R12 | 참여자 단말은 신호 세기(RSSI, dBm)가 약해지면 연결이 끊기기 전에 자기 화면 앱에 "신호 약함" 사전 경고를 띄울 **수 있다**(멘토 "보조"). 쓰면 임계값·평균 구간·히스테리시스는 거리 실측(신규 T-NET-13)으로 정하고(D-19), 이 경고는 발언권 상태와 마이크를 바꾸면 안 된다. |
| F-12-R13 | 끊김 감지 값(Keep Alive, Will Delay, Session Expiry, 재접속 간격, RSSI 임계값)은 코드에 박지 않고 설정값으로 둬야 한다 ⚠️(실측 뒤 바꾼다). |
| F-12-R14 | 진행자 단말은 연결 끊김 판정과 재접속마다 단말 번호, 종류(끊김/재접속), 진행자 단말 시각을 로그에 남겨야 한다(T-NET-03 측정, O-02). |

**동작 — 참여자 단말이 꺼질 때**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','actorBkg':'#FFFFFF','actorBorder':'#94A3B8','actorTextColor':'#1E293B','actorLineColor':'#CBD5E1','signalColor':'#475569','signalTextColor':'#1E293B','noteBkgColor':'#FEF9C3','noteBorderColor':'#EAB308','noteTextColor':'#713F12','labelBoxBkgColor':'#EEF2FF','labelBoxBorderColor':'#6366F1','labelTextColor':'#312E81','loopTextColor':'#3730A3','activationBkgColor':'#E0E7FF','activationBorderColor':'#6366F1'}}}%%
sequenceDiagram
    box rgb(236,253,245) 참여자
        participant A as 참여자 A
    end
    box rgb(238,242,255) 진행자 단말
        participant BR as 브로커 (mosquitto)
        participant P as 백엔드 A
        participant PS as 진행자 화면 앱
    end
    A-xBR: 전원 차단 / 범위 이탈 (패킷이 끊김)
    rect rgb(254,242,242)
        Note over BR: Keep Alive 6초 × 1.5 = 9초 동안 아무것도 못 받음 → 연결 끊음 (끊긴 뒤 3~9초)
        Note over BR: Will Delay 3초 기다림 (그 안에 A가 돌아오면 취소)
        BR->>P: e111/v1/device/A/presence = offline (Will, retained)
    end
    rect rgb(255,251,235)
        P->>P: A 연결 끊김 판정 → 발언 중이면 회수(연결 끊김) / 대기열이면 제거
        P->>BR: floor_state (change: revoke·disconnect 또는 dequeue·disconnect)
        P->>PS: 단말 목록 A "연결 끊김", 이탈 경고
    end
```

**동작 — 참여자 단말 자신의 연결 상태** (발언권 상태와 별개. 화면·LED는 F-08 표와 합친다)

| 연결 상태 | 들어가는 조건 | 마이크 | LED | 화면 앱 | 버튼 |
|---|---|---|---|---|---|
| 연결됨 | 접속 후 `floor_state` 수신 | 발언권 상태대로 | 발언권 상태대로(F-08) | 평소 화면 | 평소대로 |
| 신호 약함 (선택, R12) | RSSI 평균 < 임계값이 N초 이어짐 ⚠️ | 그대로 | 그대로 | "신호 약함" 표시 | 평소대로 |
| 연결 끊김 | paho `on_disconnect` 또는 진행자 단말 `offline` 수신 | **닫힘** | 빨강 점멸 ⚠️ | "진행자와 연결 끊김", 재시도 횟수 | 무시 |
| (재접속 순간) | CONNACK 수신 | — | — | — | `device_info`·`online` 발행 → retained `floor_state`로 덮어씀 → 연결됨 |

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| Wi-Fi가 2초 끊겼다 돌아옴 | Will Delay 안이라 `offline`이 나가지 않는다. 경고 없음. MQTT 세션(Session Expiry 60초)이 남아 그사이 발화가 한꺼번에 도착할 수 있다 → 처리는 D-09 | F-12-R2, mqtt-protocol §5 |
| 끊긴 단말이 60초(Session Expiry)보다 오래 있다가 돌아옴 | 브로커 세션이 끝나 새 세션으로 붙는다. 그사이 발화는 브로커에 남지 않는다. retained `floor_state`로 덮어쓴다 | mqtt-protocol §5 |
| 발언 중에 끊김 | 판정까지(잠정 최대 12초 ⚠️) 발언권이 묶인다. 판정 뒤 회수(연결 끊김). 대기열 다음 사람에게 자동으로 주지 않는다 | F-07-AC6, 멘토 "느려도 됨" |
| 끊긴 참여자 단말이 살아서 계속 말함(무선만 끊김) | 마이크를 즉시 닫는다(F-12-R6). 끊긴 동안의 ASR 결과는 보내지 않는다 | F-04-R4 ⚠️ |
| 승인 직후 끊김 | 처리표 #9로 회수 | ADR-0003 |
| 진행자 Pi 전체가 꺼짐 | 모든 참여자: 연결 끊김, 마이크 닫힘, 재접속 계속 시도. 진행자 교체(§7.4) 뒤 같은 SSID로 자동 재접속, 새 세션 | ADR-0005 |
| 진행자 앱만 멈춤(Pi·브로커는 살아 있음) | 진행자의 Will `offline` → 참여자는 연결 끊김 처리(마이크 닫힘). 앱이 다시 뜨면 새 `epoch`, `session_id: null`의 `floor_state`를 보내 모든 단말이 세션 대기로 간다 | mqtt-protocol §4.3·§4.4. 앱 재시작 = 새 세션 ⚠️(안건 1-C) |
| 진행자 화면 앱만 멈춤(백엔드는 정상) | 이탈이 아니다. 끊김 판정·회수는 백엔드에서 계속된다. 화면 앱은 백엔드에 다시 붙어 전체 상태를 받는다(§5.2) | [조사] [websocket-local](../03-cs/network/websocket-local.md) §4 |
| 참여자 화면 앱 ↔ 자기 백엔드가 끊김 | 이탈이 아니다. 로컬 문제로 따로 표시한다(연결 상태 3종: 화면 앱↔백엔드 / 백엔드↔브로커 / 신호 약함) | [조사] websocket-local §4 |
| 단말 번호가 같은 두 단말 | 같은 Client ID라 브로커가 서로를 계속 끊어 낸다(MQTT 5.0 §3.1.4). 끊김·재접속이 짧은 주기로 반복되면 진행자 화면에 번호 중복을 의심하라고 보일 수 있다 ⚠️ | F-05 구현 참고, F-09-R7 |
| 끊긴 단말이 대기열에 있었음 | 대기열에서 뺀다. 돌아와도 다시 넣지 않는다 | ADR-0004 |
| 연결 끊김 판정 뒤 그 단말의 늦은 `floor_release`가 도착 | 처리표 #13(늦은 반납, 상태만 다시 알림) | floor-control |
| 연결이 완전히 끊겨 RSSI를 못 읽음 | RSSI 경고 대신 연결 끊김을 표시한다 | [조사] wifi-softap §7.1 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-12-AC1 | 세션 중, 참여자 A 대기 | A 전원 차단 (10회) | 진행자 화면에 A "연결 끊김" 경고. 차단 → 경고까지 걸린 시간 10회 기록, 모두 D-17 안(잠정 12초 ⚠️) | T-NET-03 |
| F-12-AC2 | A 연결됨 | A를 들고 진행자 단말에서 멀어졌다 돌아옴 | (RSSI를 쓰면) A 화면 "신호 약함" → 끊기면 진행자 화면에 경고(양쪽 표시는 ⚠️) → 돌아오면 사람 조작 없이 재접속, 경고 해제, A 상태가 진행자 단말 상태로 덮어써짐 | T-NET-04 |
| F-12-AC3 | A 연결됨 | A의 Wi-Fi를 2초 끄고 켬(`nmcli radio wifi off/on`) (10회) | 진행자 쪽 `offline`·경고 0회 | 신규 T-NET-10 |
| F-12-AC4 | 세션 중, A 발언 중 | 진행자 단말 전원 차단 | 모든 참여자 마이크 닫힘, "진행자와 연결 끊김" + 빨강 점멸 ⚠️. 참여자 쪽 감지 시간 기록 | 신규 T-NET-08 |
| F-12-AC5 | 세션 중 | 진행자 백엔드 프로세스만 종료했다가 다시 시작 | 참여자: 진행자 `offline` 수신 → 연결 끊김 처리, 로그에 "진행자 앱만 멈춤"으로 구분. 재시작 뒤 새 `epoch`의 `floor_state`를 모든 단말이 따름(세션 없음) | 신규 T-NET-09 |
| F-12-AC6 | A 요청 중 | A의 Wi-Fi를 15초 끄고 켬, 끊긴 동안 A 버튼 누름 | 끊긴 동안 버튼 무시, 재접속 뒤 A는 대기열에 없고 LED 소등 | T-FLOOR-09 |
| F-12-AC7 | A 발언 중, B 대기열 | A 전원 차단 | A 회수(연결 끊김), B에게 자동 부여 안 함 | T-FLOOR-06 (F-07-AC6) |

**인터페이스**: §5.1 IF-M08 `device_presence`·Will, IF-M01 `device_info`(재접속 때 다시 보냄), IF-M03 `floor_state`(`change.kind` = `revoke`/`dequeue`, `reason` = `disconnect`, 재접속 때 `resync`), IF-M00 링크 상태(`on_link_change`, RSSI) / §5.5 IF-C06 LED 패턴(빨강 점멸), IF-C07 마이크 닫기, IF-C10 화면용 발언권 정보(단말별 연결 상태·이탈 경고) / §5.2 화면 앱 연결 상태 이벤트(화면 시안 `protocol.ts`의 `connection.status`: `ok`/`weak`/`reconnecting`, 재시도 횟수, 마지막 수신 뒤 경과 초)

**구현 참고**
- paho 2.x: `will_set()`은 `connect()` 전에, 구독은 `on_connect`에서 한다(재접속 때 다시 구독). `reconnect_delay_set(min_delay=1, max_delay=8)`. `loop_start()` 앞의 `connect()`는 첫 연결이 실패하면 예외를 던지므로 재시도 루프로 감싸거나 `connect_async()`를 쓴다 ⚠️. [조사 mqtt-deep-dive §11, mqtt-protocol §8]
- Will Delay(`WillDelayInterval`)와 Session Expiry(`SessionExpiryInterval`)는 MQTT 5.0 속성으로 준다. **Session Expiry ≥ Will Delay**가 아니면 Will Delay가 의미 없다(세션이 먼저 끝나면 Will이 바로 나감). [조사 mqtt-deep-dive §5, MQTT 5.0 §3.1.3.2.2] paho의 정확한 속성 API는 구현 때 확인 ⚠️.
- 진행자 단말의 끊김 판정은 presence 수신을 발언권 이벤트 큐에 넣는 것으로 끝난다(F-07 구현 참고의 이벤트 큐 하나). 회수·대기열 제거는 처리표가 한다.
- 브로커 `max_keepalive 10`으로 클라이언트가 Keep Alive를 길게 잡아도 10초 안으로 묶인다(MQTT 5 클라이언트만) [mqtt-protocol §7].
- RSSI 읽기(참여자): `/proc/net/wireless`의 level(dBm)을 1초마다 읽어 최근 5개 이동평균, 진입 -75 dBm / 해제 -70 dBm, 3초 지속 시에만 전이(모두 예시값). `nmcli`의 SIGNAL은 0~100 퍼센트라 쓰지 않는다. 같은 거리에서도 ±5~10 dB 흔들린다. [조사 wifi-softap §1.4, §7.1]
- RSSI를 진행자 화면에도 보이려면 ① 참여자가 RSSI를 QoS 0으로 주기 발행(토픽 추가 필요, LoRa와 일관) 또는 ② 진행자 단말이 `iw dev wlan0 station dump`를 읽음(MAC ↔ 단말 번호 대응 필요, Wi-Fi 전용). [조사 wifi-softap §7.2] → D-19
- 측정 방법: `nmcli radio wifi off`, 전원 뽑기, 10m 밖으로 걷기. 끊은 순간과 경고가 뜬 순간을 **한 시계**로 재야 한다(단말 시계는 서로 맞지 않음, A-05). 스톱워치 또는 두 화면을 한 영상에 찍는다 ⚠️. [조사 network README 실습]

**먼저 알아야 할 것**: Keep Alive 1.5배 규칙, Will·Will Delay, Session Expiry, presence 패턴 → [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md) §3~§5, `mqtt-review-01.md`(브랜치 `be-docs/S15P31E111-12-reading-list`) / RSSI·히스테리시스 → [wifi-softap.md](../03-cs/network/wifi-softap.md) §1.4·§7 / 장애 감지의 정확성과 속도 → [03-cs/network/floor-control.md](../03-cs/network/floor-control.md) §7 / 화면 앱 연결 상태 3종 → [websocket-local.md](../03-cs/network/websocket-local.md) §4

**미정**: D-17 · D-18(멘토, #2에서 답 없음) · D-19 · D-20 · D-09 재접속 단말의 놓친 발화 · D-04 마이크 닫힘 허용 시간

**담당·일정**: ① 상해(판정·presence·재접속, 백엔드 A-8) · ⑤ 이승현(경고 화면) · ⑥ 이정범(빨강 점멸, B-1) · 판정 로직은 F-07-R11이 쓰므로 **M3 (11/10)**, 무선망 위 실측과 RSSI는 **M4 (11/13)** · 에픽 S15P31E111-4 오프라인 무선망·끊김 감지

---

### F-13 고유명사 용어집

> 미리 정한 고유명사·현장 용어는 언제 누가 말해도 같은 번역으로 나오게 한다.

**원문**
- "고유명사 용어집으로 번역 일관성 확보" [명세 p.2]
- 산출물 "고유명사 용어집 모듈" [명세 p.3]
- 데이터 제공 "N" [명세 p.3] → 용어집 항목은 팀이 만든다(C-19)

**멘토 결정**
- 용어집은 **프롬프트 주입**을 생각한다. 정확도가 높으면 방식은 무관하다. [멘토 #1]
- 용어집 정보는 **우선 AIHub 데이터**를 쓰고, 모델이 쓸 만한 수준이 되면 **현장을 찾아가** 어떤 용어를 넣을지 파악해 고유명사 용어집을 만든다. [멘토 #2]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| 1안 프롬프트 주입, 2안 번역 후 치환. 정확도로 비교한다(로드맵 W4) | [멘토 #1], roadmap W4 | 진행 중 → ADR 예정 |
| 원문에 나온 항목만, 최대 5개, 긴 것 우선. 용어집 전체를 넣지 않는다 | [조사] README-mt 시사점 2 (항목 1개 ≈ 10 LLM 토큰 ≈ TTFT 75ms, 계산값) | ⚠️ 제안 |
| 원어 하나에 번역 하나. 등록할 때 중복·모순을 검사한다 | [조사] README-mt 시사점 5 (모순 용어가 있으면 품질 하락, Moslem 2023) | ⚠️ 제안 |
| 초기 목록은 AIHub 데이터에서, 현장 용어는 모델이 쓸 만해진 뒤 현장 방문으로 | [멘토 #2] | 확정 (D-29 중 용어집 부분 닫힘) |
| T-MT-02 용어 일치율 ≥ 95% | test-plan (팀 목표) | ⚠️ 문헌상 용어 사용률은 60~97% → D-51 |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-13-R1 | 번역할 때(F-02) 원문에 용어집 항목의 원어가 있으면 그 항목의 **지정 번역**이 번역문에 나오도록 해야 한다. 방식은 1안 프롬프트 주입 [멘토 #1]이고, 2안(번역 후 치환)으로 바꾸려면 R11의 실험 결과가 있어야 한다. |
| F-13-R2 | 원문에서 찾은 항목만 프롬프트에 넣어야 한다. 용어집 전체를 넣으면 안 된다(prefill 지연). |
| F-13-R3 | 한 번역에 넣는 항목은 최대 N개(잠정 5 ⚠️)여야 하고, 더 많이 찾으면 원어가 긴 것부터 고른다. |
| F-13-R4 | 찾은 원어끼리 겹치면(짧은 원어가 긴 원어 안에 있음) 긴 것만 넣어야 한다. |
| F-13-R5 | 한국어 원문에서는 조사가 붙은 형태("크레인이", "3번 게이트로")도 찾아야 한다(접두 일치 또는 형태소 분석, D-51). 영어 원문은 대소문자를 무시하고 찾는다 ⚠️. |
| F-13-R6 | 용어집은 원어 하나(같은 방향)에 번역 하나만 허용해야 한다. 같은 원어에 번역이 둘 이상이거나 형식이 틀리면 그 파일을 쓰지 않고 경고(로그·진행자 화면 ⚠️)를 내야 한다. |
| F-13-R7 | 항목은 방향(원문 언어 → 목표 언어)을 가져야 하고, 단말은 지금 번역하는 방향과 맞는 항목만 써야 한다. 언어 코드는 §6.1 목록 안의 값이어야 한다(F-02-R6). |
| F-13-R8 | 단말은 부팅 때 §6.2 형식의 용어집 파일을 읽어야 한다. 파일이 없거나 쓸 수 없으면 **용어집 없이 번역을 계속**해야 한다(번역을 멈추면 안 된다). |
| F-13-R9 | 한 세션 안의 모든 단말은 **같은 버전의 용어집**을 써야 한다(같은 원문이 단말마다 다르게 옮겨지면 일관성이 깨진다). 버전 확인 방법은 D-52(추천: 파일 해시를 단말 정보에 실어 진행자 화면에서 불일치 경고 ⚠️). |
| F-13-R10 | 번역마다 넣은 항목 ID를 계측 로그에 남겨야 한다. |
| F-13-R11 | 방식(주입 형식, 개수, 매칭, 주입 vs 치환)은 용어집 없음 / 실제 용어집 / 무작위 구절 3모드 비교 실험(T-MT-08) 결과로 정하고 ADR로 남겨야 한다. |
| F-13-R12 | 용어집 정확도는 T-MT-02 일치율 ≥ 95%여야 한다 ⚠️(팀 목표, 실험 뒤 조정 가능 D-51). |

**동작 — 번역 한 건에 용어집을 넣는 흐름**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart LR
    T["원문<br/>'3번 게이트로 크레인이 들어갑니다'"] --> N["정규화<br/>(NFC, 공백)"]
    N --> M["매칭<br/>방향 ko→en 항목만<br/>조사 고려 접두 일치"]
    M --> S["고르기<br/>겹침은 긴 것, 최대 5개"]
    S --> P["프롬프트 한 줄<br/>Terms: 3번 게이트 = Gate 3; 크레인 = crane"]
    P --> MT["translate() (F-02)"]
    MT --> L["로그: 넣은 항목 ID"]

    classDef partA fill:#ECFDF5,stroke:#10B981,stroke-width:1.5px,color:#064E3B
    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef mt fill:#F5F3FF,stroke:#8B5CF6,stroke-width:1.5px,color:#4C1D95
    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef step fill:#FAF5FF,stroke:#C4B5FD,stroke-width:1.5px,color:#4C1D95
    class T partA
    class N,M,S step
    class P decide
    class MT mt
    class L sys
```

주입 형식 후보 [조사 README-mt 시사점 4] — D-51으로 실험

| 형식 | 예 | 특징 |
|---|---|---|
| A 블록 | `Terms: 비계 = scaffold; 3번 게이트 = Gate 3` | 가장 짧다(Moslem 2023 원형) |
| B 자연어 | `In this context, the word 비계 means scaffold.` | DiPMT 방식 |
| C 인라인 | 원문 안에 `비계[scaffold]` | Dinu 2019의 append를 텍스트로 |

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 원문에 항목이 6개 이상 | 긴 원어부터 5개 ⚠️ | R3 |
| 조사가 붙은 한국어 ("크레인이") | 접두 일치로 찾음. "크레인이동" 같은 다른 낱말까지 걸릴 수 있음 → 실험에서 오탐 수 기록 | R5 |
| ASR이 고유명사를 틀리게 받아 적음 | 매칭 실패 → 용어집이 효과 없음. ASR 단계의 용어 인식률은 ③이 따로 잰다(T-ASR-08에 용어 포함 문장을 넣는다 ⚠️) | 빈 곳 |
| 용어집 파일에 모순 항목 | 파일을 쓰지 않고 경고, 용어집 없이 번역 | R6, R8 |
| 단말마다 용어집 버전이 다름 | 진행자 화면 경고 ⚠️ D-52 | R9 |
| 모델이 힌트를 무시하거나 문법이 깨짐 | 실험에서 "용어 반영/문법/누락/추가" 사람 평가 4항목으로 잼(2.3B가 175B급처럼 힌트를 따르는지 근거 없음) | R11 |
| 같은 원문 언어끼리(번역 없음) | 용어집을 쓰지 않음 | F-02-R2 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-13-AC1 | 용어 20개가 든 용어집, 그 용어가 들어간 문장(양방향) | 번역 | 용어 일치율(Term Success Rate, fuzzy 90%) ≥ 95% ⚠️, 방향별 보고 | T-MT-02 |
| F-13-AC2 | 같은 문장 세트 | 용어집 없음 / 실제 / 무작위 구절 × 형식 A·B·C | 용어 일치율, 세션 단위 일관성, chrF, COMET, TTFT 기록. baseline이 틀리는 부분집합의 개선 따로 보고 → ADR | 신규 T-MT-08 |
| F-13-AC3 | 모델 없이 매칭기만 | 조사 붙은 한국어 20건, 겹치는 원어, 항목 6개 이상인 원문, 모순 항목이 든 파일 | 넣을 항목 목록이 기대값과 100% 일치, 모순 파일은 거부·경고, 용어집 없이 번역 계속 | 신규 T-MT-09 |

**인터페이스**: `translate(text, src, tgt, glossary)` → §5.3 IF-A02 / 용어집 파일 → §6.2 / 용어집 버전을 단말 정보에 싣는 안 → IF-M01 ⚠️(① 확인)

**구현 참고**
- 근거 [조사]: constrained decoding은 P99 지연 0.19s → 0.68s(약 3배), 굴절 필요 시 BLEU 하락(Dinu 2019) → 프롬프트 주입을 택하는 근거. Moslem 2023 용어 사용률 0.67 → 0.94, 최대 5개와 10개 차이 작음, 모순 용어 시 품질 하락. WMT23 대부분 60~70%. TranslateGemma의 일→영 회귀 원인이 고유명사.
- 매칭: 원문 1~5어절 n-gram, 긴 것 우선. 한국어는 조사를 고려한 접두 일치부터, 오탐이 많으면 형태소 분석(Kiwi ⚠️ 이미지에 넣을 패키지가 늘어남, N-08).
- 지표: Term Success Rate(`rapidfuzz` fuzzy 90%), 세션 단위 Term Consistency(WMT23 정의), chrF, COMET, TTFT, 출력 길이 비율. 한국어 목표어는 조사를 떼고 비교하거나 부분 fuzzy.
- ⚠️ Moslem 2023은 completion형 프롬프트이고 Gemma는 chat 템플릿이라 그대로 옮겨지는지 미확인.
- 업스트림 gemma-translator에는 용어집이 없다. 새로 만든다.

**먼저 알아야 할 것**: 용어집 프롬프트 설계 시사점 → [README-mt.md](../02-research/papers/README-mt.md) 「용어집 프롬프트 주입 설계에 주는 시사점」 / 형식 원형 → [mt-moslem2023-adaptive-mt-llm.md](../02-research/papers/mt-moslem2023-adaptive-mt-llm.md), [mt-dipmt-dictionary-prompting.md](../02-research/papers/mt-dipmt-dictionary-prompting.md) / 디코딩 강제를 안 쓰는 이유 → [mt-dinu2019-terminology-constraints.md](../02-research/papers/mt-dinu2019-terminology-constraints.md) / 지표 → [mt-wmt23-terminology-findings.md](../02-research/papers/mt-wmt23-terminology-findings.md) / prefill 비용 → [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md) §2

**미정**: D-29 평가 데이터(용어집 초기 목록은 AIHub로 닫힘 [멘토 #2], 평가 문장은 답 없음) · D-51 · D-52

**담당·일정**: ② 권준선(매칭·주입·실험·IF-A02) · Jira에 이미 있음: S15P31E111-28 `[common] 용어집 자료조사`(담당 차서영) · 실험 W4(11/2~6) · M3 (11/10) · 에픽 S15P31E111-1

---

### F-14 오프라인 무선 링크 (자체 무선망)

> 진행자 단말이 내장 Wi-Fi로 인터넷 없는 무선망을 열고 브로커를 띄우면, 참여자 단말은 사람 손 없이 거기에 붙는다. 근거리 약 10m.

**원문**
- "오프라인 무선 링크: 외부 공유기·인터넷 없이 단말 간 자체 무선망 구성 (근거리 약 10m)" [명세 p.2]
- "무선망: 진행자 단말의 Wi-Fi SoftAP (hostapd + dnsmasq), Pi 5 내장 Wi-Fi 사용, 추가 통신 모듈 없음" [명세 p.2]
- "네트워크: Wi-Fi SoftAP (인터넷 미연결)" [명세 p.2]
- 산출물 "오프라인 무선망 구성 (SoftAP 설정, MQTT 브로커, 발화 배포 및 발언권 프로토콜, 통신 두절 감지)" [명세 p.3]
- 검증 순서 ⑤ "버튼·LED 및 SoftAP 전환" [명세 p.3]

**멘토 결정** [멘토 #1]
- NetworkManager로 호스트 AP를 대체해도 된다. 특정 기술을 강제하기보다 원활한 결과에 집중한다.
- 배터리·거리는 크게 신경 쓰지 않아도 된다.

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| SSID·비밀번호는 모든 단말 이미지에 같은 값으로 고정하고, **진행자 역할로 부팅한 단말만** 무선망을 연다 | [ADR-0005](../adr/) | accepted |
| 브로커 = 진행자 단말의 mosquitto 하나. 진행자 단말 자신도 `localhost`로 붙는다 | mqtt-protocol §1, F-04 구현 참고 | v1 |
| 참여자가 붙는 브로커 주소 = 무선망 게이트웨이 주소. NetworkManager 핫스팟이면 기본 `10.42.0.1` | mqtt-protocol §1 | ⚠️ D-16 |
| 무선망 방식은 NetworkManager 핫스팟을 추천한다. `network-manager` 1.52.1과 `dnsmasq-base` 2.91이 이미 이미지에 있고, `hostapd`·`dnsmasq` 데몬은 없다 | 안건 1-A, [실측 10/15] version-pin §4 | ⚠️ D-16 |
| WLAN 국가 = KR (`iw reg get`: `country KR`) | [실측 10/15] version-pin §5 | 적용됨 |
| 진행자 단말은 AP 전용이다. 외부 Wi-Fi에 동시에 붙지 않는다(AP+STA 동시 운용은 채널이 묶이고 불안정 사례가 있음) | [조사] wifi-softap §2.2 | ⚠️ |
| 보안은 WPA2-PSK. Pi 5 내장 칩으로 WPA3 AP는 어렵다는 보고가 있다 | [조사] wifi-softap §2.2 | ⚠️ |
| 브로커 인증은 v1에서 생략(WPA2로 닫힌 망) | mqtt-protocol §7 | ⚠️ 안건 1-C |
| 핵심 경로에 mDNS를 쓰지 않는다. 브로커 주소는 고정 IP | [조사] wifi-softap §5 | ⚠️ |

**요구사항**

| ID | 요구사항 |
|---|---|
| F-14-R1 | 진행자 역할로 부팅한 단말은 Pi 5 **내장 Wi-Fi(`wlan0`)만으로** 무선망(AP)을 열어야 한다. USB Wi-Fi 동글, 외부 공유기 등 추가 통신 모듈을 쓰면 안 된다 [명세 p.2]. 동글을 허용받을지는 멘토 확인 전이다(D-71). |
| F-14-R2 | 무선망은 hostapd + dnsmasq와 NetworkManager 핫스팟 중 D-16에서 정한 하나로 만들어야 한다. 어느 쪽이든 F-14-R3~R14의 결과가 같아야 한다. |
| F-14-R3 | 무선망 이름(SSID)과 비밀번호(WPA2-PSK 이상)는 모든 단말 이미지에 같은 값으로 들어 있어야 한다(ADR-0005). 비밀번호는 Git과 문서에 평문으로 적지 않고 이미지를 만들 때 따로 넣는다 ⚠️(os-install의 비밀번호 원칙). |
| F-14-R4 | 참여자 역할 단말은 무선망을 열면 안 되고, 사람 조작 없이(설정 화면 입장은 예외, N-05-R3) 우리 SSID에 STA로 접속해야 한다. 접속 시점(부팅 때 / 입장 뒤)과 STA 프로필 자동 접속 정책은 D-92 ⚠️. 끊기면 계속 다시 접속해야 한다(F-12-R9). |
| F-14-R5 | 진행자 단말의 무선망은 고정 게이트웨이 주소(D-16, NetworkManager면 `10.42.0.1` ⚠️)를 가져야 하고, 브로커는 이 망에서 TCP 1883으로 접속을 받아야 한다(§5.1 브로커 설정). 참여자는 브로커 주소를 설정값으로 갖는다. 핵심 경로에 mDNS(`*.local`)를 쓰면 안 된다 ⚠️. |
| F-14-R6 | 무선망은 DHCP로 참여자에게 주소를 줘야 한다. 단말 신원은 IP가 아니라 단말 번호(MQTT Client ID)다. 고정 리스는 필수가 아니다. |
| F-14-R7 | 진행자 단말은 무선망 참여자의 패킷을 다른 인터페이스로 넘기면 안 된다(NAT·IP 포워딩 없음, N-01-R4) ⚠️. DHCP가 진행자 단말 자신(`10.42.0.1`)을 게이트웨이로 알려 주는 것은 허용한다(그 너머로 나가는 경로가 없으므로). 운용 중에는 진행자 단말에 유선 LAN이나 다른 상위 망을 연결하지 않는다. |
| F-14-R8 | 진행자 단말 1대의 무선망에 STA 9대(참여자 단말 최대 수, N-03 ⚠️)가 동시에 접속해 **30분 동안** 연결과 MQTT 트래픽을 유지해야 한다(리스크 R-07). |
| F-14-R9 | 진행자 단말에서 약 10m 떨어진 참여자 단말이 모든 기능(발언권, 발화 수신·재생)을 쓸 수 있어야 한다 [명세 p.2]. 측정 조건(실내·야외, 가시선, 사람 사이)을 함께 기록한다. |
| F-14-R10 | 진행자 역할이면 사람 조작 없이(설정 화면 입력은 예외, N-05-R3) 무선망과 브로커가 켜져야 한다. 화면에서 역할을 바꿀 때 무선망·브로커를 켜고 끄는 데 sudo 비밀번호 입력이 필요하면 안 된다 → 방법은 D-72. |
| F-14-R11 | 무선망은 WLAN 국가 KR에서 허용된 **비DFS 채널**을 써야 한다(2.4GHz 1~13, 5GHz 36~48·149~161) ⚠️. 대역·채널은 설정값으로 두고 D-70에서 정한다. |
| F-14-R12 | 운용 이미지의 단말은 우리 SSID 외 다른 무선망(SSAFY_202, 휴대폰 핫스팟 등)에 자동으로 붙으면 안 된다 [조사 wifi-softap §6] → D-73. |
| F-14-R13 | 진행자 역할로 부팅한 단말은 무선망을 열기 전에 같은 SSID가 이미 보이면(다른 진행자 단말이 있음) 무선망을 열지 않고 화면 앱에 경고해야 한다 ⚠️(팀 제안, 명세 근거 없음. 같은 SSID 무선망이 둘이면 참여자가 두 브로커로 갈리고, F-09-R7 "진행자 둘" 경고도 같은 브로커에 있을 때만 동작한다). |
| F-14-R14 | 진행자 역할 단말의 전원 투입 → 무선망 열림 → 브로커 접속 가능까지 걸린 시간을 기록해야 한다(D-28 진행자 교체 목표 시간의 한 구간). |

**동작 — 역할별 부팅**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart TD
    ON[전원 투입] --> NM[NetworkManager 시작]
    NM --> ROLE{역할<br/>단말 설정 D-33 / 설정 화면 F-10}
    ROLE -- 진행자 --> SCAN{같은 SSID가 이미 보이나<br/>F-14-R13 ⚠️}
    SCAN -- 보임 --> WARN[무선망 열지 않음<br/>화면 앱 경고]
    SCAN -- 안 보임 --> AP[AP 켜기<br/>10.42.0.1/24, DHCP ⚠️ D-16]
    AP --> MQ[mosquitto 시작<br/>0.0.0.0:1883]
    MQ --> BE1[백엔드: localhost:1883 접속<br/>새 epoch floor_state 발행]
    BE1 --> UI1[화면 앱 → 진행자가 세션 시작]
    ROLE -- 참여자 --> STA[우리 SSID에 STA 접속<br/>실패하면 계속 재시도]
    STA --> DHCP[DHCP 주소 받음]
    DHCP --> BE2[백엔드: 10.42.0.1:1883 접속<br/>실패하면 1→8초 간격 재시도]
    BE2 --> PUB[device_info·online 발행<br/>retained floor_state 수신]

    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef net fill:#FFFBEB,stroke:#F59E0B,stroke-width:1.5px,color:#78350F
    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef warn fill:#FEE2E2,stroke:#DC2626,stroke-width:2px,color:#7F1D1D
    classDef mod fill:#EEF2FF,stroke:#6366F1,stroke-width:1.5px,color:#312E81
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    classDef partA fill:#ECFDF5,stroke:#10B981,stroke-width:1.5px,color:#064E3B
    class ON sys
    class NM,AP,MQ,STA,DHCP net
    class ROLE,SCAN decide
    class WARN warn
    class BE1 mod
    class UI1 ui
    class BE2,PUB partA
    linkStyle 2,4,5,6,7 stroke:#6366F1,stroke-width:2px
    linkStyle 8,9,10,11 stroke:#10B981,stroke-width:2px
    linkStyle 3 stroke:#EF4444,stroke-width:1.5px,stroke-dasharray:4 3
```

- 역할을 부팅할 때마다 화면에서 고르면(F-10), 무선망과 브로커는 고른 뒤에 켜진다. 역할을 단말 설정에 기억하면(D-33) 전원만 켜도 켜진다. 어느 쪽이든 sudo 비밀번호가 필요 없어야 한다(F-14-R10).

**예외·경계**

| 상황 | 처리 | 근거 |
|---|---|---|
| 참여자가 진행자보다 먼저 부팅 | STA 접속과 브로커 접속이 실패한다 → 둘 다 계속 재시도(첫 연결 실패 포함) | F-12-R9, mqtt-protocol §5 |
| mosquitto가 무선망보다 먼저 뜸 | `0.0.0.0`에 바인딩하므로 문제없다. 특정 IP에 바인딩하면 AP 주소가 생기기 전에 시작돼 실패하므로 금지 | mqtt-protocol §7, [조사] wifi-softap §8 |
| STA 9대보다 적은 수에서 불안정 | 공식 한도 없음. 비공식 언급 약 14대, Pi 4 사용자 5~7대에서 문제 보고. 대안: minimal 펌웨어, 대역 전환, 참여자 수 축소(멘토 협의), USB 동글(명세 위반이라 멘토 확인) | [조사] wifi-softap §2.1, R-07 → D-71 |
| 진행자 단말이 유선 LAN에도 연결됨 | NetworkManager 공유 모드가 NAT로 인터넷 경로를 열 수 있다 ⚠️ → 운용 중 금지, T-NET-12로 확인 | N-01-R4 |
| 같은 SSID 무선망이 둘 | F-14-R13 | ⚠️ |
| 참여자가 SSAFY_202에 붙어 버림 | 운용 이미지에서 개발망 프로필을 정리한다 | D-73 |
| PMF 때문에 인증 시간 초과 | `wifi-sec.pmf disable`로 피한 사례가 있다(Pi 3B). Pi 5 해당 여부 ❓ | [조사] wifi-softap §2.2 |
| 현장에 같은 채널 AP가 많음(간섭) | 대역·채널을 설정에서 바꾼다 | F-14-R11 |
| 진행자 단말 고장 | 예비 단말을 진행자로 부팅 → 같은 SSID·비밀번호라 참여자가 자동 재접속, 새 세션 | ADR-0005, §7.4 |
| 디버깅용 노트북·휴대폰이 무선망에 붙음 | STA 한 자리를 차지한다. 동시 접속 시험 때 셈에 넣는다 | §7.6 |
| NetworkManager 연결성 검사 | `[connectivity]` 설정이 있을 때만 동작한다. 우리 이미지 기본값은 ❓ → `nmcli networking connectivity`로 확인 | [조사] wifi-softap §6 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| F-14-AC1 | 진행자 1 + 참여자 2(실기기), 모든 단말의 유선·외부 Wi-Fi 끊음 | 진행자 무선망만으로, 진행자 단말에서 10m 거리에서 T-E2E-01 시나리오 | 전 기능 동작(발언권, 발화 수신·번역·재생) | T-NET-05 |
| F-14-AC2 | 같은 이미지로 구운 단말 2대 | 하나는 진행자, 하나는 참여자로 부팅 | 진행자만 무선망·mosquitto가 켜짐(`nmcli`, `systemctl`로 확인), 참여자 자동 접속, 설정 화면 외 사람 조작 없음, 부팅 → 브로커 접속 가능 시간 기록 | 신규 T-OPS-05 |
| F-14-AC3 | 진행자 무선망 | 실기기 2 + 노트북·휴대폰으로 STA 9대 동시 접속, 30분 MQTT 트래픽 | 연결 끊김 0회 ⚠️, 접속 수·끊김·재접속 기록. 못 미치면 안정적으로 버틴 최대 대수를 기록 | 신규 T-NET-11 (Jira S15P31E111-17) |
| F-14-AC4 | 진행자 무선망 | 참여자에서 외부 주소로 접속 시도, 진행자 단말의 라우팅·NAT 규칙 확인 | 외부 접속 실패, 진행자 단말이 무선망 패킷을 다른 인터페이스로 넘기지 않음(NAT·IP 포워딩 없음) | 신규 T-NET-12 |
| F-14-AC5 | 참여자 단말에 SSAFY_202 신호가 잡히는 곳 | 진행자 무선망을 껐다가 1분 뒤 켬 | 참여자가 다른 망에 붙지 않고 우리 SSID에 다시 붙음 | 신규 T-NET-14 |
| F-14-AC6 | 진행자 무선망 | 1·5·10·15m ⚠️ 거리에서 RSSI, 발화 수신, 끊김을 기록(2.4GHz·5GHz 각각) | 10m에서 끊김 0. 결과로 F-12 RSSI 임계값과 D-70을 정한다 | 신규 T-NET-13 |

**인터페이스**: §5.1 브로커 설정·끊김 감지 값, IF-M00 전송 계층(링크 교체 대비, O-05) / §6.1 단말 설정(역할, 브로커 주소) / §7.2 역할별 서비스

**구현 참고**
- NetworkManager 핫스팟, 공식 튜토리얼 형태 [조사 wifi-softap §3.3]:
  ```bash
  sudo nmcli device wifi hotspot ssid <SSID> password <PASSWORD> ifname wlan0
  ```
  세밀하게(값은 예시):
  ```bash
  sudo nmcli connection add type wifi ifname wlan0 con-name <AP 이름> autoconnect no ssid <SSID> \
    802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel 6 \
    ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
    wifi-sec.key-mgmt wpa-psk wifi-sec.psk '<PASSWORD>'
  ```
  모든 이미지에 AP 프로필을 넣되 `autoconnect no`로 두고 진행자 역할일 때만 켜는 방식이 같은 이미지 원칙(N-05-R2)과 맞는다 ⚠️ (켜는 주체는 D-72).
- 공유 모드(`ipv4.method shared`)는 NetworkManager가 `dnsmasq`로 DHCP·DNS를 띄운다(`dnsmasq-base` 필요, 이미 설치). 기본 주소 10.42.x.1/24, 리스 3600초(`ipv4.shared-dhcp-lease-time`). 고정 리스는 `/etc/NetworkManager/dnsmasq-shared.d/*.conf`의 `dhcp-host=` ❓. [조사 wifi-softap §3.2, §4.1]
- hostapd 방식으로 가면 `hostapd`·`dnsmasq`를 설치해야 하고(이미지 제작 때 인터넷 필요), `nmcli dev set wlan0 managed no`로 NetworkManager에서 `wlan0`를 빼야 한다. `max_num_sta`, `ap_max_inactivity`, `beacon_int`, `dtim_period` 같은 세밀한 제어는 hostapd만 된다. [조사 wifi-softap §3.2]
- 10/15 설치 절차에서 `nmcli`는 `sudo`로 실행했다(os-install §6). 서비스가 sudo 없이 `nmcli`를 부를 수 있는지는 확인하지 않았다 ❓.
- AP 쪽 접속 목록: `iw dev wlan0 station dump`. 브로커 접속 수: `$SYS/broker/clients/connected`(진행자 앱·디버그 클라이언트까지 세고 최대 10초 늦음) [조사 mqtt-deep-dive §10].
- 대역: 2.4GHz는 도달·투과가 낫고 혼잡하다. 5GHz는 덜 혼잡하고 도달이 짧다. 52~144번(DFS)은 레이더 감지 의무 때문에 SoftAP에서 보통 쓰지 않는다. [조사 wifi-softap §1.2]
- Pi 5 무선: "Dual-band 802.11ac" [조사 공식], 칩 CYW43455, 1×1, 최대 80MHz [조사 2차 출처].

**먼저 알아야 할 것**: [wifi-softap.md](../03-cs/network/wifi-softap.md) 전체 / [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §1·§5·§6 / [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md) §10 mosquitto 설정 / `infra/os-install.md`(브랜치 `infra-chore/S15P31E111-16-os-install`)

**미정**: D-16 무선망 방식 · D-70 · D-71 · D-72 · D-73 · D-28 진행자 교체 목표 시간

**담당·일정**: 인프라 손정민(AP·mosquitto 설정 자동화) · ① 상해(무선망 설계, 동시 접속 실측 Jira S15P31E111-17 `[be] 핫스팟 동시 접속 실측 (R-07)`) · 동시 접속 실측은 **M1 (~10/30)** 전(원래 W1) · 오프라인 무선망 전환은 **M4 (11/13)** · 에픽 S15P31E111-4 오프라인 무선망·끊김 감지

---

## 4. 비기능 요구사항 (N-01 ~ N-08)

수치·측정 방법·합격 기준을 함께 적는다.

### N-01 완전 오프라인

**원문**: "인터넷·외부 API 없이 완전 오프라인으로 동작하는 한↔영 양방향 실시간 통역 시스템" [명세 p.1], "외부 유료 API 및 인터넷 없음(초기 셋업 시 모델 다운로드 필요)" [명세 p.3], "Wi-Fi SoftAP (인터넷 미연결)" [명세 p.2]

| ID | 요구사항 |
|---|---|
| N-01-R1 | 세션 중 어떤 단말도 인터넷이나 외부 서버에 접속하면 안 된다. 모든 기능(F-01~F-14)이 인터넷이 없는 상태에서 동작해야 한다. |
| N-01-R2 | 모델·패키지·폰트 등 실행에 필요한 파일은 **이미지를 만들 때** 단말에 미리 넣어야 한다. 실행 중에 다운로드를 시도하면 안 된다(예: Hugging Face 자동 다운로드, pip 설치, CDN 폰트). |
| N-01-R3 | 화면 앱은 단말 안의 파일만 불러와야 한다. 외부 URL(CDN, 웹 폰트, 분석 스크립트)을 참조하면 안 된다. |
| N-01-R4 | 진행자 단말의 무선망은 인터넷으로 나가는 경로(기본 게이트웨이 공유, NAT)를 제공하지 않아야 한다 ⚠️. |

**완료 기준**: N-01-AC1 — 모든 단말의 유선·외부 Wi-Fi를 끊고 진행자 무선망만 있는 상태에서 T-E2E-01 시나리오가 통과한다. 이때 각 단말에서 외부 DNS 조회·외부 접속 시도가 0건이다(`journalctl`·`ss`로 확인 ⚠️). → 신규 T-OPS-02

**구현 참고**: Hugging Face 라이브러리는 `HF_HUB_OFFLINE=1`로 다운로드를 막을 수 있다 ⚠️(사용 여부는 MT·ASR·TTS 래퍼 구현에 따라). 업스트림 `setup.sh`는 인터넷에서 모델을 받으므로 이미지 제작 단계에서만 실행한다.

**담당·일정**: 전체, 인프라 확인 · M4 · ❗ Jira 에픽 없음 → 에픽 -7(단말 이미지·배포·전원)에 넣을 것을 제안 ⚠️

---

### N-02 번역 지연

> 말이 끝난 뒤 듣는 사람 이어폰에서 통역이 나오기까지의 시간을 하나의 정의로 재고, 목표 안에 들게 한다.

**원문**: "인터넷·외부 API 없이 완전 오프라인으로 동작하는 한↔영 양방향 **실시간** 통역" [명세 p.1 목표], "발화자 음성을 단말에서 **실시간** 텍스트로 변환" [명세 p.1], "**스트리밍** 합성" [명세 p.1]. 명세에 숫자는 없다.

**멘토 결정**
- "번역 지연 **1~2초**. 목표 시간을 먼저 맞추고 품질을 개선" [멘토 #1]
- "사양이 부족하면 알려 달라"(추가 지원 가능성) [멘토 #2] → 목표를 못 맞출 때의 경로(D-15)
- 지연 해석("번역 첫 음성 2초 이내"로 읽어도 되나)은 #02에서 물었으나 **답 없음** ⚠️ → D-49

**지연 정의가 문서마다 넷으로 갈린다**

| # | 정의 | 출처 | 문제 |
|---|---|---|---|
| ① | 화자 발화 종료 → 청자 이어폰 **첫 음성** | porting-checklist §4.1, speech-pipeline-latency §1, test-plan §1 | — |
| ② | 발화 종료 → 번역 첫 LLM 토큰 **화면 표시** (P50 ≤ 1.0s, P95 ≤ 2.0s, 완료 P50 ≤ 2.0s) | papers/eval-simuleval | 이 시스템은 이어폰으로 듣는다. 참여자가 화면을 보지 않을 수 있다 |
| ③ | 발화 종료 → 번역 **완료** | papers/eval-laal | 문장 길이에 비례. 30 LLM 토큰이면 decode만 약 4초 → 1~2초는 불가 [조사, 계산값] |
| ④ | ASR 확정 → TTS 첫 소리 | tts-options §4 | 쉼 대기·ASR이 빠져 실제보다 짧게 보인다 |

**정리안 ⚠️** (D-49, 멘토 확인 대기): 주 지표 하나 = **①, "발언 단말에서 발화의 마지막 말소리가 끝난 순간 → 수신 단말 이어폰에서 그 발화의 첫 음성이 나온 순간"**. 멘토의 "번역 지연 1~2초"를 "첫 음성 2초 이내"로 읽는다(R-02). 이유: 사람이 느끼는 지연이 이것이고, 이미 세 문서가 이 정의를 쓴다. ②③④는 보조 지표로 기록만 한다.

**요구사항**

| ID | 요구사항 |
|---|---|
| N-02-R1 | 지연은 주 지표 하나로 판정해야 한다. 주 지표 = 발언 단말의 발화 마지막 말소리 끝(`speech_end`) → 수신 단말 이어폰 첫 음성(`tts_first_audio`) ⚠️ D-49. |
| N-02-R2 | 번역 경로(언어 다름)의 주 지표는 잠정 **P50 ≤ 2.0초** ⚠️(R-02 "첫 음성 2초 이내" 안)여야 한다. P90 목표는 첫 실측(T-LAT-03) 뒤 D-49에서 정한다. |
| N-02-R3 | 같은 언어 경로(번역 없음)도 같은 주 지표로 재야 하고, 번역 경로보다 길면 안 된다. |
| N-02-R4 | 모든 단계는 발화마다 아래 **계측 로그**를 남겨야 한다. 단말 안의 구간은 monotonic 시계로 재고, 단말 사이 구간은 D-25 방법으로 잰다(A-05). |
| N-02-R5 | 구간별(①~⑦) p50/p90/max를 보고해 어느 구간이 예산을 넘는지 보여야 한다. 평균만 보고하면 안 된다. |
| N-02-R6 | 합격 판정은 **실제 운용 조건**에서 해야 한다: Pi 5 실기기, 화면 앱(Chromium) 켬, ASR·MT·TTS 워커 모두 상주, 온도·`get_throttled` 기록. 엔진 단독 벤치 수치로 합격을 판정하면 안 된다. |
| N-02-R7 | 입력은 녹음 파일 재생(한·영 각 20문장 ⚠️)으로 해 사람마다 다른 말 속도를 없애야 한다. 같은 세트를 버전마다 다시 돌린다. |
| N-02-R8 | 지연을 줄이는 필수 조치를 지켜야 한다: 번역문만 출력(F-02-R4), 번역 스트리밍과 조각 단위 합성(F-02-R5, F-03-R2), 모델 상주(F-02-R8, F-03-R9), 업스트림 `ping 8.8.8.8` 대기 제거. |
| N-02-R9 | 목표를 못 맞추면 품질보다 속도를 먼저 맞춘다 [멘토 #1]. 레버 순서(제안 ⚠️): 프롬프트 줄이기 → 조각 줄이기 → 쉼 길이 줄이기(D-05) → 영어 ASR 모델 줄이기 → LLM 스레드·CPU 배분 → 그래도 안 되면 멘토에게 사양 부족을 알리고(추가 지원 [멘토 #2]) D-15·D-14를 연다. |
| N-02-R10 | 30분 연속 운용(N-06) 동안 주 지표 p50이 처음 5분보다 나빠지는지 기록해야 한다(스로틀링, N-06-R3). |

**수치 — 구간 예산** (조사·계산값. 팀 실측은 아직 0건)

| 구간 | 로그 stage (시작 → 끝) | 무엇이 시간을 먹나 | 조사·계산값 | 담당 |
|---|---|---|---|---|
| ① 쉼 대기 | `speech_end` → `seg_final` | 말이 끝났다고 판정하기까지 기다리는 무음 | D-05 설정값 그대로. 후보 0.3~0.7초 [조사] | ③ |
| ② 인식 | `seg_final` → `asr_done` | 발화 인식 | 영어 Tiny Streaming 0.24 / Small 0.53 / Medium 0.80초(Pi 5, 최적화 전) [조사]. 한국어 ❓ | ③ |
| ③ 전송 | `asr_done` → `play_cmd` | A 송신, 브로커, 수신 검증 | 수~수십 ms ❓ | ① |
| ③' 큐 대기 | `play_cmd` → `mt_start`(번역) 또는 `tts_first_in`(같은 언어) | TTS 재생 큐에서 차례를 기다림(앞 발화가 재생 중이면 길어짐), 같은 언어는 조각 분할 포함 | 앞 발화가 없으면 ≈0, 있으면 앞 발화의 남은 재생 시간(D-81) | ⑥ |
| ④ MT 첫 LLM 토큰 | `mt_start` → `mt_first_token` | prefill | 0.6~0.8초(프롬프트 80 LLM 토큰) / ≈1.1초(145) [조사, 계산값] | ② |
| ⑤ 첫 조각 | `mt_first_token` → `mt_first_fragment` | 첫 조각 경계까지 decode | 6 LLM 토큰 ≈0.7초(8~9 tok/s) / 8 ≈1.0초(7.6) [조사, 계산값] | ② |
| ⑤' 조각 전달 | `mt_first_fragment` → `tts_first_in` | MT 워커 → B → TTS 워커 | 수 ms ❓ (D-80 IPC 방식에 달림) | ⑥ |
| ⑥ TTS 첫 음성 | `tts_first_in` → `tts_first_audio` | 첫 조각 합성 | ❓ | ④ |
| ⑦ 재생 버퍼 | (⑥에 포함) | 출력 장치 버퍼 | ≈21ms(PipeWire quantum 1024 @48kHz) [조사] | ⑥ |
| **합계** | `speech_end` → `tts_first_audio` | | **≈ 2초 + ASR + TTS** [조사 speech-pipeline-latency §2] → 2.0초 목표는 빠듯하다 | — |

- 같은 언어 경로는 ④⑤가 없다.
- 구간별 예산 배분은 첫 실측(T-LAT-01·03) 뒤 D-49와 함께 정한다. 지금 배분을 정하면 근거 없는 숫자가 된다.

**측정 방법**
- **구간별(방법 B)은 항상 남긴다**: 각 단말이 자기 구간을 monotonic 시계로 잰다. 단말 사이(③)는 MQTT 왕복 시간의 절반으로 추정한다.
- **끝-끝은 방법 A 또는 D** (D-25 추천): A = 한 단말 루프백(같은 시계). 자기 발화를 재생하지 않는 F-05 때문에 **시험 모드**(자기 발화 필터를 끄는 설정, 운용 때는 반드시 꺼 둠 ⚠️)가 필요하다. D = 노트북 한 대로 발언자 입력 음성과 수신 단말 이어폰 출력을 함께 녹음해 파형에서 잰다(말소리 끝을 정확히 잡는다).
- `speech_end`(말소리가 실제로 끝난 시각)를 Moonshine 이벤트에서 얻는 법은 ❓다. 못 얻으면 `seg_final - D-05 쉼 길이`로 근사하고, 방법 D로 보정한다.
- 엔진 단독: `litert-lm benchmark gemma4-e2b --backend cpu --prefill-tokens 1024 --decode-tokens 256`(공식 재현), `--prefill-tokens 150 --decode-tokens 40`(실사용). 첫 실행은 버리고 5회 중앙값, 온도·`get_throttled` 기록 [조사 porting-checklist §4.2].

**계측 로그 형식** (JSON Lines, 한 줄 = 한 사건 ⚠️ 초안)

```json
{"v":1,"device":"ssafy-03","stage":"mt_first_token","mono_ns":81234567890,"wall_ms":1760510000123,
 "utt":"s-7f3a9c21-1/7/ssafy-02/2","local_id":null,"extra":{"n_in":92,"prompt":"mt-v3","throttled":"0x0"}}
```

| 필드 | 뜻 |
|---|---|
| `device` | 기록한 단말 번호 |
| `stage` | 아래 표의 사건 이름 |
| `mono_ns` | `time.monotonic_ns()`. 같은 단말 안에서만 뺀다 |
| `wall_ms` | 벽시계. 단말 사이 비교는 D-25 방법으로만 |
| `utt` | 발화 키 `세션/발언 번호/발신 단말/발화 번호`(mqtt-protocol §6 #3의 중복 제거 키와 같은 값) |
| `local_id` | 발언 단말에서 A가 발언·발화 번호를 붙이기 전의 단말 안 일련번호. `mqtt_pub` 줄에 `local_id`와 `utt`를 함께 적어 이어 붙인다 ⚠️ |
| `extra` | 단계별 부가 값(LLM 토큰 수, 프롬프트 ID, 넣은 용어집 항목, 버린 사유, 온도 등) |

| stage | 단말 | 기록 주체 | 뜻 |
|---|---|---|---|
| `speech_start` / `speech_end` | 발언 | B(ASR) | VAD 말소리 시작 / 마지막 말소리 끝 |
| `seg_final` | 발언 | B(ASR) | 발화 확정(쉼 대기 뒤) |
| `asr_done` / `asr_dropped` | 발언 | B(ASR) | 원문 나옴 / 필터로 버림(사유) |
| `mqtt_pub` | 발언 | A | IF-M07 발행 |
| `mqtt_recv` | 수신 | A | 수신 |
| `play_cmd` | 수신 | B | 재생 지시 받음(적체 판정 기준 시각) |
| `mt_start` / `mt_first_token` / `mt_first_fragment` / `mt_done` / `mt_failed` | 수신 | B(MT) | MT 요청 / 첫 LLM 토큰 / 첫 번역문 조각 / 완료 / 실패 |
| `tts_first_in` / `tts_first_audio` / `play_done` | 수신 | B | 첫 조각 TTS 투입 / 첫 샘플 장치 출력 / 재생 끝 |
| `dropped` | 수신 | B | 적체·중단·실패로 버림(사유) |

**합격 기준**

| 지표 | 정의 | 합격 기준 | 상태 |
|---|---|---|---|
| **E2E 첫 음성(주)** | `speech_end`(발언) → `tts_first_audio`(수신), 번역 경로 | 잠정 P50 ≤ 2.0초, P90은 첫 실측 뒤 | ⚠️ 멘토 확인 대기(D-49) |
| E2E 첫 음성(같은 언어) | 같은 정의, 번역 없음 | 번역 경로 이하 | ⚠️ |
| MT 첫 LLM 토큰 / MT 완료 | `mt_start` → `mt_first_token` / `mt_done` | 기록(멘토의 "번역 지연"을 MT 구간으로 읽게 되면 이것이 기준) | 기록 |
| E2E 완료 | `speech_end` → `play_done` | 기록 | 기록 |
| 구간별 ①~⑦ | 위 표 | p50/p90/max 기록 | 기록 |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| N-02-AC1 | 1단말 파이프라인 | 단계별 타임스탬프 로깅 | 구간별 지연표(p50/p90/max) | T-LAT-01 |
| N-02-AC2 | Pi 5 8GB, 쿨러 상태 기록 | `litert-lm benchmark` 1024/256, 150/40, `max_num_tokens` 512·1024·2048 | 5회 중앙값, 피크 메모리, 온도 기록. 공개값(decode 7.6~9)과 비교 | 신규 T-LAT-02 |
| N-02-AC3 | 1단말, 시험 모드(자기 발화 필터 끔), 운용 조건(R6) | 한·영 20문장씩 녹음 재생 | 주 지표 p50/p90, 구간표. 잠정 P50 ≤ 2.0초 ⚠️ | 신규 T-LAT-03 |
| N-02-AC4 | 2단말(한↔영), 노트북 녹음(방법 D) | 20문장씩 | 주 지표 p50/p90, 구간표, 방법 A와의 차이 | 신규 T-LAT-04 |
| N-02-AC5 | 수신 단말에서 화면 앱 + MT + TTS 동시 | LLM 스레드 {2, 3, 4}, `taskset` 조합 | 조합별 주 지표·오디오 끊김(xrun) 수 기록 → 설정 결정 | 신규 T-LAT-05 |
| N-02-AC6 | 30분 연속 | 질의응답 반복 | 5분 단위 주 지표 p50, `get_throttled` 기록, 악화 여부 | 신규 T-LAT-06 |
| N-02-AC7 | 2단말(같은 언어) | 20문장 | 같은 언어 경로 주 지표 ≤ 번역 경로 | 신규 T-LAT-07 |

**구현 참고**
- 계측 함수 예시(한 줄 JSON 로그, journald 수집 뒤 `utt`로 묶기) [조사 speech-pipeline-latency §3.1].
- 단말 시계 맞추기(방법 C): chrony로 진행자 단말을 로컬 NTP 서버(`local stratum 10`, `allow`)로, 나머지는 `server <진행자 주소> iburst`, `makestep 1 -1`, `chronyc tracking` 오프셋 기록 [조사]. 이미지에 chrony가 아직 없다 [실측 10/15]. D-25 추천은 C를 쓰지 않는 것.
- 지연 레버 [조사]: VAD 쉼 줄이기(①), ASR 스트리밍(② — 한국어는 비스트리밍이라 해당 없음), 프롬프트 줄이기(④), 번역문만 출력(⑤, 필수), 쉼표 단위 조각(⑤⑥), LLM 스레드·affinity(④⑤ 경합). AI 가속 HAT(Hailo-10H)은 Gemma 4·`.litertlm`을 못 써서 MT 경로에는 맞지 않는다(2차 출처) → D-15.
- CPU 경합: 4코어를 ASR·LLM·TTS·오디오 콜백·백엔드·Chromium이 나눠 쓴다. 공개 벤치는 단독 실행 값이라 상한이다 [조사].

**먼저 알아야 할 것**: 지연 정의·예산·계측·동시성 → [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) 전체 / TTFT·decode 손계산 → [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md) §2·§7·§8 / 버퍼 지연 → [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §3 / 지연 지표 → [eval-simuleval-average-lagging.md](../02-research/papers/eval-simuleval-average-lagging.md), [eval-laal.md](../02-research/papers/eval-laal.md) / 측정 절차 → [porting-checklist.md](../02-research/tech/porting-checklist.md) §4 / 청킹 근거 → [mt-stacl-wait-k.md](../02-research/papers/mt-stacl-wait-k.md)

**미정**: D-49(멘토) · D-05 쉼 길이 · D-25 측정 시계 · D-14 · D-15 · D-41 · D-45

**담당·일정**: ② 권준선(MT 구간·벤치, 카드 주) · ③④ 차서영(ASR·TTS 구간) · 계측 로그 공통 모듈 ⑥ 이정범 ⚠️ · 루프백 시험 모드 ① 상해 · M1 첫 측정(W3 "지연 예산 측정과 병목 제거") → M2 2단말 → M5 30분 · 에픽 S15P31E111-1

---

### N-03 단말 10대 내외

**원문**
- "진행자 1명, 참여자 최대 N명이 동시 참여하는 그룹 통역 환경 구축" [명세 p.1]
- "하드웨어(공통): Raspberry Pi 5 (8GB) 3대 이상" [명세 p.2]
- 검증 순서 ④ "3단말 발언권·대기열 검증" [명세 p.3]
- N의 값은 원문에 없다.

**멘토 결정**: "N은 많아야 10명 내외, 최소 기기 3~4대" → 실기기 3~4대 + 가상 클라이언트로 10대 부하 시험 [멘토 #1]

**팀 결정**

| 결정 | 근거 | 상태 |
|---|---|---|
| "10대"는 **진행자를 포함한다**(참여자 최대 9명) | 대기열 최대 9명(floor-control §7 Q5)과 맞는다 | ⚠️ 안건 1-C 팀 확인 |
| 실기기 3대(보유) + 가상 단말 7대로 부하 시험 | 리스크 R-17, backend-split A-12 | 제안 |
| 대기열 길이 제한 없음 | floor-control §7 Q5 | 결정 10/13 |
| 공유 구독은 쓰지 않는다 | [조사] mqtt-deep-dive §7 | — |

**요구사항**

| ID | 요구사항 |
|---|---|
| N-03-R1 | 한 세션은 진행자 단말 1대와 참여자 단말 최대 9대(합계 10대) ⚠️를 지원해야 한다. 대기열·단말 목록·브로커 설정 어디에도 이보다 작은 상한이 있으면 안 된다. |
| N-03-R2 | 단말 수가 3대에서 10대로 늘어도 프로토콜·브로커 설정·코드를 바꾸지 않고 동작해야 한다. |
| N-03-R3 | 10대 부하에서도 F-04-AC2(유실·중복 처리·순서 뒤바뀜 0)와 F-07-AC10(동시 발언 0)을 지켜야 한다. |
| N-03-R4 | 10대 부하에서 발화 원문과 발언권 상태의 전달 지연은 D-22 안이어야 한다(잠정 p95 0.5초 이하 ⚠️). |
| N-03-R5 | 부하 시험은 실기기 3대 + 가상 단말 7대로 한다 [멘토 #1, R-17]. 가상 단말은 실기기와 **같은 백엔드 A 코드**(전송 계층, 발언권, 수신 검증)를 쓰고 오디오·모델·GPIO만 흉내 내야 한다 ⚠️(A-12). |
| N-03-R6 | 가상 단말도 세션 안에서 유일한 단말 번호를 가져야 한다(F-10-R5). 형식은 D-11을 따른다. |
| N-03-R7 | 가상 단말은 한 노트북에 모여 무선 STA 1대로만 잡히므로, 무선망 동시 접속 한도는 실제 STA 9대로 따로 확인해야 한다(F-14-R8, 신규 T-NET-11). |

**수치·측정 방법·합격 기준**

| 지표 | 정의 | 측정 방법 | 합격 기준 |
|---|---|---|---|
| 유실 | 보낸 발화 중 어떤 수신 단말에서도 처리되지 않은 것 | 송신 로그의 (세션, 발언 번호, 발신 단말, 발화 번호)와 수신 로그 대조 | 0 |
| 중복 처리 | 같은 키가 재생 지시(IF-C08)로 두 번 넘어감 | 수신 로그 | 0 |
| 순서 뒤바뀜 | 한 발언 안에서 발화 번호가 거꾸로 처리됨 | 수신 로그 | 0 |
| 동시 발언 | `speaker`가 둘인 순간 | `floor_state` 로그 | 0 (T-FLOOR-10) |
| 발화 전달 지연 | 발행 → 수신 `on_message` | **같은 노트북의 가상 단말끼리** 잰다(한 시계). Pi에서 받은 것은 자기 시계 로그만 남기고 단말 사이에서 시각을 비교하지 않는다(A-05, D-25) | p50·p95·최대 기록. p95 ≤ D-22(잠정 0.5초 ⚠️) |
| 발언권 상태 반영 지연 | `floor_state` 발행 → 각 단말 수신 | 위와 같음 | 위와 같음 |
| 수렴 | 시험이 끝났을 때 모든 단말의 (`epoch`, `seq`)가 같음 | 각 단말 로그 | 100% |
| 규모 영향 | 3대 대비 10대에서 지연이 얼마나 느나 | 같은 시나리오를 3대·10대로 각각 | 기록 |
| 무선 STA 수 | 진행자 AP에 동시 접속한 실제 STA | `iw dev wlan0 station dump` | 9대 30분 (F-14-AC3) |

- 부하 시나리오: 발화 100개 연달아(F-04-AC2), 30분 동안 요청·승인·반납 무작위(F-07-AC10), 참여자 이탈·복귀 주입(신규 T-E2E-03).
- 참고 수치: mosquitto 기본 `max_inflight_messages` 20, `max_queued_messages` 1000 [조사 mqtt-deep-dive §10]. 단말 사이에는 텍스트 수백 바이트만 오가므로 대역폭보다 연결 안정성이 관건이다 [조사 wifi-softap §1.2]. 브로커가 구독자마다 따로 보내므로 10대면 발화 하나를 10번 보낸다.
- 잠정 0.5초 ⚠️의 근거: 명세·멘토 수치가 없다. N-02 "번역 첫 음성 2초"(⚠️ 멘토 확인) 예산에서 단말 간 전달이 4분의 1을 넘지 않게 잡은 팀 제안이다. 첫 측정 뒤 D-22에서 정한다.

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| N-03-AC1 | 실기기 3 + 가상 7 | 한 단말이 발화 100개를 연달아 보냄 | 유실·중복 처리·순서 뒤바뀜 0, 지연 p50·p95 기록 | T-NET-06 |
| N-03-AC2 | 같은 구성, 30분 | 요청·승인·반납 무작위 반복 | 동시 발언 0, 수렴 100% | T-FLOOR-10 |
| N-03-AC3 | 같은 구성, 30분 | 발화·발언권 부하 + 참여자 2대 이탈·복귀 주입 | 크래시 0, 이탈 판정이 F-12 기준 안, 복귀 뒤 수렴 | 신규 T-E2E-03 |
| N-03-AC4 | 실제 STA 9대 | 30분 | F-14-AC3과 같음 | 신규 T-NET-11 |

**구현 참고**: 가상 단말 도구는 backend-split A-12다. 노트북 한 대에서 프로세스 7개를 띄우고 노트북을 진행자 무선망에 붙인다 ⚠️(안건 2 ① N-03 질문 1). Pi 없이 노트북 브로커로 먼저 돌려 볼 수 있다. 오디오 대신 미리 준비한 원문 텍스트를 발화로 보낸다.

**미정**: D-22 · D-11 단말 번호 형식(가상 단말 번호 포함) · D-71 · D-25 지연 측정 시계 기준

**담당·일정**: ① 상해(가상 단말 A-12, 부하 시험) · 가상 단말 도구 **M2 (11/4)**, 10대 부하 **M4 (11/13, 로드맵 W5)** · 에픽 S15P31E111-4(무선망 접속 한도) / S15P31E111-8 실환경 검증·시연(부하 시험) ⚠️

---

### N-04 소음 환경 강건성

> 공사장·야외 소음과 바람 속에서도 지어낸 말을 내보내지 않고, 사람이 한 말은 알아들을 만큼 받아 적는다.

**원문**: 사용 대상 "공사현장의 한국인 감독관과 외국인 근로자", "산악지역 도슨트 설명" [명세 p.1], "윈드스크린 장착 핀마이크(풍절음 대응)" [명세 p.2], "[개발 단계] … 야외 실환경 테스트" [명세 p.3]

**멘토 결정**: 현장의 가장 큰 문제는 **소음**이다. 잡음 → 할루시네이션. **지향성 마이크로 입 소리만** 받는다. 배터리·거리는 크게 신경 쓰지 않아도 된다. [멘토 #1]

**근거 수치** [조사]
- Moonshine 한국어 모델의 잡음 강건 구간: 입력 게인 약 -20dB, **SNR 20dB까지**(Flavors of Moonshine).
- Whisper는 비음성 입력의 40.3%에서 환각(9.1%는 반복 루프). 후처리 없음 21.3% → WebRTC VAD 12.5% → **Silero VAD 0.2%** → Silero + 반복 제거 + BoH **0%**(WER 6.5%) (Barański, ICASSP 2025). 긴 쉼이 환각을 부른다는 가설(Careless Whisper).
- 카디오이드는 옴니보다 주변 소음 약 2/3 감소, 대신 바람·파열음·근접 효과에 민감 → 퍼 윈드스크린 필수(Shure).

**요구사항**

| ID | 요구사항 |
|---|---|
| N-04-R1 | 마이크는 지향성(카디오이드) 핀마이크 + 퍼 윈드스크린이어야 하고 입 가까이 달아야 한다 [명세 p.2, 멘토 #1]. USB 사운드카드의 마이크 입력 규격(TRS/TRRS, 플러그인 전원 바이어스)과 맞아야 한다. 모델은 D-55. |
| N-04-R2 | 캡처 게인은 모든 단말에서 같은 값으로 고정(이미지·설정)해야 하고, 정상 발화의 피크가 클리핑되지 않아야 한다(출발값 피크 ≤ -6 dBFS ⚠️). |
| N-04-R3 | 발언 중에 아무도 말하지 않고 현장 소음(무음·바람·공사장)만 들어갈 때 A로 넘어간 발화가 **5분에 0건**이어야 한다(test-plan 지표, 팀 목표). |
| N-04-R4 | 소음 속 인식 정확도를 SNR 20/10/5/0 dB에서 재고, D-53의 기준을 만족해야 한다. |
| N-04-R5 | 무음 10초 감지(F-01-R13)는 소음 속에서도 동작해야 한다: 말하지 않고 현장 소음만 10초 들어오면 무음 신호가 나와야 한다. |
| N-04-R6 | 소음 속에서 8초 이하 간격으로 계속 말하는 동안에는 무음 신호가 나오면 안 된다. |
| N-04-R7 | 잡음 억제를 넣을지는 현장 소음 녹음 10~20개로 없음 / RNNoise / speexdsp를 비교(CER, 환각률, 추가 지연, CPU%)해 정해야 하며 ADR로 남겨야 한다. 억제가 정확도를 올린다는 보장은 없다 [조사]. DeepFilterNet은 CPU 여유가 확인될 때만 본다. (D-54) |
| N-04-R8 | 시험용 소음 데이터는 팀이 만든다(C-19). 녹음마다 장소·장비·길이·SNR을, 공개 자료는 출처·라이선스를 기록해야 한다(D-29). |
| N-04-R9 | 블랙리스트 v0는 무음·바람·기계음 각 5분 이상을 한·영 모델에 넣어 나온 문장으로 만들어야 한다(F-01-R11). |
| N-04-R10 | 이어폰 음성은 시험 소음 속에서 알아들을 수 있어야 한다. 청취자가 알아들은 비율과 그때 음량 값을 기록해야 한다(F-03-R8, D-46). |
| N-04-R11 | M5 야외 실환경 시험(바람·실제 소음)에서 T-E2E-01 질의응답 5분이 통과하고, 그동안 지어낸 발화가 0건이어야 한다 [명세 p.3 ⑥]. |

**수치·측정 방법·합격 기준**

| 항목 | 측정 방법 | 합격 기준 | 근거 |
|---|---|---|---|
| 비음성 환각 | 발언 중 상태로 무음·바람·공사장 소음 각 5분, 한·영 단말 | A로 넘어간 발화 0건 / 5분 | test-plan 지표 [팀 목표] |
| SNR별 정확도 | 깨끗한 30문장(T-ASR-01·02 세트)에 현장 소음을 섞어 SNR 20/10/5/0 dB | CER(한)·WER(영) 기록. 합격선 ❓ D-53 | Moonshine 한국어 SNR 20dB까지 [조사] |
| 무음 10초 오판 | 소음만 10초 / 소음 속 8초 간격 발화 1분 | 무음 신호 1회 / 0회 | F-01-R13 |
| 잡음 억제 효과 | 현장 녹음 10~20개 × (없음 / RNNoise / speexdsp) | CER 변화, 추가 지연(ms), CPU% 기록 → 채택 결정 | [조사] audio-frontend §3 |
| VAD 임계 | `vad_threshold` 0.5 / 0.6 / 0.7 | 환각률·잘린 발화 수 기록 → 값 결정 | [조사] audio-frontend §2 |
| 이어폰 가청 | 소음 재생 속 20문장 | 알아들은 비율·음량 기록 | F-03 |
| 야외 | M5 야외 5분 질의응답 | T-E2E-01 통과, 지어낸 발화 0건 | 명세 ⑥ |

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| N-04-AC1 | 발언 중, 말하지 않음 | 무음·바람·공사장 소음 각 5분 재생 | A로 넘어간 발화 0건 | T-ASR-03 (5분 조건 추가) |
| N-04-AC2 | 깨끗한 30문장 + 현장 소음 | SNR 20/10/5/0 dB × 잡음 억제(없음/RNNoise/speexdsp) | CER·WER, 환각률, 추가 지연, CPU% 표 → D-53·D-54 결정 | 신규 T-ASR-09 |
| N-04-AC3 | 마이크 열림, 공사장 소음 재생 | (a) 말하지 않고 10초 (b) 8초 간격 발화 1분 | (a) 무음 신호 1회 (b) 0회 | 신규 T-ASR-06 |
| N-04-AC4 | 실제 이어폰, 소음 재생 | 20문장 청취 | 알아들은 비율·음량 기록 | 신규 T-TTS-07 |
| N-04-AC5 | M5 야외 | 5분 질의응답 | 끊김 없음, 지어낸 발화 0건 | T-E2E-01 |

**구현 참고**
- 권장 파이프라인 [조사 audio-frontend §1]: 카디오이드 핀마이크 + 윈드스크린 → USB 오디오(48kHz/16bit mono) → (옵션) RNNoise → 16kHz 리샘플 → 무음 타이머 → Moonshine `add_audio()`(내장 Silero VAD 분절) → 환각 필터 → 발화 텍스트.
- 잡음 억제 후보 [조사]: RNNoise v0.2(48kHz, 480샘플 = 10ms 프레임, Pi 3 코어 14%, BSD-3), speexdsp(억제 + AGC + VAD, 가장 가벼움), DeepFilterNet2(PESQ 3.08, Pi 4 RTF 0.42, MIT/Apache), WebRTC VAD 2.0.10(10/20/30ms 프레임만), Silero VAD(MIT, 일부 미러에 CC BY-NC 표기가 섞여 있음 → LICENSE 직접 확인).
- 하드웨어 대책이 소프트웨어보다 먼저다(멘토도 지향성 마이크를 권함). 받은 클립 마이크 이어폰(10/13 수령)의 지향성은 ❓다.
- 캡처 게인은 `alsamixer`(또는 `wpctl`)로 본다.
- 환각 KPI 두 가지를 따로 잰다: 비음성 입력에서 출력이 생긴 비율, 지어낸 구절 비율 [조사 README-speech].

**먼저 알아야 할 것**: 마이크·VAD·잡음 억제·환각·무음 10초 → [audio-frontend.md](../02-research/tech/audio-frontend.md) 전체 / 읽기 순서 2~8 → [README-speech.md](../02-research/papers/README-speech.md), [noise-rnnoise.md](../02-research/papers/noise-rnnoise.md), [noise-deepfilternet.md](../02-research/papers/noise-deepfilternet.md), [noise-silero-vad.md](../02-research/papers/noise-silero-vad.md), [noise-whisper-nonspeech-hallucination.md](../02-research/papers/noise-whisper-nonspeech-hallucination.md), [noise-careless-whisper.md](../02-research/papers/noise-careless-whisper.md) / 리샘플 → [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §4

**미정**: D-29 현장 소음 녹음(#02 답 없음 ⚠️) · D-53 · D-54 · D-55 · D-38 · D-46

**담당·일정**: ③④ 차서영 · 마이크·USB 사운드카드 사양 확인·구매는 차서영(WP-64), 장치 설정은 이정범(WP-86), 배선 확인은 실습코치(C-18) · 잡음 억제 실험 W4(M2) → 야외 M5 (11/16~) · 에픽 S15P31E111-8 실환경 검증·시연

---

### N-05 동일 이미지·예비 단말 즉시 교체

**원문**: "OS: Raspberry Pi OS (64-bit) 전 단말 동일 이미지 / 배포: systemd 자동 등록" [명세 p.2], "전 단말 동일 구성으로 고장 시 예비 단말 즉시 대체 가능, 단일 장애점 없음" [명세 p.3], 산출물 "단말 자동 배포 스크립트 및 운용 가이드" [명세 p.3]

**멘토 결정**: 진행자 교체는 수동으로 충분하다. [멘토 #1]

**팀 결정**: 진행자 교체 시 새 세션. SSID·비밀번호는 모든 단말 이미지에 같은 값으로 고정하고 **진행자 역할로 부팅한 단말만 무선망을 연다.** [ADR-0005]

⚠️ 명세는 "단일 장애점 없음"이라고 하지만 무선망과 브로커가 진행자 단말에 있으므로 진행자 단말은 단일 장애점이다(리스크 R-06). 우리는 이를 "**어느 단말이든 진행자 역할로 부팅하면 바로 진행자 단말이 된다**"로 해석해 대응한다.

| ID | 요구사항 |
|---|---|
| N-05-R1 | 모든 단말은 **같은 이미지**에서 만들어야 한다. 단말마다 다른 값은 단말 설정 파일(단말 번호 등, §6.1)에만 있어야 한다. |
| N-05-R2 | 어느 단말이든 부팅 설정에서 역할만 진행자로 고르면 무선망·브로커·진행자 기능이 켜져야 한다. 진행자 전용 이미지를 따로 두면 안 된다. |
| N-05-R3 | 모든 서비스(백엔드, 진행자일 때 무선망·브로커)는 systemd로, 화면 앱은 자동 로그인 뒤 labwc autostart(§7.2)로 등록되어 **전원만 켜면** 사람 조작 없이 시작해야 한다(설정 화면 입력은 예외). |
| N-05-R4 | 진행자 단말이 고장 나면, 사람이 예비 단말을 진행자 역할로 부팅해 정해진 시간 안에 운용을 재개할 수 있어야 한다. 참여자 단말은 손대지 않고 새 진행자 단말에 자동으로 다시 붙어야 한다. 목표 시간 → ❓ D-28 |
| N-05-R5 | 이미지 제작 절차는 스크립트(Shell Script)로 자동화해야 한다. 새 저장장치에 같은 이미지를 다시 만들 수 있어야 한다. |
| N-05-R6 | 진행자 교체 절차를 운용 가이드에 적어야 한다(산출물). |

**완료 기준**: N-05-AC1 — 세션 중 진행자 단말 전원을 뽑고 예비 단말을 진행자로 부팅했을 때, 참여자 단말 조작 없이 모든 참여자가 재접속하고 새 세션이 시작되기까지의 시간을 기록하고 D-28 목표 안에 든다. → T-OPS-01

**담당·일정**: 인프라 손정민 · M4 · 에픽 S15P31E111-7

---

### N-06 30분 연속 시연

**원문**: "현 구현 범위는 근거리(약 10m) 그룹 운용이며 30분 내외 시연 기준" [명세 p.3]

| ID | 요구사항 |
|---|---|
| N-06-R1 | 단말 3~4대(+가상 단말)로 30분 동안 발언·발화를 계속해도 재부팅·프로세스 크래시·응답 멈춤이 없어야 한다. |
| N-06-R2 | 30분 동안 메모리 사용량이 계속 늘어나면 안 된다(누수). 스왑을 쓰면 안 된다 ⚠️ — 스왑을 끄는지, 켜 두되 사용량 0을 보는지는 D-95. |
| N-06-R3 | 30분 동안 CPU 열 스로틀링으로 지연이 N-02 목표를 넘으면 안 된다. 스로틀링 발생 여부를 기록해야 한다(리스크 R-09, 쿨러 미수령). |
| N-06-R4 | 한 프로세스(예: TTS 워커)가 죽으면 다시 띄워져야 하고(백엔드가 자식 프로세스로 / systemd가 유닛으로 → D-68), 나머지 기능은 계속 동작해야 한다 ⚠️ (§2.3 프로세스 구성). |

**완료 기준**: N-06-AC1 — 30분 연속 시연 중 크래시·재부팅 0회, 시작·끝의 메모리 사용량 차이 기록, `vcgencmd get_throttled` 결과 기록. → T-E2E-02

**담당·일정**: 전체 · M5 · 에픽 S15P31E111-8

---

### N-07 추론 순간 전류에 따른 언더볼티지 재부팅 없음 (선행 검증)

**원문**
- "[선행 검증] 추론 시 순간 전류에 따른 언더볼티지 재부팅 여부" [명세 p.3]
- "리튬이온 배터리 팩 + 5V 5A 이상 출력 부스트 모듈 (추론 시 순간 전류 확보)" [명세 p.2]
- "[활용 인프라] Device: Raspberry Pi 5 (8GB) 3대 이상, 각 단말 디스플레이·핀마이크·이어폰·버튼/LED·리튬이온 배터리 구성" [명세 p.3]

**멘토 결정**
- 방지형 배터리를 구매 중이다(구매 주체 미기재). 개발 중에는 어댑터로 충분하다. 배터리·거리는 크게 신경 쓰지 않아도 된다. [멘토 #1]
- 라즈베리파이 사양이 부족하면 알려 달라. [멘토 #2] → 배터리·부스트 모듈·쿨러처럼 전원 검증에 필요한 장비가 없으면 멘토에게 바로 알린다(D-74).

**현황**
- 공식 27W USB-C PD 어댑터(5V 5A) 3개 수령(10/13). 배터리와 5V 5A 부스트 모듈은 **미확보**, 액티브 쿨러는 구매 요청 중이다.
- 1호기 대기 상태 `throttled=0x0`, 51°C(쿨러 없음) [실측 10/15 version-pin §5].
- M0(10/16)의 "전원 선행 검증"은 배터리가 없어 하지 못했다. 명세는 이 검증을 개발 단계 ①보다 먼저 두었다 ⚠️ (리스크 R-05).

**요구사항**

| ID | 요구사항 |
|---|---|
| N-07-R1 | 최종 전원 구성(배터리 + 5V 5A 이상 부스트 모듈 + 케이블 + 쿨러 + USB 오디오·화면 등 모든 주변기기)에서 최악 부하 30분 동안 언더볼티지로 재부팅하면 안 된다. 저전압 이력 비트(16)가 한 번도 켜지면 안 된다. |
| N-07-R2 | 같은 시험에서 SoC 온도가 85°C에 닿으면 안 된다(목표 80°C 미만). |
| N-07-R3 | 배터리 구성을 확보하기 전까지 개발·실내 시연은 27W PD 어댑터로 하고, 어댑터 구성에서도 R1·R2 기준을 지켜야 한다(신규 T-HW-03). |
| N-07-R4 | `PSU_MAX_CURRENT`(EEPROM)와 `usb_max_current_enable`(`config.txt`)은 전원이 실제로 5A를 낼 수 있음을 측정으로 확인한 뒤에만 바꿔야 한다. 바꾸면 버전 고정표에 적는다. |
| N-07-R5 | 각 단말 백엔드는 10초마다 ⚠️ `vcgencmd get_throttled`와 SoC 온도를 읽어 로그에 남기고 화면 앱에 보낼 수 있어야 한다. 이력 비트(16~19)가 켜지면 경고 로그를 남겨야 한다. LED로는 표시하지 않는다(F-08 공통 표, D-57 추천 ①). |
| N-07-R6 | 재부팅 원인을 볼 수 있도록 journald를 디스크에 저장해야 한다(persistent journal, 용량 상한 포함, §7.1). |
| N-07-R7 | USB 주변기기 전류의 합이 전원 인식 상태의 한도(5A 전원으로 인식되면 1.6A, 아니면 600mA, 팬 포함)를 넘으면 안 된다. 단말마다 5A 전원으로 인식됐는지 확인해 기록한다. |

**수치·측정 방법·합격 기준**

Pi 5 전원 요구 [조사, 공식 문서 — [raspberry-pi5-power-thermal.md](../03-cs/system/raspberry-pi5-power-thermal.md) §2]

| 항목 | 값 |
|---|---|
| 정격 | 5V/5A DC, USB-C, Power Delivery |
| 최소(부팅 가능) | 5V 3A (15W) |
| USB 주변기기 전류 한도 | 5A 전원으로 인식 1.6A / 그 외 600mA. 팬 커넥터도 같은 한도를 나눠 쓴다 |
| 보드 자체 소비 | 800mA |
| 저전압 감지 | 4.63V(±5%) 미만 |
| 부스트 모듈 | 대개 PD 협상을 안 한다 ❓ → Pi가 3A 전원으로 볼 수 있다 |
| 케이블 강하 | 5A에서 0.05Ω이면 0.25V [계산] → 5A 대응(e-marker) 짧은 케이블 |

`vcgencmd get_throttled` 비트 [조사, 공식]

| 비트 | 값 | 뜻 | 합격 기준 |
|---|---|---|---|
| 0 | `0x1` | 지금 저전압 | 시험 내내 0 |
| 1 / 2 / 3 | `0x2` / `0x4` / `0x8` | 지금 클럭 제한 / 스로틀링 / soft 온도 제한 | 기록 |
| 16 | `0x10000` | 부팅 뒤 저전압이 한 번이라도 | **0** |
| 17 / 18 / 19 | `0x20000` / `0x40000` / `0x80000` | 클럭 제한 / 스로틀링 / soft 온도 제한 이력 | 기록 (N-06-R3) |

- 저전압이 급격하면 플래그가 기록되기 전에 리셋될 수 있다 → 로그를 매초 `sync`하고 `journalctl -b -1`로 이전 부팅을 본다 [조사].
- 발열: 80~85°C에서 Arm 코어가 점진적으로 스로틀링, 85°C에서 Arm·GPU 모두 [조사, 공식]. 공식 팬 곡선 50°C 30% → 60°C 50% → 67.5°C 70% → 75°C 100% [조사].

시험 절차 [조사 raspberry-pi5-power-thermal §5]

| 단계 | 시간 | 부하 |
|---|---|---|
| 준비 | — | 최종 구성으로 연결, persistent journal, `stress-ng` 설치(이미지 제작 때), 재부팅 뒤 `throttled=0x0` 확인 |
| A | 5분 | 유휴(화면 앱만) |
| B | 10분 | `stress-ng --cpu 4 --timeout 600s` |
| C | 10분 | 실제 번역 반복 + ASR 녹음 + TTS 재생 |
| D | 5분 | C를 10초 간격으로 켰다 껐다(부하 급변 — 저전압이 가장 잘 나는 패턴) |
| E | — | 배터리 잔량이 낮은 상태(예: 20%)에서 C·D 다시 (배터리 구성만) |

- 기록: `power_log.sh`가 1초마다 `ts,temp_c,arm_hz,throttled,ext5v` CSV(입력 전압 `vcgencmd pmic_read_adc EXT5V_V`는 공식 문서 미확인 ❓).
- **합격**: 모든 단계에서 비트 0·16이 한 번도 안 켜짐, 재부팅 0, 최고 온도 85°C 미만(목표 80°C 미만). 결과 CSV + 그래프를 팀 문서에 붙인다.
- 실패 시 순서: 케이블 교체 → 부스트 용량 상향 → 배터리 병렬 → LLM 스레드 축소 → 출력 측 캐패시터 ❓.

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| N-07-AC1 | 최종 배터리 구성 | 시험 절차 A~E | 합격 기준 통과 | T-HW-02 (⛔ 배터리 미확보) |
| N-07-AC2 | 27W PD 어댑터 + 쿨러 + 주변기기 | 시험 절차 A~D | 합격 기준 통과, CSV·그래프 | 신규 T-HW-03 |
| N-07-AC3 | 백엔드 실행 중 | `get_throttled` 결과를 흉내 낸 값(이력 비트 켜짐)으로 바꿈 | 로그·화면 앱에 표시, 이력 비트 경고 로그 | 신규 T-HW-04 |
| N-07-AC4 | 30분 연속 시연 | — | N-06-AC1과 함께 `throttled` 시작·끝 값 기록 | T-E2E-02 |

**구현 참고**: `get_throttled` 해석 코드는 raspberry-pi5-power-thermal §3에 있다. 화면 앱으로 보내는 `health` 이벤트(`throttled`, `tempC`)는 frontend-kiosk-ui §4의 스케치를 따른다(§5.2). 리부트 분석은 `journalctl -b -1 -k | tail -50`, `journalctl --list-boots`. 화면 시안 `protocol.ts`의 `DeviceInfo.batteryPct`는 근거가 없다: Pi 5에는 배터리 잔량을 읽는 장치가 없고 부스트 모듈도 미정이다 ⚠️.

**미정**: D-74(확보 여부, PD 지원 모듈, `PSU_MAX_CURRENT`, 시험 시점). 저전압은 LED로 표시하지 않는다(F-08 공통 표, D-57)

**담당·일정**: 인프라 손정민(선행 검증) · ⑥ 이정범(`get_throttled` 모니터, 백엔드 B) · T-HW-03은 **M1 (~10/30)** 전, T-HW-02는 배터리 확보 즉시, 늦어도 **M4 (11/13)** ⚠️(야외 M5 전) · 에픽 S15P31E111-7 단말 이미지·배포·전원

---

### N-08 이식·버전 호환성 고정

**원문**: 명세에 "버전 고정" 문장은 없다. 관련 원문은 다음이다.
- "기반 오픈소스: google-gemma/gemma-translator (Apache-2.0) 포크 및 확장" [명세 p.2]
- "온디바이스 LLM 추론 런타임: LiteRT-LM (XNNPACK CPU 가속)" [명세 p.2]
- "OS: Raspberry Pi OS (64-bit) 전 단말 동일 이미지" [명세 p.2]
- "하드웨어(공통): Raspberry Pi 5 (8GB)" [명세 p.2]

**멘토 결정** [멘토 #1]
- 팀들이 가장 많이 막히는 곳은 **이식**이다. 하드웨어 사양이나 버전이 조금만 달라도 안 되거나 일부 기능을 못 쓴다. 레포·기기를 고정한 이유다. Pi에 gemma-translator 올리기가 가장 어렵고, **호환성 체크가 가장 힘들다** → W1 버전 고정표, 이미지 스냅샷.
- 중간 점검에서 기업이 보는 것 = gemma-translator가 Pi에서 동작.
- 라즈베리파이 사양이 부족하면 알려 달라. [멘토 #2] → 이식·지연 실측에서 Pi 5 8GB 사양(메모리·CPU)이 모자라면 버전 고정표의 측정값을 근거로 알린다.
- 버전 고정표 v1 리뷰는 #2에서 요청했으나 답을 받지 못했다 ⚠️.

**팀 결정·현황**

| 내용 | 근거 | 상태 |
|---|---|---|
| OS = Raspberry Pi OS 64-bit `2026-10-06`(Debian 13 trixie, Python 3.13.5). 받은 카드의 Bookworm(Python 3.11)에는 gemma-translator의 `numpy==2.5.1`(Python ≥ 3.12)이 설치되지 않는다 | [실측 10/15] os-install "왜 새로 굽나", version-pin §1~§3 | 확정(v1) |
| 데스크톱 이미지(stage4) — 화면 앱 키오스크에 labwc가 필요 | version-pin §1 | v1 |
| 버전 고정표 v1(1호기 실측) | `infra/version-pin.md`(브랜치 -16) | 10/15 작성. #2에서 리뷰를 요청했으나 답 없음 ⚠️ |
| 부트로더(EEPROM) 3대 모두 `2026-05-11` | [실측 10/19] | V-1 사실상 닫힘: 올리지 않고 이 값으로 고정 ⚠️(인프라 확인) |
| 예비 단말도 Pi 5만 쓴다(Pi 4·CM4에서 LiteRT-LM이 illegal instruction) | [조사] porting-checklist §0 #3 | — |
| LiteRT-LM은 `--backend cpu`로 고정한다(Pi 5에서 GPU가 CPU보다 느림) | [조사] porting-checklist §0 #6 | — |
| gemma-translator를 fork하고 업스트림 HEAD `47f9b3b`를 태그(`upstream-base`)로 남긴다 | [조사] porting-checklist §2-B | 제안 |

**요구사항**

| ID | 요구사항 |
|---|---|
| N-08-R1 | 모든 단말은 버전 고정표(`infra/version-pin.md`)의 값과 같아야 한다: 이미지, OS, 커널, 부트로더, Python, apt 패키지, Python 패키지, 모델 파일, 화면 앱 빌드 결과. |
| N-08-R2 | 버전을 바꾸려면 버전 고정표를 먼저 고치고 날짜와 이유를 적은 뒤, 모든 단말에 같게 적용해야 한다. |
| N-08-R3 | 골든 이미지를 확정한 뒤에는 단말에서 `apt upgrade`, `pip install -U`, `rpi-eeprom-update -a`를 하면 안 된다 ⚠️(V-2 → D-76). |
| N-08-R4 | Python 의존성은 모두 `==` 버전과 **해시**로 고정해야 한다. 업스트림 `setup.sh`는 `--require-hashes`를 쓰는데 `requirements.txt`에 해시가 없어 그대로는 실패한다 [조사 porting-checklist §0 #1]. 고정 방법은 D-75. |
| N-08-R5 | 모델 파일(번역·ASR·TTS)은 이름, 크기, 출처(Hugging Face 저장소와 revision), SHA256을 버전 고정표에 적고 이미지에 미리 넣어야 한다(N-01-R2). |
| N-08-R6 | 의존성 설치는 인터넷 없이 다시 할 수 있어야 한다. 미리 받은 aarch64 wheel과 모델 사본으로 새 venv를 만들 수 있어야 한다 ⚠️. |
| N-08-R7 | Python 3.13.5에서 모든 의존성이 설치·동작함을 확인해야 한다. 특히 paho-mqtt 2.x(마이그레이션 문서상 지원 Python 3.7~3.12)는 MQTTv5 접속, Will, No Local 구독까지 확인한다(Jira S15P31E111-20 AC). |
| N-08-R8 | OS 이미지 파일 이름과 SHA256을 기록하고 그 파일로만 굽는다(V-5). |
| N-08-R9 | 부트로더 버전은 카드가 아니라 보드에 저장되므로 보드마다 확인해 단말 대장(`infra/devices.md`)에 적어야 한다. |
| N-08-R10 | 버전 대조는 스크립트로 해야 한다 ⚠️: 한 명령으로 단말에서 고정표 항목을 읽어 표와 다른 것만 보여 준다. |
| N-08-R11 | 단말은 자기 소프트웨어 버전을 `device_info.app_version`(IF-M01)으로 알리고, 진행자 화면은 버전이 다른 단말을 보여야 한다 ⚠️ (mqtt-protocol §4.2). |
| N-08-R12 | 화면 앱 빌드 도구 버전은 lock 파일로 고정하고 버전 고정표에 적는다. Pi에서는 빌드하지 않는다(Pi에 Node.js 불필요) [조사 frontend-kiosk-ui §3]. |

**수치·측정 방법·합격 기준**

업스트림 함정 6가지 [조사 [porting-checklist.md](../02-research/tech/porting-checklist.md) §0]

| # | 함정 | 대응 |
|---|---|---|
| 1 | `setup.sh`의 `--require-hashes`인데 해시 없음 → 즉시 실패 | N-08-R4 |
| 2 | `numpy==2.5.1`은 Python ≥ 3.12 (README "3.10+"는 틀림) | Trixie 이미지(3.13.5) |
| 3 | Pi 4·CM4에서 LiteRT-LM illegal instruction | 예비 단말도 Pi 5 |
| 4 | 한국어 STT·TTS 모델을 첫 요청 때 인터넷에서 받음 | 이미지에 미리 넣고 오프라인에서 재검증(N-01-R2) |
| 5 | `start.sh`가 `ping 8.8.8.8`로 최대 15초 대기 | fork에서 제거 |
| 6 | Pi 5에서 LiteRT-LM GPU가 CPU보다 느림 | `--backend cpu` |

아직 정하지 않은 버전 [조사 porting-checklist §1, extract-ai-pipeline N-08] → D-36·D-41

| 패키지 | 업스트림 고정 | 최신(조사 시점) | 영향 |
|---|---|---|---|
| `litert-lm` / `litert-lm-api` | 0.13.1 (2026-06-03) | 0.18.0 (2026-10-06) | 번역 지연(MTP 등), wheel `manylinux_2_27_aarch64` |
| `moonshine-voice` | 0.0.65 | 0.1.5 (문서 API는 0.1.5 기준) | ASR 이벤트, 스트리밍 TTS, `cancel_stream` |
| `numpy` | 2.5.1 | — | Python ≥ 3.12 |

- 디스크: 모델 HF 캐시 약 2.6GB + import 사본 약 2.6GB, 여유 6GB 이상 필요 [조사]. 1호기 루트 7.0G/57G 사용 [실측 10/15].
- 측정: 대조 스크립트(신규 T-OPS-04)와 오프라인 설치·스모크(신규 T-OPS-06).
- **합격**: 3대 모두 고정표와 다른 항목 0, 인터넷 없이 해시 고정 설치 성공, M1에 고정표대로 만든 Pi에서 gemma-translator 번역 성공.

**완료 기준**

| ID | Given | When | Then | 테스트 |
|---|---|---|---|---|
| N-08-AC1 | 실기기 3대 | 버전 대조 스크립트 실행 | 고정표와 다른 항목 0 | 신규 T-OPS-04 |
| N-08-AC2 | 인터넷을 끊은 Pi, 미리 받은 wheel·모델 사본 | 해시 고정 lock으로 새 venv 설치 → 스모크 | 설치 성공(해시 불일치 0), gemma-translator 한 문장 번역(CPU), paho MQTTv5 접속·Will·No Local 동작 | 신규 T-OPS-06 |
| N-08-AC3 | M1 중간 점검 | 고정표대로 만든 Pi | gemma-translator가 Pi에서 동작(F-02) | T-MT-03 |

**미정**: D-75 · D-36·D-41 · D-76(V-2 동결 시점, V-3 사용자 이름) · D-11 단말 번호 형식(V-4) · D-14 llama.cpp + GGUF 대체

**담당·일정**: 인프라 손정민(고정표·이미지) · ② 권준선(gemma-translator 의존성·모델) · ③④ 차서영(ASR·TTS 패키지·모델) · ① 상해(paho, Jira S15P31E111-20) · v1은 M0(10/15 작성) → AI 패키지 행은 **M1 (~10/30)** · 에픽 S15P31E111-7 · Jira S15P31E111-16 `[infra] Pi 5 OS 설치·버전 고정표 기록`(Jira 담당 상해)

---

## 5. 인터페이스 요구사항

트랙 사이에서 주고받는 것을 정한다. 계약을 바꾸면 정의 담당이 먼저 고치고 사용 측에 알린다(§13.1).

| 절 | 무엇 | 정의 담당 | 사용 측 | 정본 |
|---|---|---|---|---|
| 5.1 | 단말 간 MQTT (IF-M00~M08) | 상해 | 모든 단말의 백엔드 A | [mqtt-protocol.md](../04-architecture/mqtt-protocol.md) |
| 5.2 | 화면 앱 ↔ 백엔드 (IF-W01~W08) | 이정범 | 이승현 | `ws-events.md` (작성 예정) |
| 5.3 | 백엔드 ↔ 모델 래퍼 (IF-A01~A03) | 권준선·차서영 | 이정범 | 이 절 (코드 확정 후 `ai/contract`) |
| 5.4 | 하드웨어 (IF-H01~H05) | 이정범·손정민 | 백엔드 B | 이 절 + 배선도 |
| 5.5 | 단말 안 백엔드 A ↔ B (IF-C01~C13) | 상해·이정범 | 백엔드 A·B | `backend/contract/` |

### 5.1 단말 간 MQTT (IF-M00 ~ IF-M08)

> 정본은 [mqtt-protocol.md](../04-architecture/mqtt-protocol.md) v1(2026-10-15, 브랜치 `be-docs/S15P31E111-12-mqtt-protocol`, 아직 develop 아님)이다. 이 절은 개발에 필요한 값만 옮긴 요약이고, 둘이 다르면 mqtt-protocol을 고친 뒤 이 절을 맞춘다. **"어떤 상태에서 어떤 일이 일어나면 무엇이 되는가"는 [floor-control.md](../04-architecture/floor-control.md)가 정본**이다(이 문서 F-07 처리표와 같다). 단말 안(백엔드 A ↔ B, 백엔드 ↔ 화면 앱)의 주고받기는 §5.5, §5.2에 있다. MQTT는 백엔드 A만 쓴다.
>
> mqtt-protocol v1은 멘토링 #2(10/16)에서 리뷰를 요청했으나 답을 받지 못했다 ⚠️. 표의 ⚠️는 근거 없이 팀이 정한 값이거나 실측·멘토 확인이 남은 값이다.

#### 5.1.1 전제

| 항목 | 값 | 근거 |
|---|---|---|
| 브로커 | 진행자 단말의 mosquitto 하나. 진행자 단말 자신도 `localhost`로 같은 브로커에 붙는다 | [명세 p.2], F-04 |
| 브로커 주소(참여자) | 진행자 무선망의 게이트웨이 주소. NetworkManager 핫스팟이면 `10.42.0.1` ⚠️ | D-16, F-14-R5 |
| 포트 | TCP 1883, 모든 주소(`0.0.0.0`)에서 받음 | mqtt-protocol §7 |
| MQTT 버전 | **5.0** (No Local, Will Delay, Session Expiry를 쓴다) | mosquitto 2.x·paho 2.x 모두 지원 [조사] |
| 클라이언트 | `paho-mqtt` 2.x, `CallbackAPIVersion.VERSION2`, `protocol=MQTTv5` | ⚠️ paho 2.x 문서상 지원 Python 3.7~3.12, 우리 Pi는 3.13.5 → N-08-R7, Jira S15P31E111-20 |
| 직렬화 | JSON, UTF-8, 메시지 하나 = JSON 객체 하나 | 로그를 사람이 읽을 수 있다. LoRa(O-05)로 갈 때 바꾼다 |
| Client ID | **단말 번호**(현재 호스트 이름 `ssafy-0N`, 형식은 D-11) | 같은 ID로 두 번째 접속이 오면 브로커가 먼저 것을 끊는다(MQTT 5.0 §3.1.4) → 단말 번호 중복은 설정 단계에서 막는다(F-10-R5) |
| QoS | 모든 메시지 **QoS 1**. 발행·구독 둘 다 1 | 실효 QoS는 둘 중 작은 값(MQTT 5.0 §3.8.4). 중복은 앱이 거른다(5.1.6) |
| retained | **상태**(`device_info`, `device_presence`, `floor_state`)만. **사건**(`utterance`, `floor/cmd`)은 retained 아님 | 새로 붙은 단말이 기다리지 않고 현재 상태를 받는다(F-07-R4). 사건을 retained로 두면 재접속 때 지난 요청·발화가 다시 들어온다 |
| 승인·회수 | 별도 메시지 없음. 진행자가 `floor_state` 하나를 고쳐 다시 알리고 무엇이 바뀌었는지는 `change`에 적는다 ⚠️ | D-07. 토픽이 다르면 MQTT가 순서를 보장하지 않는다(MQTT 5.0 §4.6) |
| 진행자 단말 자신의 조작 | 진행자 버튼·진행자 화면 조작(승인·회수·세션 시작·종료)은 MQTT를 거치지 않고 진행자 백엔드의 상태 머신에 바로 들어간다. MQTT로 나가는 것은 결과인 `floor_state`뿐 ⚠️ | D-06 |

#### 5.1.2 토픽

접두어 `e111/v1/`. `v1`은 프로토콜 버전이고, 호환되지 않게 바꾸면 `v2`로 올린다. 방(room) 단계는 두지 않는다(진행자 단말 하나가 무선망과 브로커를 함께 열어 브로커 하나에 세션은 하나뿐, ADR-0005).

| 토픽 | 메시지 | IF | 보냄 → 받음 | QoS | retained |
|---|---|---|---|---|---|
| `e111/v1/device/{단말 번호}/info` | `device_info` | IF-M01 | 모든 단말 → 진행자(주로) | 1 | ✅ |
| `e111/v1/device/{단말 번호}/presence` | `device_presence` (`online`/`offline`) | IF-M08 | 모든 단말(끊기면 브로커가 Will로 대신) → 모든 단말 | 1 | ✅ |
| `e111/v1/floor/state` | `floor_state` | IF-M02, IF-M03 | 진행자 → 모든 단말 | 1 | ✅ |
| `e111/v1/floor/cmd/{단말 번호}` | `floor_request`, `floor_cancel`, `floor_release` | IF-M04~M06 | 참여자 → 진행자 | 1 | ❌ |
| `e111/v1/utterance/{단말 번호}` | `utterance`(발화 원문) | IF-M07 | 발언 중인 단말 → 모든 단말 | 1 | ❌ |

- 토픽 끝의 단말 번호는 보낸 단말이다. 그러나 자기 발화 판단과 발언권 판단은 **페이로드의 `sender`**로 한다(F-05-R2). 토픽은 구독을 나누는 데만 쓴다.
- 토픽 문자열은 MQTT 클라이언트 모듈(IF-M00) 안에서만 쓴다.

**구독**

| 누가 | 구독 필터 | 옵션 |
|---|---|---|
| 모든 단말 | `e111/v1/floor/state` | QoS 1 |
| 모든 단말 | `e111/v1/utterance/+` | QoS 1, **No Local** ⚠️(브로커가 자기 발화를 돌려보내지 않음. 그래도 발신 단말 번호 검사는 한다, F-05-R1) |
| 모든 단말 | `e111/v1/device/+/presence` | QoS 1. 참여자는 진행자 단말의 `offline`으로 "진행자 앱만 멈춤"을 안다(F-12-R11) |
| 진행자 | `e111/v1/floor/cmd/+` | QoS 1 |
| 모든 단말 | `e111/v1/device/+/info` | QoS 1 ⚠️ mqtt-protocol v1은 진행자만 구독한다. 참여자도 현재 발언자의 언어(F-11-R1)와 진행자 단말 번호(F-12-R6)를 알아야 해서 넓힌다 → v1.1에 반영(WP-07) |

**시나리오 메시지 11종 ↔ 토픽** ([scenarios.md](../04-architecture/scenarios.md) 메시지 목록)

| 시나리오의 메시지 | 이 절에서 |
|---|---|
| `device_info` | IF-M01 `e111/v1/device/{n}/info` |
| `device_presence` | IF-M08 `e111/v1/device/{n}/presence` + Will |
| `session_start`, `session_end` | IF-M02 = `floor_state`의 `change.kind` = `session_start` / `session_end` |
| `floor_request`, `floor_cancel`, `floor_release` | IF-M04 / M05 / M06 `e111/v1/floor/cmd/{n}` |
| `floor_grant`, `floor_revoke` | `floor_state`의 `change.kind` = `grant` / `revoke` (별도 메시지 없음 ⚠️ D-07) |
| `floor_state` | IF-M03 `e111/v1/floor/state` |
| `utterance` | IF-M07 `e111/v1/utterance/{n}` |

#### 5.1.3 메시지 필드

받는 쪽은 **모르는 필드를 무시**한다. 필수 필드가 없거나 타입이 틀리면 버리고 로그를 남긴다 ⚠️. mqtt-protocol v1에는 필드별 필수 표시가 없어서, 이 절은 표의 모든 필드를 필수로 본다(값이 `null`일 수 있다고 적은 것은 `null` 허용) ⚠️.

**공통 필드 (모든 메시지)**

| 필드 | 타입 | 뜻 |
|---|---|---|
| `v` | int | 스키마 버전. 지금 `1` |
| `type` | string | `device_info` / `device_presence` / `floor_state` / `floor_request` / `floor_cancel` / `floor_release` / `utterance` |
| `msg_id` | string | uuid4 16진 32자. **로그 추적용**이다. 발화 중복 제거 키는 아니다(5.1.6 #3) |
| `sender` | string | 보낸 단말 번호. 자기 발화·발언권 판단 기준(F-05-R2) |
| `sent_at_ms` | int | 보낸 단말 시계의 Unix 밀리초. **로그용이다. 다른 단말 시각과 비교하지 않는다**(A-05) |

**IF-M01 `device_info`** (retained, 모든 단말, CONNACK 직후마다 다시 보냄)

| 필드 | 타입 | 뜻 |
|---|---|---|
| `role` | string | `moderator`(진행자) / `participant`(참여자) |
| `lang` | string | `ko` / `en`. 언어 목록은 하드코딩하지 않는다(F-02-R6, O-03) |
| `app_version` | string | 단말 소프트웨어 버전(예: `0.1.0`). 버전이 다른 단말을 진행자 화면에 보인다 ⚠️(N-08-R11) |

```json
{"v":1,"type":"device_info","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,
 "role":"participant","lang":"en","app_version":"0.1.0"}
```

진행자는 이 목록으로 단말 번호 중복과 역할 충돌(진행자 둘)을 진행자 화면에 경고한다(F-09-R7).

**IF-M08 `device_presence`** (retained, Will)

| 필드 | 타입 | 뜻 |
|---|---|---|
| `status` | string | `online` / `offline` |

```json
{"v":1,"type":"device_presence","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,"status":"online"}
```

1. CONNECT 때 Will을 맡긴다: 같은 토픽, `status: "offline"`, QoS 1, retained, **Will Delay 3초** ⚠️.
2. CONNACK 직후 `status: "online"`을 retained로 보낸다.
3. 정상 종료할 때는 `offline`을 보낸 뒤 DISCONNECT(reason 0x00)한다. 이때 Will은 나가지 않는다.
- Will 페이로드는 CONNECT 때 만들어 두므로 `msg_id`·`sent_at_ms`가 실제 끊긴 시점과 다르다. 받는 쪽은 Will의 시각을 쓰지 않는다.
- 진행자 Pi가 통째로 꺼지면 브로커도 꺼져 진행자의 Will은 나가지 않는다. 진행자 **앱만** 죽으면 브로커가 진행자의 Will을 발행한다(F-12-R11).

**IF-M03 `floor_state`** (retained, **진행자만 보냄**)

| 필드 | 타입 | 뜻 |
|---|---|---|
| `epoch` | string | 진행자 앱이 시작할 때마다 새로 만드는 8자 16진 값 |
| `seq` | int | 같은 `epoch` 안에서 보낼 때마다 1씩 늘어난다 |
| `session_id` | string \| null | 세션이 없으면 `null`. 세션을 시작할 때 진행자가 만든다(`s-{epoch}-{n}`) |
| `speaker` | string \| null | 현재 발언자 단말 번호. 없으면 `null`. 진행자가 말하면 진행자 단말 번호 |
| `turn` | int | **발언 번호.** 진행자가 발언권을 줄 때(승인, 진행자 발언 시작)마다 1씩 늘린다. 발화 메시지가 이 값을 쓴다. 발언자가 없을 때의 값은 정의 없음 ⚠️(D-07 보강) |
| `queue` | string[] | 대기열. 진행자 단말에 도착한 순서. 참여자 화면에는 순번을 보이지 않는다(S-06) |
| `change` | object | 이번에 무엇이 바뀌었나. 화면 표시와 재생 큐 판단에 쓴다 |
| `change.kind` | string | 아래 표 |
| `change.device` | string \| null | 바뀐 대상 단말 번호. `session_start`·`session_end`·`resync`일 때 값은 정의 없음 ⚠️(D-07 보강) |
| `change.reason` | string \| null | 반납·회수·대기열 제거 사유. 없으면 `null` |

```json
{"v":1,"type":"floor_state","msg_id":"…","sender":"ssafy-01","sent_at_ms":1760510000000,
 "epoch":"7f3a9c21","seq":42,
 "session_id":"s-7f3a9c21-1","speaker":"ssafy-02","turn":7,"queue":["ssafy-03"],
 "change":{"kind":"grant","device":"ssafy-02","reason":null}}
```

- 보낼 때: floor-control 처리표에서 "보냄"이 있는 모든 줄(F-07 처리표의 ✅).
- 진행자 앱이 시작하면 브로커에 남은 지난 `floor_state`를 덮어쓰도록 새 `epoch`, `session_id: null`로 한 번 보낸다(앱 재시작 = 새 세션 ⚠️, 진행자 교체와 같게 ADR-0005).

**IF-M02 세션 시작·종료** (`floor_state`의 변화)

| `change.kind` | `session_id` | `speaker` | `queue` | 비고 |
|---|---|---|---|---|
| `session_start` | 새 값 `s-{epoch}-{n}` | `null` | `[]` | 참여자 단말: 세션 대기 → 대기 |
| `session_end` | `null` | `null` | `[]` | 발언 중이던 단말이 있으면 회수(사유 세션 종료, F-07-R16). 회수와 세션 종료를 `floor_state` 두 개로 보낼지 하나로 보낼지 정의 없음 ⚠️(D-07 보강) |

**IF-M04 `floor_request` / IF-M05 `floor_cancel` / IF-M06 `floor_release`** (`floor/cmd`, 참여자만 보냄, retained 아님)

| 메시지 | 추가 필드 | 타입 | 뜻 |
|---|---|---|---|
| `floor_request` | 없음 | — | 대기열에 넣어 달라 |
| `floor_cancel` | 없음 | — | 요청 취소. 승인 뒤에 도착하면 진행자가 본인 반납으로 처리(처리표 #5) |
| `floor_release` | `turn` | int | 반납하는 발언 번호. 지금 발언 번호와 다르면 진행자는 늦게 온 반납으로 보고 상태만 다시 알린다(처리표 #13) |
| | `reason` | string | `self`(본인 반납) / `timeout`(시간 초과) |

```json
{"v":1,"type":"floor_request","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000}
{"v":1,"type":"floor_release","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,"turn":7,"reason":"timeout"}
```

- 진행자는 같은 명령을 두 번 받아도 결과가 같게 처리한다(처리표 #2a·#4·#13). 그래서 명령에는 따로 중복 제거를 두지 않는다.
- 세션이 없을 때 온 명령은 무시한다(처리표 #1).

**IF-M07 `utterance` (발화 원문)** (retained 아님)

| 필드 | 타입 | 뜻 |
|---|---|---|
| `session_id` | string | 보낼 때의 세션 |
| `turn` | int | 보낼 때 받은 `floor_state.turn`(발언 번호) |
| `index` | int | 발언 안 발화 번호. 1부터 |
| `lang` | string | 원문 언어(발신 단말 설정 언어) |
| `text` | string | 원문. 최대 500자 ⚠️(③과 확인). 빈 문자열이나 할루시네이션 필터에 걸린 것은 보내지 않는다(F-01) |

```json
{"v":1,"type":"utterance","msg_id":"…","sender":"ssafy-02","sent_at_ms":1760510000000,
 "session_id":"s-7f3a9c21-1","turn":7,"index":2,"lang":"en","text":"Where is the exit?"}
```

- F-04-R3의 필드와 대응: 프로토콜 버전 `v`, 메시지 ID `msg_id`, 세션 ID `session_id`, 발신 단말 번호 `sender`, 원문 언어 `lang`, 원문 `text`, 발언 번호 `turn`, 발화 번호 `index`, 보낸 시각 `sent_at_ms`.
- 오디오는 절대 싣지 않는다(F-04-R2). 발신 단말은 `speaker`가 자기일 때만 보낸다(F-04-R4). 회수된 뒤 늦게 끝난 ASR 결과는 보내지 않는다(본인 반납 직전 발화는 D-32).

#### 5.1.4 `change.kind`와 `reason`

| `kind` | 언제 | `reason` 값 (GLOSSARY 사유 이름) | floor-control 처리표 |
|---|---|---|---|
| `session_start` | 세션 시작 | — | 세션 시작 |
| `session_end` | 세션 종료 | — | #15 |
| `request` | 대기열에 넣음 | — | #2 |
| `cancel` | 대기열에서 뺌(요청 취소) | — | #3 |
| `grant` | 승인, 또는 진행자 발언 시작 | — | #6, #12a |
| `release` | 반납 | `self`(본인 반납) / `timeout`(시간 초과) | #5(취소·승인 엇갈림 → `self`), #8, #12b |
| `revoke` | 회수 | `moderator`(진행자 회수) / `barge_in`(진행자 끼어들기 ⚠️ ADR-0002 proposed) / `disconnect`(연결 끊김) / `session_end`(세션 종료) | #11, #12, #9, #15 |
| `dequeue` | 대기열에 있던 단말이 끊겨서 뺌 | `disconnect` | #10 |
| `resync` | 상태는 그대로, 다시 알리기만 함 | — | #2a(중복 요청), #4(늦은 취소), #13(늦은 반납), #14(재접속) |

반납 사유 2개, 회수 사유 4개는 F-07-R17과 같다. 끼어들기(#12)는 `floor_state` 하나에 `change` = `revoke`/`barge_in`(대상 X), `speaker` = 진행자 단말 번호, `turn` + 1을 함께 싣는다(수신 규칙 4·5가 이 조합으로 동작한다) ⚠️.

#### 5.1.5 `floor_state` 수신 규칙 (모든 단말)

| # | 규칙 | 근거 |
|---|---|---|
| 1 | `epoch`가 내가 아는 값과 다르면 받아들이고, 기억한 `seq`를 버린다 | 진행자 앱 재시작·진행자 교체 |
| 2 | `epoch`가 같고 `seq` ≤ 내가 아는 최신 `seq`면 무시한다 | 중복·재전송, F-07-R14 |
| 3 | 그 밖에는 로컬 발언권 상태를 이 값으로 **덮어쓴다** | floor-control §3 |
| 4 | `speaker`가 나면 마이크를 열고, 아니면 즉시 닫는다. 내가 보낸 반납·취소가 아직 반영되지 않은 상태가 늦게 오면 → D-88 | F-07-R5 |
| 5 | `change.kind` = `revoke`이고 `reason` = `barge_in`이면 `change.device`의 재생 대기 발화를 버린다(IF-C09 중단 지시) | F-07-R13 |
| 6 | 진행자 단말도 자기 `floor_state`를 받는다. 발행할 때 자기가 아는 `seq`를 먼저 올려 두므로 규칙 2로 무시된다. 진행자 단말의 마이크·LED·중단 지시는 상태 머신 결과로 바로 낸다 ⚠️ | 같은 일을 두 번 하지 않기 |
| 7 | 참여자는 가장 최근에 받은 `floor_state`의 `sender`를 진행자 단말 번호로 기억한다(진행자 교체 때 새 `epoch`와 함께 바뀐다). 그 단말의 `device_presence`가 `offline`이면 연결 끊김으로 간다 ⚠️ | F-12-R6·R11 |

#### 5.1.6 `utterance` 수신 검증 7단계 (백엔드 A-9)

발화 원문을 받으면 아래 순서로 거른다. 통과한 것만 재생 지시(IF-C08)로 백엔드 B에 넘긴다.

| # | 검사 | 실패하면 | 근거 |
|---|---|---|---|
| 1 | 스키마가 맞는가 | 버리고 로그 | 5.1.3 |
| 2 | `session_id`가 지금 세션인가 | 버림 | F-04-R9 |
| 3 | (`session_id`, `turn`, `sender`, `index`)를 이미 받았는가 | 버림(QoS 1 중복) | F-04-R5 |
| 4 | `sender`가 그 `turn`의 발언자였나 | 버리고 로그 | D-08 |
| 5 | 그 `turn`이 끼어들기(`barge_in`)로 끝났나 | 재생하지 않음. 화면 원문은 남긴다 | F-07-R13 |
| 6 | `sender`가 나인가 | 재생하지 않음. No Local이라 보통 오지 않는다. 자기 발화를 화면에 보일 때(D-10)는 A가 보낸 원문으로 화면 표시 지시(IF-C13)를 낸다 ⚠️ | F-05-R1 |
| 7 | `lang`이 내 언어와 다른가 | 다르면 "번역 필요", 같으면 "번역 없이 재생". 다르면서 설정 언어 목록(§6.1 공통 설정)에도 없으면 재생하지 않고 화면 표시 지시(IF-C13, 사유 "언어 목록 밖") ⚠️ | F-02, F-04-R7 |

- 4·5를 하려면 단말마다 최근 발언 몇 개의 (발언 번호 → 발언자, 끝난 이유)를 기억한다. `floor_state`의 `grant`·`release`·`revoke`로 채운다.
- 3의 기억은 세션이 바뀌면 비운다.
- 발화와 `floor_state`는 토픽도 발행자도 달라 도착 순서가 보장되지 않는다(MQTT 5.0 §4.6). 발화가 그 발언의 `grant`보다 먼저 오면 잠깐(예: 1초) 들고 기다릴지, 4를 건너뛸지는 실측 뒤에 정한다 ⚠️ D-08.
- 같은 발언 안에서 `index`가 건너뛰면(2 다음 4) 기다리지 않고 4를 처리한다 ⚠️ D-08.
- 5와 6에서 "재생하지 않지만 화면에는 남기는" 원문을 백엔드 B에 넘기는 계약 줄이 없다 → §5.5 추가 후보.

#### 5.1.7 끊김 감지와 재접속 값

| 항목 | 값 | 비고 |
|---|---|---|
| Keep Alive | **6초** ⚠️ | 브로커는 1.5배(9초) 동안 아무것도 못 받으면 끊는다. 끊긴 순간부터 감지까지 3~9초 [계산] |
| Will Delay | **3초** ⚠️ | 3초 안에 돌아오면 `offline`이 나가지 않는다(헛경보 방지). 감지까지 합치면 약 6~12초 [계산] |
| Session Expiry | **60초** ⚠️ | Will Delay 이상이어야 Will Delay가 의미 있다. 60초 안에 돌아오면 구독과 그사이 QoS 1 메시지가 브로커에 남아 있다 |
| Clean Start | **0** ⚠️ | 위 세션을 이어 쓰기 위해 |
| 재접속 간격 | 1초부터 두 배씩, 최대 8초 ⚠️ | paho `reconnect_delay_set(1, 8)`. 첫 연결 실패도 재시도(진행자 무선망이 늦게 뜰 수 있음) |
| 브로커 `max_keepalive` | 10 | 클라이언트 Keep Alive 상한(MQTT 5 클라이언트만) |

- 멘토 기준 "10초 이상, 재시도 3회"를 Keep Alive와 Will Delay로 맞춘 값이다. Keep Alive에는 재시도 횟수 개념이 없어 "3회"와 정확히 대응하지 않는다. 6~12초가 "10초 이상"을 만족하는지는 멘토 답이 없다(#2) ⚠️ → F-12 카드의 표와 D-17. 실측(T-NET-03)에서 감지 시간이 들쭉날쭉하면 앱 하트비트(3초마다, 3회 연속 못 받으면 끊김)로 바꾼다.
- 진행자 단말: 참여자의 `offline`을 받으면 발언 중이면 회수(`revoke`/`disconnect`), 대기열이면 제거(`dequeue`)하고 알린다(처리표 #9·#10, F-12-R1·R5).
- 참여자 단말: 브로커 연결이 끊기면(paho `on_disconnect`) 또는 진행자 단말의 `offline`을 받으면 즉시 마이크를 닫고 "연결 끊김"으로 간다. 재접속하면 retained `floor_state`로 덮어쓴다(처리표 #14, F-12-R6·R10).
- 참여자가 브로커 끊김을 알아채기까지 걸리는 시간은 확인하지 않았다 ❓ → 신규 T-NET-08.
- 재접속 직후 브로커가 그사이 쌓인 발화를 한꺼번에 보낼 수 있다(Session Expiry 60초). 음성으로 재생할지 화면에만 보일지는 D-09(#2에서 답 없음 ⚠️). 팀 안: 화면에만("놓친 발화 N건"), 음성은 지금 발화만.

#### 5.1.8 브로커 설정 (인프라에 넘기는 값)

```conf
# /etc/mosquitto/conf.d/e111.conf  (모든 이미지에 넣고, 진행자 역할일 때만 mosquitto를 켠다 — ADR-0005, §7.2)
listener 1883 0.0.0.0
allow_anonymous true
persistence false
max_keepalive 10
```

- 로그: `log_dest syslog`(journald로 모음)와 `connection_messages true`로 접속·끊김을 남긴다 ⚠️. 메시지 내용은 브로커 로그에 남지 않으므로 단말 간 트래픽 확인(F-04-AC3, T-NET-07)은 `mosquitto_sub -v -t 'e111/#'`로 한다.

| 줄 | 이유 |
|---|---|
| `listener 1883 0.0.0.0` | mosquitto 2.x는 listener가 없으면 localhost만 받는다(다른 Pi에서 안 붙는 1순위 원인). 특정 IP에 묶으면 무선망보다 먼저 뜰 때 실패한다 |
| `allow_anonymous true` | listener를 두면 기본이 false가 된다. 인터넷 없는 닫힌 무선망(WPA2)이라 인증은 v1에서 생략 ⚠️ |
| `persistence false` | 진행자 앱이 시작할 때 `floor_state`를 새로 보내므로 브로커가 디스크에 남길 필요가 없다 |
| `max_keepalive 10` | 클라이언트가 Keep Alive를 길게 잡아도 10초 안으로 강제(MQTT 5 클라이언트만) |

- 그 밖의 값은 mosquitto 기본값을 쓴다: `max_inflight_messages` 20, `max_queued_messages` 1000, `sys_interval` 10 [조사 mqtt-deep-dive §10]. 10대 규모에서 바꿀 근거는 아직 없다(N-03 실측으로 확인).
- mosquitto 버전은 아직 설치 전이라 버전 고정표에 없다(§7.3).

#### 5.1.9 IF-M00 전송 계층 추상화

| 항목 | 내용 | 근거 |
|---|---|---|
| 목적 | 링크(MQTT/Wi-Fi)를 LoRa 등으로 바꿀 때 발언권·발화 코드를 고치지 않게 한다. 네트워크 없이 단위 시험도 한다 | [명세 p.3] "통신 계층이 MQTT로 추상화되어 링크 교체만으로 LoRa 등 광역 통신 확장 가능", O-05, A-04 |
| 경계 | **토픽 문자열·paho 호출은 MQTT 클라이언트 모듈 안에서만** 쓴다. 나머지 코드는 "발화를 보내라", "발언권 상태가 왔다" 같은 이벤트만 안다 | mqtt-protocol §8, backend-split A-7 |
| 채널(스케치) | `UTTERANCE`, `FLOOR_CMD`(참여자 → 진행자), `FLOOR_STATE`(진행자 → 모두), `PRESENCE` ⚠️ `device_info`를 어느 채널에 둘지 없음 | [조사] transport-abstraction-lora §1.1 (확정안 아님) |
| 보내기 의도 | `reliable`(MQTT QoS 1 / LoRa ack+재전송), `retain_as_state`(MQTT retained / LoRa 주기적 재방송) | 같은 문서 |
| 링크 상태 | `LinkInfo(connected, rssi_dbm, mtu)`, `on_link_change` 콜백 — F-12의 끊김·RSSI 표시가 여기서 나온다. `mtu`로 긴 발화를 나누거나 거부한다 | 같은 문서 |
| 구현체 | `MqttTransport`(지금), `LoopbackTransport`(테스트, 네트워크 없이 처리표·경쟁 조건 단위 시험), `LoRaTransport`(O-05, 설계만) | 같은 문서 |
| 끊김 감지 | Will은 MQTT 전용이다. LoRa로 가면 `on_link_change` + 앱 하트비트로 일반화한다 | 같은 문서 |

- 인터페이스를 언제 확정할지 정하지 않았다(transport-abstraction-lora 질문 1) ⚠️. v1 요구는 "토픽 문자열이 MQTT 모듈 밖에 없다"를 지키는 것까지다(코드 검사로 확인).

#### 5.1.10 미정

D-06 진행자 화면 조작 경로 · D-07 발언권 메시지 설계(+ 보강: 발언자 없을 때 `turn`, `change.device`, 세션 종료 시 회수 알림 방식) · D-08 순서·중복·발언권 검증 · D-09 재접속 단말의 놓친 발화 · D-11 단말 번호 형식 · D-16 무선망 방식(브로커 주소) · D-17 · 발화 `text` 최대 길이(③ 확인) · paho 2.x가 Python 3.13에서 동작하는가(N-08-R7)

### 5.2 화면 앱 ↔ 백엔드 (IF-W01 ~ IF-W08)

> **이 절은 초안이다. 정본은 `04-architecture/ws-events.md`**(정의 ⑥ 이정범, 사용 ⑤ 이승현, 아직 없음)다. ws-events.md가 생기면 이 절은 요구(무엇이 오가야 하나)만 남기고 이름·필드는 그 문서를 가리킨다. IF-W 번호는 그대로 쓴다.
> 이 절은 **같은 단말 안**의 주고받기다. 단말 사이(MQTT)는 §5.1, 백엔드 A ↔ B는 IF-C01~C13이다. 화면 앱은 백엔드 B(B-7 HTTP, B-8 WS, B-9 설정)와만 이야기한다.

#### 5.2.1 연결 방식 (IF-W01)

| 항목 | 요구 | 근거 |
|---|---|---|
| 전송 | HTTP + WebSocket, 같은 단말 `localhost` | C-12 "Backend: Python (HTTP + WebSocket…)" [명세 p.2] |
| 바인딩 | `127.0.0.1`만. 무선망 쪽으로 열지 않는다 | [조사 WS §2] |
| 포트 | 하나(예 8000 ⚠️). 페이지와 WS가 같은 origin이라 CORS가 필요 없다 | [조사 UI §3] |
| 페이지 서빙 | 백엔드가 `dist/`를 정적 서빙, 모르는 경로는 `index.html` | B-7, [조사 UI §3] |
| 생존 확인 | `GET /healthz` → 200. kiosk.sh가 이것을 기다린 뒤 Chromium을 띄운다 | [조사 SD §4.2] |
| 이벤트 | `GET /ws` (WebSocket). 백엔드 → 화면 이벤트, 화면 → 백엔드 명령 | B-8 |
| 설정·내보내기 | HTTP JSON (`/api/…`) ⚠️ | B-9 |
| 직렬화 | JSON 한 메시지 = 한 객체, 필드 `type` 필수 | `protocol.ts`와 같음 |
| 용어 | 값은 MQTT·SRS와 같게: 역할 `moderator`/`participant`, 언어 `ko`/`en`(소문자), 단말 번호 문자열(D-11) | mqtt-protocol §4.2 |

- **명령 경로** ⚠️ D-23: 추천은 "발언권·세션 명령은 WS(`protocol.ts`가 이미 이렇게 함), 설정 저장·로그 내보내기는 HTTP". 명령에는 `cmd_id`를 붙이고 백엔드는 거부할 때만 같은 `cmd_id`로 답한다(IF-W07). 대안: 명령도 전부 HTTP POST(요청-응답 짝 맞추기가 쉬움 [조사 WS §1]).
- **화면 앱 ↔ 백엔드 층에는 낙관적 표시가 없다.** 화면 앱은 명령을 보내고, 표시는 백엔드 이벤트로만 바꾼다(F-11-R12).

#### 5.2.2 처음 접속 때 전체 상태 (IF-W02 `snapshot`)

WS가 열리면(처음, 재연결, 새로고침) 백엔드는 **다른 이벤트보다 먼저** 전체 상태 하나를 보낸다. 화면 앱은 받으면 자기 상태를 통째로 바꾼다. 끊긴 동안의 이벤트를 따로 다시 보내지 않는다 [조사 WS §4].

| 묶음 | 내용 | 누가 채우나 | 요구사항 |
|---|---|---|---|
| `device` | 단말 번호, 역할(없으면 설정 전), 언어, 언어 목록(코드·표시 이름, §6.1 공통 설정), 앱 버전 | B(설정) | F-10 |
| `setup` | 설정 단계(설정 전 / 진행 중 / 완료 / 오류), 진행 단계 이름, 모델 준비 상태, (참여자) 진행자 단말 감지 여부, 오류 사유 | B | F-10-R2·R4·R6·R7 |
| `floor` | 세션 ID(없으면 `null`), 세션 경과 초, 현재 발언자 {단말 번호, 진행자인지, 언어}, 발언 번호, **내 상태**(세션 대기·대기·요청 중·발언 중·연결 끊김), 마지막 변경 {종류, 사유, 단말 번호} | A(IF-C10) | F-07, F-08 표, F-11-R1·R4·R5 |
| `queue` (진행자만) | 대기열 [{단말 번호, 언어, 연결 상태, 대기 초}] 도착 순 | A | F-09-R1 |
| `devices` (진행자만) | 단말 목록 [{단말 번호, 역할, 언어, online/offline, 앱 버전}] | A | F-09-R9 |
| `warnings` | 활성 경고 [{종류, 단말 번호, 시각}]: 단말 번호 중복, 진행자 둘, 이탈, 설정 오류, GPIO 실패, 저전압 이력, 진행자 재시작으로 세션 종료, 모델·워커 오류, 오디오 장치 없음, 용어집 오류·버전 불일치, 세션 로그 쓰기 실패 ⚠️ (다른 단말의 오류를 진행자에게 알리는 경로 → D-84) | A·B | F-09-R7·R10, F-08-R12 |
| `speaking` (발언 중일 때) | 무음 경과 초, 한도 10초, 내 원문(D-10) | B·A (D-30) | F-11-R6·R7 |
| `captions` | 최근 발화 N개 ⚠️ [{발화 키(세션·발언 번호·발신 단말·발화 번호), 발신 단말 번호, 진행자인지, 원문 언어, 원문, 번역 상태(필요 없음/중/완료/실패), 번역문, 재생 상태(대기/재생 중/끝/버림-적체/버림-끼어들기/버림-실패/안 함-자기 발화/안 함-언어 목록 밖), 놓친 발화인지}] | B(재생)·A(판정) | F-11-R2·R3·R7~R9 |
| `missed` | 놓친 발화 수(D-09) | A | F-11-R9 |
| `link` | 진행자 단말(브로커) 연결 상태(연결/끊김/재연결 중), 재연결 시도 횟수, 마지막 수신 후 초, 신호 등급(좋음/약함, F-12 ⚠️) | A | F-11-R10 |
| `health` (선택) | `get_throttled` 값, 온도 | B | N-07, [조사 PW §6] |

#### 5.2.3 백엔드 → 화면 이벤트 (IF-W03)

모든 이벤트는 snapshot의 한 묶음을 **통째로 바꾸거나**(상태형) 목록에 **하나를 더하거나 고친다**(자막). 이름은 예시 ⚠️.

| 이벤트 (예시 이름) | 언제 | 내용 | snapshot 묶음 |
|---|---|---|---|
| `snapshot` | WS 열림 직후 | 5.2.2 전체 | 전체 |
| `device` | 설정 저장 뒤 | `device` 묶음 | device |
| `setup` | 설정 단계가 바뀔 때 | `setup` 묶음 | setup |
| `floor` | 발언권 상태가 바뀔 때(진행자 단말 `floor_state` 반영, 로컬 낙관적 변경 포함) | `floor` (+ 진행자면 `queue`) | floor, queue |
| `devices` | `device_info`·`device_presence`가 바뀔 때 (진행자) | `devices` 묶음 | devices |
| `warning` | 경고가 생기거나 풀릴 때 | {종류, 단말 번호, 켜짐/꺼짐} | warnings |
| `speaking` | 발언 중 1초마다 ⚠️ 또는 무음 경과가 바뀔 때 | 무음 경과 초, 내 원문 | speaking |
| `caption` | 발화 원문 수신(번역 전), 번역문 조각·완료, 재생 상태 변경 | 발화 키 + 바뀐 필드 | captions |
| `link` | 진행자 단말 연결 상태·신호 등급이 바뀔 때 | `link` 묶음 | link |
| `health` | 10초마다 ⚠️ | `health` 묶음 | health |

- 자막 이벤트는 100~200ms 단위로 묶어 보내도 된다 [조사 UI §6].
- MQTT 메시지를 그대로 넘기지 않는다. 화면에 필요한 값만 담는다(backend-split §5, [조사 WS §3]).
- 언어를 고르기 전(첫 부팅) 화면 문구는 한국어·영어를 함께 보인다 ⚠️. 화면 문구 번역은 화면 앱의 i18n 파일(시안 `src/i18n/strings.ts`)에 두고, 언어 선택지의 표시 이름은 `device.언어 목록`에서 받는다.

#### 5.2.4 화면 → 백엔드 명령 (IF-W04)

| 명령 (예시 이름) | 내용 | 누가 | 백엔드에서 | 거부 사유 (IF-W07) |
|---|---|---|---|---|
| `floor.grant` | 대상 단말 번호 | 진행자 화면 | A의 진행자 이벤트 큐(처리표 #6·#7·#7a) | `not_moderator`, `no_session`, `speaker_busy`, `device_disconnected`, `not_in_queue` |
| `floor.revoke` | (대상 없음: 현재 발언자) | 진행자 화면 | 처리표 #11·#11a | `not_moderator`, `no_speaker`, `moderator_speaking` |
| `floor.moderator_toggle` ⚠️ D-87 | — | 진행자 화면 | 진행자 버튼과 같은 이벤트(처리표 #12·#12a·#12b) | `not_moderator`, `no_session` |
| `session.start` | — | 진행자 화면 | 세션 시작(IF-M02) | `not_moderator`, `session_active` |
| `session.end` | — | 진행자 화면(확인 뒤) | 처리표 #15 | `not_moderator`, `no_session` |
| `floor.request` / `floor.cancel` / `floor.release` | — | 참여자 화면 | 버튼과 같은 `Event`(IF-C01). **D-61이 "받음"일 때만** | `no_session`, `disconnected` |
| `warning.ack` | 경고 종류·단말 번호 | 진행자 화면 | 이탈 경고만 "확인함"으로 내린다 ⚠️. 중복·진행자 둘·설정 오류는 원인이 사라질 때까지 남는다. 확인 여부는 snapshot `warnings`에 싣고, 같은 단말이 다시 이탈하면 새 경고로 띄운다 | `not_moderator` |
| `setup.submit` ⚠️ | 역할, 언어 | 설정 화면 | 설정 저장 + 역할 적용 (HTTP로 하면 IF-W05) | `invalid`, `moderator_exists`(F-10-R8), `duplicate_device_id`(F-10-R5) |
| `setup.retry` ⚠️ | — | 설정 화면(실패 단계) | 실패한 단계(무선망·브로커·연결)부터 다시 | `not_failed` |

역할·언어를 실행 중에 바꾸는 명령은 두지 않는다. v1은 재부팅으로 바꾼다(D-86 추천) ⚠️.

- 명령은 진행자 단말에서 MQTT를 거치지 않고 A의 이벤트 큐로 바로 들어간다(D-06 추천, IF-C02).
- 백엔드는 화면 앱의 버튼 비활성과 상관없이 **모든 명령을 다시 검사**한다(F-09-R4).
- 진행자 버튼(GPIO)은 이 경로를 쓰지 않는다(F-08-R6).

#### 5.2.5 설정 API (IF-W05, HTTP) ⚠️

| 메서드·경로 (예시) | 하는 일 | 요구사항 |
|---|---|---|
| `GET /api/config` | 단말 번호, 역할, 언어, 언어 목록, 기억된 값 | F-10-R2·R3 |
| `PUT /api/config` {역할, 언어} | 검증 → 단말 설정 파일에 원자적으로 저장 → 역할 적용 시작. 진행 상황은 WS `setup` 이벤트로 | F-10-R6·R7·R9 |
| (선택) `GET /api/logs/{세션 ID}` | 세션 로그 내보내기(O-02, D-26) | §6.3 |

단말 번호는 이 API로 바꾸지 않는다(F-10-R2 ⚠️).

#### 5.2.6 재연결·생존 확인 (IF-W06)

| 항목 | 요구 | 근거 |
|---|---|---|
| 자동 재연결 | 화면 앱이 직접 한다(WebSocket에는 자동 재연결이 없다). 간격 0.5초부터 두 배, **최대 2초** ⚠️ | [조사 WS §4] 최대 5초 vs [조사 UI §4] 최대 2~3초 → localhost라 짧게 |
| 끊긴 동안 표시 | 끊긴 지 1초 ⚠️ 뒤부터 "연결 중…" 덮개. 마지막 화면은 흐리게 남긴다 | F-11-R10 ① |
| 재연결 직후 | 백엔드가 snapshot을 먼저 보내고, 화면 앱은 그것으로 다시 그린다 | 5.2.2 |
| 생존 확인 | WS ping/pong(RFC 6455 §5.5.2~3) 또는 앱 heartbeat. 간격 ⚠️ | [조사 WS §4] |
| 백엔드 재시작 | 참여자: snapshot으로 복원(발언권은 진행자 단말 `floor_state` retained로 다시 받음). 진행자: 진행자 앱 재시작 = 새 세션 ⚠️ → 세션 없음 + 경고 | mqtt-protocol §4.4 |
| Chromium 재시작 | kiosk.sh가 다시 띄우고 snapshot으로 복원 | F-11-R16 |

#### 5.2.7 오류·거부 (IF-W07)

- 명령이 거부되면 백엔드는 `{type: "command.rejected", cmd_id, reason, device?}`(예시 ⚠️)를 그 화면 앱에만 보낸다. 상태는 바꾸지 않는다.
- 사유 코드(예시): `not_moderator` 진행자 단말이 아님 / `no_session` 세션 없음 / `session_active` 이미 세션 중 / `speaker_busy` 누군가 발언 중(F-07-R8) / `device_disconnected` 대상 연결 끊김(처리표 #7) / `not_in_queue` 대상이 대기열에 없음 / `no_speaker` 발언자 없음 / `moderator_speaking` 진행자 본인 발언 중(처리표 #11a) / `invalid` 형식 오류 / `moderator_exists` 같은 SSID가 이미 있음 / `duplicate_device_id` 같은 단말 번호 접속 중.
- 화면 앱은 사유를 사람이 읽는 문구로 바꿔 잠정 3초 ⚠️ 이상 보인다(F-09-R5).
- 백엔드는 모르는 명령·필드를 버리고 로그를 남긴다.

#### 5.2.8 (선택) 로그 내보내기 (IF-W08)

O-02. 진행자 화면에서 세션 로그를 내보내는 명령. 방법은 D-26(USB 메모리 복사 ⚠️ / HTTP 다운로드). M4 이후.

#### 5.2.9 현재 `protocol.ts`(브랜치 -15, 10/19)

파일 머리 주석: "DRAFT — BE WS 인터페이스 계약은 아직 미확정 … 계약이 확정되면 이 파일을 그 기준으로 교체한다." 목업(`mock/scenarios.ts`)과 DEV 패널만 이 타입을 쓰고, 실제 WS 연결은 없다.

| 타입 | 현재 내용 |
|---|---|
| `Lang` | `"KO" \| "EN"` |
| `Role` | `"host" \| "participant"` |
| `DeviceInfo` | `channel`, `role`, `lang`, `peopleCount`, `batteryPct` |
| `ParticipantFloorStatus` | `"idle" \| "requesting" \| "speaking"` |
| `ParticipantFloorState` | `status`, `silenceSec?`(주석: "10초 도달 시 자동 회수(멘토링 확정)"), `recognizedText?`, `translationPreview?` |
| `IncomingUtterance` | `from`, `fromRole`, `lang`, `originalText`, `translatedText?`(내 언어와 같으면 없음) |
| `QueueEntry` | `participantId`, `label`(예 "참여자 3"), `lang`, `waitingSec` |
| `HostFloorState` | `currentSpeaker: (QueueEntry & {silenceSec}) \| null`, `queue`, `sessionElapsedSec` |
| `ConnectionStatus` | `"ok" \| "weak" \| "reconnecting"` + `reconnectAttempts`, `lastSeenSecAgo` |
| `ServerEvent` (백엔드 → 화면) | `device.info`, `utterance`, `floor.state.participant`, `floor.state.host`, `connection.status` |
| `ClientCommand` (화면 → 백엔드) | `session.join {role, lang}`, `floor.request`, `floor.cancel`, `floor.release`, `floor.approve {participantId}`, `floor.revoke` |

#### 5.2.10 `protocol.ts` ↔ SRS·mqtt-protocol 차이

| `protocol.ts` | SRS·mqtt-protocol | 정리 |
|---|---|---|
| `Role "host"`, 화면 문구 "Host/Guest" | 진행자 / 참여자, MQTT `moderator` / `participant` | 값은 `moderator`/`participant`로 맞춘다. 영어 화면 문구는 D-65에서 정한다(Host는 한국어 문서·코드에서 쓰지 않는다, GLOSSARY) |
| `Lang "KO"/"EN"` | `ko`/`en` 소문자, 목록은 설정값(F-02-R6) | 소문자로. 문자열 유니언 대신 설정값 목록 |
| `DeviceInfo.channel` ("CH-01") | 대응 개념 없음. "채널"은 GLOSSARY에서 세션 뜻으로 쓰지 않는 말 | 빼거나 진행자 단말 번호·세션 ID로 바꾼다 |
| `peopleCount` | 단말 목록 online 수 (진행자 포함 여부 ⚠️) | `devices`에서 센다 |
| `batteryPct` | 잔량을 읽을 수단 없음(배터리·부스트 모듈 미확보, 빈 곳) | 뺀다 ⚠️ |
| `ParticipantFloorStatus` 3개 | 참여자 5상태: 세션 대기·대기·요청 중·발언 중·연결 끊김 (F-07) | `idle`을 세션 대기와 대기로 나누고 연결 끊김을 상태에 넣는다 |
| 참여자용 `floor.state.participant`와 진행자용 `floor.state.host`가 따로 | 진행자 단말의 `floor_state` 하나(세션·발언자·대기열·`change`) | 화면용 `floor` 하나 + 진행자면 `queue`·`devices` (5.2.2) |
| `silenceSec` 주석 "10초 도달 시 **자동 회수**" | 시간 초과는 **반납**의 한 종류(GLOSSARY, ADR-0003) | 주석·문구를 "반납(시간 초과)"으로 |
| `recognizedText` | 자기 발화 원문(D-10) | 유지(이름은 ws-events.md) |
| `translationPreview` | 없음. 발신 단말은 번역하지 않는다(F-04-R7) | 빼는 것을 추천 ⚠️ D-66 |
| `IncomingUtterance.from` ("host-1") | 발신 단말 번호(`ssafy-NN`) | 단말 번호로 |
| `IncomingUtterance`에 발화 키 없음 | 중복 제거 키 (세션, 발언 번호, 발신 단말, 발화 번호) (mqtt-protocol §6) | 키를 넣는다(README도 같은 지적) |
| `IncomingUtterance`에 재생·번역 상태 없음 | 원문 먼저, 번역문 나중, 재생 안 됨 표시(F-11-R3·R8) | `caption` 이벤트로 상태를 고친다 |
| `QueueEntry.participantId` / `label` "참여자 3" | 단말 번호로 표시, 이름 없음(scenarios 결정) | `label` 빼고 단말 번호만 |
| `QueueEntry`에 연결 상태 없음 | 승인 판단에 연결 상태 필요(처리표 #7) | 넣는다 |
| `currentSpeaker`가 `QueueEntry`(참여자) | 발언자는 진행자일 수 있다(처리표 #12·#12a) | `{단말 번호, 진행자인지, 언어}` |
| 세션 없음 상태·세션 ID 없음, `session.start`/`session.end` 명령 없음 | 산출물 "세션 관리" [명세 p.3], F-09-R8 | 추가 |
| 단말 목록·경고 없음 | F-09-R7·R9·R10 | `devices`, `warnings` 추가 |
| `connection.status` 하나("reconnecting" = 통신 범위 이탈 화면) | 연결 문제 3종 구분(F-11-R10) | 화면 ↔ 백엔드는 화면 앱이 스스로, 진행자 단말 연결·신호는 `link` |
| `session.join {role, lang}` | 설정 저장(IF-W05), 단말 번호는 설정 파일 | `setup.submit` 또는 `PUT /api/config` |
| `floor.approve {participantId}` | 승인(GLOSSARY "승인", MQTT `change.kind = grant`) | `floor.grant {device}` ⚠️ |
| `snapshot` 없음 | 처음 접속·재연결 때 전체 상태(5.2.2) | 추가 |
| 거부 응답 없음 | IF-W07 | 추가 |
| 화면 문구 "PTT" | 버튼은 누를 때마다 전환(누르고 있는 방식 아님) | "버튼"으로 |

### 5.3 백엔드 ↔ 모델 래퍼 (IF-A01 `asr.stream()`, IF-A02 `translate()`, IF-A03 `tts.stream()`)

> **상태: 초안 ⚠️.** 정의 담당 권준선(IF-A02)·차서영(IF-A01·A03), 사용 측 이정범(B-3~B-5, B-11) [roadmap 인터페이스 계약 담당]. 로드맵은 W1(M0)에 확정하기로 했으나 아직 문서가 없다. 이 절을 계약 v1 출발점으로 쓰고, 바뀌면 정의 담당이 먼저 고친다.

#### 5.3.1 공통 원칙

| # | 원칙 | 근거 |
|---|---|---|
| 1 | 래퍼는 `ai/` 폴더에 두고 **백엔드 B만** 부른다. 백엔드 A(`control/`)는 래퍼·모델 라이브러리를 import하지 않는다 | backend-split §1·§8, git-jira-convention 라벨 `ai` |
| 2 | 모델마다 **워커 프로세스 1개**. 부팅 때 로드해 상주. B-11이 띄우고, 죽으면 다시 띄운다(자식 프로세스 vs systemd 유닛 → D-68). 프로세스 경계를 넘는 전달 방식(큐·파이프·공유 메모리)과 프록시 코드 담당 → D-80 ⚠️. 이 절의 시그니처는 B 쪽에서 본 모습이다 | [조사] speech-pipeline-latency §4.3, python-backend §6, N-06-R4 |
| 3 | 요청 하나 = 발화 하나. 모든 요청과 이벤트에 발화 키(`utt`, N-02 로그와 같은 값)를 싣는다. 단, ASR은 발언·발화 번호를 A가 나중에 붙이므로 B가 만든 `local_id`를 싣는다(IF-A01, IF-C03) | N-02-R4 |
| 4 | 결과는 **이벤트의 흐름**(스트리밍)으로 돌려준다. 결과 전체를 한 번에 돌려주는 함수는 두지 않는다 | F-02-R5, F-03-R2 |
| 5 | 취소는 요청마다 취소 플래그(`multiprocessing.Event`). 래퍼는 LLM 토큰·조각·오디오 블록마다 확인한다 | [조사] speech-pipeline-latency §4.4 |
| 6 | 시각은 래퍼가 `time.monotonic_ns()`로 재서 이벤트에 싣는다 | N-02 |
| 7 | 언어 코드는 인자로만 받는다. 래퍼 안에 `"ko"`·`"en"`을 쓰지 않는다. 언어 ↔ 모델 이름·표시 이름은 §6.1 설정에서 | F-02-R6 |
| 8 | 예외를 워커 밖으로 던지지 않는다. 실패는 실패 이벤트로 알린다. 워커가 죽은 것은 B-11이 파이프 끊김으로 안다 | — |
| 9 | 모든 래퍼는 같은 시그니처의 **가짜 구현(mock)**을 함께 낸다(고정 지연, 정해진 텍스트). B는 Pi·모델 없이 개발한다 | roadmap 원칙 2 "계약 우선 + mock" |
| 10 | 모든 모델 파일은 로컬 경로에서만 읽는다(실행 중 다운로드 금지) | N-01-R2 |

#### 5.3.2 프로세스 배치

| 워커 | 모델(단말당) | 메모리 [조사] | 로드 | 입력이 오는 곳 | 비고 |
|---|---|---|---|---|---|
| ASR 워커 | **자기 언어 1개**: ko `tiny-ko`(26~27M) 또는 en 스트리밍(D-37) | 수백 MB 이하 예상 ❓ | 부팅 | B의 오디오 어댑터가 캡처한 16kHz 블록(B-2) ⚠️ | 마이크는 B가 쥔다(backend-split B-2). 16kHz float32 = 64KB/s라 프로세스 간 전달 부담 작음 |
| MT 워커 | Gemma 4 E2B 1개 | 피크 1432MB(Pi 5 8GB) ~ 1546MB(16GB) | 부팅 | B의 TTS 재생 큐 | 한 번에 1건. 호출 방식 D-41(① `litert-lm serve` 프로세스 + 워커가 SSE로 받음 ② 워커 안 Python API) |
| TTS 워커 | **자기 언어 1개**: en Kokoro(int8 83MB, Pi 4 피크 506MB) / ko D-13 | 위 | 부팅 + 프리웜 | B의 TTS 재생 큐 | 소리를 내는 쪽은 D-44(추천: PCM을 B가 재생) |

- **모든 단말이 세 워커를 다 띄운다** ⚠️: 어느 단말이든 발언도 하고 듣기도 한다. 조사 문서의 "역할별 로딩"(porting-checklist §5)은 발언권이 바뀔 때마다 로드 비용이 생겨 쓰지 않는다. 메모리 합계는 8GB 안에 들 것으로 보이지만 실측한다(T-ASR-08, T-LAT-05).
- 단말 언어를 바꾸면(F-10) ASR·TTS 워커를 새 언어로 다시 띄운다 ⚠️.

#### 5.3.3 IF-A01 `asr.stream()` — 마이크 소리 → 발화 텍스트

```python
# ai/contract.py (초안 ⚠️ 이름·위치는 ③④·⑥ 합의로 확정)
@dataclass(frozen=True)
class AudioBlock:
    pcm: np.ndarray       # float32 [-1, 1], mono, shape (n,)
    sample_rate: int      # 16000. B-2 오디오 어댑터가 16kHz로 맞춰 넘긴다(잡음 억제를 쓰면 그 단계도 B-2, D-54)
    t_mono_ns: int        # 블록 첫 샘플의 캡처 시각

def open_asr(lang: str, cfg: AsrConfig) -> "Asr": ...      # 부팅 때 1회. 모델 로드(로컬 경로)

class Asr(Protocol):
    def stream(self, audio: Iterator[AudioBlock], *,
               silence_limit_s: float | None = 10.0) -> Iterator["AsrEvent"]: ...
    def stop(self) -> None: ...   # 진행 중 발화를 확정해 Utterance 또는 Dropped를 한 번 내고 stream을 끝낸다
```

- **호출 시점**: 마이크 열기 지시(IF-C07) 때 B가 `stream()`을 시작하고, 닫기 지시 때 오디오 흐름을 닫거나 `stop()`을 부른다.
- `silence_limit_s`는 A가 마이크 열기 지시에 실어 준 무음 한도(D-30 추천안). `None`이면 무음 감지를 하지 않는다(진행자 발언에 시간 초과를 적용하지 않기로 하면 D-03).

| 이벤트 | 필드 | 언제 | B가 하는 일 |
|---|---|---|---|
| `SpeechStarted` | `local_id`, `t_mono_ns` | VAD가 말소리 시작 판정 | 로그 `speech_start` |
| `Utterance` | `local_id`, `text`, `lang`, `t_speech_start_ns`, `t_speech_end_ns`(❓ 못 얻으면 `None`), `t_final_ns`, `t_asr_done_ns`, `duration_s`, `rms_dbfs`, `truncated` | 발화 확정 + 인식 + 필터 통과 | 발화 텍스트(IF-C03)로 A에 넘김, 로그 |
| `Dropped` | `local_id`, `reason`(`empty` / `too_short` / `low_energy` / `repeat` / `blacklist`), `text`, `duration_s` | 빈 결과·필터에 걸림 | 로그만(F-01-R7) |
| `SilenceLimit` | `silent_s`, `t_mono_ns` | 무음이 한도에 이름(무음 구간마다 1회) | 무음 신호(IF-C04)로 A에 넘김 |
| `AsrError` | `code`, `detail` | 모델·입력 오류 | 로그, 화면 오류 ⚠️ |

- 잠정 텍스트(영어 스트리밍의 `LineTextChanged`)는 이벤트로 내보내지 않는다(F-01-R5). 화면에 말하는 중 자막을 보일지는 v1 범위 밖 ⚠️.
- 필터(F-01-R8~R11)는 래퍼 안에서 한다. 값은 `AsrConfig`(D-38).
- **취소·중단**: `stop()`은 닫기 지시 후 D-04 시간 안에 끝나야 한다. 블랙리스트·필터 판정은 `stop()` 때도 그대로 한다.

#### 5.3.4 IF-A02 `translate()` — 원문 → 번역문 조각

```python
def open_translator(cfg: MtConfig) -> "Translator": ...     # 부팅 때 1회. Gemma 4 E2B 로드

class Translator(Protocol):
    def translate(self, text: str, src: str, tgt: str,
                  glossary: "Glossary | None" = None, *,
                  utt: str, cancel: CancelFlag) -> Iterator["MtEvent"]: ...

def split_fragments(text_iter: Iterator[str], lang: str, rule: FragmentRule) -> Iterator[str]: ...
# 공용 조각 분할기(F-03-R3). translate() 안에서 쓰고, 같은 언어 경로에서는 B가 직접 쓴다
```

- 앞 네 인자는 로드맵 시그니처 `translate(text, src, tgt, glossary)`를 그대로 둔다. `glossary`는 §6.2 파일을 읽은 객체 전체이고, 매칭·고르기(F-13-R2~R5)는 래퍼 안에서 한다.

| 이벤트 | 필드 | 언제 |
|---|---|---|
| `MtStarted` | `utt`, `prompt_id`, `n_in_tokens`, `glossary_ids`, `t_mono_ns` | 프롬프트 조립 후 생성 시작 |
| `FirstToken` | `utt`, `t_mono_ns` | 첫 LLM 토큰 |
| `Fragment` | `utt`, `seq`(0부터), `text`, `t_mono_ns` | 번역문 조각 경계마다 |
| `MtDone` | `utt`, `text`(전체 번역문, 화면용), `n_out_tokens`, `truncated`(출력 상한에 닿음), `t_mono_ns` | 생성 끝 |
| `MtFailed` | `utt`, `reason`(`empty` / `echo` / `time_limit` / `model_error`), `t_mono_ns` | 실패(F-02-R11) |
| `MtCancelled` | `utt`, `t_mono_ns` | 취소 플래그 확인 후 |

- **한 번에 1건**: 워커는 요청을 하나씩 처리한다. 앞 요청이 끝나기 전에 온 요청은 받은 순서대로 기다린다(F-02-R7). B는 MT 요청을 **한 번에 하나만** 보낸다(앞 요청이 끝나야 다음을 보냄) ⚠️ — 그래야 번역 시작 전 적체 판정(F-06-R4)이 된다. 재생 중에 다음 발화 번역을 미리 시작할지는 D-81.
- **취소**: `cancel`이 켜지면 다음 LLM 토큰에서 생성을 멈추고 `MtCancelled`를 낸다(잠정 0.5초 안 ⚠️). serve 방식이면 HTTP 스트림을 닫는다.
- **시간 제한**: 요청 하나의 상한(원문 길이 비례, 값 D-43)을 넘으면 `MtFailed(time_limit)`.

#### 5.3.5 IF-A03 `tts.stream()` — 번역문 조각 → 소리

```python
def open_tts(lang: str, cfg: TtsConfig) -> "Tts": ...      # 부팅 때 1회 + 프리웜

class Tts(Protocol):
    def stream(self, fragments: Iterator[str], *,
               utt: str, cancel: CancelFlag) -> Iterator["TtsEvent"]: ...
```

| 이벤트 | 필드 | 언제 |
|---|---|---|
| `Pcm` | `utt`, `seq`, `pcm`(int16 mono), `sample_rate`, `t_mono_ns` | 조각 합성 결과(D-44 ② PCM 방식일 때) |
| `FirstAudio` | `utt`, `t_mono_ns` | ① 방식에서 엔진이 첫 소리를 낸 때(얻을 수 있으면 ❓). ② 방식이면 B가 장치에 첫 샘플을 넘긴 때 직접 기록 |
| `TtsDone` | `utt`, `audio_s`, `t_mono_ns` | 마지막 조각 합성 끝 |
| `TtsFailed` | `utt`, `reason`, `t_mono_ns` | 합성 실패(F-03-R10) |
| `TtsCancelled` | `utt`, `t_mono_ns` | 취소 후 |

- 조각은 `fragments`가 끝날 때까지 들어오는 대로 합성한다(F-03-R2). 입력이 MT의 `Fragment` 흐름이면 번역과 합성이 겹쳐 돈다.
- **취소**: 남은 조각을 합성하지 않고 `TtsCancelled`를 낸다. 이미 장치로 간 소리는 ② 방식이면 B가 출력 버퍼를 비워 멈추고(F-03-R7), ① 방식이면 `cancel_stream()`(0.1.5 문서 기준, D-36).

#### 5.3.6 준비 상태와 워커 관리

| 신호 | 누가 → 누구 | 내용 |
|---|---|---|
| `Ready` | 워커 → B | `model`, `version`, `load_s`, `ok`(실패면 `detail`). 부팅 때 1회, 다시 띄웠을 때마다 |
| 준비 상태 | B → A·화면 앱 | 세 워커가 모두 `ok`인가. 모델 로드 전 단말 동작은 ❓ D-39(추천: 준비 전에는 화면에 "준비 중", 버튼 무시 → IF-C에 준비 상태 줄이 필요할 수 있음 ⚠️) |
| 워커 죽음 | B-11 | 파이프 끊김·종료 코드로 감지 → 진행 중 요청은 실패로 처리 → 다시 띄움 → `Ready`를 받을 때까지 그 워커가 필요한 발화는 실패 처리 |

#### 5.3.7 오류 정리

| 상황 | 래퍼가 내는 것 | B의 처리 | 근거 |
|---|---|---|---|
| 모델 파일 없음·로드 실패 | `Ready(ok=False)` | 화면 오류, 다시 띄우기(횟수 제한 ⚠️) | D-39 |
| ASR 빈 결과·필터 | `Dropped` | 로그만 | F-01-R7 |
| MT 빈 출력·되풀이·시간 제한 | `MtFailed` | 재생 건너뜀, 화면에 원문 | F-02-R11 |
| MT 출력 상한 | `MtDone(truncated=True)` | 재생은 함, 로그 ⚠️ | F-02-R12 |
| 취소 | `*Cancelled` | 버림 | F-06-R8 |
| TTS 합성 실패 | `TtsFailed` | 건너뜀 | F-03-R10 |
| 워커 죽음 | (이벤트 없음) | B-11이 감지·재시작 | N-06-R4 |
| 오디오 장치 오류 | (래퍼 밖, B 영역) | 로그·화면 | IF-H03·H04 |

#### 5.3.8 이 절의 미정

D-36(이벤트·`stop`·`cancel_stream` 유무) · D-41 · D-44 · D-39 · D-68 · D-30(무음 한도를 누가 쥐나) · D-03(진행자 발언에 `silence_limit_s` 적용)

### 5.4 하드웨어 (IF-H01 ~ IF-H05)

> 모든 단말(진행자 포함)이 같은 부품·같은 배선·같은 이미지다(N-05). 부품 추가·배선은 실습코치 확인 뒤에 한다(C-18, 교보재 규정 R-18). 사실은 [실측 10/15] `infra/os-install.md` §7·`version-pin.md`(브랜치 -16), 조사는 `03-cs/system/gpio-gpiozero.md`.

#### 5.4.1 헤더 핀 사용 현황

화면(Waveshare 3.5" HDMI LCD)의 26핀 커넥터가 헤더 **1~26번 핀을 물리적으로 덮고**, 터치(ADS7846, SPI0)가 GPIO 7·8·9·10·11과 25를 쓴다 [실측 10/15, `pinctrl get 7-11,25`]. 그래서 버튼·LED는 **27~40번 핀**에서 고른다. 이 구간에는 3.3V 핀이 없다.

| 물리 핀 | 이름 | 쓸 수 있나 | 예시 배정 ⚠️ (**⑥이 정한다** → D-56) |
|---|---|---|---|
| 1~26 | 3.3V·5V·GPIO 2~4, 7~11, 14~15, 17~18, 22~25 등 | ❌ 화면 커넥터가 덮음, 터치가 SPI0·GPIO25 사용 | — |
| 27 | GPIO 0 (ID_SD) | ❌ HAT 식별용 | — |
| 28 | GPIO 1 (ID_SC) | ❌ HAT 식별용 | — |
| 29 | GPIO 5 | ✅ | LED 빨강(R) |
| 30 | GND | ✅ | LED 공통 음극 |
| 31 | GPIO 6 | ✅ | LED 초록(G) |
| 32 | GPIO 12 | ✅ | (예비) |
| 33 | GPIO 13 | ✅ | LED 파랑(B) |
| 34 | GND | ✅ | (LED 공통 음극 대안) |
| 35 | GPIO 19 | ✅ | (예비) |
| 36 | GPIO 16 | ✅ | (예비) |
| 37 | GPIO 26 | ✅ | 버튼 |
| 38 | GPIO 20 | ✅ | (예비) |
| 39 | GND | ✅ | 버튼 GND |
| 40 | GPIO 21 | ✅ | (예비) |

- 배선도에는 BCM 번호(GPIO n)와 물리 핀 번호를 **둘 다** 적는다 [조사 GP §1]. gpiozero 기본은 BCM 번호다.
- ⚠️ 실물 배선 전에 커넥터가 정말 1~26번만 덮는지 눈으로 확인한다(안건 4-2).
- 핀 배정은 코드 상수가 아니라 이미지 공통 설정(§6.1)에 둔다. 모든 단말이 같은 값이다.

#### 5.4.2 IF-H01 버튼

| 항목 | 요구 | 근거 |
|---|---|---|
| 개수·종류 | 단말당 1개, 누르는 동안만 붙는 순간 접점(normally open) 푸시 버튼 ⚠️ | 명세 "물리 버튼" |
| 전기 | GPIO ↔ 버튼 ↔ **GND**, 내부 풀업(gpiozero `Button` 기본 `pull_up=True`). 안 누름 HIGH, 누름 LOW | 27~40번에 3.3V 없음 [실측], [조사 GP §2] |
| 논리 전압 | 3.3V. 5V를 GPIO에 넣지 않는다 | [조사 GP §1] |
| 디바운스 | `bounce_time` 시작값 0.05초 + 상태 전이 직후 최소 입력 간격 0.3초 ⚠️ | [조사 GP §3], D-58 |
| 길게 누르기 | v1에서 쓰지 않는다 ⚠️ | D-58 |
| 소프트웨어 출력 | 눌림 한 번 = `Event` 하나(IF-C01). 무슨 뜻인지는 B가 모른다 | backend-split §5 |
| 장갑 | 장갑 낀 손으로 누를 수 있는 크기 ⚠️ (사용 장면 §1.4) | 부품 선정 때 확인 |

#### 5.4.3 IF-H02 RGB LED

| 항목 | 요구 | 근거 |
|---|---|---|
| 종류 | RGB LED 1개, **공통 음극(common cathode)**: 공통 단자 → GND, R·G·B 각 GPIO | 27~40번에 3.3V 없음 → 공통 양극은 그대로 못 단다 [실측] |
| 저항 | R·G·B 각각 직렬 저항 필수. 값은 부품 사양(순방향 전압·전류)으로 계산 ❓ (보통 수백 Ω [조사 GP §1]) | — |
| 소프트웨어 | gpiozero `RGBLED(red, green, blue, active_high=True, pwm=True)`. 공통 양극이면 `active_high=False` | [조사 GP §5] |
| 색 | 주황은 R+G를 PWM으로 섞는다(시작값 `(1.0, 0.35, 0.0)` ⚠️). lgpio PWM에서 색이 고르게 나오는지 ❓ 실측 | [조사 GP §5·§6] |
| 패턴 | F-08 「상태별 대응 표」만. 점멸 시작값 0.4초 켜짐/0.4초 꺼짐 ⚠️ | D-57 |
| 소프트웨어 입력 | `LedPattern`(IF-C06). 왜인지는 B가 모른다 | backend-split §5 |
| 밝기 | 야외 낮에 1m ⚠️ 거리에서 구분 | 사용 장면(야외) |

GPIO 공통 소프트웨어 요구
- `python3-gpiozero` 2.0.1 + `python3-lgpio` 0.2.2(apt, 설치됨) [실측]. Pi 5는 lgpio만 동작 [조사 GP §4]. `GPIOZERO_PIN_FACTORY=lgpio`.
- 사용자가 `gpio` 그룹에 있어야 한다(Pi OS 기본 사용자는 포함 [조사]) — 단말마다 사용자 이름이 다르면(V-3) 그룹도 확인.
- 종료할 때 `close()`(F-08-R11). 시험은 `MockFactory(pin_class=MockPWMPin)`.

#### 5.4.4 IF-H03 마이크 입력 (USB 오디오)

| 항목 | 요구·사실 | 근거 |
|---|---|---|
| 경로 | Pi 5에는 3.5mm 잭·아날로그 마이크 입력이 없다 → **USB 오디오 인터페이스**(마이크 입력 + 이어폰 출력) | [조사 AF §5], R-13 |
| 보유 | USB 오디오 인터페이스 구매 요청(10/13), **미도착** ⚠️. 받은 것은 "클립 마이크 달린 유선 이어폰" 3개 | 10/13 수령 |
| 명세 마이크 | 윈드스크린 장착 핀마이크(풍절음 대응) | C-16 [명세 p.2] |
| 잭 | 클립 마이크 이어폰이 4극(TRRS) 한 플러그인지, 인터페이스가 4극 잭을 받는지 ❓ → D-55 | — |
| 형식 | 모노. 캡처 48kHz/16bit 뒤 16kHz로 리샘플(잡음 억제 RNNoise가 48kHz) / 처음부터 16kHz — ③ 결정 ⚠️ | [조사 AF·DA] |
| 장치 지정 | 카드 **이름**으로 지정(번호는 USB를 꽂는 순서로 바뀜), 예 ALSA `plughw:CARD=…` | [조사] |
| 오디오 스택 | PipeWire 1.4.2 + WirePlumber(이미지에 있음) [실측]. 백엔드를 user service로 두는 이유 | [조사 SD §2.1] |
| 게인 | 캡처 피크 -6 dBFS 이하 ⚠️ | [조사 AF §4] |
| 전류 | 27W PD 어댑터면 USB 주변기기 1.6A, 3A 전원이면 600mA | [조사 PW], N-07 |
| 열기·닫기 | 마이크는 A의 마이크 지시(IF-C07 `OPEN` / `CLOSE`)로만 열고 닫는다(소프트웨어 게이트). "발언자 = 나"일 때만 열림(F-07-R5) | backend-split §5 |

#### 5.4.5 IF-H04 이어폰 출력

| 항목 | 요구·사실 | 근거 |
|---|---|---|
| 장치 | 단일 이어폰 또는 골전도 헤드셋. **양쪽 귀를 다 막으면 안 된다** | C-16 [명세 p.2] |
| 받은 이어폰 | 한쪽 귀형인지 미확인 ⚠️ (안건 4-4) | — |
| 경로 | IF-H03과 같은 USB 오디오 인터페이스 | — |
| 형식 | TTS 22.05/24kHz → 48kHz 변환은 PipeWire가 자동으로 하거나 우리가 리샘플 | [조사] |
| 음량 | 소음 속에서 들리는 음량, 설정 방법 ❓ (`alsamixer`/`wpctl`) | N-04 |
| 출력 스트림 | 하나를 계속 열어 두고 재생 큐(F-06)가 채운다 ⚠️ | [조사] |

#### 5.4.6 IF-H05 화면·터치

| 항목 | 사실·요구 | 근거 |
|---|---|---|
| 패널 | Waveshare 3.5" HDMI LCD, 패널 **480x320**, 저항막 터치(ADS7846) | [실측 10/15] |
| 방향 | **가로형**(480 넓이 x 320 높이) | [멘토 #2] |
| 영상 | HDMI. KMS(`vc4-kms-v3d`) 드라이버, 출력 `card1-HDMI-A-2`가 **800x480**으로 잡힌다. 패널이 480x320으로 줄여 보인다 | [실측 10/15] |
| 터치 | 화면 뒤 26핀 커넥터 → SPI0. `config.txt`에 `dtoverlay=ads7846,cs=1,penirq=25,penirq_pull=2,speed=50000,swapxy=0,pmax=255,xohms=150,xmin=200,xmax=3900,ymin=200,ymax=3900` 한 줄. 세 대 모두 동작 확인. 네 귀퉁이 정확도·보정은 아직 | [실측 10/15] |
| 누르는 법 | 저항막이라 손톱·펜으로 꾹 눌러야 반응 | [실측 10/15] |
| 컴포지터 | Wayland + labwc 0.20.2, Chromium 155 | [실측 version-pin] |
| 화면 키보드 | 터치를 켜면 squeekboard가 자동으로 뜬다(기본 Autodetect) → 끈다 ⚠️ D-60 (`raspi-config nonint do_squeekboard S3`) | [실측 10/15] |
| 화면 꺼짐 | `do_blanking 1`로 끔. 10분 뒤 실제로 안 꺼지는지 확인 필요 | [실측 version-pin §5] |
| micro HDMI 연결 | Pi 5는 micro HDMI. 어댑터·케이블 포함 여부 ❓ (R-14에 남은 항목) | 리스크표 |

**해상도 문제** (D-59)

화면 앱(브랜치 -15)은 480x320 고정으로 만든다. 지금 출력은 800x480이라 이대로면 화면 앱이 화면의 가로 60%만 차지한다.

| 선택지 | 내용 | 좋은 점 | 나쁜 점·확인할 것 |
|---|---|---|---|
| ① 출력을 480x320으로 고정 | KMS 방식(예: `cmdline.txt`의 `video=HDMI-A-2:480x320@60` ⚠️ 미확인)으로 HDMI 모드를 강제. Waveshare가 안내하는 옛 `hdmi_cvt`는 KMS에서 먹는지 모름 | 화면 앱 픽셀 = 패널 픽셀, 글자가 가장 또렷 | 패널이 그 모드를 받는지 실측. 터치 좌표(xmin~ymax)가 그대로 맞는지 확인 |
| ② 800x480 기준으로 화면 앱을 다시 맞춤 | 레이아웃을 800x480으로 | 출력 설정을 안 건드림 | 패널이 0.6배로 줄이므로 글자가 작고 흐려짐. 화면 앱 코드를 다시 짜야 함 |
| ③ 480x320으로 만들고 Chromium 배율로 키움 | `--force-device-scale-factor=1.6667` ⚠️ (800/480) | 화면 앱 코드 그대로, 출력 설정 그대로 | 800x480으로 그린 뒤 패널이 다시 줄이므로 두 번 변환 → 글자가 흐려질 수 있음. 플래그 동작 실측 |

추천(안건 4-1): **①을 먼저 시험하고, 안 되면 ③.** 화면 앱 코드는 가로 480x320 그대로 둔다. 결정 뒤 F-11-R14의 글자 크기 시작값(패널 픽셀 기준)을 실물로 다시 잰다(T-UI-09).

#### 5.4.7 하드웨어 요구

| # | 요구 |
|---|---|
| 1 | 버튼·LED는 27~40번 핀만 써야 하고, 터치가 쓰는 GPIO 7~11·25와 HAT 식별 핀(27·28번)을 쓰면 안 된다. |
| 2 | 모든 단말은 같은 핀 배정·같은 부품 종류(공통 음극 LED)를 써야 한다(N-05). |
| 3 | 배선은 납땜 없이(점퍼선·브레드보드 ⚠️) 하고, 실습코치 확인 뒤에 해야 한다(C-18). |
| 4 | 마이크·이어폰 장치는 카드 이름으로 지정해, USB를 다시 꽂거나 재부팅해도 같은 장치가 잡혀야 한다. |
| 5 | 화면 앱은 가로 480x320 패널 전체를 써야 하고(F-11-R13), 터치 좌표가 누른 자리와 맞아야 한다(네 귀퉁이 확인). |
| 6 | 터치를 켠 상태에서 버튼·LED·화면이 함께 동작해야 한다(T-HW-08). |

### 5.5 단말 안 백엔드 A ↔ B 계약 (IF-C01 ~ IF-C13)

> 출처: [backend-split.md](../04-architecture/backend-split.md) §5 (브랜치 -12). ⚠️ **backend-split은 "제안(합의 전)"이다.** 이정범·상해 합의(안건 4-3)가 끝나면 ⚠️를 지운다. 합의가 안 되면 아래 번호는 유지하되 담당 칸을 비우고 D로 남긴다.
>
> 분담 기준: 백엔드 A = **단말 간 조정**(텍스트·규칙·단말 간 링크·단말 안 이벤트 흐름), 백엔드 B = **단말 내 입출력**(오디오·하드웨어·화면·저장소·모델). A는 하드웨어·오디오·모델 라이브러리를 import하지 않는다. MQTT는 A만 쓴다. 이 계약은 `backend/contract/`(공동 수정 유일 지점)에 두고, 빠진 것이 나오면 여기에 더한다. 그 밖에는 서로의 코드를 볼 일이 없다.

| ID | 방향 | 이름 | 담긴 값 | 비고 (규칙·관련 요구사항·미정) |
|---|---|---|---|---|
| IF-C01 | B → A | 버튼 이벤트 (`Event`) | 버튼이 눌렸다 | 무슨 뜻인지 B는 모른다(요청/취소/반납/끼어들기 판단은 A). 진행자 버튼도 같다. 진행자 화면 앱이 멈춰도 GPIO 경로로 들어와야 한다(F-07 예외 ⚠️). F-08, F-07-R12 |
| IF-C02 | B → A | 화면 조작 | 진행자 화면의 승인(X) · 회수 · 세션 시작 · 세션 종료 · 경고 확인 · 진행자 발언 토글(D-87) + `cmd_id` | B-8(WebSocket)이 받아 그대로 넘긴다. MQTT를 거치지 않는다(D-06). F-09, F-07-R3 |
| IF-C03 | B → A | 발화 텍스트 | 원문, 언어, `local_id`(B가 만든 발화 임시 번호), 계측 시각(F-01-R17) | 쉼마다 1개. 빈 결과·할루시네이션 필터에 걸린 것은 넘기지 않는다(F-01). 본인 반납 직전 마지막 발화 순서 → D-32. F-04-R1 |
| IF-C04 | B → A | 무음 신호 | VAD 기준 말소리 없음 | B가 "무음 한도 도달"을 한 번 보낼지, 있음/없음만 보내고 A가 잴지 → D-30(추천: 전자). F-07-R10 |
| IF-C05 | B → A | 설정 | 이 단말의 단말 번호 · 역할(진행자/참여자) · 언어 | B가 보관하고 A가 판단한다(A-4 진행자 여부, A-9 자기 발화·번역 필요). **단말 번호는 B가 준다** → A가 MQTT Client ID와 `sender`에 쓴다(F-05-R2). 저장 위치 → D-33 |
| IF-C06 | A → B | LED 패턴 (`LedPattern`) | 소등 / 주황 점멸 / 초록 점등 / 빨강 점멸 ⚠️ / 빨강 점등(설정 오류) / (진행자 단말 패턴) | 왜인지 B는 모른다. 빨강 점멸(연결 끊김)은 멘토 확인 남음(#2 답 없음). 진행자 단말 LED → D-34. F-08, F-12-R7 |
| IF-C07 | A → B | 마이크 지시 | `OPEN` / `CLOSE` (`OPEN`에는 무음 한도 값 ⚠️ D-30) | "발언자 = 나"를 받은 뒤에만 열고, 그 밖의 상태(회수·연결 끊김·세션 종료 포함)를 받으면 즉시 닫는다(F-07-R5, F-12-R6). 닫힘 허용 시간 → D-04 |
| IF-C08 | A → B | 재생 지시 | 원문 + 원문 언어 + 번역 필요 여부 + 세션 ID + 발신 단말 번호 + 발언 번호 + 발화 번호 | 수신 검증 7단계(5.1.6)를 통과한 것만. **시각을 넣지 않는다**(단말 시계 불일치, A-05). 너무 늦은 항목은 B가 받은 시각(자기 시계)으로 판정 → D-35. F-02, F-04-R7, F-06 |
| IF-C09 | A → B | 중단 지시 | 발신 단말 번호 (그 단말의 재생 대기 발화를 버려라) | 끼어들기(`barge_in`)로 회수됐을 때만. 진행자 회수·연결 끊김·세션 종료 때는 남은 발화를 끝까지 재생(F-07-R13). 지금 재생 중인 발화도 끊나 → D-31 |
| IF-C10 | A → B | 화면용 발언권 정보 | 세션 · 현재 발언자(단말 번호·역할·언어) · 대기열 · 단말 목록(역할·언어·앱 버전·연결 상태) · 진행자 연결 상태(`link`: 재시도 횟수·마지막 수신 후 초·신호 등급) · 경고(이탈·단말 번호 중복·진행자 둘) · 놓친 발화 수 · 반납·회수 사유 · 입장 결과(브로커 접속, 중복 확인) · 발언권 변화 사건(`change`, 세션 로그용) ⚠️ | MQTT 메시지를 그대로 넘기지 않고 화면에 필요한 값만 담는다. WS 형식(`ws-events.md`)은 B가 정하고 A는 값을 채운다. F-09, F-11, F-12-R4·R7 |
| IF-C11 | A → B | 세션 시작·종료 | 세션 ID | 세션 로그의 단위(O-02, B-10). F-07-R16 |
| IF-C12 ⚠️ | A → B | 명령 결과 | `cmd_id`, 수락/거부, 거부 사유 | 화면 명령(IF-C02)을 A가 판정한 결과. B가 IF-W07 `command.rejected`로 화면에 보낸다. F-09-R4·R5 (콜드 리드에서 더함) |
| IF-C13 ⚠️ | A → B | 화면 표시 지시(재생 안 함) | 원문, 원문 언어, 세션·발언·발신·발화 번호, 사유(자기 발화 / 끼어들기로 끝난 발언의 늦은 발화 / 놓친 발화 / 언어 목록 밖) | 재생 큐에 넣지 않고 자막에만. F-07-R13, F-11-R7~R9, D-09, D-10 (콜드 리드에서 더함) |

**계약을 지키는 규칙** (backend-split §5·§7·§8)
- 상태(발언권, 연결)는 A의 asyncio 루프 하나에서만 바뀐다. B의 GPIO 콜백·WS 핸들러, paho 콜백은 `loop.call_soon_threadsafe(queue.put_nowait, …)`로 루프에 넘긴다(A-11) [조사 python-backend §3].
- 디렉터리 `backend/contract/`(공동), `backend/control/`(A 전용, MQTT 스키마 포함), `backend/device/`(B 전용). B 폴더 이름을 `io/`로 하면 표준 모듈과 겹친다(10/15 Python 3.13 확인).
- 병합 전 두 사람이 모두 import 경계 검사를 돌린다: A(`control/`)가 `gpiozero|lgpio|RPi|sounddevice|pyaudio|alsaaudio|moonshine|kokoro|litert`를 import하지 않는가, B(`device/`)가 `control`을 import하지 않는가. 명령은 backend-split §8.

**계약에 더할 후보** (번호 미부여, 합의 때 정한다 ⚠️)

| 후보 | 방향 | 왜 필요한가 | 관련 |
|---|---|---|---|
| 신호 세기(RSSI) | (A 안, IF-M00) 또는 B → A | RSSI를 OS에서 읽는 일이 A(전송 계층 `LinkInfo`)인지 B(장치 입출력)인지 정해야 한다. 추천: IF-M00 `LinkInfo.rssi_dbm`으로 A가 읽는다 ⚠️ | F-12-R12, D-19 |
| 단말 상태(health) | B → 화면 앱 직접 | `get_throttled`·온도는 발언권과 무관해 A를 거치지 않는다(B → WS) ⚠️ | N-07-R5 |

**미정**: D-30 무음 타이머 주체 · D-31 끼어들기 때 재생 중 발화 · D-32 본인 반납 직전 발화 · D-33 설정 저장 위치 · D-34 진행자 단말 LED · D-35 TTS 재생 큐 적체 한도 · backend-split 합의 자체(안건 4-3)

---

## 6. 데이터 요구사항

### 6.1 단말 설정 파일

> 같은 이미지(N-05-R1)에서 **단말마다 다른 값은 이 파일 하나에만** 둔다. 단말마다 같은 값(무선망 이름, 브로커 주소, 핀 배정 등)은 이미지에 든 **공통 설정**에 둔다(아래 표). 공통 설정 파일의 위치·형식·권한과 무선망 비밀번호 보관은 D-83 ⚠️. 형식 담당은 인프라(로드맵 "버전 고정표 · 단말 설정 파일 형식", 손정민), 읽고 쓰는 코드는 ⑥(B-9).

**들어갈 값**

| 값 | 예 | 누가 쓰나 | 언제 | 근거 |
|---|---|---|---|---|
| 단말 번호 | `ssafy-03` | 인프라(사람) | 이미지를 굽거나 복제한 직후 한 번. 물리 라벨·호스트 이름과 같은 값 | D-11 (추천 `ssafy-NN`), F-10-R2·R5 |
| 역할 | `moderator` / `participant` | 백엔드 | 설정 화면 "입장" 때 | F-10-R3·R9 |
| 언어 | `ko` / `en` (하나) | 백엔드 | 설정 화면 "입장" 때 | F-10, mqtt-protocol §4.2 |
| 설정 시각·앱 버전 | (로그용) | 백엔드 | 저장할 때 | ⚠️ |

**공통 설정(이미지에 들어 있음, 단말마다 같음)** — 이 파일에 넣지 않는다

| 값 | 예 | 근거 |
|---|---|---|
| 언어 목록 | 언어마다 코드(`ko`), 표시 이름("한국어"), 프롬프트용 이름("Korean"), ASR·TTS 모델 이름 | F-02-R6, F-10-R1, §5.3.1 #7, O-03 |
| 무선망 SSID | (값은 D-83) — 비밀번호는 Git·문서에 적지 않고 별도 파일에서 주입 | ADR-0005, F-14-R3 |
| 무선망 대역·채널 | 기본 2.4GHz 6번 ⚠️ | F-14-R11, D-70 |
| 브로커 주소·포트 | `10.42.0.1:1883` ⚠️ | D-16, mqtt-protocol §1 |
| 끊김 감지 값 | Keep Alive 6초, Will Delay 3초, Session Expiry 60초, 재접속 1~8초 ⚠️ | F-12-R13, D-17 |
| RSSI 보조 경고 임계값 | 실측 뒤 | F-12-R12, D-19 |
| 버튼·LED 핀 배정 | §5.4.1 | D-56 |
| LED 색값·점멸 주기 | 주황 (1.0, 0.35, 0), 0.4/0.4초 ⚠️ | D-57 |
| 오디오 장치 이름 | §5.4.4 | D-55 |
| 캡처 게인 / 출력 음량 | 실측 뒤 | N-04-R2, F-03-R8, D-46 |
| TTS 재생 큐 적체 한도 | 후보 5초 ⚠️ | F-06, D-35 |
| 용어집 경로 `glossary_path` | §6.2.3 | F-13 |
| 할루시네이션 블랙리스트 경로 | 언어별 파일 | F-01-R11 |
| 루프백 시험 모드 | 기본 꺼짐(운용 때 반드시 꺼짐) | N-02, WP-11 |
| 화면 앱 포트 | 8000 ⚠️ | §5.2.1 |

**요구**

| # | 요구 |
|---|---|
| 1 | 단말마다 다른 값은 이 파일에만 있어야 한다. 코드·이미지 공통 설정에 단말 번호를 하드코딩하면 안 된다(N-05-R1). |
| 2 | 백엔드는 **sudo 없이** 이 파일을 읽고 써야 한다. 단말의 sudo는 비밀번호를 묻는다 [실측 10/15]. 그래서 파일은 단말 사용자가 쓸 수 있는 경로에 둔다 ⚠️ (후보 `~/.config/e111/device.toml`, systemd에서는 `%h`). 사용자 이름이 단말마다 다르므로(`ssafy-0N`, V-3) 경로에 사용자 이름을 하드코딩하지 않는다. |
| 3 | 쓰기는 원자적이어야 한다: 임시 파일에 쓰고 `fsync` 뒤 이름을 바꾼다 ⚠️. 쓰는 중 전원이 꺼져도 이전 값 또는 새 값 중 하나가 남아야 한다. |
| 4 | 백엔드는 시작할 때 파일을 검증해야 한다(단말 번호 있음·D-11 형식, 역할·언어가 허용 값). 실패하면 백엔드는 **끝나지 않고** "설정 오류" 상태로 화면 서빙·GPIO만 돌린다: 설정 화면에 오류, LED 빨강 점등(F-10-R4). 모델 워커·MQTT는 시작하지 않는다 ⚠️. 그래서 systemd 재시작 반복이 생기지 않는다. |
| 7 | 공통 설정은 이미지에 읽기 전용으로 들어가고, 백엔드·역할 적용 유닛·무선망 스크립트가 같은 파일을 읽는다. 위치·형식·권한은 D-83 ⚠️. |
| 5 | 화면 앱은 이 파일을 직접 읽거나 쓰지 않는다. IF-W05를 거친다. |
| 6 | 단말 번호를 바꾸는 일은 화면에서 하지 않는다(F-10-R2). 바꿀 때는 호스트 이름·물리 라벨도 같이 바꾼다(§7.1 절차). |

**형식 후보** (D-33 보강)

| 후보 | 좋은 점 | 나쁜 점 |
|---|---|---|
| env 파일(`KEY=값`, systemd `EnvironmentFile=`) [조사 SD §6] | 셸·systemd에서 바로 읽음 | 백엔드가 실행 중에 고친 값은 서비스를 다시 시작해야 환경변수에 반영 |
| TOML (Python 3.11+ `tomllib`로 읽기, 쓰기는 직접 또는 라이브러리) | 사람이 읽기 쉬움, 주석 가능 | 쓰기 라이브러리 하나가 버전 고정 대상에 늘 수 있음 |
| JSON | 표준 라이브러리로 읽고 쓰기 | 주석 불가 |

추천 ⚠️: 백엔드가 직접 읽고 쓰는 **JSON 또는 TOML 하나**. 셸 스크립트(핫스팟 켜기 등)가 역할을 알아야 하면 백엔드가 인자로 넘긴다. SD §6의 `/etc/interp/device.env`는 root 경로라 sudo가 필요하고, `/boot/firmware/`(FAT)도 root만 쓸 수 있다(⚠️ 마운트 옵션 확인) → 백엔드가 쓰는 값(역할·언어)에는 맞지 않는다.

**예시 (형식 미정 ⚠️)**

```toml
# ~/.config/e111/device.toml  — 단말마다 다른 값만
device_id = "ssafy-03"        # 단말 번호 (D-11). 물리 라벨·호스트 이름과 같음. 인프라가 한 번 쓴다
role = "participant"          # moderator | participant. 설정 화면에서 백엔드가 쓴다
lang = "en"                   # 공통 설정의 언어 목록 중 하나
saved_at = "2026-10-19T14:02:00+09:00"
```

**역할 전환과 권한** (D-72): 역할이 진행자면 핫스팟과 mosquitto를 켜야 하는데, 둘 다 시스템 권한이 필요하다. sudo는 비밀번호를 묻는다 [실측]. 후보는 §10.4 D-72의 ①~④다(저장 후 재부팅 / `.path` 유닛 / polkit 규칙 / sudoers 명령 한정). 어느 것이든 **이미지를 만들 때 한 번만** sudo로 설치하고, 운용 중에는 비밀번호를 묻지 않아야 한다(F-10-R10).

### 6.2 용어집 파일 형식

> **상태: 초안 ⚠️.** 정의 담당 권준선(② MT). 이 형식을 읽는 쪽은 MT 래퍼(IF-A02)뿐이다.

#### 6.2.1 데이터 모델

파일 하나 = 용어집 하나. UTF-8 JSON ⚠️(사람이 고치기 쉬운 CSV에서 변환하는 스크립트를 둘 수 있다).

| 필드 | 타입 | 필수 | 뜻 | 검증 |
|---|---|---|---|---|
| `schema` | int | ✅ | 형식 버전. 지금 `1` | 모르는 버전이면 파일을 쓰지 않음 |
| `name` | string | ✅ | 용어집 이름(예: `construction-v0`) | |
| `version` | string | ✅ | 사람이 올리는 버전(예: `2026-10-19.1`) | |
| `source` | string | | 항목 출처(예: `AIHub <데이터셋 이름>`, `현장 방문 11/xx`) | [멘토 #2] 출처를 남긴다 |
| `langs` | list[string] | ✅ | 이 파일이 다루는 언어 코드 | 모두 §6.1 언어 목록 안(F-02-R6) |
| `entries[].id` | string | ✅ | 항목 ID. 로그에 남김(F-13-R10) | 파일 안에서 유일 |
| `entries[].src_lang` / `tgt_lang` | string | ✅ | 방향(원문 언어 → 목표 언어) | `langs` 안, 서로 다름 |
| `entries[].src` | string | ✅ | 원어(원문에서 찾을 형태) | 비어 있지 않음, 길이 상한 잠정 40자 ⚠️ |
| `entries[].tgt` | string | ✅ | 지정 번역(**하나**) | 비어 있지 않음 |
| `entries[].variants` | list[string] | | 원문에서 함께 찾을 다른 표기(예: `3번게이트`, `삼번 게이트`) ⚠️ | 다른 항목의 `src`·`variants`와 겹치지 않음 |
| `entries[].kind` | string | | `person` / `place` / `equipment` / `org` / `other` | |
| `entries[].note` | string | | 메모 | |

- **방향마다 항목 하나** ⚠️: 한→영과 영→한은 매칭 규칙(조사)이 달라 따로 적는다. 반대 방향 항목을 자동으로 만드는 도구는 둘 수 있다.
- **모순 검사**(F-13-R6): (`src_lang`, `tgt_lang`, 정규화한 `src` 또는 `variants`)가 같은데 `tgt`가 다르면 모순이다. 정규화 = 유니코드 NFC, 앞뒤 공백 제거, 연속 공백 하나로, 영어는 소문자. 모순·형식 오류가 하나라도 있으면 그 파일 전체를 쓰지 않고(용어집 없이 번역, F-13-R8) 로그와 진행자 화면 ⚠️에 알린다.
- **버전 해시**: 파일 내용 SHA-256 앞 8자. 부팅 로그에 남기고, 단말 정보(IF-M01)에 실어 진행자 화면에서 단말 간 불일치를 경고하는 안 ⚠️(D-52, ① 확인).

예시 (항목은 설명용)

```json
{
  "schema": 1,
  "name": "construction-v0",
  "version": "2026-10-19.1",
  "source": "AIHub (데이터셋 확정 전)",
  "langs": ["ko", "en"],
  "entries": [
    {"id": "g001", "src_lang": "ko", "tgt_lang": "en", "src": "비계", "tgt": "scaffold", "kind": "equipment"},
    {"id": "g002", "src_lang": "en", "tgt_lang": "ko", "src": "scaffold", "tgt": "비계", "kind": "equipment"},
    {"id": "g003", "src_lang": "ko", "tgt_lang": "en", "src": "3번 게이트", "tgt": "Gate 3",
     "variants": ["3번게이트"], "kind": "place"}
  ]
}
```

#### 6.2.2 초기 목록과 출처

- **우선 AIHub 데이터**에서 고유명사·현장 용어를 뽑는다. 모델이 쓸 만한 수준이 되면 **현장을 찾아가** 넣을 용어를 파악해 보탠다. [멘토 #2]
- 자료조사는 Jira S15P31E111-28 `[common] 용어집 자료조사`(차서영). 쓴 AIHub 데이터셋의 이름·이용 조건을 `source`와 저장소 문서에 적는다 ⚠️(이용 조건 확인 필요).
- T-MT-02용 20개와 그 용어가 든 평가 문장(양방향)을 같은 자료에서 만든다.

#### 6.2.3 저장 위치

| 무엇 | 어디 (제안 ⚠️) |
|---|---|
| 정본 | 저장소 `ai/glossary/<name>.json` (MR로 고친다) |
| 단말 | 이미지에 넣은 기본 파일 1개. 경로는 공통 설정(§6.1)의 `glossary_path`가 가리킨다(모든 단말이 같은 값). 파일은 이미지 제작 또는 배포(§7.7)로 넣는다 ⚠️ |
| 버전 기록 | 버전 고정표(§7)에 `name`·`version`·해시 |

#### 6.2.4 편집 주체와 단말 간 배포 — ❓ D-52

| 선택지 | 편집 | 배포 | 장단점 |
|---|---|---|---|
| ① 팀이 저장소에서 | 개발자가 JSON(또는 CSV → 변환) | 이미지 재제작 또는 배포 스크립트로 모든 단말에 복사(§7.7) | 단순, 버전 관리됨. 현장에서 바로 못 고침 |
| ② 진행자 화면에서 | 진행자가 480x320 화면에서 입력 | 진행자 단말이 MQTT로 배포(새 토픽 ⚠️) | 현장 수정 가능. 작은 화면·화면 키보드로 입력이 어렵고 프로토콜이 늘어남 |
| ③ USB 메모리 | PC에서 편집 | 단말마다 USB로 넣음 | 오프라인 현장에 맞음. 단말마다 사람 손이 감 |
| **추천** | **① (v1)**. 세션마다 바꾸지 않는다. 버전 해시로 단말 간 같음을 확인 | | ②③은 여유가 있을 때 |

### 6.3 세션 로그 (O-02 대비 최소 필드)

> O-02(세션 종료 후 대화 로그 저장·내보내기)는 선택 기능 1순위다(§9). v1 필수 범위에서는 **나중에 O-02를 붙일 수 있도록 같은 데이터를 남기는 것**까지만 한다. 저장소는 D-24 추천대로 SQLite(로그 전용) ⚠️, 내보내기는 D-26(M4 이후). 운영 로그(journald, stdout 한 줄 JSON)와는 따로다.

**저장 범위** (D-67)
- 추천 ⚠️: **모든 단말이 자기 로그를 남긴다.** 번역문은 받은 단말에서만 생기므로(각 단말이 자기 언어로 번역) 진행자 단말 로그에는 원문 전부 + 진행자 언어 번역문만 있다. 두 언어 번역문을 다 모으려면 다른 언어 단말의 로그도 필요하다.
- 음성(오디오)은 저장하지 않는다. 텍스트만 ⚠️.
- 세션 중에 계속 쓴다(세션이 끝날 때 한 번에 쓰지 않는다). 전원이 꺼져도 마지막 몇 개만 잃게 ⚠️.

**정렬 기준**: 단말 시계는 서로 맞지 않는다(A-05). 로그 순서는 시각이 아니라 **(세션 ID, 발언 번호, 발화 번호)**로 정한다. 발언 번호는 진행자 단말이 매기므로(mqtt-protocol §4.4 `turn`) 모든 단말 로그가 같은 순서가 된다. 시각은 각 단말 자기 시계 값으로 참고만 한다.

**최소 필드**

세션 (한 세션에 한 줄)

| 필드 | 뜻 | 출처 |
|---|---|---|
| 세션 ID | `s-{epoch}-{n}` | `floor_state.session_id` |
| 진행자 단말 번호 | | `floor_state.sender` |
| 이 단말 번호·역할·언어·앱 버전 | | §6.1 |
| 시작·종료 받은 시각 | 이 단말 시계(참고용) | 수신 시각 |
| 종료 사유 | 세션 종료 / 진행자 재시작 / 연결 끊김으로 모름 ⚠️ | `change.kind` |

발화 (받거나 보낸 발화마다 한 줄)

| 필드 | 뜻 | 출처 |
|---|---|---|
| 세션 ID, 발언 번호, 발화 번호, 발신 단말 번호 | **발화 키**(중복 제거 키와 같음) | `utterance` |
| 발신 단말이 진행자인지 | 발화자 구분(O-02 "발화자 구분 표시") | `floor_state` |
| 원문 언어, 원문 | | `utterance.lang`, `text` |
| 번역했는지, 번역 언어, 번역문 | 같은 언어면 번역문 없음 | 이 단말 MT |
| 재생 결과 | 재생함 / 버림-적체(F-06) / 버림-끼어들기(F-07-R13) / 버림-실패(F-02-R11, F-03-R10) / 안 함-자기 발화 / 안 함-언어 목록 밖 / 놓침(D-09) | 이 단말 |
| 받은 시각, 재생 시작 시각 | 이 단말 시계. 지연 측정(N-02, D-25)에도 쓴다 | 이 단말 |
| 보낸 시각 | 발신 단말 시계. **다른 단말 시각과 비교하지 않는다** | `sent_at_ms` |
| 메시지 ID | 로그 추적 | `msg_id` |

발언권 변화 (진행자 단말은 필수, 나머지는 선택 ⚠️)

| 필드 | 뜻 |
|---|---|
| 세션 ID, `epoch`, `seq` | 순서 |
| 종류·사유·대상 단말 | `change.kind`·`reason`·`device` (승인, 반납 2종, 회수 4종, 요청, 취소, 대기열에서 뺌) |
| 발언 번호 | `turn` |
| 받은 시각 | 이 단말 시계 |

단말 접속 (진행자 단말만)

| 필드 | 뜻 |
|---|---|
| 단말 번호, online/offline, 받은 시각 | F-12 이탈 기록, T-NET-03 감지 시간 |
| 경고 종류 | 단말 번호 중복, 진행자 둘 등(F-09-R7) |

**요구**

| # | 요구 |
|---|---|
| 1 | 단말은 세션마다 위 최소 필드를 저장해야 한다 ⚠️ (O-02를 하지 않더라도 지연 측정·시험 로그로 쓴다). |
| 2 | 로그는 세션 ID 단위로 나눠 꺼낼 수 있어야 한다(ADR-0005: 진행자 교체 시 새 세션 = 로그도 따로). |
| 3 | 로그 순서는 (세션, 발언 번호, 발화 번호)로 정해야 하고 단말 간 시각 비교에 기대면 안 된다(A-05). |
| 4 | 저장 용량 상한을 둬야 한다(예: 최근 N 세션 또는 M MB ⚠️). SD 카드 마모·용량 때문이다. |
| 5 | 로그 쓰기가 실패해도(디스크 가득 등) 통역은 계속되어야 한다. 실패는 운영 로그와 화면 경고로 남긴다 ⚠️. |
| 6 | 내보내기 형식·방법은 D-26(후보: 진행자 화면에서 USB 메모리로 CSV/JSON Lines 복사 ⚠️). |

---

## 7. 운영·배포 요구사항

> 산출물 "단말 자동 배포 스크립트 및 운용 가이드" [명세 p.3], "OS: Raspberry Pi OS (64-bit) 전 단말 동일 이미지 / 배포: systemd 자동 등록" [명세 p.2]. 요구 문장의 뿌리는 N-05(동일 이미지·예비 단말), N-07(전원), N-08(버전 고정), F-14(무선망)이고, 이 절은 "어떻게"를 적는다. 담당은 인프라 손정민(로드맵 10/12: OS 이미지·버전 고정표, systemd·배포 스크립트, AP·mosquitto 설정 자동화, 전원 선행 검증).

### 7.1 이미지 제작

**원칙**
- 모든 단말은 같은 이미지에서 만든다(N-05-R1). 진행자 전용 이미지는 없다(N-05-R2).
- 실행에 필요한 것(패키지, 모델, 폰트, 화면 앱 빌드 결과)은 **이미지를 만들 때** 넣는다. 인터넷은 이 단계에서만 쓴다(C-01, N-01-R2).
- 단말마다 다른 값(단말 번호, 역할, 언어)은 이미지 밖, 단말 설정 파일 하나에만 둔다(N-05-R1, D-33). 호스트 이름도 단말 번호에서 만든다 ⚠️.
- 제작 절차는 스크립트(Shell Script)로 자동화해 새 저장장치에 같은 이미지를 다시 만들 수 있어야 한다(N-05-R5). 스크립트는 몇 번 돌려도 결과가 같아야 한다(멱등) [조사 linux-systemd-deploy §5].

**절차** (제안 ⚠️ — 복제 도구와 확정 시점은 D-76)

| # | 단계 | 내용 | 근거·상태 |
|---|---|---|---|
| 1 | 굽기 | Raspberry Pi Imager 2.0.8로 Raspberry Pi OS 64-bit `2026-10-06`(stage4)을 굽는다. 이미지 파일 이름·SHA256 기록(V-5) | [실측 10/15] os-install §1~§2, N-08-R8 |
| 2 | 기본 설정 | `apt full-upgrade` 1회(실행 날짜마다 결과가 달라진다 → 재현 방법은 D-93 ⚠️), 화면 자동 꺼짐 끄기(`do_blanking 1`, 10분 뒤 실제로 안 꺼지는지 확인 ⚠️), WLAN 국가 KR, 시간대 Asia/Seoul, 화면 터치 `dtoverlay=ads7846,…` 한 줄, SSH 켜기, Raspberry Pi Connect 끄기 | [실측 10/15] os-install §2·§5·§7 |
| 3 | 설치 스크립트 (`setup.sh` 등, 이름 미정) | apt: `mosquitto`(모든 단말에 설치, 진행자일 때만 켬), `mosquitto-clients`, `libportaudio2`, `stress-ng`(시험용), (D-16이 hostapd면 `hostapd`·`dnsmasq`), (D-25에 따라 `chrony`) / venv(`--system-site-packages`로 apt의 `python3-gpiozero`·`python3-lgpio` 사용) + 해시 고정 설치 / 모델 파일 복사 + SHA256 검증 / 화면 앱 `dist/` 복사 / systemd 유닛·labwc autostart 등록 / mosquitto 설정 / 무선망 프로필(AP, 우리 SSID STA) | [조사] linux-systemd-deploy §5, N-08-R4·R5, F-14 |
| 4 | 이미지 공통 설정 | persistent journal(`/var/log/journal`) + 용량 상한(예: `SystemMaxUse=200M`) / 스왑 설정 확인(N-06-R2 ⚠️) / 화면 키보드(squeekboard) 끄기 여부(⑤ 결정) / 화면 해상도(800x480 vs 480x320, 안건 4-1) / 자동 로그인(데스크톱) | [조사] linux-systemd-deploy §3·§4, version-pin §5 |
| 5 | 오프라인 검증 | 유선·외부 Wi-Fi를 끊고 진행자 1 + 참여자 1로 T-E2E-01 일부와 T-OPS-02(외부 접속 0건)를 돌린다 | N-01-AC1 |
| 6 | 정리 (골든 이미지 뜨기 전) | ① `/etc/machine-id` 비우기 ② SSH 호스트 키 지우기(첫 부팅에 다시 생성) ③ 개발용 Wi-Fi 프로필 처리(SSAFY_202·휴대폰 핫스팟, D-73) ④ 셸 기록·임시 파일·`authorized_keys` 정리 여부 ⑤ 단말 번호·역할이 든 설정 파일 비우기 | 복제하면 machine-id와 SSH 호스트 키가 모든 단말에서 같아진다 [조사 linux-systemd-deploy §5]. 구체 명령은 우리 이미지에서 검증 전 ❓ |
| 7 | 이미지 뜨기·보관 | `dd`(또는 Imager의 사용자 지정 이미지)로 `.img`를 떠서 SHA256과 함께 보관 | 리스크 R-16 "골든 이미지 `dd` 보관". 도구 → D-76 |
| 8 | 단말마다 굽기 | 같은 `.img`를 카드마다 굽는다 | N-05-R1 |
| 9 | 단말 번호 쓰기 | **굽기 직후 한 번** 단말 번호를 넣는다. 방법 → D-77(추천: PC에서 부트 파티션(FAT)에 설정 파일을 쓰고, 첫 부팅 때 시스템 서비스가 호스트 이름·단말 설정에 반영 ⚠️) | D-33 추천 "단말 번호는 이미지를 구운 뒤 한 번", 안건 2 ⑤ F-10 Q2 "화면에서 입력하지 않음" |
| 10 | 대장 기록 | 보드 라벨·일련번호·MAC·부트로더 버전·단말 번호를 `infra/devices.md`에 적고 물리 라벨을 붙인다 | N-08-R9, GLOSSARY "단말 번호 = 물리 라벨" |

- cloud-init은 첫 부팅에 한 번만 적용된다(os-install §8). 그래서 복제본의 호스트 이름·사용자를 cloud-init으로 바꿀 수 없다 ⚠️ → 9단계를 따로 둔다.
- 지금 호스트 이름과 사용자 이름이 둘 다 `ssafy-0N`이다(os-install §2). 1호기를 골든 이미지로 복제하면 모든 단말의 사용자가 `ssafy-01`이 된다 → 사용자 이름 규칙(V-3)은 D-76에서 함께 정한다. 스크립트는 사용자 이름을 하드코딩하지 않는다(`$HOME`, systemd `%h`) [os-install §2].
- 지금 3대는 각자 굽고 같은 절차를 따랐다(카드 1~3). 골든 이미지로 바꾸는 시점은 1호기에 프로그램 설치가 끝난 뒤다(os-install §9) ⚠️.
- 모델 파일(GB 단위)은 Git이 아니라 USB 등으로 복사하고 체크섬으로 검증한다 [조사 linux-systemd-deploy §5].
- 무선망 비밀번호·사용자 비밀번호는 Git과 문서에 적지 않는다(os-install). 스크립트는 실행할 때 입력받거나 Git 밖 파일에서 읽는다 ⚠️.

**외부 접속을 막기 위해 이미지에서 끌 것** ⚠️ (N-01-R1, N-01-AC1 "외부 접속 시도 0건")

| 무엇 | 하는 일 | 처리 |
|---|---|---|
| Raspberry Pi Connect | 인터넷 원격 접속 | 끈다 (os-install §2) |
| NetworkManager 연결성 검사 | 외부 주소로 인터넷 연결 확인 | 설정이 있으면 끈다 (`nmcli networking connectivity`로 확인) |
| `systemd-timesyncd` (NTP) | 외부 시간 서버 조회 | 끈다. 시계 기준은 D-25 |
| `apt-daily`·`apt-daily-upgrade` 타이머, 업데이트 알림 | 패키지 목록·업데이트 조회 | 끈다 (V-2 업데이트 동결과 같은 뜻) |
| Chromium 백그라운드 요청 | 구성요소 업데이트·안전 브라우징·번역 제안 등 | 키오스크 실행 플래그·정책으로 끈다. 목록은 실측으로 정한다 |

확인은 T-OPS-02(외부 DNS 조회·접속 시도를 `journalctl`·`ss`·DNS 로그로 센다)이고, 작업은 §12.8에 있다.

### 7.2 systemd 서비스와 부팅 순서

**역할별 서비스**

| 단위 | 종류 | 켜지는 단말 | 하는 일 | 순서·의존 | 근거 |
|---|---|---|---|---|---|
| NetworkManager | 시스템(기본) | 모두 | 진행자: AP 프로필 / 참여자: 우리 SSID STA 프로필 | — | D-16, F-14 |
| AP 프로필 | NM 연결(`autoconnect no` ⚠️) | **진행자만** 켬 | `wlan0` AP, 10.42.0.1/24, DHCP | NM 뒤 | F-14-R5, ADR-0005 |
| STA 프로필(우리 SSID) | NM 연결 | **참여자만** ⚠️ | 우리 SSID에 접속 | NM 뒤 | 자동 접속 정책·접속 시점(부팅 때 / 입장 뒤), 진행자로 바꿀 때 끄는 주체 → D-92 |
| `mosquitto.service` | 시스템 | **진행자만** 켬(모든 이미지에 설치) | 브로커 `0.0.0.0:1883` | `0.0.0.0` 바인딩이라 AP보다 먼저 떠도 된다 | §5.1.8, ADR-0005 |
| 역할 적용 단위(이름 미정) | 시스템 | 모두 | 단말 설정의 역할을 읽어 AP와 mosquitto를 켜거나 끈다. 진행자면 먼저 같은 SSID를 검사하고(F-14-R13), 있으면 켜지 않고 "진행자 둘" 설정 오류로 알린다 | NM 뒤 | ⚠️ 제안. 유닛 이름 후보 `e111-moderator`, 방법 → D-72 |
| 첫 부팅 단말 번호 적용(이름 미정) | 시스템 oneshot | 모두(설정 파일이 바뀌었을 때) | 부트 파티션의 단말 번호를 호스트 이름·단말 설정에 반영 | 네트워크보다 먼저 | ⚠️ 제안, D-77 |
| 자동 로그인 → labwc | 데스크톱 세션 | 모두 | 화면, Wayland | — | [조사] linux-systemd-deploy §1·§4.1 |
| PipeWire / WirePlumber | 사용자 서비스 | 모두 | 오디오 | 로그인 세션 | 같은 문서 |
| 단말 백엔드(예: `e111-backend.service`) | **사용자 서비스** + `loginctl enable-linger` | 모두 | 백엔드 A·B, HTTP·WS, MQTT, GPIO | `After=pipewire.service`. **`network-online.target`에 의존하지 않는다** — 네트워크가 없어도 뜨고 재접속으로 해결(F-12-R9) | [조사] linux-systemd-deploy §1·§2. PipeWire가 사용자 세션에서 돌기 때문에 사용자 서비스 |
| 모델 워커(ASR·MT·TTS) | 백엔드의 자식 프로세스 또는 별도 사용자 유닛 | 모두 | 모델 추론 | 백엔드가 띄우고 죽으면 다시 띄움 | [조사] linux-systemd-deploy §2.3 추천 자식 프로세스, backend-split B-11, N-06-R4 — 미정(안건 2 ⑥ Q4) |
| `kiosk.sh` | labwc autostart | 모두 | 백엔드 `/healthz`를 기다린 뒤 `chromium --kiosk` | 백엔드 뒤 | [조사] linux-systemd-deploy §4.2 |
| `systemd-journald` | 시스템 | 모두 | persistent, 용량 상한 | — | N-07-R6 |
| `chrony` | 시스템 | 선택 | 시간 | — | D-25 |

**부팅 순서**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'14px','lineColor':'#64748B','primaryColor':'#F8FAFC','primaryBorderColor':'#94A3B8','primaryTextColor':'#1E293B','clusterBkg':'#F8FAFC','clusterBorder':'#CBD5E1','edgeLabelBackground':'#FFFFFF','tertiaryColor':'#FFFFFF'}}}%%
flowchart LR
    subgraph 공통
      PWR[전원] --> SD[systemd] --> NMs[NetworkManager]
      SD --> ID[단말 번호 적용 oneshot ⚠️]
      SD --> AL[자동 로그인 → labwc] --> PW[PipeWire] --> BE[단말 백엔드<br/>사용자 서비스]
      BE --> HZ["/healthz 응답"] --> KI[kiosk.sh → Chromium 키오스크]
    end
    subgraph 진행자만
      NMs --> ROLE[역할 적용 ⚠️] --> AP[AP 켬 10.42.0.1]
      ROLE --> MQ[mosquitto 켬]
      MQ -.->|localhost:1883| BE
    end
    subgraph 참여자만
      NMs --> STA[우리 SSID 접속] -.->|10.42.0.1:1883 재시도| BE
    end

    classDef sys fill:#F3F4F6,stroke:#9CA3AF,stroke-width:1.5px,color:#374151
    classDef net fill:#FFFBEB,stroke:#F59E0B,stroke-width:1.5px,color:#78350F
    classDef decide fill:#FEFCE8,stroke:#CA8A04,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12
    classDef dev fill:#F0FDFA,stroke:#14B8A6,stroke-width:1.5px,color:#134E4A
    classDef ok fill:#F0FDF4,stroke:#22C55E,stroke-width:1.5px,color:#14532D
    classDef ui fill:#ECFEFF,stroke:#06B6D4,stroke-width:1.5px,color:#164E63
    class PWR,SD,AL sys
    class NMs,AP,MQ,STA net
    class ID,ROLE decide
    class PW,BE dev
    class HZ ok
    class KI ui
    style 공통 fill:#F9FAFB,stroke:#D1D5DB,stroke-width:1.5px,color:#374151
    style 진행자만 fill:#F5F7FF,stroke:#A5B4FC,stroke-width:1.5px,color:#312E81
    style 참여자만 fill:#F3FDF8,stroke:#6EE7B7,stroke-width:1.5px,color:#064E3B
    linkStyle 8,9,10 stroke:#6366F1,stroke-width:1.5px
    linkStyle 11 stroke:#6366F1,stroke-width:1.5px,stroke-dasharray:4 3
    linkStyle 12 stroke:#10B981,stroke-width:1.5px
    linkStyle 13 stroke:#10B981,stroke-width:1.5px,stroke-dasharray:4 3
```

**요구**
- 전원만 켜면 사람 조작 없이(설정 화면 입력은 예외) 모든 서비스가 떠야 한다(N-05-R3).
- 진행자 역할일 때만 무선망과 mosquitto가 켜지고, 참여자 역할에서는 꺼져 있어야 한다(ADR-0005, F-14-R4·R10). 역할을 바꿀 때 sudo 비밀번호를 묻지 않아야 한다(F-14-R10). 사용자 서비스인 백엔드는 sudo 없이 `systemctl start mosquitto`를 못 부른다(10/15 실측: sudo는 비밀번호를 묻는다) → D-72.
- 백엔드가 죽으면 systemd가 다시 띄워야 한다(`Restart=on-failure`, `RestartSec=2`). 10초 안에 5번 넘게 시작하면 systemd가 포기한다(`StartLimitIntervalSec` 10초 / `StartLimitBurst` 5 기본값) [조사]. 설정 오류일 때 백엔드는 끝나지 않고 "설정 오류" 상태로 화면 서빙·GPIO만 돌린다(§6.1 요구 4) ⚠️. 그 밖의 이유로 시작마다 실패하는 경우를 대비해 종료 코드를 구분하고 `RestartPreventExitStatus=`를 둔다 [조사 linux-systemd-deploy §6].
- 종료 신호(SIGTERM)를 받으면 GPIO 핀을 놓고(`led.close()`, `btn.close()`) 빨리 끝내야 한다(`TimeoutStopSec` 기본 90초) [조사 gpio-gpiozero §6, linux-systemd-deploy §2.2].
- 백엔드·모델 워커·화면 앱 키오스크 로그는 journald에서 볼 수 있어야 한다(stdout에 한 줄 JSON, `journalctl --user -u <백엔드>`) [조사 linux-systemd-deploy §3].
- 전원 투입 → 화면 앱 사용 가능, 진행자 단말의 전원 투입 → 브로커 접속 가능 시간을 역할별로 기록한다(신규 T-OPS-05, D-28 입력).

### 7.3 버전 고정표

> 정본: `infra/version-pin.md` v1(2026-10-15, **1호기 실측**, 브랜치 `infra-chore/S15P31E111-16-os-install`, 아직 develop 아님). srs.md에서는 `../../infra/version-pin.md`로 링크한다. 아래는 핵심 값만이다. 바꾸면 version-pin을 먼저 고치고 날짜를 적는다(N-08-R2). 멘토 #2에 리뷰를 요청했으나 답 없음 ⚠️.

| 항목 | 값 | 비고 |
|---|---|---|
| 굽기 도구 | Raspberry Pi Imager **2.0.8** (Windows) | |
| 이미지 | Raspberry Pi OS (64-bit), `Raspberry Pi reference 2026-10-06`, pi-gen `b2cd98a9…`, **stage4**(데스크톱 + 권장 프로그램) | 이미지 파일명·SHA256 ❓ (V-5) |
| OS | Debian 13 trixie, `debian_version` 13.7 | |
| 커널 | `6.18.50+rpt-rpi-2712` | |
| 부트로더(EEPROM) | **2026-05-11** (3대 같음 [실측 10/19]). 최신 2026-09-25는 올리지 않음 | V-1 사실상 닫힘 ⚠️ |
| GPU 펌웨어 | `raspi-firmware` 1:1.20260915-1, 실행 중 `66f33f7e` (2026-05-11) | |
| Python | **3.13.5** | gemma-translator 조건(≥ 3.12) 충족 |
| `network-manager` / `dnsmasq-base` | 1.52.1-1+rpt4 / 2.91-1+deb13u2 | NM 핫스팟 공유 모드에 필요한 것이 다 있다 |
| `chromium` | 155.0.8059.39 (실행 파일 `chromium`) | |
| `labwc` / `lightdm` | 0.20.2 / 1.32.0 | Wayland |
| `pipewire` / `wireplumber` | 1.4.2 / 0.5.8 | |
| `python3-gpiozero` / `python3-lgpio` | 2.0.1 / 0.2.2 | Pi 5는 lgpio만 동작 |
| `openssh-server` / `avahi-daemon` | 10.0p1 / 0.8 | |
| 설정 | 호스트 이름·사용자 `ssafy-0N`, 시간대 Asia/Seoul, Wi-Fi 국가 KR, 화면 터치 `ads7846` 오버레이, sudo 비밀번호 필요, HDMI 800x480으로 잡힘 | [실측 10/15] |

**아직 없는 행** (채울 때 version-pin에 더한다)

| 항목 | 상태 | 담당 |
|---|---|---|
| `mosquitto`, `mosquitto-clients`, `libportaudio2`, `chrony`(D-25), `hostapd`·`dnsmasq`(D-16이 hostapd일 때), `stress-ng` | 미설치 | 인프라 |
| Python 패키지(`paho-mqtt` 2.x, `pydantic`, HTTP·WS 서버 등)와 해시 | 미작성 | ①⑥ |
| gemma-translator 의존성(`litert-lm`·`litert-lm-api`, `moonshine-voice`, `numpy` 2.5.1, `requirements.txt` 해시 결과) | 미작성, D-36·D-41 | ② ③④ |
| 모델 파일 이름·크기·HF revision·SHA256 (`gemma-4-E2B-it.litertlm` 2583MB 등) | 미작성 | ② ③④ |
| 화면 앱 빌드: lock 파일 기준 React 19.3.0, Vite 8.3.4, TypeScript 6.0.3, @vitejs/plugin-react 6.1.2 / 빌드 PC Node.js(Vite 8은 `^20.19.0 \|\| >=22.12.0`) | 브랜치 -15의 `package-lock.json`에서 읽음 [실측 10/19], 고정표 미반영 | ⑤ |
| `PSU_MAX_CURRENT`·`usb_max_current_enable` | 바꾸지 않음(N-07-R4) | 인프라 |
| 2·3호기 패키지 상태 대조 | 부트로더만 확인(10/19) | 인프라 |

**V-1 ~ V-5 상태**

| # | 질문 | 상태 |
|---|---|---|
| V-1 | 부트로더를 올려 3대를 같게 맞출까 | 3대가 이미 2026-05-11로 같다 [실측 10/19] → 사실상 닫힘. 올리지 않고 이 값으로 고정 ⚠️(인프라 확인) |
| V-2 | 이후 업데이트를 어떻게 막을까 | → D-76 |
| V-3 | 사용자 이름 규칙 | → D-76 |
| V-4 | 단말 번호 형식 | → D-11 (추천 `ssafy-NN`) |
| V-5 | 이미지 파일 고정(SHA256) | N-08-R8로 요구. 다음 굽기 때 기록 |

### 7.4 진행자 교체 절차

> 근거: [ADR-0005](../adr/0005-진행자-교체-시-새-세션.md) — 진행자 단말을 교체하면 새 세션, 대기열 비움. SSID·비밀번호는 모든 이미지에 같은 값, 진행자 역할로 부팅한 단말만 무선망을 연다. 멘토: 수동 교체로 충분, 자동 승계는 백로그 [멘토 #1]. 요구: N-05-R4·R6. 목표 시간: D-28(잠정 2분 ⚠️).

| # | 누가 | 할 일 | 그때 시스템 | 시간 |
|---|---|---|---|---|
| 1 | 참여자·진행자 | 진행자 단말 고장을 알아챈다 | 모든 참여자: "진행자와 연결 끊김", 빨강 점멸 ⚠️, 마이크 닫힘, 재접속 시도(F-12-R6~R9) | F-12 감지 시간 |
| 2 | 진행자 | 고장 난 단말의 전원을 끈다 | 반쯤 살아 있는 단말이 같은 SSID로 무선망을 다시 열지 않게 한다(F-14-R13 ⚠️) | — |
| 3 | 진행자 | 예비 단말(같은 이미지, 다른 단말 번호)의 전원을 켠다 | 부팅 | ❓ 실측 |
| 4 | 진행자 | 설정 화면에서 역할 = 진행자, 언어를 고른다(역할을 기억하는 방식이면 생략, D-33) | 무선망·mosquitto가 켜진다(D-72) | ❓ |
| 5 | — | 참여자 단말이 같은 SSID·비밀번호로 자동 재접속 | 재접속 간격 최대 8초 ⚠️ + DHCP. 새 브로커라 retained가 없고, 진행자 앱이 새 `epoch`·`session_id: null`의 `floor_state`를 보내면 모두 세션 대기로 간다 | ❓ |
| 6 | 진행자 | 단말 목록에서 참여자가 다 붙었는지 확인하고 새 세션을 시작한다 | 대기열은 비어 있다. 참여자는 다시 요청한다 | ❓ |
| 7 | — | 이전 세션 로그는 고장 난 단말에 남는다 ⚠️(O-02) | | |

- 예비 단말이 없고 참여자 단말 하나를 진행자로 바꾸면 참여자가 한 명 줄어든다. 그 단말의 단말 번호는 그대로다(진행자 단말의 단말 번호가 바뀌어도 프로토콜은 `sender`만 보므로 문제없다).
- 목표 시간(D-28)은 3~6의 합으로 정한다. 지금 실측값이 하나도 없다 → T-OPS-01, 신규 T-OPS-05.
- 진행자 앱만 멈춘 경우는 교체가 아니다: 백엔드가 systemd로 다시 뜨면 새 `epoch`의 `floor_state`로 새 세션 대기가 된다(F-12 예외·경계).
- 운용 가이드(7.5)에 이 표를 그대로 싣는다(N-05-R6).

### 7.5 운용 가이드 목차

> 산출물 "단말 자동 배포 스크립트 및 운용 가이드" [명세 p.3]. 독자는 둘이다: **현장 진행자**(1~9)와 **관리자**(10~13). 글만 보고 개발자가 아닌 사람이 현장 세팅을 끝낼 수 있어야 한다(신규 T-E2E-04 ⚠️).

| # | 장 | 내용 | 관련 요구사항 |
|---|---|---|---|
| 1 | 구성품과 준비 | 단말·이어폰·마이크·충전기 목록, 라벨(단말 번호), 한쪽 귀만 막는 이어폰 착용 | C-16, §2.5 |
| 2 | 전원 | 배터리·어댑터 연결, 켜기, 끄기(전원 버튼 짧게 두 번, 빨간 불만 남으면 전원선 분리) | N-07, os-install §3 |
| 3 | 처음 설정 | 역할·언어 고르기, 진행자는 한 대만, 단말 번호 확인 | F-10, F-14-R13 |
| 4 | 세션 진행 | 세션 시작, 대기열 보기, 승인·회수, 끼어들기, 세션 종료 | F-07, F-09 |
| 5 | 표시 읽는 법 | LED 색·점멸, 화면 상태 문구(F-08 표 그대로) | F-08, F-11 |
| 6 | 이탈 경고 | 경고가 뜨면(진행자 쪽으로 이동), 신호 약함, 자동 재접속 | F-12 |
| 7 | 진행자 교체 | 7.4 표 | N-05-R4·R6 |
| 8 | 문제 해결 | 화면이 안 나옴, 소리가 안 남, 재부팅이 반복됨(`vcgencmd get_throttled`), 터치가 안 됨, 무선망이 안 보임 | N-06, N-07 |
| 9 | 로그 내보내기 | 세션 로그 꺼내기 | O-02, D-26 |
| 10 | 이미지 만들기·굽기 | 7.1 절차, 설치 스크립트 사용법, 단말 번호 쓰기 | N-05-R5, §7.1 |
| 11 | 버전 확인 | 버전 대조 스크립트 실행과 결과 읽기 | N-08-R10 |
| 12 | 원격 접속 | 7.6 | §7.6 |
| 13 | 안전 수칙 | 양쪽 귀를 막지 않는다, 배터리·발열 주의 | C-16, N-07 |

- 위치·형식(저장소 `docs/` 아래 Markdown? 인쇄본?)은 D-96 ⚠️. 작성은 로드맵 W6(11/16~)이다.

### 7.6 원격 접속

| 상황 | 방법 | 근거 |
|---|---|---|
| 개발 중 | 세 대 모두 `SSAFY_202`(MAC 등록 필요)에 붙어 있고 노트북에서 SSH로 들어간다. 멘토가 SSH로 Pi 개발 환경을 갖춘 것을 확인했다 | [실측 10/19], [멘토 #2], os-install §4·§6 |
| 접속 도구 | Windows PowerShell의 `ssh`. WSL2에서는 휴대폰 핫스팟 대역(`172.20.10.x`)으로 `No route to host`가 났다. Windows에서 `ssafy-0N.local` 이름이 잡히지 않아 IP로 접속했다(10/15) | [실측 10/15] os-install §4 |
| 인증 | 노트북 공개키를 `~/.ssh/authorized_keys`에 등록해 비밀번호 없이 접속. 다시 구운 카드는 호스트 키가 바뀌므로 `ssh-keygen -R <주소>` | os-install §4·§8 |
| sudo | **비밀번호를 묻는다**(1·2호기 `sudo -n true` 실패, 10/15). 원격 배포 스크립트는 이것을 전제로 짠다: `ssh -t`로 비밀번호를 한 번 넣거나, 특정 명령만 비밀번호 없이 허용하거나, root 작업을 이미지 제작 때 끝낸다 → D-78 | [실측 10/15] version-pin §5 |
| 운용 중(오프라인) | SSAFY_202가 없다. 노트북을 진행자 무선망에 붙여 SSH로 들어간다. 노트북이 STA 한 자리를 차지하므로 동시 접속 시험(T-NET-11)에 셈한다. 참여자 단말의 주소는 DHCP로 바뀌므로 진행자 단말의 DHCP 리스 목록에서 찾는다(파일 위치 ❓) | F-14-R6, [조사] wifi-softap §4·§5 |
| 진행자 단말을 AP로 쓰는 동안 | 그 단말은 SSAFY_202에 동시에 붙지 않는다(AP 전용). 유선 LAN으로 개발망에 붙이면 무선망에 인터넷 경로(NAT)가 생길 수 있으므로 T-NET-12·N-01 시험 때는 뽑는다 ⚠️ | F-14-R7, N-01-R4 |
| 운용 이미지의 개발망 프로필 | SSAFY_202·휴대폰 핫스팟 프로필이 남아 있으면 참여자가 그쪽에 붙을 수 있다 → D-73 | F-14-R12 |

- 비밀번호(사용자, 무선망)는 문서와 Git에 적지 않는다(os-install).
- 인터넷 원격 서비스(Raspberry Pi Connect)는 끈다(os-install §2, N-01).

### 7.7 배포 — 이미 구운 단말에 새 버전 넣기

> 산출물 "단말 자동 배포 스크립트"의 나머지 절반이다. §7.1은 새 저장장치에 이미지를 만드는 절차이고, 이 절은 운용 중인 단말에 새 백엔드 코드·화면 앱 `dist/`·모델·용어집을 넣는 절차다. 방법은 D-94 ⚠️ (콜드 리드에서 더함).

| # | 요구 |
|---|---|
| 1 | 배포는 노트북에서 스크립트 하나로 모든 단말에 같은 버전을 넣어야 한다(N-08-R2). 단말마다 손으로 고치지 않는다. |
| 2 | 배포 뒤 각 단말의 앱 버전(`device_info.app_version`)·용어집 해시·모델 파일 해시가 같아야 하고, 진행자 화면이 다른 버전을 경고해야 한다(F-13-R9, D-84). |
| 3 | 배포는 인터넷 없이 된다(N-01-R2). 노트북이 SSAFY_202 또는 진행자 무선망에 붙어 SSH로 보낸다(§7.6). |
| 4 | sudo가 필요한 변경(시스템 유닛·apt 패키지)은 배포에 넣지 않고 이미지 재제작(§7.1)으로 한다 ⚠️ (D-78). |
| 5 | 배포 중인 단말은 사용자 서비스를 멈췄다가 다시 시작한다. 세션 중에는 배포하지 않는다. |

후보(D-94): ① `deploy.sh` — `rsync`로 코드·`dist/`·용어집·모델을 사용자 경로에 복사하고 사용자 서비스를 다시 시작 ② 단말에서 `git pull`(저장소 접근이 필요해 오프라인 운용과 맞지 않음) ③ 매번 골든 이미지를 다시 굽기(느림). 추천: 개발 중 ①, 최종 시연 전 ③ ⚠️.

---

## 8. 제약과 가정

### 8.1 제약 — 명세서가 고정한 것 (바꾸려면 멘토 승인 필요)

| ID | 제약 | 원문 근거 | 비고 |
|---|---|---|---|
| C-01 | 인터넷·외부 API 없이 완전 오프라인. 인터넷은 **초기 셋업 때 모델 다운로드**에만 쓴다 | [명세 p.1 목표, p.3] | N-01 |
| C-02 | 모든 AI 처리는 단말의 **CPU**에서 한다 | [명세 p.3] | 멘토는 AI 가속 HAT·양자화를 "오히려 환영" [멘토 #1]. 지연 목표 미달 시 대안 → D-15 |
| C-03 | 기반 오픈소스 `google-gemma/gemma-translator`(Apache-2.0)를 **포크해 확장**한다 | [명세 p.2] | 제공 소스코드는 이것뿐 [멘토 #1] |
| C-04 | LLM 런타임 **LiteRT-LM**(XNNPACK CPU 가속), 번역 모델 **Gemma 4 E2B**(유효 2.3B, `.litertlm`, 피크 메모리 약 1.4GB) | [명세 p.2] | 이식 실패 시 llama.cpp + GGUF 대체 허용 여부 → D-14 |
| C-05 | ASR **Moonshine ASR**, TTS **Moonshine-voice, Kokoro TTS**(스트리밍 합성) | [명세 p.2] | **라이선스로 사용이 제한되면 대체 가능** [멘토 #2]. 라이선스 서류를 멘토에게 이메일로 보내 검토받는다. 품질 때문의 대안은 승인 필요 → D-12, D-13 |
| C-06 | 무선망: **진행자 단말의 Wi-Fi SoftAP**(hostapd + dnsmasq), Pi 5 **내장 Wi-Fi만**, 추가 통신 모듈 없음 | [명세 p.2] | NetworkManager로 대체 **허용** [멘토 #1] → D-16 |
| C-07 | 단말 간 통신: **MQTT(mosquitto) pub/sub** — 발화 원문 배포, 발언권 요청·승인·회수 | [명세 p.2] | |
| C-08 | GPIO: **gpiozero**(물리 버튼 입력, RGB LED 출력) | [명세 p.2] | |
| C-09 | DB: 팀 자체 선정(SQLite 등 경량 DB) | [명세 p.2] | → D-24 |
| C-10 | 개발 언어: Frontend **TypeScript(React + Vite)** / Backend·AI **Python** / 배포 자동화 **Shell Script** | [명세 p.2] | |
| C-11 | 화면 앱: React + Vite, 소형 디스플레이 대응, **Chromium 키오스크 모드** | [명세 p.2] | |
| C-12 | Backend: Python(**HTTP + WebSocket, MQTT 클라이언트, GPIO 제어**) | [명세 p.2] | |
| C-13 | OS: **Raspberry Pi OS 64-bit, 전 단말 동일 이미지**. 배포: **systemd 자동 등록** | [명세 p.2] | N-05 |
| C-14 | 저장소: **SSAFY GitLab**(GitHub 불가) | [명세 p.2, p.3] | |
| C-15 | 하드웨어(공통): Raspberry Pi 5(8GB) **3대 이상**, 480x320 터치 디스플레이, 물리 버튼, RGB LED | [명세 p.2] | 보유 현황 §2.5 |
| C-16 | 윈드스크린 장착 핀마이크(풍절음 대응), 단일 이어폰 또는 골전도 헤드셋. **양쪽 귀를 다 막으면 안 된다**(안전) | [명세 p.2] | |
| C-17 | 리튬이온 배터리 팩 + **5V 5A 이상** 부스트 모듈(추론 순간 전류) | [명세 p.2] | N-07 |
| C-18 | 교보재: 마이크와 충전기만 변경 가능, 고장 나면 바로 구매 [멘토 #1]. 신청 장비 외 임의 추가·전기 커스터마이징 금지, 훼손 시 수령자 부담(교보재 규정) | [멘토 #1], 리스크 R-18 | 버튼·LED 배선은 실습코치 확인 후 |
| C-19 | **기업이 데이터를 주지 않는다.** 평가용 한·영 문장, 현장 소음 녹음, 할루시네이션 블랙리스트, 용어집 항목을 팀이 직접 만든다 | [명세 「제공 가능 여부」 데이터 N] | 용어집은 **우선 AIHub 데이터**를 쓰고, 모델이 쓸 만해지면 현장을 찾아가 용어를 정한다 [멘토 #2]. 평가 문장·현장 소음 출처는 미정 → D-29 |

### 8.2 가정 — 설계가 기대고 있는 전제

| ID | 가정 | 근거 | 깨지면 |
|---|---|---|---|
| A-01 | 동시에 말하는 사람은 1명이므로 단말마다 번역은 항상 1건씩만 처리한다 | [명세 p.3] | F-07이 동시 발화를 막는 한 유지된다 |
| A-02 | 운용 범위는 근거리 약 10m, 시연은 30분 내외 | [명세 p.2, p.3] | N-06, F-14 |
| A-03 | 단말 수는 10대 내외, 실기기는 최소 3~4대 | [멘토 #1] | N-03 |
| A-04 | 통신 계층을 MQTT로 추상화해 두면 링크만 바꿔 LoRa 등으로 확장할 수 있다 | [명세 p.3] | O-05 |
| A-05 | 단말들의 시계는 서로 맞지 않는다(오프라인이라 NTP 없음). 단말 간 순서·시간 비교에 각 단말의 시각을 쓰지 않는다 ⚠️ | [floor-control 이론 §5.1], 리스크 R-12 | 지연 측정은 한 단말 기준 또는 진행자 단말 시계 기준 → D-25 |
| A-06 | 참여자는 버튼 하나로만 조작하고, 화면 터치가 필요한 것은 부팅 설정뿐이다. 진행자는 버튼 + 화면 터치를 쓴다 ⚠️ | 명세 F-08·F-09·F-10 | 터치가 안 되면 화면 앱은 표시 전용 + 버튼 조작으로 축소(R-14) |
| A-07 | 같은 언어 단말끼리는 번역 없이 TTS만 한다 | [명세 p.3] | F-02 |

---

## 9. 선택 기능 (O-01 ~ O-05)

명세 "추가 구현기능"이다 [명세 p.2]. 필수 기능(F, N)이 M4 완료 기준을 통과한 뒤 아래 우선순위로 착수한다. 우선순위는 [traceability.md](traceability.md)를 따른다.

| 우선 | ID | 원문 | 최소 범위 (v1) | 의존 | 미정 |
|---|---|---|---|---|---|
| 1 | O-02 | 세션 종료 후 대화 로그(원문·번역문) 저장 및 내보내기, 발화자 구분 표시(알림음·보이스 구분) | 단말마다 세션별 로그 파일 저장(§6.3), 진행자 화면에서 내보내기(USB 메모리 복사 ⚠️). 발화자가 바뀔 때 짧은 알림음 | F-04, F-11, §6 | D-26 내보내기 방법, D-27 알림음·보이스 구분 방식 |
| 2 | O-05 | LoRa 등 저전력 광역 통신 링크로의 확장 (대열이 길어지는 경우 대응) | **설계 문서만**: 전송 계층 추상화(§5.1 IF-M00)와 LoRa 대역폭으로 발화 원문 텍스트를 보낼 수 있는지 계산 | A-04 | — |
| 3 | O-01 | GPS 기반 지점 콘텐츠(주요 지점 도달 시 사전 번역 해설 자동 로드), 해설 대본 사전 번역·캐싱 | 착수 시 별도 카드 작성 | GPS 모듈(교보재 규정 C-18) | — |
| 3 | O-03 | 추가 언어 지원(중국어·일본어 등) | 언어 코드를 하드코딩하지 않는다(F-02-R6)는 것까지만 v1에서 지킨다 | F-01·F-02·F-03 모델 | — |
| 3 | O-04 | 단말 케이스 3D 프린팅 및 배터리 일체형 휴대 구조 | 마지막 주 여유 시 [멘토 #1 "기능 먼저"] | N-07 | — |

> O-02, O-03을 나중에 넣기 쉽도록 v1에서 지킬 것: 발화 원문·번역문을 화면에 표시할 때 같은 데이터로 로그도 남길 수 있게 메시지 구조를 둔다(§6.3), 언어 목록은 설정값으로 둔다.

---

## 10. 결정 필요 목록

> **우리가 정해야 할 것 전부.** 카드와 절에 ❓ `D-xx`로 걸린 것을 모았다. 결정되면 이 표의 상태를 "결정됨"으로 바꾸고, 추천 칸에 결정과 출처(`[멘토 #N]`, `[결정 MM/DD 회의]`)를 적은 뒤 해당 카드의 ⚠️를 지운다.

### 10.1 읽는 법

| 칸 | 뜻 |
|---|---|
| 결정 주체 | **멘토**(명세 해석·대안 승인), **팀**(회의), **트랙 담당**(그 트랙이 정하고 알림), **실측**(재 보고 정함). 여럿이면 함께 적었다 |
| 기한 | 이 마일스톤 전에 정해야 그 마일스톤의 완료 기준을 시험할 수 있다 |
| 상태 | 열림 / 결정됨 / 보류(조건이 생기면 연다) |

번호 D-17~D-23과 D-36~D-79는 10/19 전체 초안을 쓰면서, D-80~D-96은 콜드 리드에서 나온 빈 곳으로 새로 붙였다. 모두 96개다.

### 10.2 결정 주체별

한 항목이 여러 주체에 걸치면 앞선 쪽(멘토 > 실측 > 팀 > 트랙 담당)에 묶었다. "멘토 공유"(알리기만 함)는 멘토 결정으로 치지 않았다.

| 결정 주체 | 개수 | 항목 |
|---|---|---|
| 멘토 | 17 | D-01, D-02, D-03, D-05, D-07, D-09, D-12, D-13, D-14, D-15, D-17, D-18, D-34, D-49, D-57, D-71, D-74 |
| 팀 | 36 | D-04, D-06, D-10, D-11, D-16, D-19, D-20, D-22, D-24, D-25, D-26, D-27, D-28, D-29, D-30, D-31, D-32, D-33, D-39, D-40, D-48, D-51, D-52, D-60, D-61, D-62, D-66, D-76, D-79, D-84, D-85, D-86, D-87, D-90, D-95, D-96 |
| 트랙 담당 | 32 | D-21, D-23, D-36, D-42, D-43, D-44, D-45, D-46, D-47, D-50, D-54, D-55, D-56, D-63, D-64, D-67, D-68, D-69, D-72, D-73, D-75, D-77, D-78, D-80, D-82, D-83, D-88, D-89, D-91, D-92, D-93, D-94 |
| 실측 | 11 | D-08, D-35, D-37, D-38, D-41, D-53, D-58, D-59, D-65, D-70, D-81 |

### 10.3 기한별

| 기한 | 개수 | 항목 |
|---|---|---|
| 즉시 (W2) | 4 | D-01, D-48, D-79, D-90 |
| M1 | 31 | D-05, D-11, D-12, D-13, D-14, D-23, D-25, D-29, D-30, D-31, D-33, D-35, D-36, D-37, D-39, D-41, D-42, D-44, D-45, D-47, D-49, D-55, D-62, D-68, D-69, D-71, D-74, D-75, D-80, D-82, D-83 |
| M2 | 25 | D-07, D-08, D-16, D-22, D-32, D-38, D-40, D-43, D-50, D-53, D-54, D-59, D-60, D-61, D-64, D-66, D-72, D-76, D-77, D-78, D-81, D-86, D-92, D-93, D-94 |
| M3 | 23 | D-02, D-03, D-04, D-06, D-09, D-10, D-17, D-18, D-21, D-34, D-51, D-52, D-56, D-57, D-63, D-65, D-73, D-84, D-85, D-87, D-88, D-89, D-91 |
| M4 | 10 | D-19, D-20, D-24, D-28, D-46, D-58, D-67, D-70, D-95, D-96 |
| 보류·조건부 | 3 | D-15, D-26, D-27 |

### 10.4 전체 목록

| D | 질문 | 선택지 | 추천 | 근거 | 결정 주체 | 기한 | 영향 요구사항 | 상태 |
|---|---|---|---|---|---|---|---|---|
| D-01 | 중간 점검 날짜는 언제인가 | 로드맵 가정 10/30 / 멘토가 정한 날 | 멘토 답을 받아 M1을 옮긴다 | 로드맵 M1이 가정이다 | 멘토 | 즉시 (#02) | §1.5, §11.1, F-02 | 열림 (#02에서 답 없음 → #03) |
| D-02 | 진행자 우선권을 어떻게 구현하나 | ① 진행자가 버튼을 누르면 현재 발언을 즉시 회수하고 진행자가 말한다(끼어들기) ② 대기열 맨 앞에 넣기 ③ 승인·회수 권한만 | ① | 명세 "진행자가 승인·회수 및 우선권 보유", ADR-0002 proposed | 멘토 | M3 | F-07-R12·R13, F-08, F-06, D-31 | 열림 (#02에서 답 없음 → #03) |
| D-03 | 진행자 발언에도 무입력 10초 시간 초과를 적용하나 | 적용 / 미적용 | 적용 | 멘토 기준 "마이크 무입력 10초"에 발언자 구분이 없다(floor-control Q2) | 멘토 | M3 | F-07-R10, F-08 | 열림 (#02에서 답 없음 → #03) |
| D-04 | 회수·끊김 뒤 마이크가 닫히기까지 허용 시간 | 0.5초 / 1초 / "즉시"(수치 없음) | 1초 이내. 참여자 단말이 발언권 상태를 받은(또는 끊김을 감지한) 시각부터 자기 시계로 잰다 | T-FLOOR-03 "즉시"가 비수치, 단말 간 시계 비교 금지(A-05) | 팀 | M3 | F-07-AC3, F-08, T-FLOOR-03 | 열림 |
| D-05 | 발화를 자르는 쉼 길이와 발화 최대 길이 | 쉼 300~700ms 후보, 최대 15초 기본 | ③ 실측으로 정하고 멘토에게 알린다 | ADR-0001, [조사] 쉼 후보 범위 | 트랙 담당(③ 차서영) 실측 + 멘토 확인 | M1 | F-01, F-04, N-02 | 열림 |
| D-06 | 진행자 화면 조작(승인·회수·세션)의 경로 | ① 백엔드 상태 머신에 바로 ② MQTT로 자기 브로커를 거쳐 | ① | mqtt-protocol §3. 이벤트 큐 하나에 넣는 원칙은 같다 | 팀 | M3 | F-07-R3, F-09, §5.2 | 열림 |
| D-07 | 승인·회수를 별도 메시지로 둘까, 발언 번호는 누가 매기나 | ① `floor_state` 하나 + `change.kind` ② `floor_grant`·`floor_revoke` 별도 | ①, 발언 번호(`turn`)는 진행자가 발급 | 토픽이 다르면 MQTT가 순서를 보장하지 않는다(MQTT 5.0 §4.6). mqtt-protocol v1 | 팀 (#02 멘토 리뷰 반영) | M2 | F-04-R3, F-07, IF-M02~M06 | 열림 (v1 제안) |
| D-08 | 순서·중복·발언권 검증 규칙 | 메시지 ID uuid4 / 조합 · 번호 건너뜀 기다림 / 안 기다림 · 발언권 없는 단말 발화 버림 / 재생 · 발화가 `grant`보다 먼저 오면 보류 / 검사 생략 | uuid4는 로그용, 중복 제거 키는 (세션, 발언 번호, 발신 단말, 발화 번호). 건너뛰면 기다리지 않음. 발언권 없는 단말 발화는 버리고 로그. 도착 순서 역전은 T-NET-06에서 관측되면 보류를 넣는다 | mqtt-protocol §6 | 팀 (실측) | M2 | F-04-R5·R6, §5.1 | 열림 |
| D-09 | 잠깐 끊겼다 돌아온 단말의 놓친 발화 | 화면 텍스트만 / 음성까지 재생 / 버림 | 화면에 "놓친 발화 N건", 음성은 지금 발화만 | Session Expiry 60초 동안 브로커가 QoS 1 메시지를 보관한다(mqtt-protocol §5) | 멘토 | M3 | F-04, F-11, F-12 | 열림 (#02에서 답 없음 → #03) |
| D-10 | 자기 발화 원문을 자기 화면에 보이나 | 보임 / 안 보임 | 보임. 말한 사람이 받아 적힌 내용을 보고 틀리면 다시 말한다 | — | 팀 (⑤) | M3 | F-05-R4, F-11 | 열림 |
| D-11 | 단말 번호 형식 | `ssafy-NN`(지금 호스트 이름) / `tr-01`(용어집 예시) / 정수 | `ssafy-NN` 하나로 통일. 호스트 이름·MQTT Client ID·`sender`·물리 라벨이 모두 같은 값. GLOSSARY 예시를 고친다 | version-pin V-4, 문서마다 형식이 다름(부록 C) | 팀 | M1 | F-05-R3, F-10-R5, §5.1, §6.1 | 열림 |
| D-12 | 한국어 ASR 모델 | Moonshine `tiny-ko`(비스트리밍, Community License) / sherpa-onnx zipformer 한국어(스트리밍) / 기타 | Pi 5 실측(CER·지연·RTF·메모리, T-ASR-01·08) 뒤 결정 기록(ADR). 라이선스 때문이면 대체 가능 [멘토 #2] | C-05, R-04, [멘토 #2] 라이선스 서류는 이메일로 검토 | 멘토 (라이선스·대안 승인) + ③ 실측 | M1 | F-01, N-02, N-04 | 열림 (라이선스 서류 검토 대기) |
| D-13 | 한국어 TTS 모델 | Moonshine-voice `ko-kr`(MeloTTS 기반) / Supertonic 3 / Piper kss | Pi 5 실측(RTF·첫 음성·청취·명료도, T-TTS-01·04) 뒤 결정 기록(ADR). 라이선스 때문이면 대체 가능 [멘토 #2] | Kokoro에 한국어 음성이 없다(R-04), [멘토 #2] | 멘토 (라이선스·대안 승인) + ④ 실측 | M1 | F-03, N-02 | 열림 (라이선스 서류 검토 대기) |
| D-14 | 이식 실패 시 llama.cpp + GGUF(같은 Gemma 4 E2B) 대체를 허용받나 | 허용 / 불허 | 허용을 요청한다. 다만 공개값(decode 약 4 tok/s, 메모리 4.4GB)으로는 1순위 대안이 약하다 | C-04, [조사] porting-checklist | 멘토 | M1 | F-02, N-02, N-08 | 열림 (#02에서 답 없음 → #03) |
| D-15 | 지연 목표 미달 시 AI 가속 HAT을 쓰나 | 쓰지 않음 / 검토 | 지연 실측 뒤 검토. Hailo는 Gemma 4를 지원하지 않는다 | C-02, 멘토 "가속 HAT·양자화 환영" | 팀 + 멘토 | M1 이후 | N-02 | 보류 |
| D-16 | 무선망 방식 | hostapd + dnsmasq / NetworkManager 핫스팟 | NetworkManager | 멘토 허용, 이미지에 설치됨(1.52.1), mqtt-protocol의 브로커 주소 `10.42.0.1`이 전제 | 팀 (인프라) | M2 (구성 작업 전, 전환 시험은 M4) | F-14, C-06, §5.1, §7 | 열림 |
| D-17 | 멘토의 "10초 이상, 재시도 3회"를 어떤 방식·값으로 맞추나 | ① Keep Alive 6초 + Will Delay 3초(약 6~12초) ② 앱 하트비트 3초 × 3회(9~12초) ③ Keep Alive 8초 + Will Delay 6초(약 10~18초) | **① 유지.** T-NET-03에서 10회 재서 들쭉날쭉하면 ②. 멘토가 "적어도 10초"라고 답하면 ③ | [멘토 #1], mqtt-protocol §5, [조사] mqtt-deep-dive §4. #2에서 물었으나 답 없음 | 멘토(해석) + 실측(값) | **M3** (F-07-R11이 쓴다) | F-12-R1·R2, F-07-R11, F-07-AC6, §5.1.7, T-NET-03 | 열림 |
| D-18 | 이탈 경고를 진행자 화면에만, 아니면 끊긴 본인 단말에도 띄우나 | 진행자 화면만 / 양쪽(본인은 화면 + LED) | **양쪽.** 본인은 화면 문구 + 빨강 점멸 ⚠️ | scenarios 열린 질문 9. #2에서 물었으나 답 없음 | 멘토 | M3 (멘토링 #03) | F-12-R4·R7, F-08, F-11 | 열림 |
| D-19 | RSSI 사전 경고를 v1에 넣나, 진행자에게도 보이나 | ① 안 넣음 ② 참여자 화면만 ③ ② + 참여자가 RSSI를 QoS 0으로 주기 발행 → 진행자 화면 ④ ② + 진행자가 `iw … station dump`로 직접 읽음 | **② 먼저**(T-NET-13 실측 뒤), 진행자 표시는 여유 시 ③(LoRa와 일관) | [멘토 #1] "보조", [조사] wifi-softap §7 | 팀(① + 인프라) | M4 | F-12-R12, IF-M00, §5.5 추가 후보, T-NET-13 | 열림 |
| D-20 | 진행자 Pi 전체 다운과 진행자 앱만 다운을 참여자 화면에서 다르게 보이나 | 같은 문구 / 다른 문구 | **같은 문구**("진행자와 연결 끊김"), 구분은 로그에만 ⚠️. 참여자가 할 일(기다림)이 같다 | [조사] mqtt-deep-dive §5, 안건 2 ① F-12 Q2 | 팀(⑤) | M4 | F-12-R11, F-11 | 열림 |
| D-21 | 단말 번호 중복·진행자 둘을 어떻게 알아채나 | 중복: ① `device_info`에 부팅마다 바뀌는 값(`boot_id`) 또는 MAC을 넣어 진행자가 비교 ② 입장 전 임시 Client ID로 접속해 내 번호의 `presence`가 online인지 확인 ③ `presence` online/offline 반복 횟수로 추정 / 진행자 둘: ④ 진행자 입장 전 같은 SSID 스캔 ⑤ `device_info` role=moderator가 다른 sender에서 오면 경고 | 중복 **② + ①**, 진행자 둘 **④ + ⑤** ⚠️ | 같은 Client ID는 브로커가 먼저 것을 끊음(MQTT 5.0 §3.1.4), 두 진행자는 각자 무선망을 열어 같은 브로커에서 안 만날 수 있음(ADR-0005) | 트랙 담당(① A-8) + ⑥ | M3 | F-09-R7, F-10-R5·R8, F-05-R3, IF-M01 | 열림 |
| D-22 | 10대 부하에서 전달 지연의 합격 수치 | 기록만(현행 T-NET-06) / p95 상한 | **p95 ≤ 0.5초 잠정 ⚠️**, 첫 측정 뒤 확정 | N-02 예산의 4분의 1(팀 제안, 근거 약함) | 팀(①) | M2 (첫 측정) | N-03-R4, T-NET-06, T-E2E-03 | 열림 |
| D-23 | 화면 → 백엔드 명령을 WS로만 / HTTP + WS, snapshot 형식, ws-events.md 확정 시점 | ① 발언권·세션 명령 WS + 설정·내보내기 HTTP ② 명령 전부 HTTP POST, 이벤트 WS ③ 전부 WS | **①** (`protocol.ts`가 이미 WS 명령), 명령에 `cmd_id`, 거부만 응답. 재연결 상한 2초 | [조사 WS §1·§4], [조사 UI §4], 브랜치 -15 | 트랙 담당(⑥ 정의, ⑤ 사용) | M1 (W2 안에 ws-events.md v1) | §5.2 전체, F-09-R3, F-11-R12 | 열림 |
| D-24 | DB | SQLite / JSON Lines 파일 / 없음 | SQLite는 세션 로그에만. 설정은 단말 설정 파일(D-33) | C-09 | 팀 (⑥) | M4 | §6, O-02 | 열림 |
| D-25 | 지연 측정 시계 기준 | A 한 단말 루프백 / B 구간별 로그 + RTT/2 / C chrony로 진행자 시계 동기 / D 노트북 한 대로 입력 음성과 이어폰 출력을 같이 녹음 ⚠️ | B는 항상 남기고, 끝-끝 지연은 A 또는 D | A는 F-05 때문에 시험 모드가 필요하다. C는 설정 부담 대비 이득이 적다. A-05, R-12 | 팀 | M1 | N-02, T-LAT-01 | 열림 |
| D-26 | 대화 로그 내보내기 방법 | USB 메모리 복사 / HTTP 다운로드 | M4 이후 결정 | O-02 선택 기능 1순위 | 팀 | M5 | O-02 | 보류 |
| D-27 | 발화자 구분(알림음·보이스) | 알림음 / 화자별 보이스 | M4 이후 결정 | O-02 | 팀 | M5 | O-02 | 보류 |
| D-28 | 진행자 교체 목표 시간 | 1분 / 2분 / 5분 | 잠정 2분, T-OPS-01 실측 뒤 확정 | 부팅·핫스팟·브로커·모델 로드·참여자 재접속(최대 8초 간격)·세션 시작 조작을 합친 값 | 팀 | M4 | N-05-R4, T-OPS-01 | 열림 |
| D-29 | 평가·시험 데이터(한·영 평가 문장, 현장 소음, 할루시네이션 블랙리스트)를 누가 어떻게 만드나 | 팀 작성 / 공개 자료(AIHub 등) / 기업 자료 | 평가 문장은 ②, 소음 녹음·블랙리스트는 ③. 공개 자료는 라이선스 확인 뒤. **용어집 초기 목록은 AIHub 데이터로 정해짐** [멘토 #2] | 기업이 데이터를 주지 않는다(C-19). #02에서 용어집만 답을 받음 | 팀 | M1 | N-04, F-13, T-ASR-03, T-MT-02 | 열림 (용어집 부분은 결정됨 [멘토 #2]) |
| D-30 | 무음 10초 타이머를 누가 쥐나 | ① 백엔드 B가 "무음 한도 도달"을 한 번 보냄 ② B는 말소리 있음/없음만, A가 시간을 잼 | ①. 한도 값(10초)은 A가 "마이크 열기" 지시에 실어 보낸다 ⚠️ | 규칙(값, 진행자 적용 D-03)은 A, 측정은 B(backend-split §9-1) | 팀 (상해·이정범·차서영) | M1 (착수 전) | F-07-R10, F-08, IF-C | 열림 |
| D-31 | 끼어들기로 회수될 때 지금 재생 중인 발화도 끊나 | 끊음 / 재생 대기 중인 것만 버림(현재 F-07-R13) | 끊는다. 진행자 말이 바로 나와야 끼어들기 뜻이 산다 | backend-split §9-2. TTS 중단 가능 여부(F-03)와 D-02에 달림 | 팀 | M1 (T-TTS-05 전) | F-07-R13, F-06, F-03 | 열림 |
| D-32 | 본인 반납 직전에 말한 마지막 발화를 보내나 | 보냄 / 버림(F-04-R4 문자 그대로) | 본인 반납이면 진행 중 발화의 ASR을 마치고 보낸 뒤 반납한다(발화 → 반납 순). 회수 4가지는 보내지 않는다 | backend-split §9-3. 수신 검증 4가 발언 번호 기준이라 늦게 와도 통과한다 | 팀 | M2 | F-04-R4, F-01, IF-M06 | 열림 |
| D-33 | 설정(단말 번호·역할·언어)을 어디에 두나 | 단말 설정 파일 / SQLite / 둘 다 | 단말 설정 파일 하나. 단말 번호는 이미지를 구운 뒤 한 번, 역할·언어는 화면에서 고르면 백엔드가 쓴다. 사용자 권한으로 쓸 수 있는 경로 ⚠️ | N-05-R1, backend-split §9-4, sudo가 비밀번호를 묻는다 | 팀 (이정범·손정민) | M1 | F-10, N-05-R1, §6.1, D-24 | 열림 |
| D-34 | 진행자 단말의 LED | ① 참여자와 같음(발언 중 초록, 그 밖 소등) ② ① + 대기열에 요청이 있으면 파랑 점등 ⚠️ | ②. 진행자가 화면을 보지 않아도 요청을 안다. 파랑은 참여자 패턴과 겹치지 않는다 | backend-split §9-5 | 팀 + 멘토 | M3 (mock) | F-08 | 열림 |
| D-35 | TTS 재생 큐 적체 한도 | 개수(예: 3개) / 기다린 시간(받은 시각 기준) | 시간 기준. 값은 실측, 후보 5초 ⚠️ | backend-split §5 "받은 시각으로 판정", §9-6 | 트랙 담당 (이정범·차서영) 실측 | M1 (T-TTS-08 전) | F-06, T-TTS-02 | 열림 |
| D-36 | `moonshine-voice`를 업스트림 고정 0.0.65로 쓸까, 문서 API 기준 0.1.5로 올릴까 | ① 0.0.65(업스트림·해시 그대로. 이벤트 API·스트리밍 TTS·`cancel_stream` 유무 ❓ → 없으면 분절·문장 단위 합성을 직접) ② 0.1.5(`add_audio`·Line 이벤트·`stop`·`say_stream`·`cancel_stream`·`models_from` 문서 기준, `server.py` 호출부 수정) | W2 안에 두 버전을 Pi에 깔아 필요한 API 유무를 표로 확인 → 0.0.65에 없으면 ②, 고정표 갱신 | extract-ai A1, tts-options 어긋남(생성자 vs 빌더), N-08 [멘토 #1 이식] | 트랙 담당(③④) + 인프라(고정표) | M1 (W2) | F-01-R13·R14, F-03-R2·R7, D-31, IF-A01·A03, N-08 | 열림 |
| D-37 | 영어 ASR 크기 | Medium Streaming 245M(WER 6.65%, Pi 5 802ms) / Small Streaming 123M(7.84%, 527ms) / Tiny Streaming 34M(12.00%, 237ms) [조사] | Small부터 실측. N-02 ② 구간이 크면 Tiny. 업스트림 기본 `medium-streaming-en`은 지연이 가장 큼 | asr-moonshine §3 | 실측(③) | M1 | F-01, N-02 | 열림 |
| D-38 | 할루시네이션 4중 방어의 값과 v1 범위 | `vad_threshold` 0.5/0.6/0.7 · 최소 길이 0.3/0.5초 · 에너지 임계(-45 dBFS 근처) · 반복 기준(n-gram 3회) · 블랙리스트 관리 주체 | 4중 방어 모두 v1에 넣고 값은 T-ASR-03·07·09로 정함. 블랙리스트는 ③이 관리, 문장을 더할 때 T-ASR-01·02 회귀 | audio-frontend §4, Barański 2025 | 실측(③) | M2 | F-01-R8~R11, N-04 | 열림 |
| D-39 | 모델 로드가 끝나기 전(부팅 직후) 단말은 발언권 요청·재생을 어떻게 다루나 | ① 세 워커가 준비될 때까지 화면 "준비 중", 버튼 무시 ② 요청은 받되 마이크를 열 때 ASR이 안 됐으면 경고 ③ 아무것도 안 함 | ① — 준비 상태를 B → A로 알리는 줄이 IF-C에 필요(설정 줄에 붙이거나 새 줄) ⚠️ | 업스트림 `start.sh` LLM 포트 최대 60초 대기, N-05-R4 교체 시간 | 팀(⑥·①·⑤·③④) | M1 | §5.3.6, IF-C, F-08, F-10, N-05-R4 | 열림 |
| D-40 | 발언권을 받은 단말에 앞사람 발화가 아직 재생 대기·재생 중이면 | ① 계속 재생(이어폰 소리가 자기 마이크로 새어 들 수 있음, ASR과 MT·TTS가 CPU를 나눔) ② 발언 시작 때 자기 단말 재생을 멈추고 남은 발화는 화면에만 ③ 재생 중인 것만 끝내고 재생 대기는 버림 | ①로 두고 실측(새어 듦·CPU 경합: T-ASR-08, T-LAT-05). 문제가 보이면 ② ⚠️ | 리스크 R-08 "발화 중에는 그 단말 MT를 쉰다" 전제와 다름 | 팀(③④·⑥) | M2 | F-01, F-06, N-02 | 열림 |
| D-41 | MT 호출 방식과 `litert-lm` 버전 | ① `litert-lm serve` + SSE(업스트림 구조, HTTP 한 단계 더) ② MT 워커 안 Python API `send_message_async`(HTTP 없음, 스레드 수 지정 ❓) / 0.13.1 vs 0.18.0 | 1~2주차 ①로 재현(M1 중간 점검), TTFT 비교(T-LAT-02) 뒤 이득이 있으면 ②. 버전은 0.13.1 고정, 실측 이득이 있을 때만 올림 | litert-lm §2.2, gemma-translator §8 | ② 권준선 실측 → 팀 | M1 | F-02, IF-A02, N-02, N-08 | 열림 |
| D-42 | 프롬프트·샘플링·문맥·출력 상한 | 템플릿 TranslateGemma 원형(약 70 LLM 토큰) / 축약형 · temperature 0 / 낮게 / 1.0 · 대화 발화마다 새로 / 직전 발화 문맥 · 출력 상한 원문 대비 비율 | 축약형 + temperature 낮게 + 발화마다 새 대화로 30문장 비교, 프롬프트 ID로 관리. 문맥은 품질 문제가 보일 때만 | porting-checklist §3A, litert-lm §6, mt-translategemma | ② | M1 | F-02-R4·R9·R12, N-02 ④ | 열림 |
| D-43 | 빈 출력·되풀이·시간 제한·워커 사망 때 | ① 재생 건너뜀 + 화면 "번역 실패" ② 원문을 TTS로(다른 언어라 뜻이 없음) ③ 1회 재시도 | ① (재시도는 지연만 늘린다). 시간 제한은 원문 길이 비례로 실측 뒤 | 빈 곳(extract-ai F-02) | ② + ⑤(표시) | M2 | F-02-R11, F-11, IF-A02 | 열림 |
| D-44 | 누가 이어폰에 소리를 내나 | ① moonshine `say_stream`이 TTS 워커에서 직접 재생 ② TTS는 PCM만, 백엔드 B가 출력 스트림 하나로 재생 | ② ⚠️ — 폐기·중단(D-31)·첫 음성 계측을 B가 한곳에서. 조각별 PCM이 충분히 빨리 나오는지 T-TTS-03에서 확인 | extract-ai T4, backend-split B-2 | ④ + ⑥ | M1 (W2) | F-03, F-06, IF-A03, D-31 | 열림 |
| D-45 | 번역문 조각 경계 | 최소 8/12/20자 · 최대 60/80자 · 쉼표 분할 여부 · 한국어 "~요/~다" 경계 · 같은 언어 원문도 나누나 | 출발값 12/80, 쉼표 + 공백 분할, 같은 언어 원문도 같은 규칙. 첫 음성 지연과 청취(T-TTS-03·04)로 조정 | on-device-llm-inference §8, SpeakStream | ④ + ② | M1 | F-03-R3, F-02-R5, N-02 ⑤ | 열림 |
| D-46 | 출력 음량을 누가 어떻게 정하나 | ① 설정 파일 고정값 ② 화면 앱에서 조절 ③ 버튼 조작(길게 누르기 등) | ① + 현장 실측(T-TTS-07). 화면 조절은 여유가 있을 때 | 명세에 음량 조절 없음, 업스트림 볼륨 API 있음 | ④·⑥·⑤ | M4 | F-03-R8, N-04-R10 | 열림 |
| D-47 | TTS 재생 큐 항목 단위와 폐기 판정 지점 | ① 발화(재생 지시 하나) — MT 전에 판정 ② 번역문 조각 ③ PCM | ① — 항목 안에 상태·조각 버퍼, 적체·중단은 발화 단위. TTS 뒤에서 버리면 MT가 낭비 | digital-audio-basics §7, extract-ai F-06 Q2 | F-06 담당 + ④ | M1 | F-06-R3·R4, IF-C08 | 열림 |
| D-48 | F-06 카드·구현을 누가 맡나 | 이정범(backend-split B-6, 로드맵 역할표, scenarios S-08) / 차서영(traceability ④, 로드맵 W2 ④) / 나눔 | 나눔: TTS 재생 큐의 순서·폐기·중단 로직은 ⑥ 이정범, 합성·조각·중단 API는 ④ 차서영. **회의에서 확정** ⚠️ | 부록 C.3 | 팀 회의 | 10/19 회의 | F-06, F-03 | 열림 |
| D-49 | N-02 주 지표 정의와 목표 | 정의 ①~④(N-02 카드 표) · "1~2초"를 첫 음성 2초로 읽기 | 주 지표 = 말소리 끝 → 이어폰 첫 음성, 잠정 P50 ≤ 2.0초, P90은 첫 실측 뒤 | 리스크 R-02, speech-pipeline-latency §1, [멘토 #1]. #02에서 물었으나 답 없음 | **멘토** → 팀 | M1 | N-02, F-02, F-03, T-LAT | 열림 |
| D-50 | "측정 후 확정"인 ASR CER/WER·MT COMET/chrF·TTS 명료도를 언제 숫자로 | ① M1 첫 측정을 기준선으로 두고 M2까지 합격선 ② 끝까지 기록만 | ① | test-plan §1 "측정 후 확정" | 트랙 담당, 멘토 공유 | M2 | F-01-AC1·2, F-02-AC3, F-03-AC1·3 | 열림 |
| D-51 | 용어집 주입 형식·개수·매칭·방식·목표 | 형식 A/B/C · 최대 1/3/5 · 매칭 접두 일치 / 형태소(Kiwi) · 주입 / 번역 후 치환 · T-MT-02 95% 유지 / 조정 | A + 최대 5 + 접두 일치로 시작, T-MT-08 3모드 실험으로 ADR. 95%는 실험 뒤 조정 ⚠️(문헌 60~97%) | README-mt 시사점, [멘토 #1] | ② 실험 → 팀 ADR, 멘토 공유 | M3 (실험 W4) | F-13, T-MT-02 | 열림 |
| D-52 | 용어집 파일을 누가 고치고 모든 단말에 어떻게 같게 두나 | 편집: 팀(저장소) / 진행자 화면 / USB · 배포: 이미지 / 배포 스크립트 / MQTT · 세션별 교체 여부 · 버전 확인: 단말 정보에 해시 | 팀이 저장소에서 고치고 이미지·배포 스크립트로 넣음, 세션별 교체 없음, 해시를 단말 정보에 실어 진행자 화면 경고 ⚠️(① 확인) | §6.2.4, N-05 | 팀(②·인프라·①·⑤) | M3 | F-13-R8·R9, §6.2, IF-M01, §7 | 열림 |
| D-53 | N-04 합격 기준 | 절대 기준(SNR x dB에서 CER y%) / 상대 기준(조용한 실내 대비 증가폭) · 환각 "5분 0회" | 환각 0회/5분은 그대로, 정확도는 상대 기준으로 M2 첫 측정(T-ASR-09) 뒤 숫자로 ⚠️ | 빈 곳, Moonshine 한국어 SNR 20dB까지 | ③ 실측 → 팀, 멘토 공유 | M2 | N-04-R4, T-ASR-03·09 | 열림 |
| D-54 | 잡음 억제 채택·종류·위치, 캡처 샘플레이트 | 없음 / RNNoise / speexdsp / DeepFilterNet · VAD 앞 / 뒤 · 캡처 48kHz / 16kHz | 하드웨어 대책 먼저. 없음 vs RNNoise vs speexdsp를 T-ASR-09로 비교. 억제를 쓰면 48kHz 캡처 → 억제 → 16kHz | audio-frontend §3, digital-audio-basics §4 | ③ → ADR | M2 (W4) | N-04-R7, F-01, N-02 ① | 열림 |
| D-55 | 마이크·USB 오디오 인터페이스 사양과 장치 지정 | 마이크: 받은 클립 마이크 이어폰(지향성 ❓) / 카디오이드 핀마이크 + 퍼 윈드스크린 · 잭: 4극 하나 / 마이크·이어폰 분리 · 캡처 48kHz→16kHz / 16kHz 직접 · ALSA 직결 / PipeWire | 카디오이드 + 퍼 윈드스크린. USB 오디오 인터페이스가 도착하면 입력 규격에 맞춰 고르고, 장치는 카드 이름으로 지정, PipeWire(이미지에 있음) ⚠️. 마이크는 변경 허용 [멘토 #1]. 캡처 샘플레이트는 D-54에서 정한다 | audio-frontend §5, [멘토 #1] 지향성 | ③ 차서영 + ⑥ 이정범 + 실습코치(C-18) | M1 | N-04-R1, F-01, F-03-R5, IF-H03·H04 | 열림 |
| D-56 | 버튼·RGB LED의 최종 핀, LED 극성, 저항값, 부품 | 27~40번 핀 중 고름(§5.4.1). 예시: LED R·G·B = GPIO 5·6·13(29·31·33번), 공통 GND 30번 / 버튼 GPIO 26(37번), GND 39번 | 예시안 + **공통 음극** LED. 저항값은 부품 사양으로 계산 | 터치·커넥터가 1~26번 점유, 27~40번에 3.3V 없음 [실측 10/15] | 트랙 담당(⑥ 이정범) + 실습코치 확인(C-18) | M3 (11/10, 배선 전) | F-08-R1, IF-H01·H02, §6.1 공통 설정 | 열림 |
| D-57 | 모든 상태의 LED 패턴을 한 표로: 연결 끊김(빨강 점멸) vs 설정 오류(빨강 점등) 구분, 점멸 주기, 주황 색값, 저전압 표시 여부 | ① F-08 표 그대로(빨강 점멸=끊김, 빨강 점등=설정 오류, 저전압은 LED 안 씀) ② 설정 오류를 다른 색(예: 보라)으로 ③ 저전압도 LED로 | **①**, 점멸 0.4/0.4초·주황 (1.0,0.35,0.0)에서 시작해 실물로 조정 | SD §6 "설정 누락 LED 빨강", floor-control Q6 빨강 점멸 ⚠️(멘토 #2 답 없음), [조사 GP §6] | 트랙 담당(⑥) + 실측, 빨강 점멸은 멘토(#03) | M3 (mock), 실물 M4 | F-08-R7, F-08 표, F-10-R4 | 열림 |
| D-58 | 디바운스·최소 입력 간격·버튼 → LED 반응 목표·길게 누르기 | `bounce_time` 0.02~0.1초 / 최소 간격 0.2~0.5초 / 반응 목표 0.3초 / 길게 누르기 씀·안 씀 | 0.05초 / 0.3초 / 0.3초 / **안 씀** (실측으로 확정) | [조사 GP §3], 채터링 = "요청 → 즉시 취소" 버그 | 실측(⑥) | M4 | F-08-R3·R8, T-HW-06 | 열림 |
| D-59 | HDMI 출력 800x480과 패널·화면 앱 480x320을 어떻게 맞추나 | ① 출력을 480x320으로 고정(KMS `video=` ⚠️) ② 화면 앱을 800x480 기준으로 ③ 480x320 앱 + Chromium 배율 1.667 | **①을 먼저 시험, 안 되면 ③.** 화면 앱은 가로 480x320 그대로 | [실측 10/15] 800x480, 가로형 [멘토 #2], 안건 4-1 | 트랙 담당(⑤ 이승현) + 인프라(손정민) 실측 | M2 (11/4) | F-11-R13·R14, IF-H05, T-UI-09 | 열림 |
| D-60 | 터치를 켜면 뜨는 squeekboard를 끌까 | 끔(S3 Always Off) / 둠 | **끔.** 화면 앱에 글자 입력이 없다(단말 번호는 설정 파일) | [실측 10/15] 자동 표시 | 팀(⑤·인프라) | M2 | F-10-R11, IF-H05 | 열림 |
| D-61 | 참여자 화면 터치로도 요청·취소·반납을 받을까 | 받음(버튼과 같은 `Event`) / 받지 않음(물리 버튼만, A-06) | **받지 않음** ⚠️. 명세가 물리 버튼을 정했고, 화면이 작아 오탭 위험. 시안의 "요청 취소"·"발언 종료" 버튼은 뺀다. 버튼 고장 대비가 필요하면 다시 | 명세 F-08, A-06, 시안(-15)에 터치 버튼 있음, [조사 GP §6] | 팀 | M2 | F-08-R13, IF-W04, F-11 | 열림 |
| D-62 | 재부팅 때 역할·언어를 매번 고르나, 기억하나 | ① 매번 고름 ② 마지막 값 미리 선택 + "입장" 한 번 ③ 마지막 값으로 N초 뒤 자동 입장 | **②** ⚠️. 명세 "부팅 후 설정"을 지키면서 손이 덜 간다. 터치 고장 대비가 필요하면 ③ | 명세 F-10, N-05-R3 "설정 화면 입력은 예외", D-33 | 팀 | M1 | F-10-R3, T-UI-07 | 열림 |
| D-63 | 가로 480x320에 대기열 9명·현재 발언자·회수·세션·단말 목록·경고·최근 발화를 어떻게 넣나, 확인 창 | ① V2(왼쪽 현재 발언자, 오른쪽 대기열 스크롤) + 탭(단말 목록) ② V1(위 배너 + 아래 목록) ③ 대기열·단말 목록 탭 전환 / 확인 창: 세션 종료만 / 회수도 / 없음 | **①**, 현재 발언자·회수는 늘 보이게, **세션 종료만 확인 창** ⚠️ | [조사 UI §1] 한 화면 한계, 시안 V1·V2(-15) | 트랙 담당(⑤) | M3 | F-09-R2·R8·R12·R13 | 열림 |
| D-64 | 한글 글꼴을 어디서 가져오나 | ① 이미지의 시스템 글꼴(패키지 이름·버전을 version-pin에 기록) ② 화면 앱에 woff2 번들(Pretendard·Noto Sans KR, 라이선스, 서브셋) | **②** ⚠️ 이미지가 바뀌어도 같게 보인다. 시스템에 한글 글꼴이 이미 있으면 ①도 가능 | 시안은 Windows·macOS 글꼴 이름만 지정, Pi 이미지의 한글 글꼴 ❓, N-01-R3, [조사 UI §5] | 트랙 담당(⑤) + 인프라 확인 | M2 | F-11-R11, T-UI-08 | 열림 |
| D-65 | 화면에 무엇을 얼마나 크게: 최소 글자 크기, 터치 타깃, 최근 발화 개수, 영어 화면 문구(Host 등) | 글자: 주 텍스트 18~20px·상태 28px(조사) / 실물 판독으로 정함. 터치 타깃 약 10mm(약 65px, 패널 폭 74mm 가정 [조사]) | 조사값에서 시작해 **실물 1m 판독**으로 확정 ⚠️ | 시안은 11~13px가 많음, [조사 UI §1], D-59에 달림 | 트랙 담당(⑤) 실측 | M3 | F-11-R14·R15·R17, F-09-R13, T-UI-09 | 열림 |
| D-66 | 발언 중 화면의 "번역 미리보기"(내 원문을 상대 언어로)를 둘까 | 둠(발신 단말이 발언 중 MT 실행) / 뺌 | **뺌** ⚠️ | 명세·F-04-R7(발신 단말은 받는 쪽 언어를 신경 쓰지 않음)에 없음, 발언 중 MT로 CPU 경합(R-08) | 팀 | M2 | F-11, §5.2.10 | 열림 |
| D-67 | 세션 로그를 누가(전 단말/진행자만), 언제(계속/세션 끝), 얼마나(보관 한도) 남기나 | 전 단말 / 진행자만 · 계속 / 끝에 · 최근 N 세션 / 용량 | **전 단말, 계속 쓰기, 용량 상한** ⚠️ | 번역문은 받은 단말에만 생김, A-05 정렬 | 트랙 담당(⑥) | M4 | §6.3, O-02 | 열림 |
| D-68 | 모델 워커(ASR·MT·TTS)를 어떻게 띄우고 다시 띄우나 | ① 백엔드의 자식 프로세스, 죽으면 백엔드가 다시 띄움 ② 워커마다 systemd 유닛, 백엔드와 소켓으로 통신 | ① ⚠️ (6주 일정, 조사 문서 권장) | [조사] linux-systemd-deploy §2.3, python-backend §6, backend-split B-11 | 트랙 담당 (⑥ 이정범) | M1 | §2.3, §5.3.6, N-06-R4 | 열림 |
| D-69 | 백엔드 웹 프레임워크 | FastAPI / aiohttp | FastAPI ⚠️ (조사 문서 예제가 FastAPI, WebSocket·정적 파일 서빙 지원) | [조사] websocket-local §2, python-backend. 추출 보고서 공통 B 미정 | 트랙 담당 (⑥ 이정범) | M1 | §5.2, IF-W01 | 열림 |
| D-70 | 무선망 대역·채널, 고정할까 현장에서 바꿀까 | 2.4GHz(1/6/11) / 5GHz(36~48, 149~161) / 설정값으로 현장 변경 | **설정값으로 두고 기본 2.4GHz 6번 ⚠️**(도달 우선), T-NET-13 결과로 확정 | [조사] wifi-softap §1.2, 질문 2 | 인프라(실측) | M4 | F-14-R11, T-NET-13 | 열림 |
| D-71 | STA 9대가 30분 동안 버티지 못하면 | minimal 펌웨어 / 대역 전환 / 참여자 수 축소(멘토 협의) / USB Wi-Fi 동글(명세 "추가 통신 모듈 없음" 위반) | 대역 전환 → minimal 펌웨어 → 멘토와 시연 규모 협의. 동글은 마지막(멘토 #03 질문) | [조사] wifi-softap §2.1, R-07 | 실측 → 멘토 | M1 (T-NET-11 직후) | F-14-R1·R8, N-03-R1 | 열림 |
| D-72 | 같은 이미지에서 역할에 따라 핫스팟·mosquitto를 누가 어떤 권한으로 켜고 끄나 (sudo가 비밀번호를 묻는다) | ① 역할 저장 → 재부팅 → 부팅 때 root oneshot이 적용 ② systemd `.path` 유닛이 설정 파일 변경을 보고 root 서비스 실행 ③ polkit 규칙으로 이 사용자에게 진행자 유닛·NM 연결만 허용 ④ sudoers에 특정 명령만 비밀번호 없이 | ② 또는 ③ ⚠️ (백엔드는 설정 파일만 쓰고 root 일은 시스템 서비스가). 먼저 활성 데스크톱 세션에서 `nmcli` 핫스팟이 비밀번호 없이 되는지 실측. 막히면 ① | extract-network-system §5-3, [실측 10/15] sudo | 인프라 (손정민) + ⑥ | M2 | F-14-R10, N-05-R2·R3, F-10, §7.2 | 열림 |
| D-73 | 운용 이미지에 SSAFY_202·휴대폰 핫스팟 프로필을 남기나 | 지움 / `autoconnect no` / 우리 SSID의 `autoconnect-priority` 최상위 | **`autoconnect no` + 우리 SSID 최상위** ⚠️(개발 때 손으로는 붙을 수 있게) | [조사] wifi-softap §6 | 인프라 | M3 (골든 이미지 전) | F-14-R12, §7.1·§7.6, T-NET-14 | 열림 |
| D-74 | 배터리·5V 5A 부스트 모듈을 누가 언제 확보하고, 못 하면 N-07을 어떻게 닫나 | ① 기업(멘토) 구매분 대기 ② 팀 구매(실습코치 확인, C-18) ③ 어댑터 구성만 검증하고 시연도 어댑터 | ①·② 중 빠른 쪽, **PD 지원 모듈** 우선. M3까지 없으면 멘토에게 알린다([멘토 #2] "사양이 부족하면 알려 달라") | [명세 p.2·p.3], [멘토 #1] "구매 중", R-05, R-18 | 실습코치·멘토 → 인프라 | 결정 M1, 시험 M4 | N-07-R1·R4, T-HW-02, C-17, O-04 | 열림 |
| D-75 | Python 의존성을 해시로 어떻게 고정하나 | ① `pip-compile --generate-hashes`(aarch64 wheel) ② `uv` lock ③ 임시로 `--require-hashes` 제거 | ① 또는 ②. ③은 M1 전 임시로만 | [조사] porting-checklist §2-B | ② + 인프라 | M1 | N-08-R4·R6, T-OPS-06 | 열림 |
| D-76 | 복제 도구, 확정·업데이트 동결 시점, 사용자 이름(version-pin V-2·V-3) | 도구: `dd`·Imager 사용자 이미지 / `rpi-clone`(Pi 5·Trixie ❓) / 매번 설치 스크립트. 시점: M1 뒤 / M2 뒤. 사용자: 보드별 `ssafy-0N` / 공통 이름 | **`dd` + Imager, M2(2단말) 뒤 확정·동결, 사용자는 공통 이름(호스트 이름만 단말 번호)** ⚠️ | [조사] linux-systemd-deploy §5, R-16, version-pin V-2·V-3 | 인프라 + 팀(사용자 이름) | M2 | N-05-R1·R5, N-08-R3, §7.1 | 열림 |
| D-77 | 이미지를 구운 뒤 단말 번호를 어떻게 넣나 | ① PC에서 부트 파티션(FAT)에 파일 → 첫 부팅 oneshot이 반영 ② 첫 부팅 뒤 SSH 스크립트(sudo 비밀번호) ③ 화면 입력 | **①** | [조사] linux-systemd-deploy §6 대안, D-33 추천, cloud-init은 첫 부팅 1회(os-install §8) | 인프라 + ⑥ | M2 | F-10-R5, N-05-R1, §7.1 9단계, D-11 | 열림 |
| D-78 | 원격 배포·관리 때 sudo 비밀번호를 어떻게 다루나 | ① 매번 `ssh -t`로 입력 ② 특정 명령만 비밀번호 없이(sudoers) ③ root 작업은 이미지 제작 때만 | **③ + 필요할 때 ①** ⚠️. ②는 범위를 최소로 | [실측 10/15] version-pin §5 | 인프라 | M2 | §7.6, §7.1 | 열림 |
| D-79 | 화면 앱 통합 브랜치 `dev-front`를 쓸까 | ① 컨벤션대로 스토리 브랜치 → `develop` ② `dev-front` 통합 브랜치 → `develop`(컨벤션 문서 수정) | 회의에서 정한다. ②면 `dev-front`를 `develop`(10/19 병합분) 위로 올리고 컨벤션 §4에 적는다 | git-jira-convention §4, 브랜치 -15 `frontend/README.md` | 팀 | 즉시 (W2) | §12 화면 앱 작업, 화면 앱 MR | 열림 |
| D-80 | 모델 워커와 백엔드 B 사이의 프로세스 간 전달 방식(IPC)과 프록시 코드 담당 | ① `multiprocessing.Queue`(명령·이벤트 dict, PCM도 bytes로) ② `Pipe` ③ 유닉스 도메인 소켓 ④ 큰 오디오는 `shared_memory` | ①로 시작하고 PCM 전달이 첫 음성을 늦추면(T-TTS-03) ④ ⚠️. 프록시는 래퍼 담당(②③④), 워커 기동·재시작은 B-11 | [조사] speech-pipeline-latency §4, python-backend §6. 콜드 리드에서 나옴 | 트랙 담당 (②③④ + ⑥) | M1 | IF-A01~A03, F-01~F-03, F-06, N-02 | 열림 |
| D-81 | 앞 발화를 재생하는 동안 다음 발화의 번역을 미리 시작하나 | ① 순차(앞 발화 재생이 끝난 뒤 번역) ② 겹침(재생 중에 다음 발화 MT) | ② ⚠️ — 큐 대기(N-02 구간 ③')가 줄어든다. CPU 경합은 T-LAT-05로 확인 | F-06 동작, §5.3.4 "한 번에 하나". 콜드 리드에서 나옴 | 실측 (② + ⑥) | M2 | F-06-R1·R4, F-02-R7, N-02 | 열림 |
| D-82 | 발화 원문 최대 길이 | 500자(mqtt-protocol v1) / 300자 / 제한 없음 | 500자 유지, T-ASR-05(20초 넘는 낭독)로 확인 | mqtt-protocol §4.6, F-01-R4·R12. 콜드 리드에서 나옴 | 트랙 담당 (③ 확인 → ① 반영) | M1 | F-01-R12, F-04-R3, IF-M07 | 열림 |
| D-83 | 이미지 공통 설정 파일의 위치·형식·권한, 무선망 비밀번호 보관 | 위치: `/etc/e111/common.toml`(root 소유, 모두 읽기) / `/opt/e111/` / 코드 안 상수 · 비밀번호: 이미지 제작 때 Git 밖 파일에서 주입 / 팀 공용 보관처 | `/etc/e111/common.toml` 읽기 전용 + 비밀번호는 같은 폴더의 root 전용 파일, 원본은 팀 공용 보관처(인프라 관리) ⚠️ | §6.1 공통 설정 표, F-14-R3, N-05-R1. 콜드 리드에서 나옴 | 인프라 (손정민) + ⑥ | M1 | §6.1, F-02-R6, F-03-R8, F-12-R13, F-14-R3·R11 | 열림 |
| D-84 | 다른 단말의 오류(용어집 형식·버전, 모델·워커, 오디오 장치)를 진행자 화면에 어떻게 알리나 | ① `device_info`에 `glossary_hash`·`health`(오류 목록) 필드 추가(retained) ② 별도 토픽 `e111/v1/device/{n}/health` ③ 각 단말 화면에만 | ① ⚠️ — 진행자는 이미 `device_info`를 받는다. mqtt-protocol v1.1(WP-07)에 반영 | F-13-R6·R9, §5.2.2 `warnings`. 콜드 리드에서 나옴 | 팀 (① + ⑥ + ⑤) | M3 | F-13, F-01·F-03 예외, IF-M01 | 열림 |
| D-85 | 진행자 화면에 참여자 발언의 무음 경과를 보이나 | ① 보이지 않음 ② 발언 단말이 1초마다 QoS 0으로 무음 경과를 보냄 | ① ⚠️ — 트래픽·복잡도 대비 이득이 작다. 시간 초과는 반납 사유로 진행자 화면에 보인다 | F-09-R6, 시안 `silenceSec`. 콜드 리드에서 나옴 | 팀 (⑤ + ①) | M3 | F-09-R6 | 열림 |
| D-86 | 실행 중에 역할·언어를 바꾸는 방법 | ① 재부팅만(부팅 뒤 설정 화면에서 다시 고름) ② 세션이 없을 때 설정 화면 재진입 → 백엔드가 핫스팟·브로커·MQTT·워커를 다시 구성 | ① ⚠️ (v1 단순화). ②는 여유 시 | F-10-R12, §5.3.2(언어가 바뀌면 워커 재기동). 콜드 리드에서 나옴 | 팀 | M2 | F-10-R12, IF-W04 | 열림 |
| D-87 | 진행자 화면에서도 진행자 발언 시작·반납을 할 수 있게 하나 | ① GPIO 버튼만 ② 화면에도 "내가 말하기/반납" 버튼(IF-W04 `floor.moderator_toggle`) | ② ⚠️ — 버튼 부품이 아직 없고 GPIO가 실패해도 진행할 수 있다. 진행자는 원래 터치를 쓴다(A-06) | F-08-R6·R12, F-09. 콜드 리드에서 나옴 | 팀 | M3 | F-07-R12, F-09, IF-W04 | 열림 |
| D-88 | 내가 보낸 반납·취소가 반영되기 전 상태(`speaker` = 나)가 늦게 오면 | ① 그대로 덮어씀(마이크 다시 열림) ② 반납·취소를 보낸 뒤 그 명령이 반영된 상태(`change.device` = 나, 또는 다른 `turn`)를 받기 전까지 "발언자 = 나"로 마이크를 다시 열지 않음 | ② ⚠️ | F-07 낙관적 표시, §5.1.5 규칙 3·4. 콜드 리드에서 나옴 | 트랙 담당 (①) | M3 | F-07-R5, F-08-R3~R5 | 열림 |
| D-89 | 끊김 판정(Will Delay) 전에 돌아온 참여자 | ① retained 상태를 그대로 따름(발언 중이면 마이크 다시 열림) ② 발언 중이었으면 본인 반납을 보내고 대기로, 대기열이면 요청 중 유지 ③ 무조건 대기 | ② ⚠️ — 끊겼다 돌아와 갑자기 마이크가 열리지 않게 한다 | F-07 참여자 상태도, F-12-R2. 콜드 리드에서 나옴 | 트랙 담당 (①) | M3 | F-07-R5·R11, F-08, F-12-R10 | 열림 |
| D-90 | 백엔드 A·B 분담(backend-split)을 확정하나 | 제안대로 / 고쳐서 / 로드맵 원안(뼈대·가장자리) | 제안대로 확정하고 §13.3의 겹침을 같은 자리에서 정한다 | backend-split(10/15 제안), §2.3·§5.5 ⚠️. 콜드 리드에서 나옴 | 팀 (상해·이정범) | 즉시 (W2) | §2.3, §5.5, §12, §13 | 열림 |
| D-91 | 진행자 백엔드와 자기 브로커(`localhost`) 연결만 끊기면 | ① 세션 유지, 다시 붙으면 같은 `epoch`로 `floor_state`를 다시 발행(retained 복구) ② 새 `epoch` = 새 세션 | ① ⚠️. 끊긴 동안 버튼·화면 조작은 거부 | `persistence false`라 브로커가 다시 시작하면 retained가 사라진다(§5.1.8). 콜드 리드에서 나옴 | 트랙 담당 (①) | M3 | F-07-R4, F-12 | 열림 |
| D-92 | 우리 SSID STA 프로필의 자동 접속 정책과 참여자 접속 시점 | ① 부팅 때 자동 접속(진행자 역할이면 역할 적용 유닛이 끔) ② "입장" 뒤 백엔드가 요청해 접속 ③ 첫 부팅·설정 전에는 접속하지 않음 | ① ⚠️ — 전원만 켜면 붙는다(N-05-R3). 진행자 역할을 적용할 때 STA를 먼저 끄고 AP를 켠다 | F-10-R7 vs F-14-R4, §7.2. 콜드 리드에서 나옴 | 인프라 (손정민) + ⑥ | M2 | F-10-R7, F-14-R4·R13, §7.2 | 열림 |
| D-93 | apt 패키지 버전을 어떻게 고정하나(이미지 재현) | ① 골든 이미지(`dd`)로만 같게 하고 설치 스크립트 재실행 결과는 다를 수 있다고 적음 ② 우리가 더 설치하는 패키지는 버전 지정 + `.deb` 묶음 보관 ③ snapshot.debian.org 날짜 고정 | ① + ② ⚠️ | N-08-R1, N-05-R5, §7.1 2단계. 콜드 리드에서 나옴 | 인프라 (손정민) | M2 | N-05-R5, N-08-R1·R8 | 열림 |
| D-94 | 이미 구운 단말에 새 버전을 어떻게 넣나 | ① `deploy.sh`(rsync + 사용자 서비스 재시작) ② 단말에서 `git pull` ③ 매번 골든 이미지 다시 굽기 | 개발 중 ①, 최종 시연 전 ③ ⚠️ | §7.7. 콜드 리드에서 나옴 | 인프라 (손정민) + ⑥ | M2 | N-05, N-08-R2, F-13-R9 | 열림 |
| D-95 | N-06-R2 "스왑을 쓰면 안 된다"의 뜻 | ① 스왑을 끈다(zram 포함) ② 켜 두되 30분 동안 사용량 0 | ② ⚠️ — 끄면 메모리가 모자랄 때 바로 프로세스가 죽는다. `free`·`vmstat`로 30분 기록 | N-06-R2. 콜드 리드에서 나옴 | 팀 (인프라) | M4 | N-06-R2, T-E2E-02 | 열림 |
| D-96 | 운용 가이드의 위치·형식 | ① 저장소 Markdown ② 인쇄본 ③ 둘 다(시연용 한 장 요약 인쇄) | ③ ⚠️ | §7.5, 명세 산출물. 콜드 리드에서 나옴 | 팀 (인프라) | M4 | N-05-R6 | 열림 |

### 10.5 항목별 보충

카드를 쓰면서 위 항목에 더해진 정보다. 결정할 때 함께 본다.

| D | 보충 | 영향 | 나온 곳 |
|---|---|---|---|
| D-01 | M1 완료 기준의 MT 부분 = F-02-AC1(T-MT-03). #02 답 없음 ⚠️ | F-02 | AI 파이프라인 |
| D-04 | ASR 쪽: 닫기 지시 뒤 `stop()`까지 이 시간 안(IF-A01) | F-01-R2 | AI 파이프라인 |
| D-04 | LED 소등도 같은 시간 안에. 끊김은 단말이 끊김을 감지한 시각부터 | F-08-R5 | 화면 앱·하드웨어 |
| D-05 | 후보 300~700ms(speech-pipeline-latency), 0.3~0.8s(eval-simuleval), 실험 200/400/600/800ms(noise-silero-vad). 최대 길이 기본 15s / ⚠️ Moonshine에 "쉼을 기다리는 시간" 옵션이 직접 없음 → `vad_window_duration`·`vad_threshold`로 간접 조절, 안 되면 Silero 단독 분절. 측정 T-ASR-04·05. #02 답 없음 ⚠️ | F-01-R3·R4, N-02 ① | AI 파이프라인 |
| D-06 | 백엔드 직결이면 화면 명령은 IF-W04 → IF-C02 → A 이벤트 큐. 진행자 버튼은 GPIO → IF-C01로 화면 앱과 무관 | F-09, §5.2 | 화면 앱·하드웨어 |
| D-07 | `floor_state`에서 정의가 빠진 것 / (a) 발언자 없을 때 `turn` 값 (b) `session_start`·`session_end`·`resync`일 때 `change.device` (c) 발언 중 세션 종료 시 회수(`revoke`/`session_end`)와 `session_end`를 메시지 둘로 보내나 하나로 보내나 / (a) 마지막 발언 번호 유지 (b) `null` (c) 둘로 보낸다(회수 → 세션 종료, 사유가 화면에 남음) ⚠️ | §5.1.3, IF-M02·M03, F-07-R16·R17 | 네트워크·인프라 |
| D-09 | 재접속 단말에 쌓인 발화 / Session Expiry 60초 때문에 재접속 직후 발화가 한꺼번에 온다. 팀 안(화면만)을 쓰려면 ① "놓친 발화"를 가리는 기준(예: 그 발언이 이미 끝났거나 `turn` < 현재 `turn`) ② 화면 표시 전용 원문 계약(§5.5 추가 후보)이 필요하다. #2에서 답 없음 ⚠️ | F-12 예외, §5.5 | 네트워크·인프라 |
| D-09 | 팀 안을 고르면 화면에 놓친 발화 수(`missed`)와 자막의 "놓침" 표시가 필요(§5.2.2) | F-11-R9 | 화면 앱·하드웨어 |
| D-10 | 표시하면 "내 발화"로 구분, 재생 안 함, 발언 중 화면에 인식 원문(시안 `recognizedText`) | F-11-R7 | 화면 앱·하드웨어 |
| D-11 | 단말 번호 형식 / 가상 단말 번호도 같은 형식이어야 한다(N-03-R6). 골든 이미지면 호스트 이름을 단말 번호에서 만든다(D-77). 사용자 이름(V-3)은 D-76 | N-03-R6, §7.1 | 네트워크·인프라 |
| D-11 | 화면 앱 시안의 `DEV-03`, 대기열 라벨 "참여자 3", `from: "host-1"`도 같은 형식으로 바꾼다. GLOSSARY 예시 `tr-01`, develop의 GLOSSARY에는 "단말 번호" 항목 자체가 없음 | F-10-R4, §6.1 | 화면 앱·하드웨어 |
| D-12 | `tiny-ko`(CER FLEURS 8.9, Whisper small급, 비스트리밍, Community License, Pi 5 수치 없음) / sherpa zipformer 한국어(스트리밍, KsponSpeech 이용 조건 ❓) / **라이선스 때문이면 대체 허용 [멘토 #2]** — 라이선스 서류를 이메일로 보내고 MM 답 대기. 품질 때문의 대체 승인은 #02 답 없음 ⚠️. 측정 T-ASR-01·08 → ADR | F-01-R16 | AI 파이프라인 |
| D-13 | Moonshine `ko_KR-melotts-medium`(명료도 CER 25.0% vs 기준 18.6%, 가중치 라이선스 ❓) / Supertonic 3(OpenRAIL-M) / Piper kss(CC BY-NC-SA + GPL) / 라이선스 때문이면 대체 허용 [멘토 #2], 서류 검토 대기. 품질 때문의 대체는 #02 답 없음 ⚠️. 측정 T-TTS-01·04 → ADR | F-03-R12 | AI 파이프라인 |
| D-14 | llama.cpp Q4_0(Pi 5 8GB decode 4 tok/s, prefill 24, 4406MB) vs LiteRT-LM(decode 9, 1432MB) [조사, Google 블로그] / "1순위 대안"을 재검토: 먼저 다른 `litert-lm` 버전 wheel(0.14~0.18)을 시도하고, llama.cpp는 속도 절반·메모리 약 3배를 감안. #02 답 없음 ⚠️ | F-02-R3, C-04 | AI 파이프라인 |
| D-15 | 사양이 부족하면 멘토에게 알리면 추가 지원 가능성 [멘토 #2] → N-02 실측(T-LAT-03)이 목표를 넘으면 수치를 들고 요청. Hailo-10H는 Gemma 4·`.litertlm` 미지원(2차 출처)이라 MT에는 부적합, ASR·TTS 덜어 내기만 | N-02-R9 | AI 파이프라인 |
| D-16 | 무선망 방식 / hostapd를 고르면: `hostapd`·`dnsmasq` 설치(이미지 제작 때 인터넷), `nmcli dev set wlan0 managed no`, 브로커 주소가 `10.42.0.1`이 아니게 되어 mqtt-protocol §1·단말 설정을 고친다. NetworkManager를 고르면: 공유 모드 NAT 확인(T-NET-12), `nmcli`를 서비스에서 sudo 없이 부를 수 있는지 확인(D-72) | F-14-R2·R5·R7 | 네트워크·인프라 |
| D-25 | 지연 측정 시계 기준 / 10대 부하(N-03)의 전달 지연은 **같은 노트북의 가상 단말끼리** 재면 한 시계로 끝난다(선택지 A의 변형) | N-03-R4 | 네트워크·인프라 |
| D-25 | 계측 로그 형식은 N-02 카드. 루프백(방법 A)에는 자기 발화 필터를 끄는 시험 모드가 필요(①). `speech_end`를 못 얻으면 방법 D로 보정 | N-02-R4 | AI 파이프라인 |
| D-28 | 진행자 교체 목표 시간 / §7.4의 3~6단계(부팅, 역할 선택, 무선망·브로커 기동, 참여자 재접속 최대 8초 간격 + DHCP, 세션 시작)로 나눠 잰다. 진행자 역할 부팅 → 브로커 접속 가능 시간은 신규 T-OPS-05에서 먼저 잰다 | N-05-R4, T-OPS-01 | 네트워크·인프라 |
| D-28 | 진행자 입장 → 핫스팟·브로커 → 진행자 화면까지 시간을 T-UI-07에서 따로 잰다(교체 시간의 일부) | F-10-R6 | 화면 앱·하드웨어 |
| D-29 | **용어집 초기 목록은 AIHub 데이터로 닫힘 [멘토 #2]**(이용 조건 기록). 평가 문장·현장 소음 녹음은 #02 답 없음 ⚠️. 필요 수량: 한·영 문장 30+30(T-ASR-01·02), 현장 문장 50(T-MT-01), 용어 20 + 포함 문장(T-MT-02), 소음 무음·바람·공사장 각 5분 이상(T-ASR-03, 블랙리스트), 지연 측정 한·영 20+20(T-LAT-03), 한국어 TTS 청취 20문장(T-TTS-04) | F-13, N-04, T-ASR, T-MT | AI 파이프라인 |
| D-30 | `asr.stream(silence_limit_s=...)`가 무음 구간마다 `SilenceLimit`를 한 번 낸다(IF-A01). 한국어 비스트리밍에서 말 시작 이벤트가 바로 오는지 ❓ → T-ASR-06 | F-01-R13 | AI 파이프라인 |
| D-30 | 화면의 무음 경과 n/10초 표시에도 값이 필요하다. B가 "한도 도달"만 보내는 ①이면 경과 초를 화면에 따로 보내야 한다 | F-11-R6 | 화면 앱·하드웨어 |
| D-31 | 끊으려면 TTS 중단 수단이 필요: ② PCM 방식이면 B가 출력 버퍼 비우기, ① 방식이면 `cancel_stream()`(0.1.5). D-44·D-36에 달림 | F-03-R7, F-06-R9 | AI 파이프라인 |
| D-32 | ASR 쪽은 닫기 지시 때 진행 중 발화를 확정해 A에 넘기기만 한다(F-01-R14). 보낼지는 A | F-01-R14 | AI 파이프라인 |
| D-33 | 설정 저장 위치 / 역할을 기억하면(설정 파일) 진행자 단말이 전원만으로 무선망을 연다. 기억하지 않으면 설정 화면에서 고른 뒤 연다. 어느 쪽이든 그 파일을 시스템 서비스가 읽을 수 있어야 한다(D-72 ②) | F-10, F-14-R10 | 네트워크·인프라 |
| D-33 | 경로는 사용자 쓰기 가능(`~/.config/e111/…` 후보), 형식 JSON 또는 TOML, 원자적 쓰기. `/etc/interp/device.env`·`/boot/firmware/`는 root 권한이라 백엔드가 못 씀 | F-10, §6.1 | 화면 앱·하드웨어 |
| D-34 | 진행자 단말의 "세션 없음"(소등)·"브로커 연결 끊김"(빨강 점멸 ⚠️) 행도 같이 정한다 | F-08 | 화면 앱·하드웨어 |
| D-35 | 판정 시점(번역 전·재생 전)과 단위는 D-47와 같이 정한다. 적체가 생기는 조건(도착 간격 < 처리 + 재생 시간)을 T-TTS-08로 잰다 | F-06-R3·R4 | AI 파이프라인 |
| D-55 | USB 오디오 인터페이스 모델·잭 구성, 캡처 샘플레이트, 장치 지정 방법 / 잭: 4극 하나 / 마이크·이어폰 분리 · 캡처 48kHz→16kHz / 16kHz 직접 · ALSA 직결 / PipeWire / 도착 뒤 실물로. 장치는 카드 이름으로 지정, PipeWire(이미지에 있음) ⚠️ | IF-H03·H04, F-01, F-03 (AI 쪽 오디오 스택 결정과 겹치면 하나로 합친다) | 화면 앱·하드웨어 |
| D-72 | 화면 앱·하드웨어 초안의 추천: polkit 규칙(§10.4의 ③), 안 되면 저장 후 재부팅(①) ⚠️. 활성 데스크톱 세션에서 `nmcli` 핫스팟이 비밀번호 없이 되는지 먼저 실측 | F-10-R6·R10, §6.1, D-28 | 화면 앱·하드웨어 |

---

## 11. 검증 순서와 일정

### 11.1 명세서가 정한 검증 순서 [명세 p.3]

개발은 트랙별로 동시에 하지만, **검증은 이 순서를 지킨다.** 앞 단계가 통과해야 다음 단계 시험이 의미가 있다.

| 순서 | 명세 원문 | 이 문서의 완료 기준 | 마일스톤 |
|---|---|---|---|
| 선행 | 추론 시 순간 전류에 따른 언더볼티지 재부팅 여부 | N-07 | M0 (10/16) — 배터리 확보 시 |
| ① | 1단말 파이프라인 검증 | F-01, F-02, F-03, F-06(단말 안), N-02 측정 | M1 (~10/30, 중간 점검 ⚠️ D-01) |
| ② | 1인 1디바이스 구조 전환 | F-10, §2.3 단말 내부 구성으로 동작 | M1 |
| ③ | 2단말 MQTT 브로드캐스트 | F-04, F-05, F-02 언어 판단 | M2 (11/4) |
| ④ | 3단말 발언권·대기열 검증 | F-07, F-09, F-11 | M3 (11/10) |
| ⑤ | 버튼·LED 및 SoftAP 전환 | F-08, F-14, F-12 | M4 (11/13) |
| ⑥ | 야외 실환경 테스트 | N-04, N-06, F-12(10m), 전체 E2E | M5 (11/16~) |

### 11.2 요구사항 ↔ 테스트

테스트 절차와 합격 기준의 정본은 [test-plan.md](../05-plan/test-plan.md), 진행 상태의 정본은 [traceability.md](traceability.md)다. 이 문서에서 새로 제안한 테스트(§11.3)는 test-plan에 옮긴다(§12 작업).

| 요구사항 | 기존 테스트 | 이 문서에서 제안한 신규 테스트 |
|---|---|---|
| F-01 | T-ASR-01~03 | T-ASR-04, T-ASR-05, T-ASR-06, T-ASR-07, T-ASR-08, T-HW-09 |
| F-02 | T-MT-01, T-LAT-01 | T-MT-03, T-MT-04, T-MT-05, T-MT-06, T-MT-07, T-LAT-02, T-LAT-07 |
| F-03 | T-TTS-01 | T-TTS-03, T-TTS-04, T-TTS-05, T-TTS-06, T-TTS-07, T-HW-09 |
| F-04 | T-NET-01, T-NET-06 | T-NET-07 |
| F-05 | T-NET-02 | — |
| F-06 | T-TTS-02 | T-TTS-08, T-TTS-09 |
| F-07 | T-FLOOR-01~06 | T-FLOOR-07, T-FLOOR-08, T-FLOOR-09, T-FLOOR-10, T-UI-06 |
| F-08 | T-HW-01, T-FLOOR-04 | T-HW-05, T-HW-06, T-HW-07, T-HW-08 |
| F-09 | T-UI-01 | T-UI-04, T-UI-05, T-UI-06, T-UI-09 |
| F-10 | T-UI-02 | T-UI-07, T-UI-09 |
| F-11 | T-UI-03 | T-UI-04, T-UI-08, T-UI-09 |
| F-12 | T-NET-03, T-NET-04 | T-NET-08, T-NET-09, T-NET-10, T-NET-13, T-E2E-03 |
| F-13 | T-MT-02 | T-MT-08, T-MT-09 |
| F-14 | T-NET-05 | T-NET-11, T-NET-12, T-NET-13, T-NET-14, T-OPS-05 |
| N-01 | 인터넷 차단 상태에서 전 시나리오 | T-OPS-02, T-NET-12, T-UI-08 |
| N-02 | T-LAT-01 | T-LAT-02, T-LAT-03, T-LAT-04, T-LAT-05, T-LAT-06, T-LAT-07 |
| N-03 | T-NET-06 | T-NET-11, T-E2E-03 |
| N-04 | T-ASR-03 | T-ASR-06, T-ASR-09, T-TTS-07 |
| N-05 | T-OPS-01 | T-OPS-03, T-OPS-05, T-E2E-04 |
| N-06 | T-E2E-02 | T-LAT-06 |
| N-07 | T-HW-02 | T-HW-03, T-HW-04 |
| N-08 | 버전 고정표 | T-OPS-04, T-OPS-06, T-MT-03 |

### 11.3 신규 테스트 목록

| ID | 검증 내용 | 합격 기준 | 요구사항 | 마일스톤 |
|---|---|---|---|---|
| T-ASR-04 | 쉼 길이(200/400/600/800ms)별 발화 분절 | 설정마다 발화 수·잘못 잘린 문장 수·말 끝 → 확정 시간 기록, D-05 추천값 도출 | F-01-R3, D-05 | M1 |
| T-ASR-05 | 쉼 없이 20초 넘는 낭독 | 최대 길이에서 강제 확정, 경계 손실 단어 수 기록, 원문 ≤ 500자 | F-01-R4·R12 | M1 |
| T-ASR-06 | 무음 10초 감지: 조용함 / 공사장 소음만 / 8초 간격 발화 | 무음 신호 1회 / 1회 / 0회, 마이크 연 뒤 10초 ± 잠정 0.5초 ⚠️ | F-01-R13, N-04-R5·R6 | M1 (소음 조건 M2) |
| T-ASR-07 | 필터: 블랙리스트 문장, 0.2초 기침, 말소리 없는 확정 | A로 넘어간 발화 0건, 로그 사유 3종 | F-01-R7~R11 | M1 |
| T-ASR-08 | Pi 5 ASR 성능(운용 조건) | 한·영 발화 확정 → 원문 p50/p90, RTF, 메모리, CPU% 기록 | F-01, D-12, D-37 | M1 |
| T-ASR-09 | SNR 20/10/5/0 dB × 잡음 억제 없음/RNNoise/speexdsp | CER·WER, 환각률, 추가 지연, CPU% 기록 → D-53 충족 | N-04-R4·R7 | M2 |
| T-MT-03 | M1 중간 점검: 오프라인 Pi 5에서 포크한 gemma-translator로 한→영·영→한 각 5문장 | 10/10 성공, 버전·데모 영상 기록 | F-02, N-08 | M1 |
| T-MT-04 | 언어 분기(다른 언어 / 같은 언어) | 다르면 번역 TTS, 같으면 MT 호출 0회 | F-02-R1·R2 | M1 |
| T-MT-05 | 번역문만 출력 + 스트리밍(50문장) | JSON·머리말·따옴표·원문 반복 0건, 첫 조각 넘김 < 번역 완료 | F-02-R4·R5 | M1 |
| T-MT-06 | 언어 하드코딩 없음 | 설정에 언어 추가 시 코드 수정 없이 프롬프트 반영, 코드 리터럴 0건 | F-02-R6, O-03 | M2 |
| T-MT-07 | 취소·실패 주입(중단 지시, 워커 kill, 빈 출력) | 생성 멈춤 ≤ 잠정 0.5초 ⚠️, 실패 발화 재생 건너뜀·화면 원문 유지, 재시작 후 정상 | F-02-R10·R11, §5.3.6 | M2 |
| T-MT-08 | 용어집 3모드(없음/실제/무작위) × 형식 A/B/C | 용어 일치율·일관성·chrF·COMET·TTFT 기록 → ADR | F-13-R11 | M3 (W4) |
| T-MT-09 | 용어 매칭·로드 검증(모델 없이) | 기대 목록과 100% 일치, 모순 파일 거부·경고, 용어집 없이 번역 계속 | F-13-R2~R8 | M2 |
| T-TTS-03 | 스트리밍 합성: 조각 3개 0.5초 간격 | 첫 조각 재생 시작 < 셋째 조각 도착, 조각 사이 무음 기록 | F-03-R2·R4 | M1 |
| T-TTS-04 | 한국어 TTS 청취·명료도(숫자·단위·현장 용어 20문장) | 팀원 3명 1~4점, 합성 → ASR CER 기록 | F-03, D-13 | M1 |
| T-TTS-05 | 재생 중 중단 | 소리 멈춤 ≤ 잠정 0.5초 ⚠️, 남은 조각 합성 0 | F-03-R7, D-31 | M1 |
| T-TTS-06 | 오프라인 부팅 후 첫 발화(프리웜) | 다운로드 0건, 첫 발화 첫 음성 지연 ≈ 10번째(차이 기록) | F-03-R9 | M1 |
| T-TTS-07 | 실제 이어폰·소음 속 청취 | 한쪽 귀만, 알아들은 비율·음량 기록 | F-03-R5·R6·R8, N-04-R10, C-16 | M4 |
| T-TTS-08 | 적체 한도(1초 간격 10개, 발화당 약 3초 처리) | 한도 넘은 항목 재생 0, 버린 항목 MT 0, 화면 원문 10/10, 로그 사유 | F-06-R3~R7 | M1 (단말 안) |
| T-TTS-09 | 중단 지시(단말 안, 가짜 A) | 그 단말 대기 발화 버림, 다른 단말 발화 유지, 재생 중은 D-31대로, 다른 사유면 끝까지 | F-06-R8~R10 | M1 (전체는 T-FLOOR-07, M3) |
| T-LAT-02 | 엔진 벤치(1024/256, 150/40, `max_num_tokens`) | 5회 중앙값·메모리·온도 기록 | N-02, F-02 | M1 |
| T-LAT-03 | 1단말 루프백 E2E(시험 모드, 운용 조건) | 주 지표 p50/p90·구간표, 잠정 P50 ≤ 2.0초 ⚠️ | N-02-R1·R2·R6 | M1 |
| T-LAT-04 | 2단말 E2E(노트북 녹음 방식) | 주 지표 p50/p90, 방법 A와의 차이 | N-02 | M2 |
| T-LAT-05 | CPU 경합·스레드 {2,3,4} | 조합별 주 지표·xrun 수 → 설정 결정 | N-02, D-40 | M2 |
| T-LAT-06 | 30분 지연 추이 | 5분 단위 p50, `get_throttled`, 악화 여부 기록 | N-02-R10, N-06 | M5 |
| T-LAT-07 | 같은 언어 경로 E2E | 같은 언어 주 지표 ≤ 번역 경로 | N-02-R3, F-02-R2 | M2 |
| T-NET-07 | 브로커 로그·패킷으로 단말 간 트래픽 확인 | 오디오 페이로드 없음, 발화 원문 메시지 크기 기록 | F-04-AC3, F-04-R2 | M2 |
| T-NET-08 | 세션 중 진행자 단말 전원 차단 → 참여자 쪽 감지 | 모든 참여자 마이크 닫힘, "진행자와 연결 끊김" + 빨강 점멸 ⚠️, 참여자 쪽 감지 시간 10회 기록 | F-12-R6·R7·R11, F-12-AC4 | M3(1차), M4 |
| T-NET-09 | 진행자 백엔드만 종료했다가 다시 시작 | 참여자가 진행자 `offline`을 받아 연결 끊김 처리하고 로그에 "앱만 멈춤" 구분. 재시작 뒤 새 `epoch`·`session_id: null`의 `floor_state`를 모든 단말이 따름 | F-12-R11, IF-M03, F-12-AC5 | M3 |
| T-NET-10 | 참여자 Wi-Fi 2초 끊고 켜기(10회) | 진행자 쪽 `offline`·경고 0회 | F-12-R2, F-12-AC3 | M3 |
| T-NET-11 | 진행자 무선망에 실제 STA 9대(실기기 2 + 노트북·휴대폰) 동시 접속, 30분 MQTT 트래픽 | 연결 끊김 0회 ⚠️. 못 미치면 안정적으로 버틴 최대 대수 기록 | F-14-R8, N-03-R7, F-14-AC3 | M1, M4 |
| T-NET-12 | 무선망 인터넷 경로 확인 | 참여자에서 외부 주소 접속 실패, 진행자 단말에 NAT·IP 포워딩 없음 | F-14-R7, N-01-R4, F-14-AC4 | M2 |
| T-NET-13 | 1·5·10·15m ⚠️ 거리에서 RSSI·발화 수신·끊김(2.4GHz·5GHz 각각) | 10m에서 끊김 0, 거리별 RSSI 표 작성(F-12 임계값, D-70 근거) | F-14-R9·R11, F-12-R12, F-14-AC6 | M4 |
| T-NET-14 | SSAFY_202가 잡히는 곳에서 진행자 무선망을 껐다가 1분 뒤 켬 | 참여자가 다른 망에 붙지 않고 우리 SSID에 재접속 | F-14-R12, F-14-AC5 | M4 |
| T-FLOOR-07 | 끼어들기: A 발언 중, A 발화 2개가 재생 대기일 때 진행자 버튼 | A 회수(진행자 끼어들기), 진행자 발언 시작, 수신 단말이 A의 대기 발화를 버림 | F-07-AC7, F-07-R13 | M3 |
| T-FLOOR-08 | 취소와 승인이 엇갈림 | 진행자 단말 기준 결과 하나로 모든 단말 수렴 | F-07-AC8 | M3 |
| T-FLOOR-09 | 요청 중 Wi-Fi 끊었다 다시 연결 | 재연결 후 로컬 상태가 진행자 단말 상태로 덮어써짐 | F-07-AC9 | M3 |
| T-FLOOR-10 | 실기기 3 + 가상 7, 30분 요청·승인·반납 무작위 | 발언 중인 단말이 2대 이상인 순간 0 (로그 검사) | F-07-AC10 | M4 |
| T-HW-03 | 27W PD 어댑터 + 쿨러 + 주변기기, 전원 시험 A~D | 비트 0·16 미발생, 재부팅 0, 최고 온도 85°C 미만(목표 80°C 미만), USB 전류 한도 인식 상태 기록 | N-07-R2·R3·R7, N-07-AC2 | M1 |
| T-HW-04 | 백엔드 실행 중 `get_throttled` 결과를 흉내 낸 값으로 바꿈(이력 비트 켜짐) | 10초 안에 로그·화면 앱에 표시, 경고 로그 1건 | N-07-R5, N-07-AC3 | M2 |
| T-HW-05 | 상태별 대응 표 전체: 참여자 5상태 + 진행자 단말 행 + 설정 오류를 mock 상태 주입과 실물로 하나씩 | 행마다 LED(색·점멸)·마이크·화면 문구·버튼 반응이 F-08 표와 일치, 서로 다른 상태의 LED 조합 중복 0 | F-08-R2~R7·R10, F-08 표 | M3(mock), M4(실물) |
| T-HW-06 | 버튼 채터링·연타: 사람이 100회 누름(1초 간격 ⚠️), 빠른 연타 20회 | 누름 1회당 이벤트 1개(로그), "요청 → 즉시 취소" 0회, 버튼 → LED 반응 0.3초 ⚠️ 안 | F-08-R3·R8 | M4 |
| T-HW-07 | 진행자 화면 앱 없이 진행자 버튼: 진행자 단말 Chromium 종료 상태에서 끼어들기·반납 | 화면 앱 없이 처리표 #12·#12a·#12b 결과가 모든 단말에 반영 | F-08-R6 | M3 |
| T-HW-08 | GPIO와 터치 공존·재시작: 터치를 켠 단말에서 버튼·LED 사용, 백엔드 10회 재시작 | GPIO 점유 오류 0, 터치 정상, 재시작마다 LED가 진행자 단말 상태로 복원 | F-08-R11, §5.4.7-6 | M4 |
| T-HW-09 | USB 오디오: 3대에서 마이크 녹음·이어폰 재생, USB 다시 꽂기·재부팅 | 매번 같은 장치가 잡힘(카드 이름), 녹음 파일 재생 확인, 한쪽 귀 출력 확인 | IF-H03·H04, C-16 | M1 |
| T-UI-04 | 화면 앱 ↔ 백엔드 재연결: 세션 중 백엔드 재시작, Chromium 종료·재시작, 화면 새로고침 | 끊긴 지 1초 ⚠️ 안에 "연결 중…", 재연결 뒤 발언권·대기열·자막이 백엔드 상태와 같음(목록 비교), 재연결 간격 최대 2초 ⚠️ | F-09-R14, F-11-R10·R12, IF-W02·W06 | M2 |
| T-UI-05 | 진행자 화면 거부·경고: 발언 중 승인, 끊긴 단말 승인, 대기열에 없는 단말 승인(IF-W04로 직접), 같은 단말 번호 두 대, 진행자 역할 두 대 | 모든 거부가 백엔드에서 일어나고 사유가 3초 ⚠️ 이상 표시, 중복·진행자 둘 경고 표시와 걸린 시간 기록 | F-09-R4·R5·R7, IF-W07 | M3 |
| T-UI-06 | 세션 관리: 세션 시작 → 요청·승인 → 세션 종료(발언 중) → 다시 시작 | 모든 단말이 세션 대기 ↔ 대기로 함께 바뀜, 종료 때 회수(세션 종료)·대기열 비움, 새 세션 ID | F-09-R8, F-07-R16 | M3 |
| T-UI-07 | 설정·역할 적용: 첫 부팅 입장, 재부팅 기억, 진행자 선택 시 핫스팟·브로커 기동, 같은 SSID가 있을 때 진행자 선택, 단말 번호 중복 입장, 설정 파일 없음 | sudo 입력 0회, 진행자 기동 시간 기록(D-28 안), 경고·입장 거부 동작, 설정 오류 시 재시작 반복 0 | F-10-R3~R10 | M2 |
| T-UI-08 | 오프라인 자산: 외부 망을 모두 끊고 Wi-Fi 끈 채 재부팅, 화면 앱 모든 화면 표시 | 한글 깨짐 0, Chromium 네트워크 기록의 외부 요청 0건 | F-11-R11, N-01-R3 | M2 |
| T-UI-09 | 실물 패널 표시·조작: 해상도 결정 반영 후 가로 화면 전체 사용, 1m ⚠️ 거리 3명 판독, 모든 버튼 10회씩 누름, 화면 키보드 미표시, 10분 ⚠️ 뒤 화면 안 꺼짐 | 화면 전체 사용, 주 텍스트·상태 라벨 3명 모두 판독, 오탭 0, 키보드 0회, 꺼짐 0 | F-11-R13·R14·R16, F-09-R13, F-10-R11, IF-H05 | M3 |
| T-OPS-02 | 유선·외부 Wi-Fi를 끊고 진행자 무선망만으로 T-E2E-01 | 외부 DNS 조회·외부 접속 시도 0건 | N-01-AC1 | M4 |
| T-OPS-03 | 골든 이미지로 2장 이상 굽고 단말 번호 기록 | 단말마다 `machine-id`, SSH 호스트 키, 호스트 이름(= 단말 번호)이 서로 다름, 단말 번호 중복 0 | §7.1, N-05-R1·R5 | M3 |
| T-OPS-04 | 버전 대조 스크립트를 실기기 3대에서 실행 | 고정표와 다른 항목 0 | N-08-R1·R9·R10, N-08-AC1 | M1 |
| T-OPS-05 | 같은 이미지로 진행자·참여자 부팅 | 진행자만 무선망·mosquitto 켜짐, 참여자 자동 접속, 설정 화면 외 조작 없음, 역할별 전원 투입 → 사용 가능 시간 기록, 같은 SSID가 이미 있으면 진행자 쪽이 무선망을 열지 않음 ⚠️ | F-14-R4·R10·R13·R14, N-05-R2·R3, §7.2, F-14-AC2 | M2 |
| T-OPS-06 | 인터넷을 끊은 Pi에서 해시 고정 lock + 미리 받은 wheel로 새 venv 설치 → 스모크 | 해시 불일치 0, 설치 성공, gemma-translator 한 문장 번역(CPU), paho MQTTv5 접속·Will·No Local 동작 | N-08-R4·R6·R7, N-08-AC2 | M1 |
| T-E2E-03 | 실기기 3 + 가상 7, 30분: 발화·발언권 부하 + 참여자 2대 이탈·복귀 주입 | 크래시 0, 이탈 판정이 D-17 안, 복귀 뒤 모든 단말 (`epoch`, `seq`) 수렴 | N-03-R3, F-12-R1·R10, N-03-AC3 | M4 |
| T-E2E-04 | 개발에 참여하지 않은 사람이 운용 가이드만 보고 전원 투입 → 세션 시작 → 진행자 교체까지 | 도움 없이 끝냄, 막힌 곳 기록 ⚠️ | N-05-R6, §7.5 | M5 |

기존 테스트 보강 제안: T-ASR-03에 "5분" 조건과 소음 3종을 명시한다. T-TTS-01에 엔진별·문장 길이(5/20/50자)·Pi 5 조건을 명시한다. T-MT-02는 M1 → M3(F-13 마일스톤)으로 옮긴다. T-NET-03에 감지 상한(D-17), T-TTS-02에 적체 한도(D-35), T-FLOOR-03에 닫힘 시간(D-04)을 넣는다.

---

## 12. 작업 목록 (WBS)

> **우리가 해야 할 것 전부.** 요구사항·인터페이스·결정에서 나온 작업을 Jira 스토리 한 개 크기(1·2·3·5·8점)로 나눴다. 이 표의 한 줄을 그대로 스토리로 만든다(제목 `[담당] 작업`, Parent = 카드의 에픽, AC = 완료 기준). 이미 Jira에 있는 것은 "(Jira 있음)"으로 표시했다.

### 12.1 읽는 법

- **담당은 제안이다.** 회의에서 확정한다(§13.3). ⚠️가 붙은 담당은 문서마다 다른 곳이다.
- 마일스톤: M0 10/16 · M1 ~10/30(중간 점검, 가정 D-01) · M2 11/4 · M3 11/10 · M4 11/13 · M5 11/16~ ([roadmap.md](../05-plan/roadmap.md)). "W2"는 이번 주(10/19~10/23).
- 선행 작업은 WP 번호로 적었다. D-xx가 선행이면 그 결정이 나야 시작할 수 있다.
- 테스트 ID의 "신규"는 §11.3 목록에 있다.

### 12.2 사람·마일스톤별 포인트

| 담당 | 작업 수 | M0~M1 | M2 | M3 | M4 | M5 | 기타 | 합계 |
|---|---|---|---|---|---|---|---|---|
| 상해 | 32 | 30 | 16 | 34 | 9 | 5 | 1 | 95 |
| 권준선 | 18 | 31 | 12 | 5 | 0 | 2 | 3 | 53 |
| 차서영 | 21 | 49 | 10 | 0 | 0 | 3 | 0 | 62 |
| 이승현 | 11 | 3 | 11 | 16 | 3 | 0 | 0 | 33 |
| 이정범 | 23 | 33 | 13 | 12 | 6 | 5 | 0 | 69 |
| 손정민 | 25 | 10 | 30 | 6 | 5 | 6 | 0 | 57 |

포인트에 "Jira 값"인 줄은 합계에서 뺐다. **상해 몫이 다른 사람의 1.4~2.9배다.** 차서영도 M0~M1에 49점이 몰렸다 → 영어 ASR 크기 선정(WP-55)·한국어 TTS 실측(WP-60) 일부를 M2로 미루는 것을 같이 본다. 이관 후보: WP-08 핫스팟 실측·WP-28 거리·대역 실측 → 손정민, WP-10 gemma-translator 설치 → 권준선, WP-24 LED 패턴 결정 → 이정범(B-1과 함께). 이승현은 M0~M1이 가볍다 → 설정 화면(WP-70)과 참여자 화면 mock(WP-73)을 앞당긴다. 회의에서 정한다(§13.3 #15).

### 12.3 상해 — ① 네트워크·프로토콜, 백엔드 A, 문서

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-01 | (Jira 있음) MQTT 프로토콜 v1 · 발언권 상태 머신 문서 확정, 멘토링 #02 기록 | F-04, F-05, F-07, IF-M00~M08 | ① | 상해 | — | M0 → W2 | `mqtt-protocol.md`·`floor-control.md` 리뷰 1명, #02 답 반영, develop 병합 | — | 5 |
| WP-02 | (Jira 있음) Pi 5 OS 설치·버전 고정표 v1 마무리·MR | N-05, N-08 | 인프라 | 상해 (Jira) | — | M0 → W2 | os-install·version-pin·devices MR, 10/19 사실(부트로더 3대 같음, SSAFY_202 접속) 반영 | — | 2 |
| WP-03 | (Jira 있음) 요구사항 명세서(SRS) v1 | 전체 | 공통 | 상해 | WP-01 병합 | W2 | 회의 확인, 콜드 리드 통과, develop 병합 | — | 5 |
| WP-04 | 단말 안 뼈대: 시작점·asyncio 루프·스레드 브리지 | §2.3, A-11 | ① | 상해 | WP-09 | M1 | `main`에서 루프 하나로 MQTT·GPIO(Mock)·타이머 이벤트를 받는 골격, 상태 변경이 루프 밖에서 일어나지 않음 | — | 3 |
| WP-05 | test-plan 갱신: 요구사항 열, SRS 신규 테스트 이관, 비수치 기준 수치화 | 전체 | 공통 | 상해 | WP-03 | M1 | `test-plan.md`에 요구사항 열과 신규 테스트, "즉시"·"기록만" 기준을 SRS 값으로 | — | 2 |
| WP-06 | GLOSSARY 갱신 | §1.6 | 공통 | 상해 | WP-03 | W2 | "TTS 재생 큐", "번역문 조각" 추가, 단말 번호 예시(D-11) | — | 1 |
| WP-07 | mqtt-protocol v1.1: D-07 보강·D-08 정리, 멘토 리뷰 반영 | §5.1, F-04, F-07 | ① | 상해 | 멘토링 #03 | M1 | mqtt-protocol v1.1 병합 + 모든 단말 `device/+/info` 구독, `device_info` 오류·해시 필드(D-84), 진행자 자기 `floor_state` 규칙(§5.1.5 #6·#7) | — | 2 |
| WP-08 | (Jira 있음) 핫스팟 동시 접속 실측(STA 9대, 30분) | F-14-R8, N-03-R7, R-07 | ① | 상해 (Jira) → 손정민 이관 제안 ⚠️ | 수동 핫스팟(`nmcli device wifi hotspot`) | M1 | 접속 수·끊김 기록, D-71 입력 | T-NET-11 | 2 |
| WP-09 | backend-split 합의 + `contract/` 초안(IF-C01~C13 타입) | §5.5 | ① ⑥ | 상해·이정범 | 회의 (§13.3) | M1 | `backend/contract/` + backend-split "확정" | — | 3 |
| WP-10 | (Jira 있음) gemma-translator Pi 5 설치·실행 확인 | F-02, N-08 | ② | 상해 (Jira), 결과는 권준선이 이어받음 | — | M1 | porting-checklist §1·§4.4 채움, 오프라인 번역 데모 영상 | T-MT-03 | 3 |
| WP-11 | 루프백 시험 모드(자기 발화 필터 끄기 설정) | N-02, D-25 | ① | 상해 | — | M1 | 설정 플래그 + 운용 때 꺼짐 확인 | T-LAT-03 | 2 |
| WP-12 | (Jira 있음) 2단말 MQTT 브로드캐스트·자기 발화 필터·중복 제거 | F-04, F-05, IF-M07 | ① | 상해 | WP-01 | M2 (W2 착수) | 발화 메시지 모델, paho 2.x MQTTv5 클라이언트 + 루프 브리지, 노트북 2프로세스에서 1회 처리·자기 발화 제외·중복·다른 세션 버림, paho × Python 3.13 확인 기록 | T-NET-01, T-NET-02 | 5 |
| WP-13 | 전송 계층 추상화(IF-M00): `MqttTransport` + `LoopbackTransport` | IF-M00, O-05 | ① | 상해 | — | M2 | 모듈 + 토픽 문자열이 모듈 밖에 없음을 검사 | — | 3 |
| WP-14 | 가상 단말 도구(A-12): 노트북 프로세스 N개, 같은 백엔드 A 코드, 오디오 흉내 | N-03-R5·R6 | ① | 상해 | WP-13, WP-15 | M2 | 도구 + 사용법 | T-NET-06 | 5 |
| WP-15 | 수신 검증 7단계를 순수 함수로 + 단위 시험 | §5.1.6, F-04-R5·R9, F-05 | ① | 상해 | WP-12 | M2 | 함수 + 시험 | T-NET-01, T-NET-02 | 3 |
| WP-16 | 발언권 상태 머신(순수 함수)과 처리표 단위 테스트 | F-07-R1~R17 | ① | 상해 | WP-01 | M3 | `(상태, 이벤트) → (새 상태, 알릴 메시지)`, floor-control 처리표 #1~#15 전부 pytest | T-FLOOR-01~06 (로직) | 5 |
| WP-17 | 진행자 단말 발언권 서버 | F-07, IF-M02~M06 | ① | 상해 | WP-16 | M3 | 이벤트 큐 하나, `floor_state` retained 발행(epoch·seq), 앱 재시작 시 새 epoch | T-FLOOR-01~06 | 5 |
| WP-18 | 참여자 단말 발언권 클라이언트 | F-07-R5, F-08 | ① | 상해 | WP-17 | M3 | 참여자 5상태, 진행자 상태로 덮어쓰기, 마이크 지시·LED 패턴을 B에 전달 | T-FLOOR-01·02·09 | 3 |
| WP-19 | 세션 관리 | F-07-R15·R16, F-09 | ① | 상해 | WP-17 | M3 | 세션 시작·종료, 세션 ID 발급, 세션 전 버튼 무시, 종료 시 대기열 비우고 회수 | 신규 T-UI-06 | 2 |
| WP-20 | 끼어들기·엇갈림·재연결 시나리오 시험 | F-07-AC7~AC9 | ① | 상해 | WP-18 | M3 | 신규 시험 3개 자동화 | T-FLOOR-07~09 | 3 |
| WP-21 | presence·Will·Session Expiry 설정과 끊김 판정 이벤트(설정값화) | F-12-R1·R2·R13·R14, IF-M08 | ① | 상해 | WP-13 | M3 | 판정 코드 + Loopback 단위 시험 | T-NET-10 | 3 |
| WP-22 | 참여자 끊김 처리: 마이크 닫기, 버튼 무시, 재접속, 상태 덮어쓰기, 다운 종류 로그 | F-12-R6·R8·R9·R10·R11 | ① | 상해 | WP-21 | M3 | 참여자 연결 상태 머신 + 시험 | T-FLOOR-09, T-NET-08, T-NET-09 | 3 |
| WP-23 | 끊김 감지 실측 1차(노트북 브로커·SSAFY_202 위) + D-17 결정 기록 | F-12-R1, D-17 | ① | 상해 | WP-21, WP-22 | M3 | 측정표(10회 × 3종) | T-NET-03, T-NET-08, T-NET-10 | 3 |
| WP-24 | LED 패턴 결정(A-5): 상태 → `LedPattern` (F-08 표 전체) | F-08 표, F-08-R7 | ① | 상해 | D-34, D-57 | M3 | 표의 모든 행 순수 함수 시험 | 신규 T-HW-05 | 2 |
| WP-25 | 화면용 발언권 정보 채우기(A → B, IF-C10): 내 상태·대기열·단말 목록·경고·사유 | §5.2.2 `floor`·`queue`·`devices`·`warnings` | ① | 상해 | WP-16 | M3 | snapshot의 A 부분이 처리표와 일치 | T-FLOOR-01~10 | 2 |
| WP-26 | 단말 번호 중복·진행자 둘 감지 (A-8) | F-09-R7, F-10-R5·R8, D-21 | ① | 상해 (+ 이정범) | D-21 | M3 | 중복 두 대·진행자 두 대 시험에서 경고·입장 거부 | 신규 T-UI-05, T-UI-07 | 3 |
| WP-27 | RSSI 읽기·이동평균·히스테리시스(D-19 결정 뒤) | F-12-R12 | ① | 상해(인프라 협조) | WP-28 | M4 | RSSI 모듈 + 임계값 기록 | T-NET-04, T-NET-13 | 3 |
| WP-28 | 거리·대역 실측(1·5·10·15m, 2.4/5GHz) | F-14-R9·R11, F-12-R12 | ① + 인프라 | 상해·손정민 | WP-107 | M4 | 거리별 RSSI·끊김 표, D-70 결정 | T-NET-05, T-NET-13 | 3 |
| WP-29 | 10대 부하 시험(발화 100개, 30분 발언권, 이탈 주입) + D-22 | N-03-R1~R4 | ① | 상해 | WP-14, WP-107 | M4 | 측정 보고(p50·p95, 수렴) | T-NET-06, T-FLOOR-10, T-E2E-03 | 3 |
| WP-30 | 3~4대 질의응답 시나리오 시험 | 전체 | 전체 | 상해 | M3 기능 | M5 | 5분 시나리오 끊김 없음, 지연 기록 | T-E2E-01 | 2 |
| WP-31 | O-05 LoRa 확장 설계 문서 (여유 시) | O-05 | ① | 상해 | WP-13 | M5 | 대역폭·airtime 계산, IF-M00으로 링크 교체 설계 | — | 3 |
| WP-32 | traceability 갱신 (주간) | 전체 | 공통 | 상해 | — | 매주 금요일 | 상태 열 갱신, 멘토링 전 공유 | — | 1 |

### 12.4 권준선 — ② MT

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-33 | gemma-translator 의존성 해시 고정 + 오프라인 wheel 미러 | N-08-R4·R6 | ② + 인프라 | 권준선·손정민 | D-75 | M1 | lock 파일, wheel 묶음 | T-OPS-06 | 3 |
| WP-34 | 모델 파일 기록(이름·크기·HF revision·SHA256) | N-08-R5 | ② ③④ | 권준선·차서영 | 모델 확정 | M1 | version-pin 모델 행 | T-OPS-04 | 1 |
| WP-35 | LiteRT-LM 엔진 벤치 실측(1024/256, 150/40, `max_num_tokens` 512·1024·2048) | N-02, F-02 | ② | 권준선 | WP-10 | M1 | 기록표(5회 중앙값, 메모리, 온도) | T-LAT-02 | 2 |
| WP-36 | 번역 프롬프트 템플릿·번역문만 출력·언어 변수화 | F-02-R4·R6·R9 | ② | 권준선 | WP-10 | M1 | `ai/mt` 템플릿, 50문장 출력 검사 결과 | T-MT-05, T-MT-06 | 3 |
| WP-37 | MT 호출 방식 비교(serve + SSE vs Python API) | F-02, D-41 | ② | 권준선 | WP-10 | M1 | TTFT 비교표 + 결정 기록 | T-LAT-02 | 3 |
| WP-38 | temperature·프롬프트 형식 비교(30문장) | D-42 | ② | 권준선 | WP-36 | M1 | 비교표 + 프롬프트 ID v1 | T-MT-01 | 2 |
| WP-39 | `translate()` 래퍼 + MT 워커(스트리밍·취소·실패·출력 상한) + mock | IF-A02, F-02-R5·R7·R10~R13 | ② | 권준선 | WP-36, WP-37, WP-42 | M1 | 코드, 단위 테스트, mock | T-MT-04, T-MT-07 | 5 |
| WP-40 | MT 평가셋: 현장 문장 50개 한·영 + 참조 번역 | F-02, T-MT-01, D-29 | ② | 권준선 | — | M1 | `eval/` 데이터 + 출처 | T-MT-01 | 3 |
| WP-41 | MT 품질 평가 스크립트(COMET·chrF·사람 평가 양식) | F-02, D-50 | ② | 권준선 | WP-40 | M1~M2 | 스크립트, 첫 결과표 | T-MT-01 | 3 |
| WP-42 | 모델 래퍼 계약 v1 문서(§5.3) + mock 3종 | IF-A01~A03 | ②③④ | 권준선·차서영(리뷰 이정범) | — | M0 지연 → W2 | `ai/contract` 문서, mock | — | 3 |
| WP-43 | 1단말 E2E 지연 측정·병목 보고(W3) | N-02 | ②③④ | 권준선 | WP-87, WP-83, WP-11 | M1 | 단계별 지연표, 병목 목록, `latency-budget.md`(구간 예산과 측정 결과) | T-LAT-01, T-LAT-03 | 3 |
| WP-44 | 용어집 파일 형식·로더·검증(§6.2) | F-13-R6~R8 | ② | 권준선 | — | M2 | 스키마 문서, 로더, 모순 검사 테스트 | T-MT-09 | 3 |
| WP-45 | 원문 매칭기(조사 고려, 겹침, 최대 N개) | F-13-R2~R5 | ② | 권준선 | WP-44 | M2 | 매칭기 + 단위 테스트 | T-MT-09 | 3 |
| WP-46 | 2단말 E2E 측정(노트북 녹음 방식) + 같은 언어 경로 | N-02 | ②③④① | 권준선 | WP-43, WP-12 | M2 | 보고서 | T-LAT-04, T-LAT-07 | 3 |
| WP-47 | CPU 경합·스레드 튜닝(LLM {2,3,4} × ASR·TTS, `taskset`) | N-02, D-40 | ②⑥ | 권준선 | WP-43 | M2 | 결과표 + 설정 결정 | T-LAT-05 | 3 |
| WP-48 | 용어집 3모드 × 형식 A/B/C 실험 → ADR(주입 vs 치환) | F-13-R11·R12, D-51 | ② | 권준선 | WP-39, WP-65, WP-45 | M3 (W4) | 실험 보고서 + ADR | T-MT-08, T-MT-02 | 5 |
| WP-49 | 30분 지연 추이·스로틀링 | N-02-R10, N-06 | 전체 | 권준선 | 쿨러 도착 | M5 | 5분 단위 추이표 | T-LAT-06 | 2 |
| WP-50 | llama.cpp fallback 준비(멘토 승인 시에만) | D-14 | ② | 권준선 | WP-10 실패 | 조건부 | `llama-server` 실행·벤치 기록 | T-LAT-02 | 3 |

### 12.5 차서영 — ③④ ASR·TTS

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-51 | 번역문 조각 분할기(공용, 한국어 경계 튜닝) | F-03-R3, F-02-R5 | ④② | 차서영 | — | M1 | `split_fragments` + 테스트(한·영 문장 각 30) | T-TTS-03 | 3 |
| WP-52 | `moonshine-voice` 0.0.65 vs 0.1.5 API 확인 | D-36, N-08 | ③④ | 차서영 | — | M1 (W2) | API 유무 표 + 결정, 고정표 갱신 요청 | — | 2 |
| WP-53 | 라이선스 서류 멘토에게 이메일(Moonshine 한국어 모델·TTS 가중치) [멘토 #2] | F-01-R16, F-03-R12, D-12, D-13 | ③④ | 차서영 | — | M1 | 메일 발송, MM 답 기록 | — | 1 |
| WP-54 | 한국어 ASR Pi 5 실측(`tiny-ko` vs sherpa zipformer: CER·지연·RTF·메모리) | F-01, D-12 | ③ | 차서영 | WP-52 | M1 | 결과표 + ADR | T-ASR-01, T-ASR-08 | 5 |
| WP-55 | 영어 ASR 크기 선정(Tiny/Small/Medium Streaming) | D-37 | ③ | 차서영 | WP-52 | M1 | 결과표 + 결정 | T-ASR-02, T-ASR-08 | 3 |
| WP-56 | `asr.stream()` 래퍼 + ASR 워커(로컬 로드, 이벤트) + mock | IF-A01, F-01-R1~R6·R15·R17 | ③ | 차서영 | WP-52, WP-42 | M1 | 코드, mock, 단위 테스트 | T-ASR-04 | 5 |
| WP-57 | 발화 분절 실측(쉼 200/400/600/800ms, 최대 길이) | D-05, F-01-R3·R4·R12 | ③ | 차서영 | WP-56 | M1 | 결과표, 멘토 확인 자료 | T-ASR-04, T-ASR-05 | 3 |
| WP-58 | 할루시네이션 필터(최소 길이·에너지·반복·블랙리스트) | F-01-R7~R11 | ③ | 차서영 | WP-56 | M1 | 필터 코드 + 테스트 | T-ASR-07 | 3 |
| WP-59 | 무음 10초 감지(VAD 기준, `SilenceLimit`) | F-01-R13, F-07-R10, D-30 | ③⑥ | 차서영 | WP-56 | M1 | 코드, 조용함·소음·간헐 발화 시험 | T-ASR-06, T-FLOOR-04 | 3 |
| WP-60 | 한국어 TTS 후보 Pi 5 실측(RTF·첫 음성·메모리·청취·명료도·라이선스) | F-03, D-13 | ④ | 차서영 | WP-52 | M1 | 결과표 + ADR | T-TTS-01, T-TTS-04 | 5 |
| WP-61 | 영어 Kokoro voice 선택 + Pi 5 실측 | F-03 | ④ | 차서영 | WP-52 | M1 | 결과표 + voice 결정 | T-TTS-01 | 2 |
| WP-62 | 재생 주체 프로토타입 비교(`say_stream` vs PCM) | D-44, D-31 | ④⑥ | 차서영 | WP-52 | M1 (W2) | 비교표 + 결정 | T-TTS-03, T-TTS-05 | 2 |
| WP-63 | `tts.stream()` 래퍼 + TTS 워커(조각 입력, 중단, 프리웜) + mock | IF-A03, F-03-R1~R4·R7·R9~R11 | ④ | 차서영 | WP-51, WP-62, WP-42 | M1 | 코드, mock, 단위 테스트 | T-TTS-03, T-TTS-05, T-TTS-06 | 5 |
| WP-64 | 마이크·USB 사운드카드 사양 확인·구매 | N-04-R1, D-55 | ③·인프라 | 차서영 | USB 오디오 도착 | M1 | 사양표, 구매 요청, 실습코치 확인 | — | 2 |
| WP-65 | (Jira 있음) 용어집 자료조사 — AIHub 데이터 우선 [멘토 #2] | F-13, D-29 | common | 차서영(Jira 담당) | — | M2 | 초기 목록 v0, 데이터셋 이름·이용 조건 | T-MT-02 | Jira 값 |
| WP-66 | 블랙리스트 v0 수집(무음·바람·기계음 각 5분 × 한·영) | F-01-R11, N-04-R9 | ③ | 차서영 | 마이크·USB 오디오 도착 | M2 | `hallucination_blacklist.ko.txt`·`.en.txt` | T-ASR-03 | 2 |
| WP-67 | 소음 시험 데이터 제작(현장 소음 녹음·공개 자료, SNR 혼합 스크립트) | N-04-R8, D-29 | ③ | 차서영 | WP-64 | M2 | 데이터셋 + 출처·라이선스 기록 | T-ASR-03, T-ASR-09 | 3 |
| WP-68 | SNR별 CER·환각률 + 잡음 억제 A/B(없음/RNNoise/speexdsp) | N-04-R4·R7, D-53, D-54 | ③ | 차서영 | WP-58, WP-67 | M2 (W4) | 결과표 + ADR | T-ASR-09, T-ASR-03 | 5 |
| WP-69 | 야외 실환경 시험 | N-04-R11 | 전체 | 차서영 | M4 통과 | M5 | 보고서 | T-E2E-01 | 3 |
| WP-122 | 평가용 음성 녹음 세트: 한·영 각 30문장 + 지연 측정용 20+20, 화자 2명 이상 ⚠️, 녹음 조건(마이크·샘플레이트·장소) 기록 | F-01-AC1·AC2, N-02-R7, D-29 | ③ | 차서영 | WP-40(문장), WP-64(마이크) | M1 | 녹음 파일 + 조건표 | T-ASR-01·02, T-LAT-03 | 3 |
| WP-123 | CER·WER 정규화 규칙과 스크립트(한국어 `normalize_ko` 등) | F-01-AC1·AC2, N-04-R4 | ③ | 차서영 | — | M1 | 규칙 문서 + 스크립트 + 예시 | T-ASR-01·02 | 2 |

### 12.6 이승현 — ⑤ 화면 앱

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-70 | 설정 화면: 역할·언어, 단말 번호 표시, 진행 단계, 오류·경고 | F-10-R1~R8 | ⑤ | 이승현 | WP-85 | M1 | 첫 부팅~입장, 진행자·참여자 흐름 | T-UI-02, 신규 T-UI-07 | 3 |
| WP-71 | `protocol.ts`를 §5.2 용어·ws-events로 다시 맞춤 (Host/Guest·KO/EN·5상태·snapshot·세션·단말 목록·경고) | §5.2.10 | ⑤ | 이승현 | WP-84 | M2 | 타입 파일 + 목업 시나리오 갱신 | — | 3 |
| WP-72 | WS 클라이언트 + 재연결 + "연결 중…" 덮개 | IF-W06, F-11-R10·R12 | ⑤ | 이승현 | WP-90 | M2 | 백엔드 재시작 시 덮개 → 복원 | 신규 T-UI-04 | 3 |
| WP-73 | 참여자 화면 5상태 + 사유 + 연결 끊김 3종 | F-11-R1·R4·R5·R10, F-08 표 | ⑤ | 이승현 | WP-71 | M2 | 5상태·사유 목업 전부 표시 | T-UI-03, 신규 T-HW-05 | 3 |
| WP-74 | 한글 글꼴 로컬화 + 외부 요청 0 확인 | F-11-R11, N-01-R3 | ⑤ | 이승현 | D-64 | M2 | `dist/`에 글꼴, 오프라인 재부팅 후 한글 정상 | 신규 T-UI-08 | 2 |
| WP-75 | 자막: 발화자·원문 먼저·번역문 채움·재생 안 됨·놓친 발화·내 발화 | F-11-R2·R3·R7~R9 | ⑤ | 이승현 | WP-72 | M3 | 순서·표시 시험 통과 | T-UI-03, T-FLOOR-07 | 3 |
| WP-76 | 진행자 화면: 대기열·승인·회수·거부 사유·현재 발언자(진행자 발언 포함) | F-09-R1~R6·R11 | ⑤ | 이승현 | WP-92 | M3 | 9명 대기열 실물 조작 | T-UI-01, 신규 T-UI-05 | 5 |
| WP-77 | 진행자 화면: 세션 시작·종료(확인), 단말 목록, 경고(중복·이탈) | F-09-R7~R10 | ⑤ | 이승현 | WP-76 | M3 | 세션 흐름·경고 표시 | 신규 T-UI-05, T-UI-06 | 3 |
| WP-78 | 실물 가독성·터치 타깃 측정과 글자 크기 조정 | F-11-R14, F-09-R13 | ⑤ | 이승현 | D-59 | M3 | 판독표·오탭 기록, CSS 반영 | 신규 T-UI-09 | 2 |
| WP-79 | 이탈 경고 화면(진행자 단말 목록 끊김, 참여자 "진행자와 연결 끊김", 재시도 횟수, 신호 약함) | F-12-R4·R7·R12 | ⑤ | 이승현 | WP-84, WP-25 | M4 | 화면 + 목업 이벤트 | T-NET-03, T-NET-04 | 3 |
| WP-124 | 화면 문구 다국어(i18n)와 경고 표시(모델·오디오·용어집·GPIO·저전압), 참여자 무음 n/10초, 자막 2줄 말줄임, 자막 개수 상한 | F-11-R6·R15·R17·R18, F-09-R12, §5.2.2 `warnings` | ⑤ | 이승현 | WP-72 | M3 | 문구 표 + 경고 목업 | T-UI-03, T-UI-09 | 3 |

### 12.7 이정범 — ⑥ 백엔드 B·하드웨어

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-80 | 출력 장치·한쪽 귀·음량 확인 | F-03-R5·R6·R8, D-46 | ⑥④ | 이정범 | USB 오디오 도착 | M1 → M4 | 장치 설정 기록, 음량 값 | T-TTS-07 | 2 |
| WP-81 | 모델 워커 관리(기동·재시작·`Ready`) | §5.3.6, N-06-R4, D-39, D-68 | ⑥ | 이정범 ⚠️ | WP-42 | M1 | 워커 관리 코드, 죽이기 시험 | T-MT-07 | 3 |
| WP-82 | TTS 재생 큐(발화 단위, 시간 기준 적체 폐기, 중단 지시) | F-06 | ⑥④ | 이정범 ⚠️ (D-48) | WP-42 | M1 (단말 안) | 큐 코드 + 단위 테스트 | T-TTS-02, T-TTS-08, T-TTS-09 | 5 |
| WP-83 | 계측 로그 공통 모듈(JSON Lines, stage 목록, `utt` 키) | N-02-R4 | ⑥ | 이정범 ⚠️ | — | M1 | 모듈 + 사용법 | T-LAT-01 | 2 |
| WP-84 | `ws-events.md` v1 작성 (§5.2 초안을 확정, 이름·필드, 거부 사유) | §5.2, D-23 | ⑥ | 이정범 (리뷰 이승현, 상해) | WP-09 | M1 | `04-architecture/ws-events.md` MR 병합 | — | 2 |
| WP-85 | 단말 설정 파일 읽기·검증·원자적 쓰기 + 설정 API (B-9) | §6.1, IF-W05, F-10-R3·R4·R9 | ⑥ | 이정범 | D-33, WP-106 | M1 | 설정 저장·재부팅 후 기억, 오류 시 재시작 반복 없음 | 신규 T-UI-07 | 3 |
| WP-86 | USB 오디오 확인(도착 후): 녹음·재생, 장치 이름 고정 | IF-H03·H04, D-55 | ⑥③ | 이정범·차서영 | 인터페이스 도착 | M1 | 3대에서 녹음·재생, 재부팅 후 같은 장치 | 신규 T-HW-09 | 3 |
| WP-87 | 1단말 파이프라인 연결: 발화 텍스트 → 재생 지시 → MT → TTS → 재생 큐를 한 단말에서 잇기 (로드맵 W2 ⑥) | F-01, F-02, F-03, F-06, §2.3 | ⑥① | 이정범 (+ 상해 뼈대) | WP-04, WP-56, WP-39, WP-63, WP-82 | M1 | 한 단말에서 말하면 루프백 시험 모드로 자기 이어폰에서 번역·재생된다. 같은 언어·다른 언어 둘 다 | T-LAT-03, 신규 T-MT-04 | 5 |
| WP-88 | `get_throttled`·온도 모니터(10초, 로그·화면 이벤트) | N-07-R5 | ⑥ | 이정범 | WP-04, WP-84 | M2 | 모니터 + 흉내 값 시험 | T-HW-04 | 2 |
| WP-89 | 적체 한도 실측(도착 간격 vs 처리 시간) | D-35 | ⑥④ | 이정범 ⚠️ (D-48), 차서영 | WP-82 | M2 | 측정표 + 한도 값 제안 | T-TTS-08 | 2 |
| WP-90 | WS 서버 + snapshot + 이벤트 브로드캐스트 (B-8) | IF-W01~W03, IF-W06 | ⑥ | 이정범 | WP-84 | M2 | 가짜 상태로 화면 앱이 snapshot·이벤트를 받음, 재연결 시 snapshot | 신규 T-UI-04 | 5 |
| WP-91 | HTTP 서빙 `dist/` + `/healthz` (B-7) | IF-W01, F-11-R16 | ⑥ | 이정범 | — | M2 | 백엔드가 화면 앱을 띄우고 `/healthz` 200 | T-UI-03 | 1 |
| WP-92 | 화면 명령 처리와 거부 응답 (B-8 → A, IF-C02) | IF-W04, IF-W07, F-09-R4 | ⑥ | 이정범 | WP-90, WP-04 | M3 | 승인·회수·세션 명령이 이벤트 큐로 들어가고 거부 사유가 돌아옴 | 신규 T-UI-05 | 3 |
| WP-93 | GPIO 어댑터(B-1): `Button`·`RGBLED`, `LedPattern` 출력, 종료 시 해제, MockFactory 시험 | F-08-R1·R8·R11·R12 | ⑥ | 이정범 | WP-04 | M3 | mock 단위 시험 통과 | 신규 T-HW-06 | 3 |
| WP-94 | 진행자 버튼 경로(GPIO → 이벤트 큐, 화면 앱 무관) | F-08-R6 | ⑥① | 이정범·상해 | WP-93, WP-17 | M3 | Chromium 없이 끼어들기·반납 | 신규 T-HW-07 | 2 |
| WP-95 | 핀 배정·배선도·실습코치 확인 | IF-H01·H02, D-56 | ⑥ | 이정범 | 부품 도착 | M3 | 배선도(BCM·물리 번호), 실습코치 확인 기록 | — | 2 |
| WP-96 | 무음 경과·내 원문 화면 이벤트 | F-11-R6·R7, D-30, D-10 | ⑥ | 이정범 | D-30 | M3 | 발언 중 화면 n/10초 표시 | T-FLOOR-04 | 2 |
| WP-97 | 실물 배선 + LED 색·점멸·버튼 반응 실측 | F-08-R3·R8, D-57, D-58 | ⑥ | 이정범 | WP-95, WP-93 | M4 | 실측값으로 시작값 갱신, 터치와 함께 동작 | T-HW-01, 신규 T-HW-06, T-HW-08 | 3 |
| WP-98 | 세션 로그 SQLite(최소 필드) | §6.3, D-67 | ⑥ | 이정범 | D-24 | M4 | 세션별 로그, (세션, 발언, 발화) 정렬 | T-E2E-02 (로그 확인) | 3 |
| WP-99 | O-02 대화 로그 내보내기·발화자 알림음 (여유 시) | O-02 | ⑥⑤ | 이정범 + 이승현 | M4 완료 | M5 | 세션별 로그 저장(§6.3), 진행자 화면에서 내보내기 | — | 5 |
| WP-125 | 오디오 어댑터(B-2): 마이크 캡처·게이트(IF-C07)·16kHz 리샘플·장치 빠짐 재열기, 출력 스트림 하나에 PCM 이어 쓰기·중단 때 버퍼 비우기·`tts_first_audio` 기록 | F-01-R2·R14, F-03-R4·R5·R7·R11, IF-H03·H04 | ⑥ | 이정범 | WP-86, D-80 | M1 | 녹음·재생 경로 코드 + 장치 뽑기 시험 | T-HW-09, T-TTS-05 | 5 |
| WP-126 | 입장(역할 적용) 흐름: 설정 저장 → 역할 적용 요청(D-72 경로) → 진행 단계 이벤트(`setup`)·`setup.retry` | F-10-R6~R8, IF-W04 | ⑥ | 이정범 (+ 손정민) | WP-85, WP-112 | M2 | 단계 표시·실패 재시도 동작 | 신규 T-UI-07 | 3 |
| WP-127 | 모델 워커 IPC 계약과 프록시(D-80): 큐 메시지 형식, PCM 전달, 취소 플래그 전달 | IF-A01~A03, §5.3 | ⑥②③④ | 이정범 + 권준선·차서영 | WP-42, D-80 | M1 | IPC 문서(§5.3 보강) + 프록시 코드 + mock 워커로 시험 | T-MT-07, T-TTS-05 | 3 |

### 12.8 손정민 — 인프라

| 작업 ID | 작업 | 관련 요구사항 | 트랙 | 담당(제안) | 선행 작업 | 마일스톤 | 완료 기준(산출물) | 테스트 ID | 포인트 |
|---|---|---|---|---|---|---|---|---|---|
| WP-100 | 어댑터 구성 전원·발열 시험(A~D) | N-07-R2·R3·R7 | 인프라 | 손정민 | `stress-ng` 설치. 쿨러가 없으면 쿨러 없이 1차, 도착 뒤 2차 ⚠️ | M1 | CSV + 그래프 | T-HW-03 | 2 |
| WP-101 | 배터리 구성 확보 결정(실습코치·멘토) | N-07-R1, D-74 | 인프라 | 손정민 | — | M1 | 결정 기록 | — | 1 |
| WP-102 | persistent journal·용량 상한·스왑 확인을 이미지 설정에 | N-07-R6, N-06-R2 | 인프라 | 손정민 | — | M1 | 설정 + version-pin 반영 | T-HW-03 | 1 |
| WP-103 | 버전 고정표 v1.1: 2·3호기 대조, V-1 기록, 화면 앱 lock 버전, 미설치 패키지 행 | N-08-R1·R9·R12 | 인프라 | 손정민 | — | M1 | version-pin·devices 갱신 | T-OPS-04 | 2 |
| WP-104 | 버전 대조 스크립트 | N-08-R10 | 인프라 | 손정민 | WP-103 | M1 | 스크립트 + 3대 결과 | T-OPS-04 | 2 |
| WP-105 | 이미지 파일 SHA256 기록(V-5) | N-08-R8 | 인프라 | 손정민 | — | M1 | version-pin 갱신 | — | 1 |
| WP-106 | 설정 파일 형식·경로 정의 | §6.1, D-33 | 인프라 | 손정민 | D-11 | M1 | 형식 문서 + 예시 파일, 버전 고정표에 경로 | — | 1 |
| WP-107 | 무선망 프로필 생성 스크립트(D-16, SSID·비밀번호 외부 주입, 비DFS 채널, 멱등) | F-14-R1~R6·R11 | 인프라 | 손정민 | D-16 | M2 | 스크립트 + 프로필 2종(AP, STA) | T-NET-05, T-OPS-05 | 3 |
| WP-108 | mosquitto 설치·`e111.conf` 배포(모든 이미지 설치, 진행자만 켬) | F-14-R5, §5.1.8 | 인프라 | 손정민 | WP-107 | M2 | 설정 파일 + 설치 스크립트 반영, 로그 설정(journald, 접속·끊김) | T-OPS-05 | 2 |
| WP-109 | 인터넷 경로 차단 확인(NAT·기본 경로) | F-14-R7, N-01-R4 | 인프라 | 손정민 | WP-107 | M2 | 확인 절차·결과 | T-NET-12, T-OPS-02 | 1 |
| WP-110 | 설치 스크립트(`setup.sh` 등, 멱등) | N-05-R5, §7.1 3단계 | 인프라 | 손정민 | WP-107, WP-108, WP-33 | M2 | 스크립트, 새 카드에서 재현 | T-OPS-03 | 5 |
| WP-111 | systemd 유닛과 부팅 순서(백엔드·모델 워커·진행자 서비스) | §7.2, N-05-R3 | 인프라 + ⑥ | 손정민·이정범 | WP-110 | M2 | 유닛 파일 | T-OPS-05 | 3 |
| WP-112 | 역할 전환 권한 + 진행자 유닛(핫스팟 + mosquitto) | F-10-R6·R10·R13, D-72 | 인프라 | 손정민 (+ 이정범) | D-16, D-72, WP-108 | M2 | 화면에서 진행자 선택 → sudo 입력 없이 핫스팟·브로커 켜짐, 시간 기록 | 신규 T-UI-07 | 5 |
| WP-113 | 해상도 시험: 480x320 출력 고정(KMS) / Chromium 배율 | D-59, F-11-R13 | 인프라 | 손정민 (+ 이승현) | — | M2 | 두 방법 결과 사진·설정 줄, 추천 확정 | 신규 T-UI-09 | 2 |
| WP-114 | 키오스크 자동 실행(labwc autostart, kiosk.sh, `/healthz` 대기, Chromium 재시작, 화면 꺼짐·키보드 끔) | F-11-R16, F-10-R11 | 인프라 | 손정민 | WP-91 | M2 | 전원만 켜면 화면 앱 전체 화면, Chromium kill 후 다시 뜸 | T-UI-03, 신규 T-UI-09 | 3 |
| WP-115 | 골든 이미지 정리·복제·단말 번호 기록(D-76, D-77) | §7.1 6~10단계, N-05-R1 | 인프라 | 손정민 | WP-110, WP-117 | M3 | 절차 문서 + `.img`·SHA256 | T-OPS-03 | 3 |
| WP-116 | 용어집 배포·버전 해시 표시 | F-13-R9, D-52 | 인프라·①·⑤ | 손정민 | WP-44 | M3 | 배포 스크립트 항목, 해시 로그 | T-MT-09 | 2 |
| WP-117 | 개발망 프로필 정리(D-73) | F-14-R12 | 인프라 | 손정민 | WP-110 | M3 (골든 이미지 전) | 정리 명령 + 시험 결과 | T-NET-14 | 1 |
| WP-118 | 배터리 구성 선행 검증(A~E) | N-07-R1·R2·R4 | 인프라 | 손정민 | 배터리·부스트 확보 | M4 | CSV + 그래프, `PSU_MAX_CURRENT` 결정 | T-HW-02 | 3 |
| WP-119 | 진행자 교체 리허설과 D-28 측정 | N-05-R4, §7.4 | 인프라 + ① | 손정민·상해 | WP-115, WP-112 | M4 | 단계별 시간 표 | T-OPS-01 | 2 |
| WP-120 | 30분 연속 시연 리허설 | N-06 | 전체 | 손정민 주관 ⚠️ | 다단말 통합 | M5 | 30분 크래시·재부팅 0회, 메모리·`get_throttled` 기록 | T-E2E-02 | 3 |
| WP-121 | 운용 가이드 v1(§7.5 목차) | N-05-R6, §7.5 | 인프라(+ 전원) | 손정민 | §7 인프라 작업 전부 | M5 | 가이드 문서 | T-E2E-04 | 3 |
| WP-128 | 터치 네 귀퉁이 정확도 확인·보정(해상도 결정 뒤) | IF-H05, §5.4.7 | 인프라 | 손정민 (+ 이승현) | WP-113 | M2 | 보정 값·확인 기록 | 신규 T-UI-09 | 1 |
| WP-129 | 외부 접속 차단 설정(§7.1 표: Connect·연결성 검사·NTP·apt 타이머·Chromium 백그라운드)과 확인 | N-01-R1, N-01-AC1 | 인프라 | 손정민 | WP-110 | M2 | 이미지 설정 + 확인 결과 | T-OPS-02 | 2 |
| WP-130 | 배포 스크립트 `deploy.sh`(§7.7, D-94): 코드·`dist/`·용어집·모델을 모든 단말에 같은 버전으로 | N-05, N-08-R2, F-13-R9 | 인프라 | 손정민 (+ 이정범) | WP-110 | M2 | 스크립트, 3대 동시 배포 시험, 버전·해시 대조 | T-OPS-04 | 3 |

---

## 13. 역할과 책임

> 근거: [roadmap.md](../05-plan/roadmap.md) 역할표(10/12 확정), `backend-split.md`(10/15 제안, **합의 전**), 인터페이스 계약 담당(roadmap), Jira 스프린트 W2(10/19). ⚠️가 붙은 칸은 회의에서 확정한다(§13.3).

### 13.1 트랙별 담당

| 트랙 | 담당 | 주로 맡는 요구사항 | 함께 맡는 요구사항 | 정의하는 계약·문서 | 검토자 (제안) | 기대는 트랙 |
|---|---|---|---|---|---|---|
| ① 네트워크·프로토콜 + 백엔드 A | 상해 | F-04, F-05, F-07, F-12(판정), N-03 | F-09(세션 로직), F-14(망 설계 값), O-05 | IF-M00~M08 [mqtt-protocol.md](../04-architecture/mqtt-protocol.md), [floor-control.md](../04-architecture/floor-control.md), IF-C01~C13(⑥과 공동), 이 문서(SRS), GLOSSARY | 이정범, 이승현 | 인프라(브로커·무선망), ⑥(계약), ⑤(표시) |
| ⑥ 백엔드 B·하드웨어 | 이정범 | F-08, F-06 ⚠️, O-02 | F-03(재생), F-10(설정 저장), F-11(화면 데이터), N-06-R4(워커 재시작) | IF-W01~ `ws-events.md`, IF-H01~H05 핀 배정·배선, IF-C01~C13(①과 공동) | 상해, 이승현 | ③④(모델 래퍼), ⑤, 인프라(설정 파일 형식) |
| ② MT | 권준선 | F-02, F-13 | N-02(MT 구간), N-08(gemma-translator 의존성), M1 중간 점검 | IF-A02 `translate()`, §6.2 용어집 형식, `latency-budget.md`(N-02 구간 예산과 측정 결과 기록, `docs/04-architecture/`, WP-43 산출물) ⚠️ | 차서영, 이정범 | 인프라(Pi·버전 고정표), ⑥(워커 관리) |
| ③④ ASR·TTS | 차서영 | F-01, F-03, N-04 | F-06 ⚠️, F-07-R10(무음 10초 감지), N-02(ASR·TTS 구간) | IF-A01 `asr.stream()`, IF-A03 `tts.stream()`, 한국어 ASR·TTS 결정 기록(ADR) | 권준선, 이정범 | ⑥(오디오 장치), 인프라(USB 오디오) |
| ⑤ 화면 앱 | 이승현 | F-09(화면), F-10(설정 화면) ⚠️, F-11 | F-12(경고 표시) | `src/types/protocol.ts`(IF-W 사용 측) | 이정범, 상해 | ⑥(`ws-events.md`), ①(발언권 상태 뜻) |
| 인프라 | 손정민 | F-14(구성·자동화), N-05, N-07, N-08 | N-01(오프라인 확인), F-10(역할별 서비스 기동), N-06 | 버전 고정표, 단말 설정 파일·공통 설정 형식 §6.1(로드맵 계약 담당), §5.4 화면(해상도·터치·키오스크), §7 운영·배포(배포 §7.7 포함), 운용 가이드 | 상해(무선망·브로커), 이정범(systemd·설정) | ①(브로커 설정 값), ⑥(설정 파일 사용) |
| 전체 | — | N-06(30분 연속), T-E2E-01·02, O-01·O-03·O-04 | — | — | — | — |

- MR 리뷰 수: 코드 MR 2명 이상, `*-docs` MR 1명([git-jira-convention.md](../05-plan/git-jira-convention.md)).
- 계약을 바꾸면 정의 담당이 먼저 문서를 고치고, 사용 측 트랙에 알린다.

### 13.2 요구사항별 담당

| 요구사항 | 주 담당 | 함께 | 마일스톤 | 에픽 |
|---|---|---|---|---|
| F-01 ASR | 차서영 | 이정범(오디오 어댑터, B-2·B-3) | M1 | -1 |
| F-02 MT | 권준선 | 이정범(호출, B-4), 상해(언어 판단, A-9) | M1 | -1 |
| F-03 TTS | 차서영 | 이정범(재생, B-5) | M1 | -1 |
| F-04 1:N 브로드캐스트 | 상해 | — | M2 | -2 |
| F-05 자기 발화 필터 | 상해 | — | M2 | -2 |
| F-06 TTS 재생 큐 | 이정범 ⚠️ | 차서영(TTS 조각·중단) | M1(단말 안) → M2 | -2 |
| F-07 발언권 제어 | 상해 | 이승현(진행자 화면), 이정범(버튼·마이크) | M3 | -3 |
| F-08 버튼·LED | 이정범 | 상해(LED 패턴 결정, A-5), 차서영(무음 10초) | M4 | -5 |
| F-09 진행자 대기열·세션 관리 화면 | 이승현 | 상해(세션 로직, A-10), 이정범(WS) | M3 | -3 |
| F-10 부팅 후 역할·언어 설정 | 이승현(화면) ⚠️ | 이정범(저장), 손정민(설정 파일 형식·역할별 기동) | M1(설정) → M2(진행자 무선망) | -6 |
| F-11 화면 표시 | 이승현 | 이정범(WS 데이터), 손정민(해상도·키오스크) | M3 | -6 |
| F-12 통신 범위 이탈 경고 | 상해 | 이승현(표시), 손정민(RSSI 실측 협조) | M3(판정) → M4 | -4 |
| F-13 고유명사 용어집 | 권준선 | 차서영(용어집 자료조사, AIHub [멘토 #2]) | M3 | -1 |
| F-14 자체 무선망 | 손정민 ⚠️ | 상해(브로커 설정 값) | M4 | -4 |
| N-01 완전 오프라인 | 손정민(외부 접속 차단·확인) | 전체 | M4 | 없음 → -7 제안 ⚠️ |
| N-02 번역 지연 | 권준선 ⚠️ | 차서영, 이정범 | M1 | -1 |
| N-03 단말 10대 | 상해 | 손정민(핫스팟 동시 접속) | M4 | -4 |
| N-04 소음 강건성 | 차서영 | — | M2(측정) → M5 | -8 |
| N-05 동일 이미지·예비 단말 | 손정민 | — | M4 | -7 |
| N-06 30분 연속 시연 | 손정민 ⚠️ | 전체 | M5 | -8 |
| N-07 언더볼티지 | 손정민 | 이정범(`get_throttled` 모니터) | M1(어댑터) → 배터리 확보 시 | -7 |
| N-08 이식·버전 고정 | 손정민 | 권준선(MT 의존성), 차서영(Moonshine) | M0~M1 | -7 |
| O-02 대화 로그 | 이정범 | 이승현(내보내기 화면) | M5 | — |
| O-05 LoRa 설계 | 상해 | — | M5 | — |

### 13.3 담당이 겹치거나 비는 곳 — ⚠️ 회의에서 확정

| # | 무엇 | 문서마다 다른 담당 | 추천 | 관련 D |
|---|---|---|---|---|
| 1 | F-06 TTS 재생 큐 | backend-split B-6 이정범 / traceability ④ 차서영 / roadmap W2 ④ | 큐(순서·폐기·중단)는 **이정범**, TTS 합성 조각 크기·중단 API는 **차서영**(IF-A03). 카드 주 담당은 이정범 | D-31, D-35 |
| 2 | 무음 10초 감지 | roadmap ③④ 차서영 / backend-split B-2 이정범(오디오 어댑터) + A(반납 결정) | 무입력 판정 알고리즘(VAD·에너지 기준)은 **차서영**, 오디오 어댑터에 붙이는 것은 **이정범**, 한도 값과 반납 결정은 **상해** | D-30 |
| 3 | F-08 버튼·LED | traceability ⑥③ / backend-split B-1 이정범 + A-5 상해 | **이정범** 주, 상태 → LED 패턴 결정은 상해 | D-34 |
| 4 | F-10 설정 | traceability ⑤⑥ / roadmap 계약 "단말 설정 파일 형식 = 손정민" / backend-split B-9·B-10 이정범 | 파일 형식 **손정민**, 저장·REST **이정범**, 설정 화면 **이승현** | D-11, D-33 |
| 5 | F-14 무선망 | traceability ① / roadmap 인프라 "AP·mosquitto 설정 자동화" + ① "AP 망 설계" / Jira 핫스팟 실측 스토리 담당 상해 | 구성·자동화·실측 **손정민**, 브로커 설정 값(§5.1)은 상해 | D-16 |
| 6 | OS 설치·버전 고정표 | roadmap 인프라 손정민 / Jira 스토리 담당 상해(실제 작업도 상해, 10/15) | v1은 상해가 마무리해 MR, 이후 유지는 **손정민** | — |
| 7 | gemma-translator Pi 설치 | roadmap ② 권준선 / Jira 스토리 담당 상해 | Jira 담당은 상해지만 상해 쏠림(#15) 때문에 **권준선**으로 옮기기를 추천. 옮기지 않으면 설치·버전 기록은 상해, 측정·래퍼부터 권준선 | D-14 |
| 8 | 오케스트레이터 1단말 연결(③→②→④) | roadmap W2 ⑥ / backend-split A-11 뼈대(상해) + B-3~B-5 호출(이정범) | 루프·이벤트 뼈대는 **상해**, 모델 호출 연결은 **이정범** | — |
| 9 | 모델 워커 관리 | 로드맵에 없음(빈 곳) / backend-split B-11 이정범 | **이정범** | D-68 |
| 10 | N-02 지연 측정 총괄 | traceability ②③④ 공동 | 로그 형식(stage 목록)·`latency-budget.md`·끝-끝 측정은 **권준선**, 계측 로그 공통 모듈 구현은 **이정범**(WP-83), 구간별 측정은 각 트랙 | D-25 |
| 11 | N-06 30분 연속 시연 | traceability "전체"(주관자 없음) | 리허설 주관 **손정민**, 장애 주입 시나리오는 상해 | — |
| 12 | 시험 데이터(한·영 문장, 현장 소음, 블랙리스트, 용어집 초기 목록) | 어디에도 없음(C-19) | 평가 문장 **권준선**, 용어집 초기 목록(AIHub [멘토 #2])·평가용 음성 녹음·소음·블랙리스트 **차서영** | D-29 |
| 13 | test-plan 갱신(요구사항 열, 이 문서의 신규 테스트 이관) | 어디에도 없음 | **상해**(SRS와 함께) | — |
| 14 | 화면 앱 브랜치 전략(`dev-front` 통합 브랜치) | 컨벤션은 스토리 브랜치 → `develop` | 회의에서 정하고 컨벤션 문서에 반영 | D-79 |
| 15 | 상해 작업 쏠림 (§12.2: 95점, 다른 사람 33~69점) | roadmap이 뼈대·프로토콜·발언권·끊김 감지·SRS를 모두 상해에 둠, Jira 인프라·AI 스토리도 상해 | 실측(핫스팟·거리)은 **손정민**, gemma-translator 설치는 **권준선**, LED 패턴 결정은 **이정범**으로 옮긴다 | — |
| 16 | 마이크·USB 오디오 | N-04 카드 "인프라" / WP-64 차서영 / D-55 차서영·이정범·실습코치 / WP-86 이정범 | 사양 확인·구매 **차서영**, 장치 설정·오디오 어댑터 코드 **이정범**, 배선 확인 실습코치(C-18) | D-55 |
| 17 | 모델 워커 IPC·프록시 | 어디에도 없음(콜드 리드) | 프록시(§5.3 시그니처로 보이게 하는 코드)는 래퍼 담당 **권준선·차서영**, 워커 기동·재시작은 **이정범**(B-11) | D-80 |

### 13.4 이번 주(W2, 10/19~10/23)에 할 일

스프린트 목표: "1단말 파이프라인: ① 2단말 MQTT 브로드캐스트·자기 발화 필터·중복 제거 ② 번역 래퍼 API ③ 스트리밍 ASR+VAD ④ 스트리밍 TTS·재생 큐 ⑤ 참여자 화면 mock ⑥ 오케스트레이터 1단말 연결·systemd". 10/19 기준 Jira에는 ①과 문서 스토리만 있다. 나머지는 §12의 작업으로 스토리를 만든다.

| 사람 | 이번 주 | 작업 (§12) | Jira |
|---|---|---|---|
| 상해 | SRS 회의 확인·MR, MQTT 프로토콜 v1 MR(#02 결과 기록), OS·버전 고정표 MR, A·B 분담 합의, 2단말 MQTT 착수, gemma-translator Pi 설치 | WP-01, WP-02, WP-03, WP-09, WP-12, WP-10 | 있음 (SRS, MQTT 프로토콜, OS 설치, 2단말 MQTT, gemma-translator 설치, 핫스팟 실측) |
| 이정범 | A·B 분담 합의와 `contract/` 초안, `ws-events.md` v1, 1단말 파이프라인 연결 골격, TTS 재생 큐, 모델 워커 관리 | WP-09, WP-84, WP-87, WP-82, WP-81 | 없음 → 생성 |
| 권준선 | 모델 래퍼 계약 v1(§5.3), MT 호출 방식 비교, `translate()` 래퍼, 프롬프트 템플릿, Pi에서 엔진 벤치(TTFT·tok/s). WP-35~37은 gemma-translator 설치(WP-10)가 끝나야 시작 | WP-42, WP-37, WP-39, WP-36, WP-35 | 없음 → 생성 |
| 차서영 | `moonshine-voice` 버전 확인, 라이선스 서류 메일, `asr.stream()` 래퍼, 재생 주체 비교, 한국어 ASR·TTS Pi 실측, 용어집 자료조사(AIHub) | WP-52, WP-53, WP-56, WP-62, WP-54, WP-60, WP-65 | 용어집 자료조사만 있음 → 나머지 생성 |
| 이승현 | 참여자 화면 mock(발화자·원문·번역문, 5상태), 해상도 시험(손정민과), `protocol.ts`를 SRS 용어로 | WP-73, WP-113, WP-71 | 없음 → 생성 |
| 손정민 | 핫스팟 동시 접속 실측(이관 시), 버전 고정표 v1.1, 전원·발열 시험(쿨러가 없으면 쿨러 없이 1차), 배터리 확보 결정, 설정 파일 형식, 해상도 시험 | WP-08, WP-103, WP-100, WP-101, WP-106, WP-113 | 없음 → 생성 |

---

## 부록

### 부록 A. 학습 지도

요구사항을 구현하기 전에 읽을 것이다. "빈 곳"은 우리 문서에 아직 없는 지식이다. 빈 곳을 채우는 학습 문서를 쓰면 이 표에 링크를 더한다.

| 요구사항 | 필요한 기술·지식 | 학습 문서 | 빈 곳 (문서 없음) |
|---|---|---|---|
| F-01 | 샘플레이트·PCM·리샘플, 콜백 + 버퍼, VAD와 쉼 대기, Moonshine API·옵션, 환각과 4중 방어, CER·WER 정규화 | [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §1~4·§6~8, [asr-moonshine.md](../02-research/tech/asr-moonshine.md), [audio-frontend.md](../02-research/tech/audio-frontend.md), [noise-silero-vad.md](../02-research/papers/noise-silero-vad.md), [asr-flavors-of-moonshine.md](../02-research/papers/asr-flavors-of-moonshine.md), [eval-wer-cer-normalization.md](../02-research/papers/eval-wer-cer-normalization.md) | moonshine-voice 0.0.65 API 문서(0.1.5 기준 문서뿐), 한국어 `tiny-ko` Pi 5 수치, 한국어 정규화 규칙(`eval/normalize_ko.py`는 제안만), 쉼 대기 시간을 Moonshine에서 조절하는 법 |
| F-02 | prefill·decode·KV cache·대역폭, LiteRT-LM CLI·serve·Python API, 프롬프트 설계, 스트리밍·취소, 품질 평가(COMET·chrF) | [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md), [litert-lm-gemma4.md](../02-research/tech/litert-lm-gemma4.md), [gemma-translator.md](../02-research/tech/gemma-translator.md), [gemma-translator-walkthrough.md](../03-cs/backend/gemma-translator-walkthrough.md), [porting-checklist.md](../02-research/tech/porting-checklist.md), [README-mt.md](../02-research/papers/README-mt.md) 1~9 | SSE 필드 구조·프리픽스 캐시 API·GIL 해제 여부, Python API 스레드 수, 최종 프롬프트 문자열, 한↔영 E2B 품질 기준값 |
| F-03 | 스트리밍 합성, 조각 분할, 출력 버퍼·리샘플, PipeWire·사용자 서비스, TTS 라이선스 | [tts-options.md](../02-research/tech/tts-options.md), [on-device-llm-inference.md](../03-cs/audio-ai/on-device-llm-inference.md) §8, [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §3·§5·§7, [tts-speakstream.md](../02-research/papers/tts-speakstream.md), [tts-styletts2.md](../02-research/papers/tts-styletts2.md) | Pi 5 TTS RTF·첫 음성(모든 엔진), Moonshine 한국어 음성 가중치 라이선스, 소음 속 가청성·음량 기준 |
| F-06 | 생산자·소비자 큐, 시간 기준 폐기, asyncio 이벤트, 프로세스 간 취소 | [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) §7, [python-backend.md](../03-cs/backend/python-backend.md) §3·§7, [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) §4.4·§5 | 적체가 생기는 조건의 정량 분석(도착률 vs 처리율), MT·TTS 파이프라인 겹치기 설계 |
| F-08 | GPIO 기초, 풀업, 디바운스, Pi 5 RP1·lgpio, `RGBLED`·PWM, MockFactory | [gpio-gpiozero.md](../03-cs/system/gpio-gpiozero.md) §1~§7 | LED 저항값 계산·브레드보드 배선 실습, lgpio PWM 색 품질 |
| F-08 | 스레드 콜백 → asyncio 루프(`call_soon_threadsafe`) | [python-backend.md](../03-cs/backend/python-backend.md) §3·§4 | — |
| F-08, F-09 | 참여자 5상태, 낙관적·확정 표시, 처리표 | [floor-control.md](../04-architecture/floor-control.md) §2~§5, [03-cs/network/floor-control.md](../03-cs/network/floor-control.md) | — |
| F-09, F-11, §5.2 | HTTP vs WebSocket, snapshot, 재연결, 연결 상태 3종 | [websocket-local.md](../03-cs/network/websocket-local.md), [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) §4 | FastAPI·aiohttp WebSocket 실습(reading-list D에 링크만) |
| F-09, F-11 | 480x320 레이아웃, 터치 타깃, 글자 크기, 성능 | [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) §1·§2·§6 | 진행자 화면처럼 목록이 긴 화면의 소형 디스플레이 UX |
| F-10 | 장치별 설정 분리, systemd user service, `RestartPreventExitStatus` | [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §2·§6 | — |
| F-10 | NetworkManager 핫스팟, 참여자 Wi-Fi 프로필 | [wifi-softap.md](../03-cs/network/wifi-softap.md) §3·§6·§8 | — |
| F-10 | polkit·sudoers로 특정 명령만 허용 | — | **없음** (D-72) |
| F-10, F-09-R7 | 같은 Client ID 접속 시 끊김(takeover), retained `device_info`·presence | [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md) §3·§5 | — |
| F-11 | 오프라인 자산, 한글 글꼴 번들·서브셋 | [frontend-kiosk-ui.md](../03-cs/system/frontend-kiosk-ui.md) §5 | 글꼴 라이선스(Pretendard·Noto Sans KR) 정리 |
| F-11, IF-H05 | labwc 키오스크, Chromium 플래그 | [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §4 | KMS에서 HDMI 출력 해상도 강제(`video=`) |
| F-12 | Keep Alive 1.5배 규칙과 감지 시간 계산, Will·Will Delay, Session Expiry, presence 패턴 | [mqtt-deep-dive.md](../03-cs/network/mqtt-deep-dive.md) §3~§5, `mqtt-review-01.md`(브랜치 reading-list) | paho 2.x가 PINGRESP를 얼마나 기다리는지(참여자 쪽 감지 시간) |
| F-12 | 장애 감지의 정확성과 속도(느린 감지 허용의 뜻) | [03-cs/network/floor-control.md](../03-cs/network/floor-control.md) §7 | — |
| F-12 | RSSI(dBm vs 퍼센트), 이동평균, 히스테리시스 | [wifi-softap.md](../03-cs/network/wifi-softap.md) §1.4, §7 | 거리별 RSSI 실측값 |
| F-12 | 화면 앱 연결 상태 3종 구분, 재연결 | [websocket-local.md](../03-cs/network/websocket-local.md) §4 | — |
| F-13 | 용어 제약 번역, 프롬프트 주입 형식, 한국어 조사·형태소 매칭, 용어 지표 | [README-mt.md](../02-research/papers/README-mt.md) 시사점, [mt-moslem2023-adaptive-mt-llm.md](../02-research/papers/mt-moslem2023-adaptive-mt-llm.md), [mt-dinu2019-terminology-constraints.md](../02-research/papers/mt-dinu2019-terminology-constraints.md), [mt-wmt23-terminology-findings.md](../02-research/papers/mt-wmt23-terminology-findings.md), [mt-dipmt-dictionary-prompting.md](../02-research/papers/mt-dipmt-dictionary-prompting.md) | 한국어 형태소 분석기(Kiwi) 사용법, AIHub 데이터 찾기·이용 조건, 용어집 편집·배포 방법 |
| F-14 | 802.11 AP/STA, 채널·DFS, WLAN country, CYW43455 AP 한계 | wifi-softap §1~§2 | — |
| F-14 | NetworkManager 핫스팟 vs hostapd + dnsmasq, DHCP(DORA), mDNS, 인터넷 없는 AP | wifi-softap §3~§6 | NetworkManager 공유 모드의 NAT·방화벽 동작 |
| F-14, §7.2 | 같은 이미지에서 역할별로 시스템 서비스를 켜는 권한(systemd `.path` 유닛, polkit, sudoers) | — | **빈 곳.** 학습 문서 필요 |
| N-02 | 지연 정의·예산, monotonic 계측, 단말 간 시계(chrony), p50/p90 분석, CPU 경합·스레드 배분 | [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md), [eval-simuleval-average-lagging.md](../02-research/papers/eval-simuleval-average-lagging.md), [eval-laal.md](../02-research/papers/eval-laal.md), [porting-checklist.md](../02-research/tech/porting-checklist.md) §4 | 외부 녹음(입력·출력 동시 녹음)으로 끝-끝 지연을 재는 절차, `speech_end`를 얻는 법 |
| N-03 | 가상 단말로 부하 시험, `$SYS` 토픽, mosquitto 기본 한도 | mqtt-deep-dive §10, `03-cs/backend/README.md` 실습 | 가상 단말 도구 설계 |
| N-04 | 마이크 지향성·윈드스크린, 잡음 억제(RNNoise·speexdsp·DFN), SNR 혼합, 환각 KPI | [audio-frontend.md](../02-research/tech/audio-frontend.md), [README-speech.md](../02-research/papers/README-speech.md) 2~8, [noise-rnnoise.md](../02-research/papers/noise-rnnoise.md), [noise-deepfilternet.md](../02-research/papers/noise-deepfilternet.md), [noise-whisper-nonspeech-hallucination.md](../02-research/papers/noise-whisper-nonspeech-hallucination.md) | 마이크·USB 사운드카드 구매 사양, Pi 5에서 RNNoise·DFN 처리 시간, 풍절음 정량 근거, SNR 혼합 스크립트 |
| N-07 | Pi 5 전원 요구, USB 전류 한도, `get_throttled` 비트, 팬 곡선, 선행 검증 절차 | [raspberry-pi5-power-thermal.md](../03-cs/system/raspberry-pi5-power-thermal.md) §2~§6 | 부스트 모듈 PD 사양, `EXT5V_V` 공식 근거 |
| N-08 | 버전 고정표, 해시 고정, 오프라인 wheel, 업스트림 함정 | [porting-checklist.md](../02-research/tech/porting-checklist.md) §0~§3·§5, `02-research/tech/gemma-translator.md` §5·§8 | aarch64 wheel 해시를 PC에서 만드는 방법(`pip-compile` 크로스 플랫폼) |
| §5.1 | MQTT 5.0 전반(QoS, retained, 순서 보장 §4.6, No Local, Client ID takeover) | mqtt-deep-dive 전체, reading-list A-1 | — |
| §5.1 IF-M00 | 전송 계층 추상화, LoRa 제약 | [transport-abstraction-lora.md](../03-cs/network/transport-abstraction-lora.md) §1~§2 | — |
| §5.3 | 워커 프로세스, `multiprocessing.Queue`·`Event`, 스트리밍 이벤트 설계, mock | [speech-pipeline-latency.md](../03-cs/audio-ai/speech-pipeline-latency.md) §4, [python-backend.md](../03-cs/backend/python-backend.md) §3·§6 | 워커 재시작 방식(자식 프로세스 vs systemd 유닛) 비교 문서, 프로세스 간 PCM 전달(`shared_memory`) 실습 |
| §5.5 | asyncio 루프 하나 + 스레드 브리지(`call_soon_threadsafe`), 모델 워커 프로세스 | [python-backend.md](../03-cs/backend/python-backend.md) §3~§6 | — |
| §6.2 | JSON 스키마·검증, 유니코드 정규화(NFC) | — | 용어집 파일 형식 문서 전체(이 절이 처음) |
| §6.3 | SQLite 기본, 세션별 로그 설계 | — | **없음** (SQLite·스키마 문서) |
| §7.1 | 골든 이미지 복제, 장치별 설정 분리, cloud-init 1회 적용 | [linux-systemd-deploy.md](../03-cs/system/linux-systemd-deploy.md) §5·§6, `infra/os-install.md`(브랜치 -16) | machine-id·SSH 호스트 키 정리 절차(우리 이미지 검증) |
| §7.2 | systemd 유닛·지시어, 사용자 서비스·linger, journald, labwc 키오스크 | linux-systemd-deploy §1~§4 | 사용자 유닛에서 `network-online.target` 동작 |
| IF-H03·H04 | 샘플레이트·리샘플, ALSA·PipeWire 장치 지정 | [digital-audio-basics.md](../03-cs/audio-ai/digital-audio-basics.md) | USB 오디오 인터페이스·4극 잭 선택 |

### 부록 B. 출처 목록

근거 우선순위 순서로 적는다. "위치"가 브랜치인 문서는 그 브랜치가 `develop`에 병합되면 링크가 살아난다.

**① 명세**

| 문서 | 위치 | 이 문서에서 |
|---|---|---|
| 명세서 원문 | [spec-original.pdf](spec-original.pdf) | `[명세 p.N]` |
| 명세 구조화 요약 | [spec-summary.md](spec-summary.md) | ID 목록 |

**② 멘토링**

| 문서 | 위치 | 이 문서에서 |
|---|---|---|
| 멘토링 #1 (10월, 날짜 미기입) | [../meetings/2026-10-mentoring-01.md](../meetings/2026-10-mentoring-01.md) | `[멘토 #1]` |
| 멘토링 #2 (10/16) 준비본 | `../meetings/2026-10-16-mentoring-02.md` (브랜치 -12) | 질문만 있음. 답을 받으면 `[멘토 #2]` |

**③ 팀 결정**

| 문서 | 위치 | 이 문서에서 |
|---|---|---|
| ADR-0001 발화 단위 전송 · 0002 진행자 우선권(proposed) · 0003 시간 초과 판정 주체 · 0004 발언권 결정은 진행자 단말 하나 · 0005 진행자 교체 = 새 세션 | [../adr/](../adr/) (0001~0005) | `[ADR-000N]` |
| 운용 시나리오 S-01~S-10, 메시지 11종 | [../04-architecture/scenarios.md](../04-architecture/scenarios.md) | `[결정 10/13]` |
| 발언권 상태 머신, 처리표, 라운드 3 결정 | `../04-architecture/floor-control.md` (브랜치 -12) | `[결정 10/13]`, F-07 |
| MQTT 프로토콜 v1 | `../04-architecture/mqtt-protocol.md` (브랜치 -12, 10/15) | §5.1 |
| 백엔드 A·B 구현 범위 (제안, 합의 전) | `../04-architecture/backend-split.md` (브랜치 -12, 10/15) | §2.3, §5.5, §13 |
| 용어집 | [../GLOSSARY.md](../GLOSSARY.md) | §1.6 |
| 회의 결정 | 이 문서 | `[결정 MM/DD 회의]` |

**④ 조사 (실측 아님)**

| 묶음 | 위치 | 주로 쓴 곳 |
|---|---|---|
| 기술 조사: gemma-translator, LiteRT-LM·Gemma 4, Moonshine ASR, TTS 후보, 오디오 프런트엔드, 이식 점검표 | [../02-research/tech/](../02-research/tech/) | F-01~F-03, F-13, N-02, N-04, N-08 |
| 논문 노트 (MT·음성·평가·잡음) | [../02-research/papers/](../02-research/papers/) (README-mt, README-speech) | F-13, N-02, N-04 |
| CS: 오디오·AI (디지털 오디오, 온디바이스 추론, 음성 파이프라인 지연) | [../03-cs/audio-ai/](../03-cs/audio-ai/) | F-01, F-03, F-06, N-02 |
| CS: 백엔드 (Python 백엔드, gemma-translator 코드 읽기) | [../03-cs/backend/](../03-cs/backend/) | §2.3, F-02, F-06 |
| CS: 네트워크 (MQTT, Wi-Fi SoftAP, 발언권 이론, WebSocket, LoRa 추상화) | [../03-cs/network/](../03-cs/network/) | F-04, F-07, F-12, F-14, §5 |
| CS: 시스템 (키오스크 화면, gpiozero, systemd 배포, Pi 5 전원·발열) | [../03-cs/system/](../03-cs/system/) | F-08, F-11, N-05, N-07, §7 |
| MQTT 읽기 목록·복습 노트 | `../03-cs/backend/reading-list.md`, `mqtt-review-01.md` (브랜치 `be-docs/S15P31E111-12-reading-list`) | F-04, §5.1 |

**⑤ 계획**

| 문서 | 위치 |
|---|---|
| 로드맵(역할표, M0~M5, W1~W7) | [../05-plan/roadmap.md](../05-plan/roadmap.md) |
| 테스트 계획 | [../05-plan/test-plan.md](../05-plan/test-plan.md) |
| 리스크 관리표 | [../05-plan/risk-register.md](../05-plan/risk-register.md) |
| Git·Jira 컨벤션 | [../05-plan/git-jira-convention.md](../05-plan/git-jira-convention.md) |

**⑥ 실측 (단말)**

| 문서 | 위치 | 내용 |
|---|---|---|
| OS 설치 절차, 화면 터치 켜기(§7) | `../../infra/os-install.md` (브랜치 -16) | GPIO 점유, HDMI 800x480, sudo |
| 버전 고정표 v1 | `../../infra/version-pin.md` (브랜치 -16) | OS·커널·펌웨어·패키지 버전 |
| 단말 대장 | `../../infra/devices.md` (브랜치 -16) | 보드별 MAC·부트로더 |

**⑦ 화면 앱 코드**

| 무엇 | 위치 |
|---|---|
| 화면 시안(설정·참여자·진행자·범위 이탈, V2 시안)과 `src/types/protocol.ts` | 브랜치 `fe-feature/S15P31E111-15-kiosk-screens-scaffold`의 `frontend/` |

### 부록 C. 문서끼리 어긋나는 곳과 정리

SRS를 쓰면서 찾은 어긋남이다. 원래 문서를 고칠 때 이 표를 본다. "정리" 칸이 SRS의 기준이다.

**C.1 계획·공통**

| 주제 | 어디가 어떻게 다른가 | 정리 |
|---|---|---|
| 지연 정의 | 명세·traceability "번역 지연 1~2초" / risk R-02·README "첫 음성 2초 이내" / test-plan "발화 종료 → 첫 음성" / 조사 문서마다 시작·끝점이 다름 | N-02에서 하나로 정리, 멘토 확인(#02) 대기 ⚠️ |
| 단말 수 | 명세 검증 순서 ④ "3단말" / M3 "3~4단말" / 멘토 "최소 3~4대" / 보유 3대 / 시스템 README "6대" | 실기기 3 + 가상 단말(N-03). 4번째 이후는 가상 |
| 10대에 진행자 포함 여부 | 네트워크 README "사회자 1 + 참가자 최대 ~10대" / N-03 "단말 10대 내외" / floor-control Q5 "대기열 최대 9명" | 진행자 포함 10대로 해석 ⚠️ (N-03) |
| 마일스톤 | F-06은 M2인데 T-TTS-02는 M1 절 / F-13은 M3인데 T-MT-02는 M1 절, 로드맵은 W4 / F-08은 M4인데 T-FLOOR-04는 M3 | 카드의 "담당·일정"과 §12 WBS를 기준으로 한다. test-plan 갱신 작업(§12) |
| ADR 번호 | 멘토링 #1 "ADR-001 후보(NetworkManager)", R-04 "ADR-002/003"(ASR·TTS), python-backend "ADR-004 후보"(모델별 프로세스) / 실제 ADR-0001~0005는 다른 주제 | 새 ADR은 0006부터. 무선망은 D-16, 한국어 ASR·TTS는 D-12·D-13, 워커 방식은 §10 |
| 용어 | traceability "토큰", "관리자" / test-plan "발화 중" / roadmap `device_id` / 화면 앱 초안 Host·Guest / CS 문서 "사회자", "참가자", "브라우저", "타임아웃", "세그먼트" | GLOSSARY를 따른다(§1.6). 코드 식별자(`floor_*`, `utterance`)는 허용 |
| 끊김 기준 | 멘토 "10초 이상, 재시도 3회" / README "약 10초" / mqtt-protocol Keep Alive 6초 + Will Delay 3초 → 약 6~12초 | F-12에서 "약 10초 수준"으로 해석 ⚠️, T-NET-03 실측으로 확정 |
| 할루시네이션 기준 | 측정 지표 "5분에 0회" / T-ASR-03 "0회"(시간 조건 없음) | N-04에서 시간 조건을 붙인다 |
| 재생 큐 담당 | roadmap 이정범 / traceability F-06 ④ 차서영 / backend-split B-6 이정범 | §13.3 #1 |
| 확정처럼 적힌 미정 | info-sheet가 Moonshine 한·영, Kokoro, NetworkManager, Silero VAD를 확정처럼 적음 / R-04에서는 미정, Kokoro는 한국어 음성이 없음 | D-12, D-13, D-16 |
| 브랜치 | 컨벤션 초판 `dev` / 실제 `develop` / 화면 앱은 `dev-front` 통합 브랜치를 새로 씀 | `develop` 기준. `dev-front`는 §10 |
| 시간 초과의 분류 | CS floor-control 이론 "Revoked: timeout" / GLOSSARY·ADR-0003 "시간 초과 = 반납" | 반납(F-07-R17) |
| 진행자 쪽 무음 타이머 | CS 이론 "양쪽 + 서버 백업 타이머" / ADR-0003은 진행자 쪽 판정을 기각, 끊김 감지로 대체 | ADR-0003 (F-07) |
| 참여자 상태 이름 | GPIO 문서 IDLE/REQUESTING/SPEAKING/END / python-backend 3상태 / floor-control 5상태(세션 대기·대기·요청 중·발언 중·연결 끊김) / 화면 시안 "수신 중·발언 요청 중·발언 중·통신 범위 이탈" | floor-control 5상태(F-07, F-08 대응 표) |
| "낙관적" | 키오스크 UI 문서 "낙관적 업데이트 금지"(화면 앱 ↔ 백엔드) / floor-control "주황 점멸·소등은 로컬 즉시 = 낙관적 표시"(단말 ↔ 진행자 단말) | 서로 다른 층이다. 화면 앱은 백엔드 상태만 그리고, 낙관적 표시는 백엔드가 버튼·LED에만 한다(F-08) |
| 브로커·AP 주소 | systemd 문서 `MQTT_HOST=192.168.50.1` / Wi-Fi 문서·mqtt-deep-dive `10.42.0.1`(NM 기본) / hostapd 예시 `192.168.4.1` | D-16 결정에 따름. NM이면 `10.42.0.1` |
| 단말 번호 형식 | GLOSSARY `tr-01` / python-backend·systemd `dev-01` / mqtt-deep-dive `p03` / LoRa 문서 "1바이트 번호" / 실제 호스트 이름 `ssafy-01` | D-11 |
| 메시지 ID 형식 | python-backend uuid / LoRa 문서 발신자별 정수 / CS floor-control `{device}-{counter}` | mqtt-protocol v1: uuid4는 로그용, 중복 제거는 (세션, 발언, 발신, 발화) 키(D-08) |
| 놓친 발화 | mqtt-deep-dive "놓친 건 놓친 것, 짧은 만료" / reading-list "Session Expiry 60초로 살려 화면 표시" | D-09 (멘토) |
| 송신 시각으로 만료 판단 | mqtt-deep-dive "페이로드 timestamp로 만료" / python-backend "단말 간 비교 금지" | 받은 단말이 자기 시계로 판정(F-06, A-05) |
| OS 버전 | systemd 문서 "기획서에는 Bookworm" / 명세는 버전 없음 / numpy 2.5.1은 Python 3.12+ → Trixie | Trixie 기반 2026-10-06 이미지로 설치 완료 [실측 10/15] |
| paho 2.x × Python 3.13 | python-backend "3.13 예상" / paho 문서 지원 3.7~3.12 | 2단말 MQTT 작업(§12)에서 확인 |
| 브로커가 모든 이미지에 있어야 함 | systemd 문서 "mosquitto는 브로커 장치만", setup 스크립트는 클라이언트만 설치 / ADR-0005 "모든 이미지 동일, 진행자 역할만 무선망" | 모든 이미지에 mosquitto 설치, 진행자 역할일 때만 켬(N-05, §7) |
| 설정 시점 | systemd 문서 `device.env`(부팅 전, `LANG_IN`·`LANG_OUT` 두 개) / 명세 "부팅 후 설정", 화면 시안 설정 화면 | F-10, D-33 |
| 네트워크 대기 | systemd 문서 예시 `After=network-online.target` / 같은 문서 "오프라인 장비에서 네트워크 대기를 필수로 만들지 말 것" | §7 부팅 순서 |
| LED 빨강 | systemd 문서 "설정 누락 시 빨강" / floor-control Q6 "연결 끊김 빨강 점멸" / 전원 문서 "저전압 경고 LED 고려" | F-08 LED 대응 표에서 하나로 |
| 발언 중 버튼 | CS 문서 "발언 중 버튼 = 종료인지 ❓" / 명세 F-08 "본인 반납" | 반납(F-08) |
| 단일 장애점 | 명세 "단일 장애점 없음" / R-06 "진행자 단말이 단일 장애점" | 해석으로 대응(N-05 ⚠️) |
| 첫 연결 실패 | mqtt-deep-dive "첫 연결 실패는 예외" / python-backend 예제는 처리 안 함 | mqtt-protocol §5 "첫 연결 실패에도 재시도" |
| 화면 터치로 발언 요청 | 키오스크 UI 문서 "메인 버튼(발언 요청·취소)" / 명세 F-08은 물리 버튼만 | A-06, F-11 |
| 교보재 | spec-summary "미제공, 팀 확보" / 10/13 실제 수령 | §2.5 |

**C.2 네트워크·인프라**

| 어디 vs 어디 | 무엇이 다른가 | 정리 |
|---|---|---|
| mqtt-protocol §2·§5 "약 6~12초" vs 멘토 "10초 이상"(traceability, test-plan T-NET-03) | 최소 감지 시간이 10초보다 짧을 수 있다 | 세 방식 표와 잠정 12초 이내 ⚠️, D-17(멘토 #2 답 없음) |
| backend-split A-8 "하트비트·재시도" vs mqtt-protocol §5 Keep Alive만(앱 하트비트 없음) | 끊김 감지 수단 | mqtt-protocol을 따르고 하트비트는 D-17의 선택지 ② |
| infra `version-pin.md`·`devices.md`(10/15): 2·3호기 부트로더 ❓, SSAFY 등록 "신청" vs 10/19 사실 | 3대 부트로더 같음(2026-05-11), 3대 모두 SSAFY_202 접속 | SRS는 10/19 값 `[실측 10/19]`를 쓴다. infra 문서 갱신 필요 |
| version-pin V-1 추천 "최신(2026-09-25)으로 올림" vs 10/19 3대가 이미 같음 | V-1의 목적(같은 버전)은 이미 충족 | V-1 사실상 닫힘, 올리지 않고 고정 ⚠️(인프라 확인) |
| linux-systemd-deploy §6 `DEVICE_ID=dev-03`, `MQTT_HOST=192.168.50.1` vs mqtt-protocol `ssafy-0N`, `10.42.0.1` vs wifi-softap hostapd 예 `192.168.4.1` | 단말 번호 형식·브로커 주소 | mqtt-protocol 값 사용, D-11·D-16 |
| linux-systemd-deploy §1 "mosquitto.service(브로커 장치/모더레이터만)", §5 `setup.sh`는 `mosquitto-clients`만 설치 vs ADR-0005 같은 이미지 | 예비 단말이 진행자가 되려면 모든 이미지에 브로커가 있어야 한다 | §7.1·§7.2: 모든 이미지에 설치, 진행자 역할일 때만 켬 |
| linux-systemd-deploy §2.1 유닛 예 `After=/Wants=network-online.target` vs 같은 문서 §2.2 "오프라인 장비에서 네트워크 대기를 필수로 만들지 말 것" | 백엔드 유닛 의존 | §7.2: 백엔드는 `network-online.target`에 의존하지 않고 재접속으로 해결 |
| porting-checklist §2-A "호스트명 규칙 지정(`tr-01` 등)" vs os-install `ssafy-0N` vs GLOSSARY `tr-01` | 단말 번호·호스트 이름 | D-11(추천 `ssafy-NN`) |
| porting-checklist §1 "vite 5.4.21 / react 18.3.1 (lock)" vs 우리 화면 앱 lock(브랜치 -15) React 19.3.0, Vite 8.3.4 | 앞의 것은 업스트림 gemma-translator 값이다. 우리 화면 앱은 다른 버전 | §7.3: 고정표에 우리 lock 값을 적는다(N-08-R12) |
| 화면 앱 `package.json`의 `^` 범위 vs N-08 버전 고정 | 범위 지정 | lock 파일을 정본으로 본다(N-08-R12) |
| mqtt-protocol §1 paho 2.x "지원 Python 3.7~3.12" vs Pi Python 3.13.5 | 호환 미확인 | N-08-R7, 신규 T-OPS-06, Jira S15P31E111-20 |
| wifi-softap §3 NM 공유 모드 설명에 NAT 언급 없음 vs N-01-R4 "인터넷 경로를 주지 않음" | NM 공유 모드는 상위 인터페이스가 있으면 NAT를 열 수 있다 ⚠️ | F-14-R7 + 신규 T-NET-12 |
| os-install "비밀번호는 문서와 Git에 적지 않는다" vs ADR-0005 "SSID·비밀번호를 이미지에 고정" | 설치 스크립트가 비밀번호를 어디서 얻나 | F-14-R3: Git 밖에서 주입 ⚠️ |
| 로드맵 W1 ① "핫스팟 10대 접속 실측", R-07 "W1에 실측" vs 10/19 아직 안 함(Jira S15P31E111-17 열림) | 일정 밀림 | F-14 일정: M1 전 |
| 로드맵 M0 "전원 선행 검증", raspberry-pi5-power-thermal §1 "2주차 안에 검증" vs 배터리 미확보 | 명세 선행 검증이 밀림 | N-07: T-HW-03(어댑터)을 M1 전, T-HW-02는 배터리 확보 뒤 ⚠️ |
| floor-control §6 "끊김 판단 10초 이상, 재시도 3회 — 진행자 단말이 잰다" vs mqtt-protocol: 실제로는 브로커가 Keep Alive로 재고 진행자 단말은 `offline`을 받기만 한다 | 판정 주체 | F-12-R1: 판정은 진행자 단말, 근거는 브로커가 발행한 `offline` |
| mqtt-protocol §4.4 `change` 하나 vs F-07 처리표 #15 "세션 종료 (+발언 중이면 회수, 사유 세션 종료)" | 메시지 하나로 둘을 알릴 수 없다 | D-07 보강 (c) |
| scenarios S-02·S-04 `floor_grant`·`floor_revoke` 별도 메시지 vs mqtt-protocol `floor_state` 하나 | 메시지 종류 | §5.1.2 대응표(mqtt-protocol §3)를 따른다, D-07 |
| 화면 시안 `protocol.ts` `ConnectionStatus` = `ok`/`weak`/`reconnecting` vs F-12 "연결 끊김" | 끊김을 "재연결 중"으로 표현 | 같은 상태로 본다(재연결 시도 중 = 연결 끊김). 문구는 ⑤가 정함 |
| 화면 시안 `protocol.ts` `DeviceInfo.batteryPct` vs 배터리 잔량을 읽는 장치·요구 없음 | 근거 없는 필드 | N-07 구현 참고에 적음 ⚠️ |
| 화면 시안 `protocol.ts` `silenceSec` 주석 "10초 도달 시 자동 회수" vs GLOSSARY "시간 초과는 반납의 한 종류", ADR-0003 | 용어 | 반납(시간 초과)으로 읽는다(F-07-R17). ⑤에 알림 |
| infra README(브랜치 -16) "담당: 인프라 트랙(손정민)" vs Jira S15P31E111-16 담당 상해 | 담당 표기 | 카드에 둘 다 적음. 사람이 맞춘다 |
| N-03: network README "사회자 1 + 참가자 최대 ~10대", wifi-softap §2.1 "참가자 ~10대 + 사회자 자신" vs floor-control Q5 "10대 내외라 대기열 최대 9명" | 10대에 진행자 포함 여부 | N-03: 진행자 포함 ⚠️(안건 1-C) |
| linux-systemd-deploy §5 "6대에 같은 이미지" vs 보유 3대, 멘토 "최소 3~4대" | 단말 대수 | N-03: 실기기 3 + 가상 7 |

**C.3 AI 파이프라인**

| 어디 vs 어디 | 무엇이 다른가 | 정리 |
|---|---|---|
| gemma-translator §7, porting-checklist §3B, speech-pipeline-latency §2 vs ADR-0001, 명세 F-08, backend-split §2 | 앞의 셋은 "버튼을 누르는 동안 말하기(버튼으로 발화 종료)" 전제. 명세 버튼은 누를 때마다 상태가 바뀜 | 발화 경계는 VAD로만(F-01-R3). 버튼은 발언의 시작·끝만 |
| porting-checklist §4.1 "PTT 해제" vs asr-moonshine "VAD 종료 판정" vs speech-pipeline-latency "마지막 음성 샘플" | ASR·E2E 지연의 시작점 | `speech_end` = 마지막 말소리 끝(N-02-R1), 쉼 대기는 구간 ① |
| porting-checklist·speech-pipeline-latency·test-plan vs eval-simuleval vs eval-laal vs tts-options §4 | 지연 주 지표 4종(첫 음성 / 화면 첫 LLM 토큰 / 번역 완료 / ASR 확정 기점) | 주 지표 하나(첫 음성) ⚠️, 나머지는 보조. 멘토 확인 D-49 |
| gemma-translator "`base-ko`" vs porting-checklist "`tiny-ko`" / HF `UsefulSensors/moonshine-tiny-ko` vs `moonshine-ai/moonshine-tiny-ko` / 26M·27M·27.1M | 한국어 모델 이름·경로·크기 | "`tiny-ko`(0.0.65 내부 이름 `base-ko`, arch `TINY`)"로 적음 |
| asr-moonshine 표 "6.46% WER" vs 논문 FLEURS CER 8.9 | 한국어 정확도 지표 | 6.46%는 문자 가중 평균이라 CER에 가까울 수 있음. SRS는 논문 CER 값을 씀 |
| gemma-translator §8 #3 "멘토 지침대로 0.13.1 고정" vs 멘토링 #1 | 멘토는 버전을 지정하지 않음 | 0.13.1은 업스트림 고정값을 따른 **팀 결정** ⚠️ |
| HF 모델 카드 decode 7.6(Pi 5 16GB) / LiteRT-LM 페이지 8 / Google 블로그 9(Pi 5 8GB) / 명세 "약 1.4GB" vs 1546MB | Pi 5 decode·메모리 공개값 | 기기 메모리를 붙여 둘 다 적음. 명세 1.4GB는 블로그 8GB 값(1432MB)과 맞음 |
| porting-checklist §5 "llama.cpp 1순위 대안" vs Google 블로그 공개값(decode 4, 4406MB) | 대안이 속도 절반·메모리 약 3배 | D-14 보강에 적고 "다른 litert-lm 버전 먼저"로 |
| gemma-translator-walkthrough "단말당 TTS 2개(한·영)" vs 출력은 항상 자기 언어 | TTS 로드 개수 | 자기 언어 하나 ⚠️(F-03-R1, §5.3.2) |
| gemma-translator "한국어 TTS가 Kokoro인지 Piper인지 확정 불가(0.0.65)" vs tts-options "`ko_KR-melotts-medium`(main)" | 한국어 TTS 실체 | 0.1.5 문서 기준 값을 적고 버전 확인은 D-36 |
| tts-options 생성자 `TextToSpeech('ko-kr')` vs 빌더 `.language().load()` | API 형태(버전 차이로 추정) | D-36 |
| audio-frontend §7 "Pi OS Lite + ALSA 직결" vs 실제 이미지 stage4 데스크톱 + PipeWire 1.4.2 [실측 10/15], 명세 Chromium 키오스크 | 오디오 스택 | 데스크톱 이미지 + PipeWire(사용자 서비스). Lite는 쓰지 않음 |
| audio-frontend "48kHz 캡처" vs digital-audio-basics "처음부터 16kHz로 열기" | 캡처 샘플레이트 | 잡음 억제를 쓰면 48kHz, 안 쓰면 16kHz → D-54 |
| speech-pipeline-latency 300~700ms vs eval-simuleval 0.3~0.8s vs noise-silero-vad 200/400/600/800ms | 쉼 길이 후보 | 실험은 200/400/600/800ms(T-ASR-04), 결정 D-05 |
| audio-frontend "Moonshine 내장 VAD에 분절을 맡김" vs README-speech "Silero VAD를 따로 앞에" | VAD 위치 | 내장 VAD 우선, 쉼 길이 조절이 안 되면 Silero 단독 ⚠️ |
| noise-silero-vad "MIT" vs 일부 미러 "CC BY-NC" | Silero 라이선스 표기 | LICENSE 파일 직접 확인(N-04 구현 참고) |
| litert-lm §6·tts-options §4 "수신 단말은 ASR을 안 하므로 경합 없음", 리스크 R-08 "발화 중 그 단말 MT 휴지" vs 발언권을 받은 단말에 앞사람 발화가 남는 경우 | 발언 단말의 CPU·재생 | D-40 |
| porting-checklist §5 "역할별 로딩(수신기는 ASR 안 올림)" vs 모든 단말이 발언·수신 | 모델 로드 범위 | 모든 단말이 세 워커를 다 띄움 ⚠️(§5.3.2) |
| speech-pipeline-latency §2 "MT를 화자 쪽에서 할지 청자 쪽에서 할지는 결정사항" vs F-04 | MT 위치 | 받는 쪽(F-04, 멘토 "텍스트로만")으로 이미 정해짐 |
| backend-split B-6·로드맵 역할표·scenarios S-08 "재생 큐 = 이정범" vs traceability F-06 ④·로드맵 W2 ④ | F-06 담당 | D-48 회의에서 확정 ⚠️ |
| digital-audio-basics §7 "남은 재생 시간 합계 4초 초과 시 폐기" vs backend-split B-6 "받은 시각 기준" vs 안건 D-35 "기다린 시간, 후보 5초" | 적체 기준 | 받은 시각부터 기다린 시간(D-35), 값 미정 |
| traceability F-06 M2 vs test-plan T-TTS-02 M1 / traceability F-13 M3 vs test-plan T-MT-02 M1 vs roadmap W4 | 마일스톤 | F-06은 M1(단말 안) → M2(다단말), F-13·T-MT-02는 M3(실험 W4) |
| test-plan 지표 "할루시네이션 0회 / 5분" vs T-ASR-03 "0회"(시간 조건 없음) | 할루시네이션 기준 | 5분 조건을 넣음(F-01-AC3, N-04-R3) |
| audio-frontend §6 "MQTT `talk/end` 발행" vs floor-control·mqtt-protocol `floor_release`(사유 `timeout`) | 무음 10초 뒤 메시지 | B는 무음 신호(IF-C04)만 보내고 반납 메시지는 A가 `floor_release` |
| gemma-translator §8 #10 "헤드리스 수신기에는 Chromium 불필요" vs 명세 "모든 단말 화면 표시" | 수신 단말 화면 | 모든 단말에 화면 앱 |
| mqtt-protocol §4.6 "원문 최대 500자" vs ASR 쪽 확인 없음 | 원문 길이 | F-01-R12 ⚠️, T-ASR-05로 확인 |
| git-jira-convention 에픽 표 F-06 → -2 vs part-roles(다른 초안) F-06 → -1 | F-06 에픽 | git-jira-convention대로 -2 |
| 용어: audio-frontend "타임아웃" / scenarios S-08 "재생 대기열" / 여러 조사 문서 "세그먼트·청크·utterance" / gemma-translator "사회자", speech-pipeline-latency "모더레이터", gemma-translator §4 "브라우저" | GLOSSARY 위반 | 시간 초과 / TTS 재생 큐 / 발화·번역문 조각 / 진행자 / 화면 앱 |
| 용어집 주입 형식 라벨(README-mt A·B·C vs 논문 노트들) | 형식 이름이 문서마다 다름 | F-13 표의 A 블록·B 자연어·C 인라인으로 통일 |

**C.4 화면 앱·하드웨어**

| 어디 vs 어디 | 무엇이 다른가 | 정리 |
|---|---|---|
| 브랜치 `origin/dev-front` + -15 `frontend/README.md`("`develop` 밑에 트랙별 통합 브랜치 `dev-front`, FE 기능 브랜치는 `dev-front`로 MR", 커밋 c92d9f4는 "팀 Git Branch 전략 Notion 문서" 근거) vs `git-jira-convention.md` §4(develop판: "`develop`에서 분기 → `develop`으로 MR") | 통합 브랜치 단계가 컨벤션에 없다. 또 `dev-front`는 c22b7d4(develop의 첫 커밋)를 가리켜 10/19에 병합된 !1~!4가 없다 | SRS가 정할 일이 아님. 컨벤션 문서를 고치거나 dev-front를 쓰지 않거나 팀이 정한다. 그때까지 -15의 develop MR이 없다(안건 5) |
| `protocol.ts`(-15) vs mqtt-protocol·SRS | 역할 `host`, 언어 `KO/EN`, 참여자 3상태, 진행자용·참여자용 상태 따로, 세션·단말 목록·경고·snapshot 없음, `label` "참여자 3", `batteryPct`·`channel` | §5.2.10 대응표. 값은 mqtt-protocol에 맞춘다 |
| `protocol.ts` 주석 "무음 10초 도달 시 **자동 회수**(멘토링 확정)" vs GLOSSARY·ADR-0003 | 시간 초과는 **반납**의 한 종류 | 반납(시간 초과)으로 |
| -15 발언 중 화면 "번역 미리보기"(`translationPreview`) vs 명세 F-04 "각 단말이 자체 판단하여 번역", F-04-R7, R-08 | 발신 단말이 자기 말을 번역하는 기능은 명세에 없고 발언 중 CPU를 더 쓴다 | D-66(추천 뺌) |
| -15 화면 문구 "PTT 눌러서 발언 요청" vs backend-split §2 "누르고 있는 동안만 말하는 방식이 아니다" | PTT는 누르고 있는 동안 말하는 방식을 뜻한다 | "버튼"으로(F-11 구현 참고) |
| -15 참여자 화면의 "요청 취소"·"발언 종료" 터치 버튼 vs A-06(참여자는 버튼만), 명세 F-08(물리 버튼) | 터치 발언 조작을 받을지 정해지지 않았다 | D-61(추천 받지 않음), 받으면 F-08-R13 |
| -15 `index.css` 글꼴 `system-ui, "Malgun Gothic", "Apple SD Gothic Neo"` + README "시스템 폰트만" vs `frontend-kiosk-ui.md` §5 "한글 폰트 woff2 로컬 번들" | 지정한 두 글꼴은 Pi에 없다. Pi 이미지의 한글 글꼴 유무 미확인 | D-64, F-11-R11 |
| -15 CSS 글자 크기(대부분 11~13px) vs `frontend-kiosk-ui.md` §1(본문 18~20px, 상태 28px) | 조사 권장보다 작다 | F-11-R14 시작값, T-UI-09로 실물 확정 |
| -15 설정 화면 "입장"이 `hostDetected` 아니면 비활성 vs F-10(진행자가 무선망을 연다) | 진행자를 고르면 감지할 진행자가 없어 입장할 수 없다 | F-10 구현 참고(진행자는 조건 없이 입장) |
| -15 참여자 "통신 범위 이탈" 화면(연결 재시도 중이면 모두) vs floor-control §3 "진행자와 연결 끊김", mqtt-protocol §4.3(진행자 Pi 전체 다운 / 앱만 다운) | 내가 멀어진 것과 진행자 단말이 꺼진 것을 구분하지 못한다 | F-11-R10(연결 문제 3종 구분, 문구 "진행자와 연결 끊김") |
| -15 `HostScreen`(V1·V2) vs 명세 산출물 "세션 관리" [명세 p.3], scenarios S-01(단말 목록) | 세션 시작·종료, 단말 목록, 경고, 진행자 발언 상태가 없다 | F-09-R6~R10 |
| -15 `frontend/README.md` "BE-12의 WS 이벤트 규격(**백엔드1** 담당)" vs roadmap "백엔드 ↔ UI WebSocket 이벤트(`ws-events.md`) 정의 담당 **이정범**", backend-split §5 "WS 이벤트 형식은 **B**가 정한다" | 누가 정의하는지 표기가 다르다(-12는 MQTT 프로토콜 스토리) | §5.2 머리말: 정의 ⑥ 이정범(백엔드 B), 사용 ⑤ 이승현 |
| -15 README "자막 화면 FE-5 요구사항" vs SRS ID 체계 | `FE-5`는 SRS에 없는 ID | 화면 요구는 F-09·F-10·F-11 ID로 부른다 |
| `mqtt-protocol.md` §4.2 "진행자는 `device_info` 목록으로 역할 충돌(진행자 둘)을 경고" vs ADR-0005 "진행자 역할로 부팅한 단말만 무선망을 연다" | 진행자 단말 두 대는 각자 무선망·브로커를 열어 같은 브로커에서 만나지 않을 수 있다 → `device_info`로는 못 볼 수 있다 | F-10-R8(진행자 입장 전 같은 SSID 검사) + F-09-R7, D-21 |
| `mqtt-protocol.md` §4.2 "단말 번호 중복을 진행자 화면에 경고" vs 같은 문서 §1(Client ID = 단말 번호, 두 번째 접속이 먼저 것을 끊음), `device_info` 토픽이 단말 번호마다 하나(retained) | 두 단말이 같은 토픽·같은 Client ID를 써서 진행자에게는 한 단말이 접속·끊김을 반복하는 것으로만 보인다 | D-21(`boot_id` 등 필드 추가, 입장 전 확인) |
| `linux-systemd-deploy.md` §6 `LANG_IN`/`LANG_OUT` 두 개 vs 명세 F-10 "언어(한/영)", mqtt-protocol `device_info.lang` 하나 | 언어 필드 수 | 하나(`lang`) ⚠️ (§6.1) |
| `linux-systemd-deploy.md` §6 `/etc/interp/device.env`(부팅 전에 써 둔 파일, `ROLE=` 포함) vs F-10 "부팅 후 설정"(화면 선택), sudo 비밀번호 [실측 10/15] | 설정 시점과 쓰기 권한 | 단말 번호만 미리 쓰고 역할·언어는 화면에서, 사용자 경로(§6.1, D-33 보강) |
| `backend-split.md` B-9 "설정 저장(단말 번호까지 열지는 미정)", B-10 "SQLite: 세션 로그·**설정 영속화**" vs 안건 D-33(설정 파일 하나)·D-24(SQLite는 로그만) | 설정 저장소가 둘 | 설정 파일 하나, SQLite는 로그만 ⚠️ (§6.1, §6.3) |
| `linux-systemd-deploy.md` §6 "설정 누락 LED **빨강**" vs floor-control §7 Q6 "연결 끊김 **빨강 점멸**" | 빨강의 뜻이 겹친다 | 설정 오류 = 빨강 점등, 끊김 = 빨강 점멸 ⚠️ (F-08 표, D-57) |
| `gpio-gpiozero.md` §6 `END` 상태, "취소 직후 승인은 무시 + 진행자에게 취소 재전송", SPEAKING 중 버튼 ❓ vs floor-control §3·ADR-0004 | 상태 수, 경쟁 처리, 발언 중 버튼 | 5상태, 진행자 단말 쪽으로 덮어쓰기, 발언 중 버튼 = 반납(F-08) |
| `frontend-kiosk-ui.md` §4 "낙관적 업데이트 금지" vs floor-control §3 "낙관적 표시" | 같은 말이 다른 층(화면 앱 ↔ 백엔드 / 단말 ↔ 진행자 단말)을 가리킨다 | F-08 동작 아래 문단, F-11-R12에서 두 층을 나눠 씀 |
| `websocket-local.md` §4 재연결 최대 5초 vs `frontend-kiosk-ui.md` §4 최대 2~3초 | 재연결 상한 | 최대 2초 ⚠️ (§5.2.6) |
| test-plan T-UI-01~03 "480x320에서 터치 조작 가능" vs 실측 HDMI 800x480 [10/15] | 시험 조건의 해상도가 실제 출력과 다르다 | D-59 결정 뒤 T-UI-09로 실물 확인 |
| traceability F-10 마일스톤 M2 vs srs §11.1 검증 ② "1인 1디바이스 구조 전환" = F-10, M1 | F-10 마일스톤 | 설정 화면·파일 M1, 진행자 무선망 기동 M2 (F-10 담당·일정) ⚠️ |
| GLOSSARY(이 브랜치) 단말 번호 예시 `tr-01` vs 호스트 이름 `ssafy-0N`(os-install), 화면 시안 `DEV-03`, develop의 GLOSSARY에는 "단말 번호" 항목 없음 | 단말 번호 형식과 용어집 반영 상태 | D-11 보강(추천 `ssafy-NN` 하나로) |
| -15 `package.json` React `^19.2.8`·Vite `^8.3.0`(범위 지정) vs 업스트림 gemma-translator React 18.3.1·Vite 5.4.21, version-pin에 화면 앱 빌드 버전 없음 | 버전이 고정되지 않았고 업스트림과 다르다 | 단말에는 `dist/`만 들어가므로 실행에는 영향이 작다. lockfile과 버전 고정표에 적는다(N-08) |
| `risk-register.md`(develop) R-14 "해소" vs 남은 일(800x480, 화면 키보드, 핀) | 해소로 표시했지만 화면 관련 결정이 남았다 | D-59, D-60, D-56으로 넘김 |

### 부록 D. 변경 이력

| 날짜 | 판 | 바뀐 것 |
|---|---|---|
| 10/14 | v1 초안 시작 | §0 읽는 법, §1 개요 |
| 10/14 | — | F-04·F-05·F-07, N-01·N-05·N-06, §8 제약·가정, §9 선택 기능, §11 검증 순서 |
| 10/15 | — | 명세 재대조: §1.7 산출물 대응표, C-19 데이터 미제공, F-09에 세션 관리 포함 |
| 10/19 | v1 전체 초안 | §2 시스템 개요, F-01·02·03·06·08~14 카드, N-02·03·04·07·08 카드, §5 인터페이스, §6 데이터, §7 운영·배포, §10 결정 필요 목록, §12 작업 목록(WBS), §13 역할과 책임, 부록 A~D. 팀 회의 확인 전 |
| 10/19 | 콜드 리드 반영 | 맥락 없는 독자 4명(백엔드·AI·화면 앱·인프라 관점)의 질문으로 고침: 같은 SSID 규칙 통일, F-07 처리표 #0·#0a·#2b·#11a와 참여자 상태도 전이, 수신 규칙 #6·#7, 모든 단말 `device/+/info` 구독, IF-C12·IF-C13, 공통 설정 키(§6.1), 설정 오류 때 백엔드를 끝내지 않음, §7.1 외부 접속 차단 표, §7.7 배포, D-80~D-96, WP-122~WP-130, 일정 역순 D 기한 정리, 담당 겹침 #16·#17 |
