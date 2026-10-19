# Flavors of Moonshine: Tiny Specialized ASR Models for Edge Devices
- 저자/연도/게재처: Evan King, Adam Sabra, Manjunath Kudlur, James Wang, Pete Warden / 2025-09 / arXiv 프리프린트 (cs.CL)
- 링크: https://arxiv.org/abs/2509.02523 (모델: https://huggingface.co/moonshine-ai/moonshine-tiny-ko)
- 우선순위: 필독
- 관련 트랙: ASR·오디오

## 한 줄 요약
27M 파라미터급 초소형 모델에서는 **다국어 모델보다 단일 언어 전용 모델이 훨씬 낫다**는 것을 보이고 한국어 등 6개 언어 Moonshine Tiny를 공개했다. **우리 한국어 ASR의 1순위 후보**다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 작은 다국어 모델(Whisper Tiny 등)은 용량을 여러 언어가 나눠 써서 비영어 성능이 크게 떨어진다.
- **방법**
  - Moonshine Tiny 구조(약 27.1M)를 언어별로 따로 학습한다.
  - 사람 라벨, 의사 라벨, 합성 데이터를 섞어 쓴다.
  - 대상 언어는 아랍어, 중국어, 일본어, **한국어**, 우크라이나어, 베트남어다.
  - 한국어 학습 데이터는 공개 27.6k시간과 내부 44.4k시간을 합친 **72.0k시간**이다(합성 0시간).
- **결과**
  - 전체적으로 Whisper Tiny 대비 오류율이 48% 낮다. 9배 큰 Whisper Small보다 낫고, 대부분 언어에서 Whisper Medium과 같거나 낫다.
  - **한국어 CER(%)** (Table 9):

    | 모델 | CV17 | Fleurs | Zeroth-Korean |
    |---|---|---|---|
    | Whisper Tiny | 37.27 | 15.83 | 18.66 |
    | Whisper Small | 12.32 | 8.47 | 8.82 |
    | Whisper Medium | 9.38 | 6.99 | 6.66 |
    | **Moonshine Tiny (Final)** | 14.94 | 8.90 | **5.72** |
  - 한국어는 Whisper Small과 비슷하고 Medium보다는 약 2.2pt 뒤처진다. 6개 언어 중 유일하게 Medium을 따라잡지 못했다.
  - 잡음 강건성: Fleurs에 입력 게인과 SNR을 바꿔 시험한 결과 **약 -20dB 게인, 20dB SNR까지는 강건**했다. 그보다 나빠지면 오류가 오른다. 저자들은 게인 정규화와 잡음 억제를 추가하라고 권한다.
  - 연산량은 Whisper Tiny의 0.7배 FLOPs다. "온디바이스에서 5~15배 빠르다"고 주장하지만 하드웨어 실측 수치는 논문에 없다.
- **한계**: GPT-2 다국어 토크나이저를 써서 한국어 토큰 효율이 낮을 수 있다. 저자들도 언어별 토크나이저를 향후 과제로 든다. 환각과 반복은 다루지 않는다.

## 우리 프로젝트 적용점
- **KO→EN 방향 ASR = moonshine-tiny-ko**를 기본안으로 하고 ADR을 작성한다. 비교 대상은 Whisper tiny/base 다국어다.
- 논문이 밝힌 **강건 구간이 SNR 20dB까지**라는 점이 중요하다. 행사장·거리 같은 현장 잡음은 대개 이보다 나쁘다. 그래서 **전처리(RNNoise/DeepFilterNet)와 지향성 마이크가 필수**라는 근거가 된다. 멘토 피드백과 일치한다.
- 실험 1: Zeroth-Korean 일부에 babble/거리 잡음을 SNR 20/10/5/0dB로 섞는다. 여기서 (a) 원본, (b) RNNoise, (c) DeepFilterNet을 적용해 CER을 비교한다.
- 실험 2: 무음·비음성 입력에서 한국어 출력이 나오는 비율(환각률)을 직접 잰다. 논문에 이 수치가 없다.
- 토큰 상한 휴리스틱은 GPT-2 토크나이저의 한국어 tok/s 분포를 정상 발화로 측정한 뒤 정한다.

## 같이 볼 것
- [asr-moonshine.md](asr-moonshine.md)
- [noise-rnnoise.md](noise-rnnoise.md), [noise-deepfilternet.md](noise-deepfilternet.md)
- [noise-whisper-nonspeech-hallucination.md](noise-whisper-nonspeech-hallucination.md)
