# Moonshine v2: Ergodic Streaming Encoder ASR for Latency-Critical Speech Applications
- 저자/연도/게재처: Manjunath Kudlur, Evan King, James Wang, Pete Warden (Moonshine AI) / 2026-02 / arXiv 프리프린트 (cs.CL), 7쪽
- 링크: https://arxiv.org/abs/2602.12241
- 우선순위: 권장
- 관련 트랙: ASR·오디오 / 지연 최적화

## 한 줄 요약
인코더에 **슬라이딩 윈도우 셀프어텐션**을 써서 발화 길이와 상관없이 첫 토큰 지연(TTFT)을 일정하게 묶은 스트리밍 ASR. 지연 예산 설계에 쓸 참고 수치가 많다.

## 핵심 내용 (문제 → 방법 → 결과)
- **문제**: 전체 어텐션 인코더는 발화 전체 prefix를 인코딩한 뒤에야 디코딩할 수 있다. 그래서 스트리밍에서 TTFT가 발화 길이에 비례해 늘어난다.
- **방법**
  - 프레임은 20ms(50Hz)다.
  - 처음 2층과 마지막 2층은 (좌 16, 우 4) 프레임 창을 쓴다. 우측 4프레임은 **약 80ms 룩어헤드**다.
  - 중간층은 (16, 0)으로 완전 인과적이다.
  - 표현이 확정되려면 최대 16프레임(약 320ms)의 미래 오디오가 필요하다. 그 전에는 "잠정(provisional)" 상태로 디코딩할 수 있다.
- **결과**
  - 크기는 Tiny 약 34M, Small 약 123M, Medium 약 245M이다.
  - Open ASR 평균 WER은 Tiny 12.01%, Small 7.84%, Medium 6.65%다. 저자들은 약 6배 큰 모델과 동급이라고 주장한다.
  - 응답 지연은 **Apple MacBook M3**에서 쟀다. VAD가 발화 끝을 감지한 시점부터 전사 반환까지다.

    | 모델 | 지연(ms) | 연산 부하(%) |
    |---|---|---|
    | Moonshine v2 Tiny | 50 | 8.03 |
    | Moonshine v2 Small | 148 | 17.97 |
    | Moonshine v2 Medium | 258 | 28.95 |
    | Whisper Tiny | 289 | 8.46 |
    | Whisper Small | 1940 | 56.84 |
    | Whisper Large v3 | 11286 | 330.65 |
- **한계**
  - **영어 전용**이다. 다국어는 향후 과제다.
  - Raspberry Pi 실측이 없다. Cortex-A55 수치는 이론 추정뿐이다.
  - 잡음 강건성과 환각은 다루지 않는다.
  - 사용한 VAD의 종류와 설정이 명시되지 않았다.

## 우리 프로젝트 적용점
- **지연 측정 방법론을 차용한다.** "VAD 발화 종료 → 전사 반환"을 ASR 지연으로 정의한다. 우리 전체 지연도 `EoU 감지 → ASR → MQTT → 번역 첫 토큰 → TTS 첫 오디오` 구간으로 나눠 계측한다.
- EN 입력에 한해 v2 Tiny/Small 스트리밍을 v1과 비교하는 실험을 할 수 있다. 다만 **한국어 스트리밍 모델이 없으므로** KO 방향은 v1 계열(tiny-ko)과 VAD 발화 단위 처리를 유지해야 한다.
- 80ms 룩어헤드와 320ms 확정 지연은 "부분 결과를 번역으로 미리 흘릴지" 결정할 때 근거가 된다. 잠정 결과를 MQTT로 보내고 확정되면 덮어쓰는 프로토콜을 검토한다.
- M3 기준 Tiny 50ms라는 수치를 Pi 5에서 재현해 보고 하드웨어 간 배율을 기록한다.

## 같이 볼 것
- [asr-moonshine.md](asr-moonshine.md)
- [noise-silero-vad.md](noise-silero-vad.md): 발화 끝 감지
- [tts-speakstream.md](tts-speakstream.md): 출력 쪽 스트리밍
