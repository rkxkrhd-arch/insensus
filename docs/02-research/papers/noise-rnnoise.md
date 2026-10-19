# A Hybrid DSP/Deep Learning Approach to Real-Time Full-Band Speech Enhancement (RNNoise)
- 저자/연도/게재처: Jean-Marc Valin (Mozilla) / 2017-09 arXiv, 2018 IEEE MMSP (5쪽)
- 링크: https://arxiv.org/abs/1709.08243 · 코드 https://github.com/xiph/rnnoise
- 우선순위: 필독
- 관련 트랙: 잡음·강건성 / ASR·오디오 전처리

## 한 줄 요약
전통 DSP 잡음 억제 구조는 그대로 두고, 튜닝이 어려운 추정기만 **소형 GRU(약 8.7만 가중치)**로 바꿔서 **Raspberry Pi 3에서도 코어 14%로 48kHz 실시간** 동작하는 잡음 억제기.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 전통 잡음 억제(잡음 추정 + VAD + 스펙트럼 추정)는 튜닝이 어렵다. 반대로 end-to-end DNN은 연산이 너무 무겁다. 논문은 수백만~천만 개 가중치가 드는 기존 예를 든다.
- **방법**
  - 20ms 창, 50% 오버랩(10ms 홉), Vorbis 윈도우를 쓴다.
  - 주파수 빈마다 마스크를 내는 대신 **22개 Bark 대역의 이득(gain)**만 예측해 출력 차원을 줄인다.
  - 대역 해상도가 거칠어 생기는 잔여 잡음은 **피치 필터**로 고조파 사이 잡음을 줄여 보완한다.
  - 네트워크는 GRU 기반으로 은닉층 4개, 총 215 유닛, **87,503개 가중치**다. 부가 출력으로 VAD 확률을 낸다(가중치 24개 추가).
  - 학습 데이터는 음성 6시간과 잡음 4시간을 조합해 만든 140시간이다. 음성은 McGill TSP와 NTT 21개 언어 DB에서 가져왔다.
- **결과**
  - 총 연산량은 약 40 MFLOPS다. 비벡터화 C 구현으로 x86(i7-4800MQ) 코어의 약 1.3%, **Raspberry Pi 3(Cortex-A53 1.2GHz) 코어의 14%**를 쓴다.
  - 가중치를 8비트로 양자화해도 성능 손실이 없고 CPU L2 캐시에 들어간다.
  - babble, car, street 잡음의 SNR 0~20dB에서 PESQ MOS-LQO가 SpeexDSP MMSE 억제기보다 크게 높았다(그래프로만 제시되어 정확한 수치는 ❓ 확인불가).
  - 참고: DeepFilterNet2 논문(VoiceBank+DEMAND)에서 RNNoise는 PESQ 2.33(원본 잡음 1.97), 파라미터 0.06M, RTF 0.03으로 보고되었다.

## 우리 프로젝트 적용점
- **Pi 5에서 비용이 사실상 0인 1차 전처리 후보**다. Pi 3에서 14%였으므로 Pi 5에서는 ASR·번역 모델과 CPU를 거의 다투지 않을 것으로 예상한다. 실측으로 확인한다.
- **주의할 점**
  - RNNoise는 **48kHz** 기준이고 Moonshine은 16kHz 입력이다. 마이크를 48kHz로 받아 RNNoise → 16kHz 리샘플 → ASR 순서로 할지, 다른 구성을 쓸지 정해야 한다.
  - 잡음 억제가 ASR 정확도를 오히려 떨어뜨릴 수 있다(음성 왜곡). 논문은 사람 청취 품질(PESQ)만 평가했고 **ASR WER 영향은 다루지 않았다**. 그래서 반드시 CER/WER로 A/B 실험한다.
- RNNoise의 VAD 출력은 Silero VAD와 비교하거나 보조 신호로 쓸 수 있다.
- 실험: Flavors of Moonshine의 강건 한계(SNR 20dB) 아래인 10/5/0dB 조건에서 원본, RNNoise, DeepFilterNet을 거친 입력의 CER, 비음성 환각률, 추가 지연(ms), CPU%를 비교하는 표를 만든다.

## 같이 볼 것
- [noise-deepfilternet.md](noise-deepfilternet.md)
- [asr-flavors-of-moonshine.md](asr-flavors-of-moonshine.md)
