# 아키텍처 문서

조사(`02-research`, `03-cs`)가 끝난 뒤 설계 결정을 여기에 기록한다. **트랙 사이 계약 문서는 W1 안에 v1을 확정한다.**

| 문서 | 내용 | 담당 | 상태 |
|---|---|---|---|
| [`scenarios.md`](scenarios.md) | 명세 F-xx를 시나리오로 풀고, 거기서 필요한 메시지 목록을 뽑는다 (mqtt-protocol.md의 입력) | ① | 초안 (10/13) |
| `system-overview.md` | 단말 내부 파이프라인(프로세스 구성) + 단말 간 구조 | ⑥ | 작성 예정 |
| [`mqtt-protocol.md`](mqtt-protocol.md) | 토픽, QoS, retained, Will, 메시지 스키마(JSON), 끊김 감지, 수신 검증, 브로커 설정 | ① | v1 초안 (10/15), 10/16 멘토 리뷰 요청 |
| [`floor-control.md`](floor-control.md) | 발언권 상태 머신, 버튼·LED·UI 상태 대응, 타임아웃 10초, 끊김 처리 | ① | 초안 (10/13) |
| [`backend-split.md`](backend-split.md) | 백엔드 A(단말 간 조정)·B(단말 내 입출력) 구현 범위와 둘 사이 계약 | ①⑥ | 제안, 이정범님 합의 전 (10/15) |
| `ws-events.md` | 백엔드 ↔ React UI WebSocket 이벤트 | ⑤⑥ | 작성 예정 (W1) |
| `latency-budget.md` | 단계별 지연 예산과 측정값 | ②③④ | 작성 예정 (W2) |

## ADR (Architecture Decision Record)

ADR은 [`../adr/`](../adr/)에 `0001-제목.md` 형식(4자리 번호)으로 둔다. 용어는 [`../GLOSSARY.md`](../GLOSSARY.md)를 따른다.

- 다음 세 가지를 **모두** 만족할 때만 쓴다: ① 되돌리기 어렵다 ② 맥락 없이 보면 의아하다 ③ 실제로 다른 선택지와 비교해 골랐다
- 형식은 짧게: 제목 + 1~3문장(배경, 결정, 이유). 상태(proposed / accepted / superseded), 검토한 선택지, 결과는 필요할 때만 붙인다
- 번호는 `../adr/`에서 가장 큰 번호 + 1

후보 (쓸 때 번호를 붙인다):
- 무선망: hostapd + dnsmasq vs NetworkManager 핫스팟
- 한국어 ASR 모델
- 한국어 TTS 모델
- 단말 내부 프로세스 구조 (단일 프로세스 vs 모델별 프로세스)
- 진행자 단말 장애 대응 (예비 단말 수동 교체)
- 용어집 방식 (프롬프트 주입 vs 후처리 치환)
