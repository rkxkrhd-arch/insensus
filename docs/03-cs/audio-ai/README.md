# Audio·AI 트랙 학습 로드맵 (ASR / MT / TTS)

> 작성일: 2026-10-12 · 대상 트랙: ASR, MT(번역), TTS 담당자 (오디오 파이프라인 공통)
> 전제: 웹 백엔드(Spring/Python) 경험은 있고 임베디드·온디바이스 AI는 처음인 팀원

## 0. 이 폴더가 다루는 것

우리 디바이스 하나에서 일어나는 일은 아래 한 줄입니다.

```
마이크 → (VAD) → Moonshine ASR → MQTT 텍스트 → Gemma 4 E2B 번역(LiteRT-LM, CPU/XNNPACK)
      → 문장 단위 스트리밍 → TTS → 재생 큐(밀리면 오래된 것 drop) → 이어폰
```

웹 백엔드와 비교하면 다음이 다릅니다.

| 웹 백엔드 감각 | 이 프로젝트의 현실 |
|---|---|
| 요청 → DB → 응답, 수십 ms | 모델 추론이 초 단위. **CPU 4코어를 ASR·LLM·TTS가 나눠 씀** |
| 서버 스케일아웃 | 장치 1대 = 8GB RAM, 4코어가 전부 |
| 바이트/JSON | **PCM 샘플 스트림**(시간이 곧 데이터 크기) |
| 응답 전체를 기다림 | **토큰/문장 단위 스트리밍**으로 체감 지연을 줄임 |
| 전원은 당연히 있음 | 배터리 + 부스트 컨버터. 추론 순간 전류 스파이크에 저전압 리부트 위험 → `../system/raspberry-pi5-power-thermal.md` |

## 1. 문서 목록과 읽는 순서

| 순서 | 문서 | 핵심 질문 | 예상 소요 |
|---|---|---|---|
| 1 | [digital-audio-basics.md](./digital-audio-basics.md) | 16kHz/16bit/mono가 뭔지, 버퍼 크기와 지연의 관계, Pi OS 오디오 스택(PipeWire) | 1.5h |
| 2 | [on-device-llm-inference.md](./on-device-llm-inference.md) | 왜 Pi 5에서 LLM decode가 느린지, TTFT·tok/s로 번역 지연을 어떻게 추정하는지 | 2h |
| 3 | [speech-pipeline-latency.md](./speech-pipeline-latency.md) | 1~2초 목표를 구간별로 어떻게 나누고 측정하는지, asyncio/스레드/프로세스 중 무엇을 쓸지 | 1.5h |

## 2. 트랙별 우선순위

### ASR 담당
1. `digital-audio-basics.md` 전부. 특히 샘플레이트 변환(48kHz 마이크 → 16kHz ASR)과 콜백·큐 패턴
2. `speech-pipeline-latency.md`의 VAD endpoint delay 절
3. 확인할 사실: Korean 모델은 `moonshine-tiny-ko` (27M 파라미터, FLEURS CER 8.9) — https://huggingface.co/moonshine-ai/moonshine-tiny-ko . 모델 카드 license 표기가 "other"이고, Moonshine README는 영어 외 legacy 모델이 비상업 라이선스라고 밝힘 — https://github.com/moonshine-ai/moonshine . 프로젝트 성격(교육용)에서 문제없는지 팀 차원에서 한 번 확인할 것.

### MT(번역) 담당
1. `on-device-llm-inference.md` 전부
2. `speech-pipeline-latency.md`의 프로세스 분리·스레드 수 절
3. 확인할 사실: 공식 벤치마크(Pi 5)에서 Gemma 4 E2B는 **prefill 99~133 tok/s, decode 8~9 tok/s, peak 메모리 1.4~1.5GB** 수준 — https://developers.googleblog.com/en/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma/ , https://developers.google.com/edge/litert-lm/models/gemma-4

### TTS 담당
1. `digital-audio-basics.md`의 출력 샘플레이트·재생 큐 절
2. `on-device-llm-inference.md`의 "문장 단위 스트리밍" 절
3. **설계 리스크**: Kokoro-82M의 공식 voice 목록에는 **한국어가 없음**(영·일·중·스·프·힌·이·포만 있음) — https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md . 영→한 방향(한국어 음성 출력)에는 별도 TTS 엔진이 필요. 후보 엔진의 한국어 품질·Pi 5 속도는 ❓ 확인불가 → 1주차에 직접 벤치마크.
4. Kokoro 출력은 24kHz (공식 예제 코드가 `rate=24000`) — https://huggingface.co/hexgrad/Kokoro-82M

## 3. 6주 일정에 맞춘 학습 타임라인 (제안)

| 주차 | 학습 | 산출물 |
|---|---|---|
| 1주 (10/12~) | 세 문서 정독, Pi에서 실습 체크리스트 수행 | 각 모델 단독 벤치마크 표(지연, 메모리, CPU%) |
| 2주 | 파이프라인 연결(마이크→ASR→MQTT→MT→TTS) | 구간별 타임스탬프 로그 |
| 3주 | 스트리밍(문장 청크), 재생 큐 drop 정책 | end-of-speech → first-audio 지연 분포 |
| 4주 | 동시 실행 시 CPU 경합·스로틀링 측정 | 스레드 수 튜닝 결과 |
| 5~6주 | 배터리 구동 상태에서 재측정, 안정화 | 최종 지연 리포트 |

## 4. 공통 용어 미니 사전

- **PCM**: 압축 안 된 오디오 샘플 배열. ASR 입력/TTS 출력 모두 결국 PCM.
- **VAD**: Voice Activity Detection. "말이 끝났다"를 판단하는 장치. 기다리는 시간이 그대로 지연.
- **TTFT**: Time To First Token. LLM이 첫 토큰을 내기까지 시간(≈ prefill 시간).
- **tok/s (decode)**: 첫 토큰 이후 토큰 생성 속도.
- **XNNPACK**: TFLite/LiteRT의 CPU 신경망 연산 가속 라이브러리.
- **Throttling**: 과열·저전압 시 CPU 클럭을 낮추는 것. 지연이 갑자기 늘어나는 주원인.

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `arecord -l`, `aplay -l`로 USB 마이크/USB 오디오(이어폰) 장치가 보이는지 확인 (Pi 5에는 3.5mm 오디오 잭이 없음 — 공식 스펙 목록에 오디오 커넥터 항목 없음: https://www.raspberrypi.com/products/raspberry-pi-5/)
- [ ] `wpctl status`로 PipeWire가 돌고 있는지, 기본 sink/source가 무엇인지 확인
- [ ] `vcgencmd measure_temp`, `vcgencmd get_throttled`를 각 1회 실행해 값 읽는 법 익히기
- [ ] 세 문서의 실습 체크리스트 중 자기 트랙 항목 1개씩 수행
