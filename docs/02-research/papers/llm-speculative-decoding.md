# Fast Inference from Transformers via Speculative Decoding (+ Gemma 4 MTP / LiteRT-LM)
- 저자/연도/게재처: Yaniv Leviathan, Matan Kalman, Yossi Matias (Google) / 2023 (arXiv 2022-11) / ICML 2023
- 링크: (verified) https://arxiv.org/abs/2211.17192 , LiteRT-LM Gemma 4 MTP 설명: https://developers.google.com/edge/litert-lm/models/gemma-4
- 우선순위: 권장
- 관련 트랙: 온디바이스 지연 최적화

## 한 줄 요약
작은 draft 모델이 여러 토큰을 먼저 추측하고, 큰 모델이 한 번에 병렬로 검증한다. 이렇게 하면 **출력 분포를 바꾸지 않고** 디코딩을 가속할 수 있다(T5-XXL 2~3배). Gemma 4의 MTP drafter가 이 아이디어를 쓰고 LiteRT-LM에 구현되어 있다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 자기회귀 디코딩은 K 토큰에 K번의 직렬 실행이 필요하고, 메모리 대역폭에 묶인다.
- **방법**
  - 관찰 ①: 어려운 생성 과제에도 쉬운 하위 단계가 섞여 있어 작은 모델로 근사할 수 있다.
  - 관찰 ②: 큰 모델은 draft 토큰들을 한 번의 forward로 병렬 검증할 수 있다. 새 샘플링 기법(speculative sampling)을 쓰면 출력 분포가 원래 모델과 동일하게 보장된다.
  - 재학습이나 구조 변경 없이 기존 모델에 적용할 수 있다.
- **결과**: T5-XXL에서 표준 T5X 구현 대비 **2~3배** 가속, 출력 동일.
- **Gemma 4 / LiteRT-LM에서의 형태**(llm-gemma4-technical-report.md 참고)
  - E2B에는 76M MTP drafter가 있다. 본 모델의 KV 캐시를 cross-attend하므로 별도 prefill이 필요 없다.
  - LiteRT-LM 공식 페이지: MTP는 "zero quality degradation"이며 모바일 GPU에서 최대 2.2배, **모바일 CPU에서 최대 1.5배** decode 가속을 낸다. CPU에서는 E4B에만 권장한다고 기술되어 있다.
  - Pi 5에서 MTP를 켰을 때의 수치는 공개 자료에서 찾지 못했다(❓ 확인불가). LiteRT-LM에서 MTP를 켜는 정확한 플래그나 API도 페이지에 없으므로 플랫폼 가이드에서 확인해야 한다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **최우선 지연 최적화 후보**: Pi 5 decode가 8 tok/s라 지연의 대부분을 decode가 차지한다. 품질 손실이 없다고 하므로 품질 재평가 부담이 작다. **MTP on/off A/B**를 2주차 핵심 실험으로 둔다.
   - 측정 항목: decode tok/s, 청크당 번역 완료 시간(P50/P95), 출력 문자열 동일성(같은 프롬프트, greedy)
2. **번역은 투기적 디코딩에 유리한 과제일 가능성**: 번역 출력은 원문에 강하게 묶여 있어 draft 적중률이 높을 수 있다. 특히 용어집으로 고정된 고유명사는 예측하기 쉽다. 이는 가설이며 수치 근거는 ❓ 확인불가이므로 실측으로 확인한다.
3. CPU에서 E2B에는 MTP가 권장되지 않는다고 적혀 있으므로, 이득이 없을 수도 있다는 결과도 미리 열어 둔다. 이득이 없으면 "청크 길이 축소 + 스트리밍 출력"으로 체감 지연을 줄이는 쪽에 집중한다.

## 같이 볼 것
- llm-matformer.md (서브모델을 draft로 쓰는 변형), llm-gemma4-technical-report.md, eval-simuleval-average-lagging.md
