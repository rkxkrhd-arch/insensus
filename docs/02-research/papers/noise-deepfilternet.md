# DeepFilterNet (1·2·3): 저연산 풀밴드 음성 향상
- 저자/연도/게재처: Hendrik Schröter, Alberto N. Escalante-B., Tobias Rosenkranz, Andreas Maier
  - DeepFilterNet: A Low Complexity Speech Enhancement Framework for Full-Band Audio based on Deep Filtering, ICASSP 2022
  - DeepFilterNet2: Towards Real-Time Speech Enhancement on Embedded Devices for Full-Band Audio, IWAENC 2022
  - DeepFilterNet: Perceptually Motivated Real-Time Speech Enhancement (DeepFilterNet3 데모), Interspeech 2023 Show & Tell
- 링크: https://arxiv.org/abs/2110.05588 · https://arxiv.org/abs/2205.05474 · https://arxiv.org/abs/2305.08227 · 코드 https://github.com/Rikorose/DeepFilterNet
- 우선순위: 필독 (2편 위주), 1·3편은 참고
- 관련 트랙: 잡음·강건성 / ASR·오디오 전처리

## 한 줄 요약
ERB 대역 이득으로 스펙트럼 포락선을 먼저 복원하고, **deep filtering**(복소 필터)으로 음성의 주기 성분을 복원하는 2단계 구조. RNNoise보다 무겁지만 품질이 확실히 높다. 2편에서 **Raspberry Pi 4 RTF 0.42**를 보고했다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 48kHz 풀밴드 음성 향상 모델은 대부분 연산량이 크고 긴 시간 버퍼가 필요해 임베디드 기기에서 쓰기 어렵다.
- **방법**
  - 1단계는 ERB 스케일 이득으로 포락선을 향상한다. RNNoise·PercepNet 계열 아이디어다.
  - 2단계는 저주파 대역에 이웃 시간 프레임을 쓰는 복소 필터(deep filtering)를 적용해 고조파 구조를 복원한다.
  - 분리 합성곱과 그룹화된 선형·순환층으로 희소성을 강제한다.
  - DFN2에서는 학습 스케줄, 다중 해상도 스펙트럼 손실, 데이터 증강을 개선하고 DNN을 단순화했다. 학습 데이터는 DNS4 기반으로 깨끗한 음성 500시간 이상, 잡음 약 150시간이다.
- **결과 (DFN2 논문, VoiceBank+DEMAND, RTF는 노트북 Core i5-8250U 기준)**

  | 모델 | Params(M) | MACs(G) | RTF | PESQ |
  |---|---|---|---|---|
  | 잡음 원본 | – | – | – | 1.97 |
  | RNNoise | 0.06 | 0.04 | 0.03 | 2.33 |
  | DeepFilterNet(1) | 1.78 | 0.35 | 0.11 | 2.81 |
  | DeepFilterNet2 (단순화 DNN 단계) | 2.31 | 0.36 | 0.04 | 3.08 |
  - **Raspberry Pi 4에서 RTF 0.42**로 실시간이 가능하다.
  - DFN3 데모 논문은 단일 스레드 노트북 CPU에서 RTF 0.19를 보고한다.
  - 알고리즘 지연(룩어헤드 ms)은 논문 초록·표에서 확인하지 못했다(❓ 확인불가). 저장소 설정값으로 확인할 것.

## 우리 프로젝트 적용점
- **RNNoise의 상위 대안**이다. PESQ는 2.33에서 약 3.0으로 오르지만 Pi 4 RTF가 0.42다. Pi 5에서는 더 낮겠지만 ASR(Moonshine), 번역(Gemma E2B), TTS와 **CPU 4코어를 나눠 써야 한다**. 전처리에 코어 1개를 상시 고정하면 번역 지연이 늘어날 수 있다.
- 결정 실험(1주차 말~2주차): Pi 5에서 DFN2/3을 단독으로 돌렸을 때와 전체 파이프라인과 동시에 돌렸을 때의 RTF, CPU%, 추가 지연, 다운스트림 CER을 RNNoise와 비교한다. "품질 대비 지연" 표로 ADR을 작성한다.
- RNNoise와 마찬가지로 48kHz 모델이므로 16kHz ASR 입력과의 리샘플 경로를 정해야 한다.
- 지향성 마이크(하드웨어)와 DFN(소프트웨어)의 효과를 따로 측정한다. 마이크만으로 충분하다면 DFN은 빼서 CPU를 아낀다.

## 같이 볼 것
- [noise-rnnoise.md](noise-rnnoise.md)
- [noise-silero-vad.md](noise-silero-vad.md): 전처리 후 VAD 순서 결정
