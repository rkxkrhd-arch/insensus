# Gemma 4 Technical Report (+ Gemma 4 모델 카드, LiteRT-LM Gemma 4 페이지)
- 저자/연도/게재처: Gemma Team (Sherif El Abd 외 다수) / 2026 (v1 2026-07-02, v2 2026-07-24) / arXiv:2607.02770 (cs.CL)
- 링크: (verified)
  - 논문: https://arxiv.org/abs/2607.02770
  - 공식 모델 카드: https://ai.google.dev/gemma/docs/core/model_card_4
  - LiteRT-LM Gemma 4 페이지(벤치마크 표): https://developers.google.com/edge/litert-lm/models/gemma-4
- 우선순위: 필독
- 관련 트랙: LLM / MT / 온디바이스 최적화

## 한 줄 요약
우리 번역 모델(Gemma 4 E2B)의 공식 기술 보고서다. E2B는 **유효 2.3B / 전체 5B**이며 Per-Layer Embeddings(PLE), KV 캐시 공유, 76M짜리 MTP drafter(투기적 디코딩용)를 갖는다. LiteRT-LM 공식 표의 **Raspberry Pi 5 CPU 측정값은 decode 8 tok/s, prefill 133 tok/s**다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 2.3B~31B 범위에서 연산 효율, 추론 속도, 메모리, 멀티모달(비전·오디오), 추론 능력을 함께 끌어올린다.
- **방법 (E2B 관련)**
  - 파라미터: 보고서 원문 표현은 "2.3B and 4.5B effective out of 5B and 8B total parameters"(E2B/E4B). 모델 카드에는 "2.3B effective, 5.1B including embeddings"로 적혀 있다.
  - Table 1의 E2B 구성: embedder 400M + 2,340M(per-layer embeddings), einsum 1,870M, 오디오 인코더 305M, 비전 인코더 150M, **drafter 76M**
  - PLE는 Gemma 3n과 같은 방식이다. "추가 embedder 파라미터"가 곧 per-layer embedding이다.
  - KV 캐시 공유 비율: E2B 20/35, E4B 18/42. E2B는 local:global attention을 4:1로 섞는다.
  - **MTP drafter**: 소형 autoregressive drafter head다. 별도 embedder와 4-layer Transformer로 이루어지고, 본 모델의 KV 캐시를 cross-attend하므로 별도 prefill이 필요 없다. E2B/E4B에서는 전체 어휘 projection(d×262,000) 대신 토큰 클러스터 top-k(d×4096)를 써서 비용을 줄였다. 보고서에는 acceptance rate나 speedup 수치가 없다(❓ 확인불가).
  - 양자화(Table 3, 32k context 기준 가중치 메모리): E2B는 bf16 4.6GB에서 mobile quantization 0.8GB로 줄고, int8 KV를 포함하면 0.85GB다. mobile quantization은 int2/int4 혼합 per-channel 가중치와 int8 activation을 쓴다.
- **결과 (E2B)**
  - MMMLU 67.4 (보고서 Table 5와 모델 카드 일치)
  - CoVoST 음성→텍스트 번역 BLEU: 보고서 평균 35.4 (ja/de/fr/es/it/ru/zh→en 7개, Gemma 3n E2B는 31.6). 모델 카드에는 CoVoST 33.47로 적혀 있어 언어 집합이 다른 것으로 보인다. 정확한 차이는 ❓ 확인불가.
  - FLEURS ASR 평균 0.090 (Gemma 3n E2B 0.108). **한국어 CER 0.066**(E4B 0.053)
  - WMT24++ 같은 텍스트 MT 벤치마크는 보고서에 **없다**. 한↔영 텍스트 번역 품질은 직접 측정해야 한다.
  - 컨텍스트: 모델 카드 기준 128K. 오디오 입력은 최대 30초다.
- **LiteRT-LM 공식 벤치마크 (Gemma-4-E2B, .litertlm 2.58GB)**

| 기기 | 백엔드 | Prefill tok/s | Decode tok/s | TTFT s | Peak CPU MB |
|---|---|---|---|---|---|
| Raspberry Pi 5 16GB | CPU | 133 | 8 | 7.8 | 1546 |
| Linux Arm (2.3/2.8GHz) | CPU | 260 | 35 | 4 | 1628 |
| MacBook Pro M4 | CPU | 901 | 42 | 1.1 | 736 |

  - MTP 효과(같은 페이지): 모바일 GPU에서 최대 2.2배, **모바일 CPU에서 최대 1.5배** decode 가속, "zero quality degradation"
  - 벤치마크의 프롬프트 길이와 MTP 사용 여부는 페이지에 없다(❓ 확인불가). TTFT 7.8s ≈ 1024/133이므로 1k 토큰 prefill로 **추정**되지만 확인되지 않았다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **지연 예산 계산의 기준값**: Pi 5에서 decode 8 tok/s라면 출력 20토큰에만 약 2.5초가 든다. 1~2초 목표를 맞추려면 (a) 출력 길이를 줄이도록 짧은 청크 단위로 번역하고, (b) 프롬프트를 짧게 유지하고(prefill 133 tok/s이므로 프롬프트 200토큰이면 약 1.5초), (c) MTP를 켜고, (d) 번역 결과를 스트리밍으로 표시해야 한다. 1주차에 우리 Pi 5 8GB에서 같은 표를 재측정하는 것이 첫 실험이다.
2. **용어집 주입 비용**: 프롬프트 토큰이 늘면 TTFT가 선형으로 늘어난다. 용어집 전체가 아니라 **입력 문장에 매칭된 항목만** 넣는다.
3. **MTP on/off A/B 실험**: 공식 페이지는 CPU에서 E4B에만 MTP를 권장한다고 서술한다. 따라서 E2B on Pi에서 실제 이득이 있는지 측정해야 한다(tok/s, TTFT, 번역 결과 동일성).
4. **메모리**: peak 1.5GB 수준이므로 8GB Pi에서 ASR(Whisper 계열)과 함께 상주할 여지가 있다.
5. **E2B 내장 ASR/AST 검토**: 한국어 CER 0.066이고 오디오 입력은 30초 제한이다. 별도 ASR 대신 E2B 단일 모델로 처리하는 구성을 비교 후보로 둔다. 다만 오디오 토큰 prefill 비용을 측정해야 한다.

## 같이 볼 것
- llm-gemma3n-ple.md (PLE·KV 공유의 원 출처), llm-matformer.md
- llm-speculative-decoding.md (MTP drafter의 이론적 배경)
- mt-translategemma.md (Gemma 계열 번역 특화 프롬프트)
- llm-awq.md, llm-gptq.md (int4 양자화)
