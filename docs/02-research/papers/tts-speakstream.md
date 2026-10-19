# SpeakStream: Streaming Text-to-Speech with Interleaved Data
- 저자/연도/게재처: Richard He Bai, Zijin Gu, Tatiana Likhomanenko, Navdeep Jaitly (Apple) / 2025-05 arXiv. ICML 2026 목록(icml.cc/virtual/2026/77307)에 올라 있다는 검색 결과가 있으나 arXiv 페이지에는 게재처가 명시되지 않았다(❓ 게재처 최종 확인 필요).
- 링크: https://arxiv.org/abs/2505.19206
- 우선순위: 참고
- 관련 트랙: TTS·재생 / 지연 최적화

## 한 줄 요약
LLM이 텍스트를 단어 단위로 흘려보내는 상황을 가정하고, **텍스트·음성을 교차(interleave)로 학습한 디코더 전용 TTS**로 첫 단어에서 소리까지 지연을 50ms 미만으로 줄였다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 기존 TTS는 완성된 문장을 입력으로 받는다. 그래서 TTS가 빨라도 "LLM 출력 → 문장 완성 대기 → 합성"에서 지연이 생긴다. 기존 TTS를 짧은 단위로 쪼개 쓰면 품질이 무너진다.
- **방법**
  - 36층, 258M 파라미터 decoder-only Transformer다. 문자 단위 텍스트와 dMel 음성 토큰을 교차 배치하고, 음성 토큰에만 손실을 준다.
  - 텍스트 창 m단어 중 앞의 n단어를 발화하고 나머지 m−n단어는 룩어헤드 문맥으로 쓴다. 이전 구간은 KV 캐시로 이어간다.
  - 1 Mel 프레임만으로 첫 파형을 내는 인과적 스트리밍 보코더 **VocStream**(11.9M, ParallelWaveGAN 기반)을 함께 제안한다.
- **결과**
  - 지연(Mac mini M4 Pro, MLX, m=3): TTS 27±2ms + 보코더 13±1ms = **40±3ms**. 비스트리밍 보코더를 쓰면 약 180ms다. 오디오 플레이어를 포함한 전체가 50ms 미만이다.
  - 품질(LJSpeech, WhisperX base.en으로 잰 WER): 실제 음성 2.09, 비스트리밍 RichTTS 3.28, **SpeakStream(m=5, n=1) 3.38**. 같은 조건의 스트리밍 RichTTS는 68.18, XTTS는 222.28로 무너졌다.
  - 사람 평가(1~5): 자연스러움은 SpeakStream 3.7±0.1(m=4)이고 스트리밍 기준선은 2.2~2.5, 실제 음성은 4.4다.
- **한계**: 단일 화자 영어(LJSpeech)만 실험했다. LLM 토큰 생성 시간은 지연에서 빼고 단어 수로 대체했다. 모델과 코드 공개 여부는 확인하지 못했다(❓ 확인불가).

## 우리 프로젝트 적용점
- 우리는 이 모델을 **직접 쓰지 않는다**(258M, 영어 단일 화자, Pi 미검증). 쓰는 것은 **설계 아이디어**다.
  - **룩어헤드 창 m 개념**: 번역(Gemma) 출력을 TTS에 넘길 때 "몇 단어/어절이 쌓이면 합성을 시작할지"가 지연과 품질을 정한다. Kokoro 같은 비스트리밍 TTS에서도 "구두점·어절 n개 단위 청킹" 정책을 m 값처럼 실험한다.
  - 같은 TTS도 **잘게 쪼개면 품질이 급락한다**(WER 3.28 → 68.18). 그러니 청크를 너무 작게 자르면 안 된다는 경고로 쓴다. 최소 청크를 구·절 단위로 둔다.
  - 보코더 스트리밍이 지연의 큰 몫이다(40ms vs 180ms). TTS 출력을 청크 단위로 오디오 장치에 바로 흘리는 재생 버퍼 설계에 반영한다.
- 지연 계측 시 "번역 첫 토큰 → 첫 오디오 샘플 재생" 구간을 따로 잰다(이 논문의 first-token-to-speech 정의를 따른다).

## 같이 볼 것
- [tts-styletts2.md](tts-styletts2.md)
- [asr-moonshine-v2-streaming.md](asr-moonshine-v2-streaming.md)
