# Introducing Gemma 3n: The developer guide (Per-Layer Embeddings·MatFormer·KV 캐시 공유 출처)
- 저자/연도/게재처: Omar Sanseviero, Ian Ballantyne (Google) / 2025-06-26 / Google Developers Blog (논문 아님. PLE 단독 논문은 찾지 못함)
- 링크: (verified) https://developers.googleblog.com/introducing-gemma-3n-developer-guide/ , 모델 개요: https://ai.google.dev/gemma/docs/gemma-3n
- 우선순위: 권장
- 관련 트랙: LLM 구조 / 온디바이스

## 한 줄 요약
E2B/E4B의 "E(effective)" 개념이 처음 나온 공식 문서다. PLE(층별 임베딩을 CPU에서 계산·캐시)와 KV 캐시 공유(prefill 2배)로 5B짜리 모델을 2B급 메모리로 돌린다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 모바일·엣지 기기에서는 가속기 메모리가 작아 큰 모델의 품질을 쓰기 어렵다.
- **방법**
  - **MatFormer**: E2B는 E4B 학습 중에 함께 최적화된 서브모델이다. 미리 추출한 E2B는 "최대 2배 빠른 추론"을 낸다. Mix-n-Match로 층별 FFN hidden(8192~16384)을 조절하거나 일부 층을 건너뛰면 중간 크기를 만들 수 있다. 런타임에 E4B와 E2B 경로를 오가는 elastic execution은 향후 과제로 남아 있다.
  - **PLE (Per-Layer Embeddings)**: 층별 임베딩을 CPU에서 로드·계산한다. 가속기 메모리에는 core transformer 가중치(E2B 약 2B, E4B 약 4B)만 올린다. 모델 개요 문서에 따르면 PLE 파라미터는 빠른 로컬 저장소에 캐시할 수 있다.
  - **KV 캐시 공유**: 중간 층의 local/global attention K/V를 상위 층과 공유한다. Gemma 3 4B 대비 **prefill 2배 개선**으로 스트리밍 응용의 TTFT를 줄인다.
  - **오디오 인코더**: USM 기반이며 160ms당 토큰 1개(약 6 tok/s)를 만든다. ASR과 AST를 지원하고, 출시 시점 기준 30초 클립까지 처리한다.
- **결과**: 원시 파라미터는 E2B 5B, E4B 8B다. "전통적 2B/4B 모델과 비슷한 메모리"로 동작하며, 최소 메모리는 E2B 2GB, E4B 3GB다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
- **"2.3B인데 왜 파일이 2.58GB인가"를 설명하는 근거**다. 전체 파라미터 약 5B 중 상당 부분이 PLE 테이블이다. 메모리·발표 자료에서 effective/total을 구분해 쓴다.
- Pi 5는 GPU 가속기를 쓰지 않는 CPU 전용 환경이다. 따라서 PLE의 "가속기 메모리 절약" 이점은 우리에게 직접 적용되지 않는다. 다만 PLE 캐시를 빠른 저장소에 두는 설정이 있으므로 **SD카드 vs NVMe SSD**에 따라 로딩·추론 시간이 달라질 수 있다. 2주차에 저장 매체별 콜드 스타트 시간과 tok/s를 측정한다. LiteRT-LM에서 이 동작을 어떻게 설정하는지는 ❓ 확인불가.
- KV 캐시 공유로 prefill이 빨라졌다는 점은 용어집을 프롬프트에 넣는 방식이 감당할 만하다는 근거다. 그래도 Pi 실측(133 tok/s, Gemma 4 페이지)으로 검증해야 한다.
- AI 가속기 HAT(예: Hailo 계열)을 검토할 때, PLE를 CPU에 두고 core만 가속기에 올리는 분리 구조가 이론상 HAT 활용과 잘 맞는다. 다만 LiteRT-LM이 해당 HAT을 지원하는지는 ❓ 확인불가.

## 같이 볼 것
- llm-matformer.md, llm-gemma4-technical-report.md
