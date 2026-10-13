# StyleTTS 2: Towards Human-Level Text-to-Speech through Style Diffusion and Adversarial Training with Large Speech Language Models
- 저자/연도/게재처: Yinghao Aaron Li, Cong Han, Vinay S. Raghavan, Gavin Mischler, Nima Mesgarani (Columbia Univ.) / 2023 / NeurIPS 2023
- 링크: https://arxiv.org/abs/2306.07691 · 코드 https://github.com/yl4579/StyleTTS2
- 우선순위: 권장
- 관련 트랙: TTS·재생

## 한 줄 요약
화자 스타일을 확산(diffusion)으로 샘플링하고 WavLM을 판별기로 쓰는 적대적 학습으로 **LJSpeech에서 사람 녹음 수준을 넘긴** 비자기회귀 TTS. 우리가 후보로 둔 **Kokoro-82M의 기반 구조**다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 기존 TTS는 운율과 스타일이 단조롭고, 참조 음성 없이 자연스러운 스타일을 만들기 어렵다.
- **방법**
  - 스타일을 잠재 확률변수로 보고 **스타일 확산**으로 생성한다. 노이즈 제거기는 3층 Transformer이고, 추론 시 5스텝이다.
  - 사전학습 음성 LM인 **WavLM(12층, 고정) + 학습 가능한 CNN 헤드**를 판별기로 쓴다.
  - 미분 가능한 길이(duration) 모델링을 쓴다.
  - 디코더는 LJSpeech에서 iSTFTNet 기반, VCTK와 LibriTTS에서 HiFi-GAN 기반이다.
- **결과**
  - LJSpeech: 실제 녹음 대비 CMOS-N +0.28(p=0.021)로 사람 녹음보다 선호되었다. MOS-N은 3.83, 실제 녹음은 3.81이다.
  - VCTK: CMOS-N -0.02(p=0.628)로 실제 녹음과 통계적으로 구분되지 않았다.
  - **RTF 0.0185**(VITS 0.0599, FastDiff 0.0769, ProDiff 0.1454). 측정 하드웨어는 GPU로 추정되지만 이 노트에서 확인하지 않았다(❓ 확인불가).
- **Kokoro-82M과의 관계** (HF 모델 카드 기준)
  - StyleTTS 2 + ISTFTNet 기반의 82M 파라미터 모델이다. "Decoder only: no diffusion, no encoder release"라서 스타일 확산을 빼고 고정 보이스 임베딩을 쓴다.
  - 라이선스 Apache-2.0, 학습 데이터 수백 시간.
  - **지원 언어는 미국·영국 영어, 일본어, 중국어, 스페인어, 프랑스어, 힌디어, 이탈리아어, 브라질 포르투갈어이고 한국어 보이스는 없다**(VOICES.md 기준).

## 우리 프로젝트 적용점
- **중요한 설계 리스크: Kokoro는 KO→EN 방향(영어 출력)에만 쓸 수 있다.** EN→KO 방향의 한국어 TTS는 따로 골라야 한다. 이 내용을 TTS 트랙 1주차 과제로 올리고, 후보 조사를 별도 tech 노트로 남긴다.
- 비자기회귀 구조라서 문장 단위로 한 번에 생성한다. 첫 소리 지연은 "문장 하나 전체 합성 시간"과 같다. 번역 출력을 **문장·구 단위로 잘라** TTS에 순차 투입하는 청킹 정책이 필요하다. 이 정책과 [tts-speakstream.md](tts-speakstream.md)의 interleaving 아이디어를 비교한다.
- Pi 5 실측 항목: 문장 길이별(5/10/20단어) 합성 시간, RTF, 메모리. 논문 RTF는 Pi 환경과 무관하므로 그대로 쓰지 않는다.
- 스타일 확산을 제거한 Kokoro의 선택(품질을 조금 포기하고 속도·단순성 확보)은 우리 "엣지 우선" 설계 원칙의 사례로 인용할 수 있다.

## 같이 볼 것
- [tts-speakstream.md](tts-speakstream.md)
- Kokoro 모델 카드: https://huggingface.co/hexgrad/Kokoro-82M
