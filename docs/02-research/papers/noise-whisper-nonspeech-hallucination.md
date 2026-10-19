# Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio
- 저자/연도/게재처: Mateusz Barański, Jan Jasiński, Julitta Bartolewska, Stanisław Kacprzak, Marcin Witkowski, Konrad Kowalczyk / 2025 / IEEE ICASSP 2025
- 링크: https://arxiv.org/abs/2501.11378 · DOI 10.1109/ICASSP49660.2025.10890105
- 우선순위: **필독** (잡음 대응 설계의 핵심 근거)
- 관련 트랙: ASR·오디오 / 잡음·강건성

## 한 줄 요약
비음성 오디오 30만 개를 Whisper large-v3에 넣으니 **40.3%에서 텍스트가 나왔다**("thank you" 등). 대책을 비교한 결과 **Silero VAD + 반복 제거 + 환각 사전(BoH) 필터** 조합이 가장 효과적이었다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 비음성(잡음, 환경음, 무음)이 들어가면 Whisper가 그럴듯한 문장을 출력한다.
- **방법**
  - 모델은 Whisper large-v3, 영어, temperature 0, greedy다.
  - 비음성 파일 301,317개를 썼다. 출처는 AudioSet, MUSAN, UrbanSound8K, FSD50K와 직접 만든 white/pink noise·무음이다. 음성, 노래, 음악이 든 파일은 뺐다.
  - 자주 나오는 환각 출력을 모아 **Bag of Hallucinations(BoH)**를 만들고, 후처리에서 일치하는 출력을 지운다.
- **결과**
  - 비음성 입력의 **40.3%에서 환각**이 나왔고, 그중 9.1%는 반복 루프였다.
  - 자주 나온 환각은 "thank you" 24.76%, "thanks for watching" 10.32%, "so" 3.80%, "thank you for watching" 2.58% 순이다. 자막 데이터에서 온 흔적으로 보인다.
  - 카테고리별 환각률: 출처 모호 48.9%, 자연음 44.2%, 동물 40.2%, 사물음 39.4%, 사람(비발화) 36.7%, 환경/배경 31.4%.
  - 음성에 비음성을 덧붙이는 실험(9dB SNR): 덧붙인 길이 1초에서 탐지된 환각은 0.3~0.4%였고, 30초에서는 44.5~46.1%로 늘었다.
  - **대책 비교(Table VII)**:

    | 구성 | 탐지된 환각 | WER |
    |---|---|---|
    | 후처리 없음 | 21.3% / 20.3% | 104.8% / 112.0% |
    | hallucination silence threshold 20s | 14.6% / 14.4% | 39.8% / 53.7% |
    | WebRTC VAD | 12.5% / 15.4% | 68.3% / 75.4% |
    | **Silero VAD** | **0.2% / 0.2%** | 8.0% / 10.8% |
    | 반복 제거 + BoH | 0.0% / 0.0% | 17.1% / 21.1% |
    | **Silero VAD + 반복 제거 + BoH** | **0.0% / 0.0%** | **6.5% / 9.4%** |
  - 저자들은 이 조합도 완전한 해결책은 아니라고 밝힌다.

## 우리 프로젝트 적용점
- **"VAD 게이팅 + 출력 블랙리스트" 2단 방어**를 아키텍처에 넣는 직접 근거다. WebRTC VAD보다 Silero VAD가 압도적으로 낫다는 수치도 VAD 선택 ADR에 그대로 쓴다.
- **우리용 BoH를 만든다**: Moonshine tiny-ko와 Moonshine EN에 현장 잡음(박수, 웅성거림, 마이크 핸들링, 무음)을 넣어 자주 나오는 환각 문자열을 수집한다. 한국어는 "감사합니다", "시청해 주셔서 감사합니다" 같은 패턴이 예상되지만 실측으로 확정한다. 수집한 BoH는 ASR 출력 → MQTT 발행 전에 필터로 둔다.
- 반복 제거(delooping): 같은 n-gram이 반복되면 잘라낸다. 압축률 기반 감지와 함께 구현한다.
- 실험 설계를 이 논문 방식으로 축소 재현한다. 비음성 클립 수백 개로 "비음성 → 출력 발생률"을 재고, VAD와 BoH 적용 전후를 비교하는 표를 중간 발표에 넣는다.
- 같이 볼 것: **Calm-Whisper** (Wang et al., Interspeech 2025, arXiv:2505.12969). Whisper-large-v3 디코더의 20개 헤드 중 3개가 UrbanSound 환각의 75% 이상을 일으켰다. 이 헤드만 미세조정하니 비음성 환각이 80% 이상 줄고 LibriSpeech WER은 0.1% 미만만 나빠졌다. 모델 수정은 6주 범위를 넘으므로 참고만 한다.

## 같이 볼 것
- [noise-careless-whisper.md](noise-careless-whisper.md)
- [noise-silero-vad.md](noise-silero-vad.md)
- https://arxiv.org/abs/2505.12969 (Calm-Whisper)
