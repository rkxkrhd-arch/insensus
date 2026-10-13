# Silero VAD: pre-trained enterprise-grade Voice Activity Detector (기술 노트)
- 저자/연도/게재처: Silero Team / 2024 / GitHub 저장소. **동료 심사 논문은 없다.** 저장소의 공식 BibTeX(@misc)로 인용한다.
- 링크: https://github.com/snakers4/silero-vad
- 우선순위: 필독 (논문은 아니지만 사실상 표준 구성요소)
- 관련 트랙: ASR·오디오 / 잡음·강건성

## 한 줄 요약
2MB 정도의 소형 신경망 VAD. 30ms 이상 청크 하나를 단일 CPU 스레드에서 1ms 미만에 처리한다. **Whisper 비음성 환각 실험에서 WebRTC VAD를 압도했다.**

## 핵심 내용 (저장소 기재 사양)
- 처리 속도: 30ms 이상 청크 1개에 단일 CPU 스레드에서 **1ms 미만**.
- 샘플레이트: 8kHz, 16kHz. Moonshine 입력인 16kHz와 바로 맞는다.
- 모델 크기: JIT 모델 약 2MB.
- 학습 데이터: 6,000개 이상 언어 포함(저장소 주장).
- 라이선스: MIT. 일부 배지·미러에 CC BY-NC 4.0 표기가 섞여 있으니 LICENSE 파일을 직접 확인한다.
- 정량 근거(제3자 논문): Barański et al.(ICASSP 2025)의 Whisper 비음성 환각 실험에서 탐지 환각률이 **후처리 없음 21.3% → WebRTC VAD 12.5% → Silero VAD 0.2%**로 줄었다. WER은 104.8%에서 8.0%가 되었다.
- 저장소에 자체 정확도 비교 표(ROC 등)가 있지만 이 노트에서는 수치를 옮기지 않았다(❓ 확인불가).
- 기본 threshold, min_silence 등 파라미터 기본값은 저장소 메인 페이지에서 확인하지 못했다(❓ 확인불가). 코드(`get_speech_timestamps`)에서 확인한다.

## 우리 프로젝트 적용점
- **ASR 게이트**: 마이크 → (잡음 억제) → Silero VAD → 발화 구간만 Moonshine에 넣는다. 환각 방지의 1차 방어선이다.
- **발화 끝(EoU) 감지**가 곧 지연이다. min_silence 길이가 지연과 문장 쪼개짐 사이의 핵심 트레이드오프다.
  - 짧게 잡으면 빠르지만 쉼마다 문장이 잘려 번역 품질이 떨어진다.
  - 길게 잡으면 1~2초 예산을 잡아먹는다.
  - 실험: min_silence 200/400/600/800ms에서 평균 지연, 문장 분할 오류, 번역 BLEU/사람 평가를 비교한다.
- threshold 튜닝: 현장 잡음(박수, 웅성거림)에서 오탐률을 측정한다. 잡음 억제를 VAD 앞에 둘지 뒤에 둘지도 실험한다. 억제가 VAD 오탐은 줄이지만 지연을 더할 수 있다.
- 지향성 마이크와 함께 쓰면 옆사람 말소리(babble)에 대한 오탐이 얼마나 줄어드는지 측정한다.
- 인용(BibTeX): `@misc{Silero VAD, author={Silero Team}, title={Silero VAD: pre-trained enterprise-grade Voice Activity Detector (VAD), Number Detector and Language Classifier}, year={2024}, publisher={GitHub}, howpublished={\url{https://github.com/snakers4/silero-vad}}}`

## 같이 볼 것
- [noise-whisper-nonspeech-hallucination.md](noise-whisper-nonspeech-hallucination.md)
- [asr-moonshine-v2-streaming.md](asr-moonshine-v2-streaming.md): VAD 종료 시점 기준 지연 정의
- 엔드포인팅 심화(참고): SpeculativeETD, arXiv:2503.23439 (미검토)
