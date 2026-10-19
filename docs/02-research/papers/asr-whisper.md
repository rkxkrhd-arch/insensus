# Robust Speech Recognition via Large-Scale Weak Supervision (Whisper)
- 저자/연도/게재처: Alec Radford, Jong Wook Kim, Tao Xu, Greg Brockman, Christine McLeavey, Ilya Sutskever (OpenAI) / 2022-12 arXiv, ICML 2023 (PMLR 202:28492–28518)
- 링크: https://arxiv.org/abs/2212.04356 · https://proceedings.mlr.press/v202/radford23a.html
- 우선순위: 필독
- 관련 트랙: ASR·오디오

## 한 줄 요약
인터넷에서 모은 68만 시간의 약지도(weak supervision) 데이터로 학습한 다국어·다작업 ASR. 분포 밖 데이터와 잡음에 강하지만 **환각과 반복 루프**라는 고질적 실패 모드가 있다. 이 분야의 기준선 논문이다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: LibriSpeech 같은 단일 벤치마크로 학습한 모델은 다른 분포에서 성능이 크게 무너진다.
- **방법**
  - 다국어·다작업(전사, 번역, 언어 식별, 타임스탬프) 데이터 68만 시간으로 인코더-디코더 Transformer를 학습한다.
  - 오디오는 30초 세그먼트로 자른다. 음성이 없는 구간도 낮은 확률로 학습에 넣는다.
  - 모델 크기는 Tiny 39M, Base 74M, Small 244M, Medium 769M, Large 1550M이다.
- **결과**
  - LibriSpeech에서 비슷한 성능을 내는 지도학습 모델과 비교했을 때, 다른 데이터셋에서 **평균 55.2% 적은 오류**를 냈다(zero-shot).
  - 잡음 강건성: white noise와 pub noise를 더해 실험했다. LibriSpeech 학습 모델들은 Whisper보다 빨리 성능이 무너졌다. 저잡음에서는 NVIDIA STT가 더 좋았지만 **pub noise SNR 10dB 미만에서는 Whisper가 앞섰다**.
  - 롱폼 전사 휴리스틱:
    - beam 5를 쓴다.
    - temperature를 0에서 시작해, 평균 log-prob < -1 이거나 gzip 압축률 > 2.4이면 0.2씩 1.0까지 올린다.
    - **no-speech 확률 0.6과 log-prob -1 임계값을 같이 써야** 무음 판정이 안정적이다.
  - 한국어 Fleurs WER(%): tiny 36.1, base 27.8, small 19.6, medium 16.4, large-v2 14.3. 저자들은 한국어처럼 고유 문자를 쓰는 언어가 데이터 양에 비해 성능이 낮다고 지적한다. 원인 후보로 byte-level BPE 토크나이저 부적합 등을 든다.
- **한계(논문이 직접 인정)**: 반복 루프, 발화 앞뒤 단어 누락, **오디오와 무관한 문장을 통째로 만들어 내는 환각**.

## 우리 프로젝트 적용점
- **기준선(baseline)**: Moonshine tiny-ko / Moonshine EN과 Whisper tiny·base를 같은 Pi 5와 같은 잡음 세트에서 비교한다. 이 비교 표가 ASR ADR의 핵심 근거가 된다.
- **환각 방지 휴리스틱을 Moonshine에도 이식한다.** (1) 평균 log-prob 임계값, (2) 압축률(반복 감지) 임계값, (3) 초당 토큰 상한. Moonshine 쪽에서 log-prob을 꺼낼 수 있는지 구현 단계에서 확인한다.
- "30초 패딩" 구조 때문에 짧은 발화에서 지연 하한이 생긴다(Moonshine 논문 측정 약 500ms). Pi 5에서 Whisper를 실시간 ASR로 쓰지 않는 근거다.
- 한국어 Fleurs WER tiny 36.1 / base 27.8은 Flavors of Moonshine의 한국어 결과와 함께 보면 소형 다국어 모델을 배제하는 근거가 된다.

## 같이 볼 것
- [noise-careless-whisper.md](noise-careless-whisper.md)
- [noise-whisper-nonspeech-hallucination.md](noise-whisper-nonspeech-hallucination.md)
- [asr-moonshine.md](asr-moonshine.md)
