# TTS 옵션 조사 (Kokoro, Moonshine-voice, 한국어 TTS 대안)

- 작성일: 2026-10-12
- 담당 트랙: TTS·재생
- 검증 요약:
  - ❌ **Kokoro는 한국어를 지원하지 않는다.** 공식 VOICES.md의 언어는 미국·영국 영어, 일본어, 중국어, 스페인어, 프랑스어, 힌디어, 이탈리아어, 브라질 포르투갈어뿐이다. → 사양서의 "Kokoro TTS"는 **영어 출력에만** 쓸 수 있다.
  - ✅ **"Moonshine-voice"는 TTS를 포함한 라이브러리(`moonshine-voice`)다.** 내부에서 Kokoro(영어)와 Piper VITS 음성을 쓰고, `ko-kr`를 지원한다. 한국어 음성은 `ko_KR-melotts-medium` 1종이다. 스트리밍 합성 API(`stream()`, `say_stream()`)가 있다.
  - ⚠️ Moonshine 한국어 G2P의 명료도 CER은 25.0%로, espeak 기반 참조값 18.6%보다 나쁘다. 한국어 음질과 발음은 실측 검증이 필요하다.
  - ❓ **Kokoro와 Moonshine-ko 음성의 Pi 5 RTF 공식 수치는 없다.** Pi 4 상대 개선율만 공개돼 있다. 1주차에 직접 측정해야 한다.
  - 한국어 대안은 Supertonic 3(OpenRAIL-M, sherpa-onnx 지원), MeloTTS-Korean(MIT, PyTorch로 무거움), Piper `ko_KR-kss-medium`(**CC BY-NC-SA 학습 데이터**)이다.

---

## 1. "Moonshine-voice"란? (사양서 TTS 항목 해석)

출처: https://github.com/moonshine-ai/moonshine/blob/main/docs/using/text-to-speech.md

- `moonshine-voice`는 STT와 TTS를 함께 제공하는 Python/C++ 라이브러리다(PyPI 0.1.5, MIT). `TextToSpeech` 클래스가 TTS를 담당한다.
- 지원 TTS 언어(`list_tts_languages()`): `ar-msa, de-de, en-gb, en-us, es-*, fr-fr, hi-in, it-it, ja-jp, **ko-kr**, nl-nl, pt-*, ru-ru, tr-tr, uk-ua, vi-vn, zh-hans`
- 엔진:
  - **Kokoro**(영어 등 다수 음성): `kokoro_af_heart`, `kokoro_am_adam` 등 미국·영국 영어 음성
  - **Piper VITS**: `piper_<voice>` 형식. 언어마다 1개 이상
  - **ZipVoice**: 음성 복제용. "significantly longer to generate"라서 Pi 실시간 용도에는 부적합할 것으로 판단
- **한국어 음성**: `ko_KR-melotts-medium` 1종(카탈로그 `piper-voice-catalog.cpp`에서 `m["ko"]`로 확인)
  - MeloTTS 모델 자체가 아니라, **MeloTTS로 만든 합성 한국어 데이터로 학습한 Piper VITS(22.05kHz, medium)**다. int8로 패킹된 `.ort`로 배포된다.
  - 출처: https://github.com/moonshine-ai/moonshine/blob/main/core/moonshine-tts/data/ko/README.md
  - 이 음성 가중치의 라이선스는 README에 명시돼 있지 않다 → ❓ 확인불가. 저장소 코드는 MIT이고, 원천인 MeloTTS도 MIT다. docs/license.md는 "TTS 모델은 각 README의 조건을 따른다"고만 적는다.
- **G2P**: Kokoro와 Piper가 원래 쓰는 espeak-ng(GPL) 대신 **자체 MIT G2P**를 구현했다. 한국어는 `ipa-dict`(MIT) 사전과 규칙 기반 `KoreanRuleG2p`로 처리한다.
  - 명료도(합성 후 ASR로 되돌려 CER 측정): **ko_kr Moonshine 25.0% vs Reference 18.6%**, en_us 12.6% vs 9.8%
  - 한국어 숫자 읽기 모듈(`korean-numbers.cpp`)이 있다.

### 스트리밍 API

```python
from moonshine_voice import TextToSpeech
tts = TextToSpeech().language("ko-kr"); tts.load()   # 최초 load는 다운로드 → 오프라인 배포 전 캐시 필요
with tts.say_stream() as speech:
    for token in translated_tokens():   # Gemma 번역 토큰 스트림
        tts.push_text(token)
    tts.end_input()
    speech.wait()
```

- 텍스트는 **문장이나 구 단위로 버퍼링**했다가 합성한다. `flush()`는 버퍼를 강제로 합성하고, `cancel_stream()`은 진행 중인 합성을 중단한다(새 발화가 끼어들 때 사용).
- 첫 청크는 문장보다 짧게 잘라 첫 소리가 빨리 나온다. Piper의 문장 내 청크는 "sample-exact"이고, Kokoro는 크로스페이드로 잇는다.
- `say()`를 연달아 호출해도 오디오 장치를 열어 둔 채 유지하므로 클릭 노이즈가 없다(0.1.5 changelog: https://github.com/moonshine-ai/moonshine/blob/main/CHANGELOGS.md).
- 장치가 없으면 `synthesize()`로 PCM만 받을 수 있다. ALSA/PipeWire로 직접 재생할 때 쓴다.

### 성능 근거(Pi)

- Moonshine 번들 Kokoro(int8 per-channel, 2단계 분할 83MB)는 기존 93MB 양자화판 대비 **Raspberry Pi 4(4스레드)에서 7토큰 문장 4.0배, 130토큰 2.1배 빠르다**. WER 2.2%는 동일하고, 피크 메모리는 506MB로 기존 422MB보다 약 85MB 많다(https://github.com/moonshine-ai/moonshine/blob/main/core/moonshine-tts/data/kokoro/README.md).
- ❓ 절대 RTF(합성 시간 ÷ 오디오 길이)는 Pi 4와 Pi 5 모두 공개 수치가 없다.

## 2. Kokoro TTS (원본)

| 항목 | 내용 | 출처 |
|---|---|---|
| 모델 | Kokoro-82M (82M 파라미터), v1.0(2025-01-27) | https://huggingface.co/hexgrad/Kokoro-82M |
| 라이선스 | **Apache-2.0**(가중치). 상업 사용 가능 | 같은 페이지 |
| 언어 | `a` 미국 영어, `b` 영국 영어, `j` 일본어, `z` 중국어, `e` 스페인어, `f` 프랑스어, `h` 힌디어, `i` 이탈리아어, `p` 브라질 포르투갈어. **한국어 없음** | https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md |
| G2P | `misaki`. 영어 OOD 단어와 일부 언어는 **espeak-ng 폴백(GPL)** | https://github.com/hexgrad/kokoro |
| ONNX 런타임 | `kokoro-onnx`(코드 MIT, PyPI 0.6.1). 약 300MB, 양자화판 약 80MB. **`async create_stream()`** 제공. 의존성: `onnxruntime`, `phonemizer`, `espeakng-loader`(espeak-ng 사용) | https://github.com/thewh1teagle/kokoro-onnx , https://pypi.org/project/kokoro-onnx/ |
| sherpa-onnx | `kokoro-int8-multi-lang-v1_1`(약 147MB) 등 제공 | https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models |
| Pi 5 RTF | ❓ **확인불가**. 공개된 1차 벤치마크가 없다. kokoro-onnx는 "near real-time on macOS M1"만 언급 | 위 저장소 |

→ 영어 출력은 Kokoro(Moonshine 번들판)가 적합하다. 한국어 출력은 다른 엔진을 써야 한다.

## 3. 한국어 TTS 대안 (Pi 5 오프라인)

| 후보 | 형태/크기 | 라이선스 | Pi 5 실현성 | 스트리밍 | 출처 |
|---|---|---|---|---|---|
| **Moonshine `ko_KR-melotts-medium`** (Piper VITS) | int8 `.ort`, 22.05kHz, 1화자 | 코드 MIT. 음성 가중치 ❓(원천 MeloTTS는 MIT) | Piper medium급이므로 Pi에서 가벼울 것으로 **예상**(미측정) | ✅ `stream()`/`say_stream()` | https://github.com/moonshine-ai/moonshine/blob/main/core/moonshine-tts/data/ko/README.md |
| **Supertonic 3** (Supertone) | 약 99M(ONNX 합계), **31개 언어(ko 포함)**, 24kHz, 프리셋 10화자 | 코드 MIT. **모델 OpenRAIL-M**(용도 제한 조항 있음) | ONNX Runtime CPU. **sherpa-onnx int8판 약 129MB**. Pi 수치 ❓ | ❓ 공식 언급 없음(문장 단위 분할로 대응) | https://huggingface.co/Supertone/supertonic-3 , https://k2-fsa.github.io/sherpa/onnx/tts/all/Korean/supertonic-3-ko.html |
| Supertonic 2 | 66M, en/ko/es/pt/fr | 코드 MIT, 모델 OpenRAIL-M | M4 Pro CPU RTF 0.012~0.015(2-step). Pi 수치 ❓ | ❓ | https://huggingface.co/Supertone/supertonic-2 |
| MeloTTS-Korean (MyShell) | PyTorch, VITS2/Bert-VITS2 계열 | **MIT** | "CPU real-time" 주장만 있고 수치 없음. torch, transformers, mecab, g2pkk 등 **의존성이 무거워 Pi 5에서 부담** | ❌(공식 없음) | https://github.com/myshell-ai/MeloTTS , https://huggingface.co/myshell-ai/MeloTTS-Korean |
| Piper `ko_KR-kss-medium` (rhasspy 공식) | 약 63MB ONNX, 22.05kHz, 1화자 | 엔진 piper1-gpl은 **GPL-3.0**. **학습 데이터 KSS는 CC BY-NC-SA 4.0(비상업)** | Piper는 Pi를 겨냥해 가볍다. 수치 ❓ | 문장 단위 | https://huggingface.co/rhasspy/piper-voices/blob/main/ko/ko_KR/kss/medium/MODEL_CARD , https://github.com/OHF-Voice/piper1-gpl |
| sherpa-onnx `vits-mimic3-ko_KO-kss_low` | 약 67MB | KSS 기반이라 위와 같은 비상업 조건 추정 ❓ | 가벼움(low) | 문장 단위 | https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models |

비고:
- sherpa-onnx 공식 문서의 Korean TTS 페이지는 현재 **supertonic-3-ko**만 대표 모델로 소개한다(https://k2-fsa.github.io/sherpa/onnx/tts/all/Korean/index.html).
- OpenRAIL-M은 오픈 가중치이지만 **사용 제한 조항(유해 용도 금지 등)**이 붙은 라이선스다. 배포할 때 라이선스 사본을 함께 넣어야 한다. 세부 조항은 HF LICENSE 파일을 다시 확인할 것(❓ 이번 조사에서 원문 미열람).

## 4. 지연 예산 관점 메모

- 멘토가 제시한 목표 번역 지연 1~2초는 **ASR 확정 → MQTT → 번역(Gemma) → TTS 첫 소리**까지의 합이다.
- TTS 쪽은 "첫 청크 지연(Time-to-first-audio)"이 핵심이다. Moonshine `stream()`은 번역 토큰을 받으면서 문장이나 구 단위로 합성을 시작하므로, 번역이 끝날 때까지 기다리지 않는다.
- ❓ Pi 5에서 Gemma(LiteRT-LM)와 TTS를 동시에 돌릴 때의 CPU 경합은 실측해야 한다. 수신 기기는 ASR이 쉬는 동안 번역과 TTS를 처리하므로, 화자와 청자 역할 분리가 경합을 줄이는 데 도움이 될 것으로 예상한다.

## 5. 권장안

### 영어 TTS (한→영 수신자용)

| 순위 | 엔진 | 이유 | 리스크 |
|---|---|---|---|
| **1** | **Moonshine-voice + Kokoro**(`kokoro_af_heart` 등) | 사양 고정 항목. Apache-2.0과 MIT. espeak-free G2P. 스트리밍 API. Pi 4에서 최적화가 검증됨 | Pi 5 RTF ❓, 메모리 약 0.5GB |
| 2 | Moonshine-voice + Piper `en_US-*` | Kokoro가 느릴 때 더 가벼운 대안. 같은 API | 음질은 Kokoro보다 낮을 것으로 예상 |
| 3 | kokoro-onnx 단독 | `create_stream` 제공 | espeak-ng(GPL) 의존 |

### 한국어 TTS (영→한 수신자용)

| 순위 | 엔진 | 이유 | 리스크 |
|---|---|---|---|
| **1** | **Moonshine-voice `ko-kr`**(`ko_KR-melotts-medium`) | 사양서의 "Moonshine-voice"와 일치. ASR과 같은 라이브러리·API·스트리밍. 가벼운 Piper급 모델 | **음성 1종뿐**, G2P 명료도 CER 25%, 가중치 라이선스 ❓ |
| 2 | **Supertonic 3 (sherpa-onnx)** | 한국어 정식 지원, 화자 10종, ONNX CPU | OpenRAIL-M 조항, Pi 5 RTF ❓, 스트리밍 직접 구현 필요 |
| 3 | Piper `ko_KR-kss-medium` | 가볍고 검증된 Piper 계열 | **CC BY-NC-SA(비상업)** + GPL 엔진 |
| 제외 | MeloTTS-Korean(PyTorch) | MIT이지만 의존성과 연산량 때문에 Pi 5 실시간 경로에 부적합 | — |

### 1주차 검증 항목(TTS 트랙)
- [ ] Pi 5에서 `kokoro_af_heart`와 `ko_KR-melotts-medium`의 **RTF와 첫 청크 지연** 측정(5·20·50자 문장)
- [ ] 한국어 숫자, 단위, 고유명사(현장 용어: "비계", "크레인", "3번 게이트") 발음 청취 평가
- [ ] Supertonic 3(sherpa-onnx) 같은 조건 A/B 비교
- [ ] 단일 이어폰이나 골전도 헤드셋에서 22.05kHz와 24kHz 출력 리샘플링 경로 확인(`audio-frontend.md` 참조)
