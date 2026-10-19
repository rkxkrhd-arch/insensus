# AWQ: Activation-aware Weight Quantization for LLM Compression and Acceleration
- 저자/연도/게재처: Ji Lin, Jiaming Tang, Haotian Tang, Shang Yang, Wei-Ming Chen, Wei-Chen Wang, Guangxuan Xiao, Xingyu Dang, Chuang Gan, Song Han (MIT 외) / 2024 (arXiv 2023-06) / MLSys 2024 (Best Paper Award, arXiv 코멘트 기준)
- 링크: (verified) https://arxiv.org/abs/2306.00978 , 코드: https://github.com/mit-han-lab/llm-awq
- 우선순위: 권장
- 관련 트랙: 양자화 / 온디바이스

## 한 줄 요약
가중치 크기가 아니라 **활성값 크기**로 중요한 채널(약 1%)을 찾는다. 그 채널을 스케일링으로 보호하면 혼합정밀도 없이 4bit 가중치 양자화 오차를 크게 줄일 수 있다. 온디바이스 LLM을 정면으로 겨냥한 논문이다.

## 핵심 내용 (문제 → 방법 → 결과, 수치 포함)
- **문제**: 엣지 기기에서 LLM을 돌리려면 저비트 양자화가 필수다. 그런데 일부 중요한 가중치가 망가지면 품질이 크게 떨어진다.
- **방법**
  - 활성값 통계로 salient 채널을 찾는다. **약 1%의 salient 가중치만 보호해도** 양자화 오차가 크게 준다.
  - 혼합정밀도(하드웨어 비효율) 대신, 해당 채널을 수학적으로 유도한 스케일로 키운 뒤 양자화한다.
  - 역전파나 재구성을 쓰지 않아 calibration 셋에 과적합하지 않는다. 그래서 instruction-tuned 모델과 멀티모달 모델에도 일반화된다.
  - **TinyChat**: 4bit 온디바이스 LLM/VLM 추론 프레임워크
- **결과(초록)**: 언어 모델링, 코딩, 수학 벤치마크에서 기존 방법보다 우수하다. TinyChat은 데스크톱과 모바일 GPU에서 HF FP16 대비 **3배 이상** 빠르며, Llama-2 70B를 모바일 GPU에서 돌릴 수 있게 했다.

## 우리 프로젝트 적용점 (구체적: 어떤 설계 결정/실험에 쓰나)
1. **"번역 같은 생성 과제에서 4bit는 안전한가"의 근거**: AWQ는 instruction-tuned 모델에서도 일반화된다고 보고한다. 따라서 양자화된 E2B로 번역 품질을 크게 잃지 않을 것이라는 가설을 세울 수 있다. 단, 한국어 같은 비영어 생성 품질은 이 논문이 직접 다루지 않으므로 **우리 측정으로 검증**해야 한다.
2. **calibration 데이터 관점**: 우리가 직접 양자화를 해야 하는 경우(대안 런타임 사용 시), 한국어·영어 번역 문장으로 calibration하는 것이 합리적이다. AWQ는 calibration 과적합이 적다고 주장하지만, 언어 분포 차이에 대한 근거는 ❓ 확인불가.
3. **현 결정**: LiteRT-LM .litertlm의 기본 양자화(Google 제공)를 그대로 쓴다. 필요하면 2주차에 한해 llama.cpp 계열 int4 변종과 decode tok/s와 chrF를 비교해 "런타임 선택 근거" 표를 만든다.
4. AI 가속기 HAT 검토 시 가속기가 지원하는 정밀도(int8 위주인지 int4도 되는지)를 확인하는 체크리스트 항목으로 쓴다.

## 같이 볼 것
- llm-gptq.md, llm-gemma4-technical-report.md
