# 아키텍처 문서

조사(`02-research`, `03-cs`)가 끝난 뒤 설계 결정을 여기에 기록한다. **트랙 사이 계약 문서는 W1 안에 v1을 확정한다.**

| 문서 | 내용 | 담당 | 상태 |
|---|---|---|---|
| `system-overview.md` | 단말 내부 파이프라인(프로세스 구성) + 단말 간 구조 | ⑥ | 작성 예정 |
| `mqtt-protocol.md` | 토픽, QoS, retained, LWT, 메시지 스키마(JSON), 버전 필드 | ① | 작성 예정 (W1) |
| `floor-control.md` | 발언권 상태 머신, 버튼·LED·UI 상태 대응, 타임아웃 10초, 끊김 처리 | ① | 작성 예정 (W1) |
| `ws-events.md` | 백엔드 ↔ React UI WebSocket 이벤트 | ⑤⑥ | 작성 예정 (W1) |
| `latency-budget.md` | 단계별 지연 예산과 측정값 | ②③④ | 작성 예정 (W2) |

## ADR (Architecture Decision Record)

`adr/NNN-제목.md`. 되돌리기 어려운 결정만 기록한다.

후보:
- ADR-001 무선망: hostapd + dnsmasq vs NetworkManager 핫스팟
- ADR-002 한국어 ASR 모델
- ADR-003 한국어 TTS 모델
- ADR-004 단말 내부 프로세스 구조 (단일 프로세스 vs 모델별 프로세스)
- ADR-005 진행자 단말 장애 대응 (예비 단말 수동 교체)
- ADR-006 용어집 방식 (프롬프트 주입 vs 후처리 치환)

### 템플릿

```markdown
# ADR-NNN: 제목
- 상태: 제안 / 승인 / 폐기
- 날짜:
## 배경
## 선택지 (장단점)
## 결정
## 결과 (감수하는 것)
```
