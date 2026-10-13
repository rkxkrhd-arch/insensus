# GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers
- 저자/연도/게재처: Elias Frantar, Saleh Ashkboos, Torsten Hoefler, Dan Alistarh / 2023 (arXiv 2022-10) / ICLR 2023
- 링크: (verified) https://arxiv.org/abs/2210.17323 , 코드: https://github.com/IST-DASLab/gptq
- 우선순위: 참고
- 관련 트랙: 양자화 / 온디바이스

## 한 줄 요약
근사 2차 정보(Hessian)를 이용해 층별로 가중치를 하나씩 양자화하고 오차를 보정하는 **원샷 PTQ**다. 175B 모델을 GPU 약 4시간 만에 3~4bit로 줄이면서 정확도 손실이 거의 없다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 기존 원샷 양자화는 대형 GPT에서 4bit 이하로 내리면 정확도가 무너지고, 재학습 기반 방법은 너무 비싸다.
- **방법**: OBQ(Optimal Brain Quantization) 계열이다. 층 단위 재구성 오차를 최소화하도록 열 순서대로 양자화하고, 남은 가중치를 Hessian 역행렬로 갱신한다. 이를 대형 모델에 맞게 근사·고속화했다.
- **결과(초록)**
  - 175B GPT를 약 **4 GPU 시간**에 양자화
  - 가중치당 **3~4bit**에서 무시할 만한 정확도 손실. 기존 원샷 방법보다 압축률 2배 이상
  - 2bit나 ternary에서도 "합리적" 정확도
  - 생성 추론에서 FP16 대비 A100 약 **3.25배**, A6000 약 **4.5배** 가속(GPU 커널 기준)

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
- **직접 적용 가능성은 낮다**: 우리 모델은 Google이 이미 양자화한 .litertlm(Gemma 4 보고서상 mobile quantization은 int2/int4 혼합 per-channel 가중치 + int8 activation)이다. GPTQ로 다시 양자화해 LiteRT-LM에 넣는 경로는 공식 지원 여부가 ❓ 확인불가이고, 6주 범위를 넘는다.
- **활용처**: (1) 발표 자료에서 "int4 가중치 양자화가 품질을 거의 유지한다"는 일반 근거로 인용한다. (2) 비교 실험용 대안 경로(llama.cpp GGUF Q4 vs LiteRT-LM)를 검토할 때 배경 지식으로 쓴다. GGUF의 Q4 양식은 GPTQ와 다른 방식이므로 혼동하지 않도록 주의한다.
- GPU 가속 수치(3.25×/4.5×)는 **Pi 5 CPU에 옮겨 적용할 수 없다**. CPU에서 양자화의 이득은 주로 메모리 대역폭 절감에서 나오며, 우리 장비에서 실측해야 한다.
- 실험 제안(선택): 같은 문장셋으로 .litertlm 기본 양자화 모델과 다른 정밀도 변종(배포되어 있다면)의 chrF/COMET과 decode tok/s를 비교한다.

## 같이 볼 것
- llm-awq.md, llm-gemma4-technical-report.md
