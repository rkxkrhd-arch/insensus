# SimulEval: An Evaluation Toolkit for Simultaneous Translation (AL/AP/DAL의 음성 버전)
- 저자/연도/게재처: Xutai Ma, Mohammad Javad Dousti, Changhan Wang, Jiatao Gu, Juan Pino (Facebook AI, JHU) / 2020 / EMNLP 2020 System Demonstrations
- 링크: (verified) https://aclanthology.org/2020.emnlp-demos.19/ , arXiv: https://arxiv.org/abs/2007.16193 , 코드: https://github.com/facebookresearch/SimulEval
- 우선순위: 필독
- 관련 트랙: 평가 / 지연

## 한 줄 요약
동시통역(텍스트·음성)의 지연을 재는 표준 도구다. AP, **AL**, DAL을 정의하고, 이를 **음성 입력(시간 단위, ms)** 으로 확장했다. IWSLT 동시통역 트랙의 공식 평가 도구로 쓰였다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 동시통역은 품질뿐 아니라 지연도 함께 평가해야 하는데, 표준 절차가 없었다.
- **방법**
  - 서버(원문 공급 + 평가)와 클라이언트(정책 실행)가 REST로 통신하며 실시간 상황을 시뮬레이션한다.
  - 지연 지표. d_i는 i번째 목표 토큰을 낼 때까지 읽은 원문 양이다.
    - **AP**(Average Proportion): 읽은 원문 비율의 평균. 길이에 불변이 아니다. wait-3의 AP는 |X|=|Y|=10일 때 0.72, 100일 때 0.52다.
    - **AL**(Average Lagging, Ma et al. 2019): `AL = 1/τ · Σ_{i=1..τ} [d_i − (i−1)/γ]`, γ=|Y|/|X|, τ=원문을 다 읽은 시점의 목표 인덱스. 이상적 정책 대비 뒤처진 정도이며 길이에 불변이고 직관적이다.
    - **DAL**(Differentiable AL, Cherry & Foster 2019): 각 단계에 최소 지연 1/γ를 부과해 τ 이후 토큰도 반영한다.
  - **음성 확장**: d_i를 소비한 오디오 시간(ms)으로 바꾼다. 출력이 너무 짧을 때(조기 종료) AL이 음수가 되는 문제가 있어, 이상적 정책을 **참조 길이 |Y*|** 기준으로 다시 정의했다.
- **결과**: 도구 논문이라 성능 수치는 없다. IWSLT 2020 동시 음성번역 과제에서 이미 광범위하게 쓰였다(초록).
- 후속 관행(IWSLT 2024 Findings 기준): 지연을 **초 단위**로 보고하고, 실제 연산 시간을 포함한 **computation-aware** 값을 괄호로 병기한다(https://arxiv.org/abs/2411.05088). 이 내용은 검색 결과 요약으로 확인했고 원문 표까지는 읽지 않았다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
우리는 단어 단위 동시통역이 아니라 **문장/절 청크 캐스케이드**(VAD → ASR → MT → 출력)다. 그래서 AL을 그대로 쓰기보다 같은 철학(입력 대비 얼마나 뒤처지는가 + 연산 시간 포함)으로 **E2E 지연 지표를 정의**한다.

| 지표 | 정의 | 목표 |
|---|---|---|
| **Speech-end → Translation-first-token** | 화자 발화(청크) 종료 시각 → 번역 첫 토큰 화면 표시 | 주 KPI, P50 ≤ 1.0s, P95 ≤ 2.0s |
| Speech-end → Translation-complete | 발화 종료 → 번역 마지막 토큰 | P50 ≤ 2.0s |
| 단계별 분해 | VAD 확정 지연 / ASR 시간 / MT TTFT / MT decode 시간 | 병목 식별용 |
| Computation-aware AL (선택) | SimulEval 방식 AL을 초 단위, 실제 연산 시간 포함으로 계산 | 논문 수치와 비교할 때만 |

- **측정 방법**: 녹음 파일을 실시간 속도로 재생해 입력하고(SimulEval 서버 방식), 각 단계에 `time.monotonic()` 타임스탬프를 로깅한다. 발화 종료 시각은 참조 강제 정렬이나 수동 라벨링으로 정한다. **VAD가 무음을 확인하는 대기 시간(hangover)도 지연에 포함**해야 한다. 이 값이 흔히 0.3~0.8s를 차지하며 튜닝 대상이다(구체 값은 우리 측정으로 확정).
- 모든 지연은 **같은 품질 지표(COMET/chrF)와 함께** 품질-지연 곡선으로 보고한다. 예: 청크 최대 길이별, MTP on/off별.
- SimulEval을 직접 쓸지는 2주차에 판단한다. 우리 파이프라인을 에이전트로 감싸는 비용이 크면 자체 로깅으로 대체하고, 지표 정의만 이 논문을 따른다.

## 같이 볼 것
- mt-stacl-wait-k.md (AL 원 정의), eval-laal.md (AL의 과생성 편향 수정), llm-speculative-decoding.md
