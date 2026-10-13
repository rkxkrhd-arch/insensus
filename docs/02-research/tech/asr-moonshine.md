# Moonshine ASR 조사 (한국어 지원·Pi 5 성능·라이선스)

- 작성일: 2026-10-12
- 담당 트랙: ASR·오디오
- 검증 요약:
  - ✅ **한국어 모델이 있다.** `moonshine-voice` 라이브러리에서 `language("ko")`를 고르면 **Korean Tiny(26M, 비스트리밍)** 모델이 로드된다. 한국어 **스트리밍 모델은 아직 없다**.
  - ⚠️ **한국어 모델은 MIT가 아니라 비상업 라이선스(Moonshine Community License)다.** 학습·연구·비상업 목적에는 문제없다. 상업화하려면 등록이 필요하고, 연매출 100만 달러를 넘으면 별도 계약을 맺어야 한다.
  - ✅ 영어는 스트리밍 모델(Tiny/Small/Medium Streaming)이 MIT 라이선스다. Pi 5 지연 수치가 공식 문서에 있다.
  - ❓ **한국어 Tiny의 Pi 5 지연·RTF 수치는 공식 자료에 없다.** 직접 측정해야 한다(1주차 과제로 제안).
  - 아래 수치는 모두 1차 출처(GitHub 문서, HF 모델 카드, arXiv 논문)에서 확인했다. 확인하지 못한 항목은 ❓로 표시했다.

---

## 1. Moonshine 개요

| 항목 | 내용 | 출처 |
|---|---|---|
| 개발 주체 | Moonshine AI(구 Useful Sensors). HF 조직명은 `UsefulSensors`이고, GitHub는 `moonshine-ai/moonshine` | https://github.com/moonshine-ai/moonshine , https://huggingface.co/UsefulSensors/moonshine-tiny-ko |
| 성격 | STT, 의도 인식, **TTS**를 함께 담은 툴킷. "live streaming, low latency"를 목표로 한다 | https://github.com/moonshine-ai/moonshine (README) |
| 런타임 | 휴대용 C++ 코어 + **OnnxRuntime**. 모델은 메모리 매핑이 가능한 `.ort` flatbuffer 형식으로 배포 | https://github.com/moonshine-ai/moonshine/blob/main/docs/models/available-models.md , https://github.com/moonshine-ai/moonshine/blob/main/docs/moonshine-vs-whisper.md |
| Python 패키지 | `moonshine-voice` (PyPI 최신 0.1.5, MIT, Python ≥3.8). **`manylinux aarch64` 휠이 있어** Pi 5(64bit OS)에 pip로 바로 설치된다 | https://pypi.org/project/moonshine-voice/ |
| 지원 플랫폼 | Python, JS/WASM, iOS, Android, macOS, Linux, Windows, **Raspberry Pi** | README |
| Pi 설치 | Pi에서는 USB 마이크가 필요하다. `sudo pip install --break-system-packages moonshine-voice`를 쓰거나 venv(uv) 사용을 권장 | https://github.com/moonshine-ai/moonshine/blob/main/docs/quickstart.md , https://github.com/moonshine-ai/moonshine/blob/main/examples/raspberry-pi/my-dalek/README.md |
| 내장 VAD | 코어에 **Silero VAD**가 컴파일돼 들어 있다(`core/silero-vad.cpp`) | https://github.com/moonshine-ai/moonshine/tree/main/core |

> 참고: 구 `useful-moonshine`/`moonshine-onnx` 패키지 시절의 1세대 문서와 지금 `moonshine-voice`(2세대) 문서는 내용이 다르다. 이 문서는 **2026-10 기준 main 브랜치 문서**를 따른다.

## 2. 모델 목록과 정확도

출처: https://github.com/moonshine-ai/moonshine/blob/main/docs/models/available-models.md

### 2.1 현재 모델(발췌)

| 언어 | 아키텍처 | 파라미터 | WER/CER | 라이선스 |
|---|---|---|---|---|
| English | Medium Streaming | 245M | 6.65% | MIT |
| English | Small Streaming | 123M | 7.84% | MIT |
| English | Tiny Streaming | 34M | 12.00% | MIT |
| English | Base | 58M | 10.07% | MIT |
| English | Tiny | 26M | 12.66% | MIT |
| **Korean** | **Tiny (비스트리밍)** | **26M** | **6.46%** (FLEURS 전체) | **Community(비상업)** |
| Japanese | Small/Tiny Streaming | 123M/34M | 17.2%/19.7% (CER) | MIT |

- 영어 WER은 Open ASR Leaderboard 8개 데이터셋의 평균이다(float 기준).
- 문서 원문: "**Korean and Ukrainian have no streaming model yet**". 그래서 `"ko"`는 지금 비스트리밍 Community 모델을 기본으로 내려받는다.
- ⚠️ 한국어 6.46%는 표에 "WER"로 적혀 있지만, accuracy 문서는 이 수치를 `eval-model-accuracy.py`의 "character-weighted average"로 설명한다. 그래서 **CER에 가까운 값일 수 있다**. 다른 행과 직접 비교하지 말 것(https://github.com/moonshine-ai/moonshine/blob/main/docs/models/accuracy.md).
- LICENSE 파일은 비상업 대상에 "Korean: Base, Tiny"를 함께 적는다. 반면 available-models 표에는 Korean **Tiny만** 있다. Korean Base를 공개적으로 받을 수 있는지는 ❓ 확인불가.

### 2.2 논문 "Flavors of Moonshine"(arXiv 2509.02523)의 한국어 수치

출처: https://arxiv.org/abs/2509.02523 (Table 9), https://huggingface.co/UsefulSensors/moonshine-tiny-ko

| 모델 | CER CV17 | CER FLEURS | CER Zeroth | WER CV17 | WER FLEURS | WER Zeroth |
|---|---|---|---|---|---|---|
| whisper-medium (769M) | 9.38 | 6.99 | 6.66 | 26.93 | 16.18 | 21.83 |
| whisper-small | 12.32 | 8.47 | 8.82 | 33.38 | 19.56 | 27.95 |
| whisper-base | 19.42 | 11.95 | 16.42 | 45.45 | 27.16 | 43.56 |
| whisper-tiny | 37.27 | 15.83 | 18.66 | 63.79 | 35.44 | 47.84 |
| **moonshine-tiny-ko (27M)** | **14.94** | **8.9** | **5.72** | 35.22 | 20 | 16.38 |

- 한국어 학습 데이터는 7.2만 시간(open 2.76만 + internal 4.44만)이다(Table 1).
- 해석: 한국어 Tiny(27M)의 정확도는 **Whisper Small급**이다. 논문 Table 4 기준 Whisper Small 대비 평균 차이는 "-0.0"이다. 크기는 Whisper Small(244M)의 약 1/9이다.
- 단, 평가셋은 모두 **깨끗한 낭독·크라우드 음성**이다. 공사장·산악처럼 **잡음이 많은 환경의 성능은 ❓**이며 현장에서 실측해야 한다.

### 2.3 환각(hallucination) 관련 공식 언급

- 모델 카드: "the predictions may include texts that are not actually spoken… (hallucination)", "prone to generating repetitive texts". 짧은 클립이나 앞뒤가 잘린 클립에서 더 심해진다(https://huggingface.co/UsefulSensors/moonshine-tiny-ko).
- 라이브러리 옵션 `max_tokens_per_second`(기본 6.5)는 토큰 생성 속도가 비정상적으로 높으면 디코딩을 잘라 반복 환각을 막는다. **한국어 등 비라틴 문자는 13.0으로 올리라고 권고**한다. 기본값을 그대로 두면 정상 출력도 잘린다(https://github.com/moonshine-ai/moonshine/blob/main/docs/api/options.md , available-models.md 하단).

## 3. 라즈베리파이 5 성능

출처: https://github.com/moonshine-ai/moonshine/blob/main/docs/moonshine-vs-whisper.md (지표 정의: https://github.com/moonshine-ai/moonshine/blob/main/docs/using/benchmarks.md)

| 모델 | WER | 파라미터 | **R. Pi 5 지연** | Linux x86 |
|---|---|---|---|---|
| Moonshine Medium Streaming | 6.65% | 245M | 802ms | 269ms |
| Moonshine Small Streaming | 7.84% | 123M | 527ms | 165ms |
| **Moonshine Tiny Streaming** | 12.00% | 34M | **237ms** | 69ms |
| Whisper Small (faster-whisper) | 8.59% | 244M | 10,397ms | 3,425ms |
| Whisper Tiny (faster-whisper) | 12.81% | 39M | 5,863ms | 1,141ms |

- "지연"은 **VAD가 발화 종료를 판정한 시점부터 최종 텍스트를 받기까지**의 평균 시간이다. 영어 `two_cities.wav` 기준이다.
- 문서에 따르면 Pi 5 열은 빌드 최적화 수정 **이전**에 측정해 "read pessimistically"하다. 실제로는 이보다 빠를 수 있다.
- 벤더가 직접 측정한 값이므로 Whisper 쪽 수치는 Moonshine에 유리하게 설정됐을 가능성이 있다.
- ❓ **한국어 Tiny(비스트리밍)의 Pi 5 수치는 공개되지 않았다.** 비스트리밍이므로 발화가 끝난 뒤 전체를 한 번에 인코딩한다. 따라서 Tiny Streaming보다 지연이 길 것으로 **추정**된다(미검증). 코어의 `benchmark` 바이너리에 `--model-arch`와 `--wav-path`를 넘겨 직접 측정할 수 있다(benchmarks.md).

## 4. API와 스트리밍 사용법

출처: https://github.com/moonshine-ai/moonshine/blob/main/docs/using/transcription.md , https://github.com/moonshine-ai/moonshine/blob/main/docs/api/options.md

```python
from moonshine_voice import MicTranscriber

mic = (
    MicTranscriber()
    .language("ko")                       # 한국어 → Tiny(Community) 자동 다운로드
    .options({"max_tokens_per_second": 13.0, "vad_threshold": 0.5})  # 옵션 키는 options.md 참조. 메서드 형태는 실측 시 확인
    .on_text(lambda t: print(t, end="\r"))  # 진행 중 텍스트
    .on_line(lambda line: publish(line.text))  # 확정 문장 → MQTT 발행
)
mic.load(); mic.start()
```

- 이벤트는 `LineStarted → LineUpdated/LineTextChanged → LineCompleted` 순서로 온다. `LineStarted`와 `LineCompleted`는 세그먼트마다 정확히 한 번씩 보장된다.
- 오디오를 직접 넣으려면(예: 노이즈 억제 후 입력) `Transcriber(model_path, model_arch)`에 `add_audio(chunk, sample_rate)`를 쓴다. 청크 길이와 샘플레이트는 자유이고 **mono만** 받으면 된다.
- 주요 VAD 옵션:

| 옵션 | 기본값 | 의미 |
|---|---|---|
| `vad_threshold` | 0.5 | 높이면 세그먼트가 짧아진다. 0이면 VAD 비활성 |
| `vad_window_duration` | 0.5s | VAD 점수 평균 구간 |
| `vad_look_behind_sample_count` | 8192 | 발화 시작 시 앞에 붙이는 샘플 수(16kHz) |
| `vad_max_segment_duration` | 15s | 이 길이를 넘으면 강제로 확정 |
| `update_interval` | 0.5s | 중간 결과 갱신 주기 |
| `skip_transcription` | false | VAD·분절만 수행 |

- **배포 시 주의**: `load()`는 처음 실행할 때 모델을 내려받는다. 현장은 오프라인이므로 **이미지 빌드 단계에서 캐시를 미리 받아 두거나 `models_from()`으로 로컬 경로를 지정**해야 한다(transcription.md).

## 5. 라이선스 정리

출처: https://github.com/moonshine-ai/moonshine/blob/main/LICENSE , https://github.com/moonshine-ai/moonshine/blob/main/docs/license.md

| 대상 | 라이선스 |
|---|---|
| 라이브러리 코드 | MIT |
| 영어 전 모델, 모든 스트리밍 모델 | MIT |
| **비영어 레거시 비스트리밍 모델**(Korean Base/Tiny, Japanese, Arabic, Mandarin, Ukrainian, Vietnamese, Spanish Base) | **Moonshine Community License(비상업)** |

Community License 요지(LICENSE 원문 기준):
- 연구와 비상업 용도(개인 사용, 평가 등)는 자유롭게 쓸 수 있다.
- 상업적으로 쓰려면 Moonshine AI에 등록해야 한다. **연매출이 미화 100만 달러를 넘으면 라이선스가 종료**되고 별도 계약이 필요하다.
- 배포할 때는 Notice를 포함하고 **"Powered by Moonshine AI"를 표시**해야 한다.
- 모델이나 출력물로 foundational generative AI 모델을 만들거나 개선하면 안 된다.

→ SSAFY 교육 프로젝트는 비상업이므로 사용 가능하다. 다만 발표 자료와 README에 **라이선스와 "Powered by Moonshine AI" 표기**를 넣고, 향후 상업화할 때 리스크로 기록해 둔다.
→ 한국어 스트리밍 모델이 나오면 changelog 기조상 MIT로 공개될 가능성이 크다. 다만 일정은 ❓ 확인불가.

## 6. 한국어 ASR 대안 (Moonshine-ko가 현장 소음에서 약할 경우)

| 후보 | 한국어 | Pi 5 실현 가능성 | 라이선스 | 출처 |
|---|---|---|---|---|
| **sherpa-onnx `streaming-zipformer-korean-2024-06-16`** | 전용(KsponSpeech로 학습, icefall). **스트리밍** | sherpa-onnx는 ARM 지원. int8 ONNX 포함(encoder/decoder/joiner). Pi 5 수치는 ❓ | 코드 Apache-2.0. 모델의 학습 데이터(KsponSpeech, AI Hub) 이용 조건은 ❓ 확인 필요 | https://huggingface.co/k2-fsa/sherpa-onnx-streaming-zipformer-korean-2024-06-16 , https://github.com/k2-fsa/icefall/pull/1651 |
| sherpa-onnx `zipformer-korean-2024-06-24` | 전용, 비스트리밍 | 위와 같음 | 위와 같음 | https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models |
| **SenseVoice-Small** (zh/en/ja/ko/yue) | 다국어. 비자기회귀 방식이라 빠름("10s 오디오 70ms", GPU 기준 추정) | sherpa-onnx int8판 약 163MB. Pi 수치는 ❓ | **FunASR MODEL_LICENSE(커스텀)**. 조건 검토 필요 | https://huggingface.co/FunAudioLLM/SenseVoiceSmall |
| sherpa-onnx `moonshine-tiny-ko-quantized-2026-02-27` | Moonshine-ko를 sherpa-onnx로 포팅(49MB) | sherpa 런타임 하나로 ASR·TTS를 통일할 때 유리 | 원 모델을 따르므로 Community(비상업) | https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models |
| whisper.cpp base/small | 다국어. 한국어 CER은 2.2절 표 참조(base FLEURS 11.95, small 8.47) | 메모리 base 약 388MB, small 약 852MB. Pi 5 지연은 faster-whisper 기준 Tiny 5.9s, Small 10.4s(3절). **실시간 통역 목표(1~2s)에는 부적합** | MIT | https://github.com/ggml-org/whisper.cpp |

**결론**
1. 1순위는 **Moonshine Tiny-ko**(사양 고정, 정확도는 Whisper Small급, 비상업 라이선스 확인 완료)다. 영어 화자는 **Moonshine Tiny/Small Streaming(MIT)**을 쓴다.
2. 2주차까지 현장 소음 샘플(공사장·바람)로 CER과 지연을 측정한다. 기준에 못 미치면 **sherpa-onnx 스트리밍 zipformer 한국어**를 백업으로 A/B 비교한다.
3. Whisper 계열은 Pi 5 CPU 지연 때문에 실시간 경로에서 제외한다.

## 7. 1주차 검증 체크리스트(ASR 트랙)

- [ ] Pi 5에 `moonshine-voice` 설치. `ko`/`en` 모델을 미리 받아 오프라인으로 로드되는지 확인
- [ ] `benchmark --model-arch <ko tiny> --wav-path <한국어 10문장>`으로 지연과 CPU% 측정
- [ ] `max_tokens_per_second=13.0` 적용 전후의 한국어 출력 잘림·반복 비교
- [ ] 무음, 바람, 공사 소음만 넣었을 때 출력되는 환각 문구를 수집 → `audio-frontend.md`의 블랙리스트에 반영
- [ ] Gemma 4 E2B 번역과 동시에 돌릴 때 CPU 경합 측정(ASR + LLM + TTS가 한 기기에서 동시 실행)
