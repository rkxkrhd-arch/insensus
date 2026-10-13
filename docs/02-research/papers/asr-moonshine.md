# Moonshine: Speech Recognition for Live Transcription and Voice Commands
- 저자/연도/게재처: Nat Jeffries, Evan King, Manjunath Kudlur, Guy Nicholson, James Wang, Pete Warden (Useful Sensors) / 2024-10 / arXiv 프리프린트 (cs.SD)
- 링크: https://arxiv.org/abs/2410.15608
- 우선순위: 필독
- 관련 트랙: ASR·오디오

## 한 줄 요약
Whisper처럼 입력을 30초로 패딩하지 않고 **입력 길이에 비례해서만 연산**하도록 만든 엣지용 인코더-디코더 ASR. 짧은 발화가 많은 실시간 통역에 맞는 구조다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: Whisper는 모든 입력을 30초 창으로 패딩한다. 그래서 짧은 발화도 고정 비용을 낸다. 논문은 저가 ARM 프로세서에서 Whisper tiny.en의 지연 하한이 오디오 길이와 상관없이 약 500ms라고 측정했다.
- **방법**
  - 인코더-디코더 Transformer에 절대 위치 임베딩 대신 RoPE를 쓴다.
  - 제로 패딩 없이 4~30초 가변 길이 세그먼트로 학습한다.
  - 학습 데이터는 약 20만 시간이다. 공개 ASR 데이터 약 9만 시간과 자체 데이터 10만 시간 이상으로 이루어졌다. 자체 데이터는 Whisper large-v3 의사 라벨과 Levenshtein 거리, 평균 log-prob 임계값으로 걸렀다.
  - 반복·환각을 막으려고 greedy 디코딩에 **"오디오 1초당 최대 6 토큰"** 상한 휴리스틱을 둔다.
- **결과**
  - 파라미터 수는 Tiny 27.1M(Whisper tiny.en 37.8M), Base 61.5M(Whisper base.en 72.6M)이다.
  - OpenASR 리더보드 평균 WER은 Tiny 12.66%(Whisper tiny.en 12.81%), Base 10.07%(Whisper base.en 10.32%)다.
  - 10초 세그먼트 기준 연산량은 Whisper tiny.en의 약 1/5이다. FLOPs는 tiny.en을 1로 놓았을 때 Moonshine Tiny 0.7x, Base 1.6x다.
  - 결론부는 지연이 최대 3배 감소한다고 서술한다.
- **한계**: **영어 전용**이다(영어 토크나이저 사용). 잡음 강건성과 환각률은 따로 정량 평가하지 않았다.

## 우리 프로젝트 적용점
- **영어 입력(EN→KO) ASR 기본 후보**다. 인코딩 비용이 짧은 발화에서 작으므로 VAD로 자른 발화 단위 처리와 궁합이 좋다.
- **"초당 토큰 상한" 휴리스틱을 그대로 가져온다.** 잡음 구간에서 디코더가 반복 루프에 빠지는 것을 막는 가장 싼 안전장치다. 단, 6 tok/s는 영어 토크나이저 기준이다. 한국어 모델에는 Pi 5 실측으로 값을 다시 정한다.
- RPi 5 벤치마크 계획: Tiny/Base에 대해 1·3·5·10초 발화의 인코딩·디코딩 시간을 잰다. Pi에서도 "길이 비례" 특성이 유지되는지 확인해 1~2초 지연 예산을 배분한다.
- 논문의 Whisper 500ms 하한 측정은 Whisper 계열을 쓰지 않는 근거로 ADR에 인용할 수 있다.

## 같이 볼 것
- [asr-flavors-of-moonshine.md](asr-flavors-of-moonshine.md): 한국어 Moonshine Tiny
- [asr-moonshine-v2-streaming.md](asr-moonshine-v2-streaming.md): 스트리밍 인코더
- [asr-whisper.md](asr-whisper.md): 비교 기준선
