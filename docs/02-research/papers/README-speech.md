# 음성(ASR·잡음·TTS) 논문 읽기 순서

프로젝트: 라즈베리파이 5(CPU) 오프라인 한↔영 실시간 통역
(Moonshine ASR → MQTT → Gemma 4 E2B 번역 → TTS, 목표 지연 1~2초)
작성일: 2026-10-12. 각 노트의 수치는 원문(arXiv/학회)에서 확인한 것만 적었고, 확인하지 못한 항목은 "❓ 확인불가"로 표시했다.

| 순서 | 논문 (파일) | 우선순위 | 트랙 | 왜 읽나 (1줄) |
|---|---|---|---|---|
| 1 | [Moonshine (2024)](asr-moonshine.md) | 필독 | ASR | 우리 ASR의 기본 구조. 30초 패딩을 없애 짧은 발화 지연이 작고, 초당 토큰 상한 휴리스틱이 있다 |
| 2 | [Flavors of Moonshine (2025)](asr-flavors-of-moonshine.md) | 필독 | ASR | 한국어 Moonshine Tiny의 CER 근거. 잡음 강건 한계가 SNR 20dB라서 전처리가 필요하다 |
| 3 | [Whisper Non-Speech Hallucination (ICASSP 2025)](noise-whisper-nonspeech-hallucination.md) | 필독 | 잡음 | 비음성 입력 40%에서 환각. Silero VAD + BoH로 환각을 거의 0으로 줄인 정량 근거 |
| 4 | [Silero VAD (기술 노트)](noise-silero-vad.md) | 필독 | 잡음/ASR | ASR 게이트이자 발화 끝 감지 담당. min_silence가 곧 지연이다 |
| 5 | [RNNoise (MMSP 2018)](noise-rnnoise.md) | 필독 | 잡음 | Pi 3 코어 14%로 도는 초경량 잡음 억제. 1차 전처리 후보 |
| 6 | [DeepFilterNet 1·2·3 (2022~23)](noise-deepfilternet.md) | 필독 | 잡음 | RNNoise보다 PESQ가 높고 Pi 4 RTF 0.42. CPU 예산과 품질의 트레이드오프를 판단할 근거 |
| 7 | [Whisper (ICML 2023)](asr-whisper.md) | 필독 | ASR | 비교 기준선. 환각 방지 디코딩 휴리스틱(log-prob, 압축률, no-speech)의 원전 |
| 8 | [Careless Whisper (FAccT 2024)](noise-careless-whisper.md) | 권장 | 잡음/평가 | 환각의 38%가 해로운 내용. 긴 쉼이 환각을 유발한다. 문제 정의·발표용 근거 |
| 9 | [Moonshine v2 Streaming (2026)](asr-moonshine-v2-streaming.md) | 권장 | ASR/지연 | 슬라이딩 윈도우 스트리밍 ASR. 지연 측정 정의 참고(영어 전용) |
| 10 | [StyleTTS 2 (NeurIPS 2023)](tts-styletts2.md) | 권장 | TTS | Kokoro의 기반. **Kokoro는 한국어 미지원**이라 KO TTS를 따로 골라야 한다 |
| 11 | [SpeakStream (2025)](tts-speakstream.md) | 참고 | TTS/지연 | 번역 출력을 TTS에 넘기는 청킹(룩어헤드 m) 정책 아이디어 |

## 읽고 나서 바로 할 결정·실험
1. **ASR 모델 ADR**: KO는 moonshine-tiny-ko, EN은 Moonshine(v1 또는 v2)으로 하고 Whisper tiny/base와 Pi 5에서 CER/WER, 지연을 비교한다. (1~3, 7, 9번)
2. **잡음 대응 파이프라인 ADR**: 지향성 마이크 → (RNNoise | DFN | 없음) → Silero VAD → ASR → 반복 제거·BoH 필터 → MQTT. SNR 20/10/5/0dB에서 CER, 환각률, 지연, CPU%를 비교한다. (2~6번)
3. **환각 KPI 도입**: WER/CER과 별도로 "비음성 입력 출력 발생률"과 "지어낸 구절 비율"을 잰다. (3, 8번)
4. **TTS 언어 공백 해결**: 한국어 TTS 후보 조사를 1주차 과제로 둔다. 번역 → TTS 청킹 단위를 실험한다. (10, 11번)
5. **지연 예산 분해**: EoU 감지 → ASR → MQTT → 번역 첫 토큰 → TTS 첫 오디오 구간을 계측한다. (4, 9, 11번)
