# MatFormer: Nested Transformer for Elastic Inference
- 저자/연도/게재처: Devvrit, Sneha Kudugunta, Aditya Kusupati, Tim Dettmers, Kaifeng Chen, Inderjit Dhillon, Yulia Tsvetkov, Hannaneh Hajishirzi, Sham Kakade, Ali Farhadi, Prateek Jain / 2023 (arXiv), 2024 / NeurIPS 2024
- 링크: (verified) https://arxiv.org/abs/2310.07707 , NeurIPS: https://papers.neurips.cc/paper_files/paper/2024/hash/fe066022bab2a6c6a3c57032a1623c70-Abstract-Conference.html , 코드: https://github.com/devvrit/matformer
- 우선순위: 참고
- 관련 트랙: LLM 구조 / 온디바이스

## 한 줄 요약
FFN 블록을 마트료시카처럼 중첩시켜 함께 학습한다. 그러면 큰 모델 하나에서 추가 학습 없이 여러 크기의 서브모델을 꺼내 쓸 수 있다. Gemma 3n의 E2B⊂E4B 구조가 이 논문에서 나왔다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 배포 환경마다 필요한 모델 크기가 다른데, 크기별로 따로 학습하면 비용이 크다.
- **방법**: 각 Transformer 층의 FFN hidden을 g=4개 granularity(비율 {0.5, 1, 2, 4}, 즉 d_ff/8 ~ d_ff, S/M/L/XL)로 중첩해 동시에 최적화한다. 층마다 다른 granularity를 고르는 **Mix'n'Match**로 학습하지 않은 중간 크기도 만들 수 있다.
- **결과**
  - 850M decoder-only MatLM에서 582M~850M 서브모델을 추출했다. 독립 학습한 같은 크기 모델보다 validation loss와 1-shot 성능이 좋다(초록).
  - 서브모델과 XL 모델의 일관성이 baseline보다 최대 11.5% 높다.
  - 투기적 디코딩(393M S를 draft, 850M XL을 verifier로 사용): baseline 1.10×/1.08×에 비해 MatLM+공유 attention cache는 1.16×/1.14×다(LAMBADA/TriviaQA). 저자들은 "기존 투기적 디코딩보다 최대 6% 빠름"이라고 요약한다.
  - MatViT-L/16: 같은 추론 비용에서 baseline보다 최대 0.35% 정확하다. 검색에서는 정확도 손실 0.5% 미만으로 연산을 40% 줄인다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
- **배경 지식용**이다. Gemma 3n 개발자 가이드에 따르면 E2B는 E4B 안에서 함께 최적화된 서브모델이다. 그래서 "E4B 품질이 필요하면 같은 계열 E4B로, 속도가 필요하면 E2B로" 바꾸는 판단이 자연스럽다.
- Gemma 4 기술 보고서 본문에는 MatFormer 언급이 없다(llm-gemma4-technical-report.md 참고). Gemma 4 E2B도 MatFormer 기반인지는 ❓ 확인불가. 발표 자료에 "E2B는 MatFormer 서브모델"이라고 쓰지 않도록 주의한다.
- Mix'n'Match로 E2B와 E4B 사이 크기를 만드는 방법은 .litertlm 변환 파이프라인 작업이 필요해 6주 범위를 넘는다. **채택하지 않음**으로 결정하고 근거로 남긴다.
- 투기적 디코딩 개선 폭(약 6%)은 작다. 따라서 Gemma 4의 전용 MTP drafter를 쓰는 편이 현실적이다.

## 같이 볼 것
- llm-gemma3n-ple.md, llm-gemma4-technical-report.md, llm-speculative-decoding.md
