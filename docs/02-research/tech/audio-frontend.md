# 오디오 프런트엔드 조사 (VAD, 잡음 억제, 환각 억제, 마이크, ALSA/PipeWire, 10초 타임아웃)

- 작성일: 2026-10-12
- 담당 트랙: ASR·오디오
- 검증 요약:
  - ✅ Moonshine 코어에는 **Silero VAD가 내장**돼 있어 별도 VAD 없이 분절할 수 있다. 다만 "10초 무입력 타임아웃"과 에너지 게이트는 앱에서 직접 구현해야 한다.
  - ✅ **Pi 5에는 3.5mm 오디오 잭도, 아날로그 마이크 입력도 없다.** 마이크 입력과 이어폰 출력 모두 **USB 오디오 인터페이스(또는 USB 헤드셋/I2S HAT)**가 필요하다.
  - ⚠️ 잡음 억제(RNNoise, DeepFilterNet)는 **48kHz 전용**이다. ASR 입력은 16kHz이므로 리샘플링 경로가 필요하다. Pi에서의 처리 속도는 ❓라서 실측이 필요하다.
  - ⚠️ "잡음 억제를 하면 ASR 정확도가 오른다"는 보장이 없다(❓ 1차 근거 없음). **켠 경우와 끈 경우를 A/B로 실측한 뒤 결정**한다.
  - 환각 대책은 4중 방어를 권장한다: ① VAD 게이트 ② 최소 에너지/길이 필터 ③ 토큰률 상한(`max_tokens_per_second`) ④ 환각 문구 블랙리스트(BoH, ICASSP 2025 논문 근거).

---

## 1. 권장 파이프라인

```
[cardioid 핀마이크 + 윈드스크린]
   → USB 오디오 인터페이스 (48kHz/16bit mono capture)
   → (옵션) 잡음 억제 RNNoise @48kHz          ← A/B 실측 후 결정
   → 16kHz 리샘플
   → 에너지 게이트 + 10초 무입력 타이머 (앱)
   → Moonshine Transcriber.add_audio()  [내장 Silero VAD로 분절]
   → LineCompleted 텍스트 → 환각 필터(길이/반복/블랙리스트)
   → MQTT publish
```

## 2. VAD 옵션

| 옵션 | 특징 | 라이선스 | 출처 |
|---|---|---|---|
| **Moonshine 내장 VAD** | 코어에 Silero VAD 포함(`core/silero-vad.cpp`). `vad_threshold`(기본 0.5), `vad_window_duration`(0.5s), `vad_look_behind_sample_count`(8192), `vad_max_segment_duration`(15s) 조정 가능. `skip_transcription=true`로 VAD만 쓸 수도 있다 | MIT | https://github.com/moonshine-ai/moonshine/blob/main/docs/api/options.md |
| **Silero VAD**(단독) | 30ms 이상의 청크 하나를 **단일 CPU 스레드에서 1ms 미만**에 처리. 모델 약 2MB. 8k/16kHz. pip 패키지 `silero-vad`(ONNX 쓰려면 `[onnx-cpu]`) | MIT | https://github.com/snakers4/silero-vad |
| **WebRTC VAD**(`webrtcvad` 2.0.10) | GMM 기반이라 매우 가볍다. 16bit mono, 8/16/32/48kHz, **프레임 10/20/30ms만 허용**. aggressiveness 0~3 | MIT | https://github.com/wiseman/py-webrtcvad |
| speexdsp preprocess VAD | `SPEEX_PREPROCESS_SET_VAD`. 잡음 억제·AGC와 한 번에 처리 | BSD 계열(Xiph) | https://github.com/xiph/speexdsp |

권장:
- 분절은 Moonshine 내장 VAD에 맡긴다. 현장에서는 소음 때문에 오검출이 늘 수 있으므로 `vad_threshold`를 0.5에서 **0.6~0.7로 올려 가며** 실측한다. 이 값은 미검증 출발점이다.
- 10초 타임아웃 판정처럼 "말이 있었는가"만 빠르게 알아야 하는 곳에는 Moonshine `LineStarted` 이벤트나 경량 WebRTC VAD를 함께 쓴다(6절).

## 3. 잡음 억제(Noise Suppression)

| 옵션 | 처리 조건 | 라이선스 | Pi 실현성 | 출처 |
|---|---|---|---|---|
| **RNNoise**(v0.2) | **48kHz, 프레임 480샘플(10ms)**(`FRAME_SIZE 480`). 16bit raw PCM. "little" 경량 모델도 있음 | BSD-3-Clause | C 라이브러리라 가볍다. 문서의 SIMD 최적화 안내는 x86(AVX2/SSE4.1) 위주라 ARM 성능은 ❓ | https://github.com/xiph/rnnoise |
| **DeepFilterNet**(2/3) | **48kHz 풀밴드**. Rust 바이너리 `deep-filter`, Python `deepfilternet`, **LADSPA 플러그인**으로 PipeWire filter-chain에 넣을 수 있음 | MIT/Apache-2.0 | DFN2 논문 RTF 0.04(노트북 Core i5), DFN1 0.19(단일 스레드 노트북). **Pi 수치는 ❓** | https://github.com/Rikorose/DeepFilterNet , https://arxiv.org/abs/2205.05474 |
| **speexdsp** preprocess | denoise + AGC + VAD (`SPEEX_PREPROCESS_SET_DENOISE/AGC/VAD`). 고전 DSP 방식이라 가장 가벼움 | BSD 계열 | 매우 가벼움 | https://github.com/xiph/speexdsp |

메모:
- 하드웨어 대책(지향성 마이크, 윈드스크린, 입에 가까이 부착)이 소프트웨어 대책보다 앞선다. 멘토도 지향성 마이크를 권했다.
- Pi 5 CPU는 ASR, Gemma 번역, TTS를 함께 맡는다. 그래서 잡음 억제는 **RNNoise나 speexdsp 같은 경량 방식부터** 시험하고, DeepFilterNet은 CPU 여유가 확인될 때만 검토한다.
- 잡음 억제 출력이 오히려 ASR 오인식을 늘리는지는 모델마다 다르다(❓). **현장 소음 녹음 10~20개로 CER을 비교한 뒤** 결정한다.

## 4. 환각(hallucination) 억제

근거:
- Whisper는 비음성 소리에서 **자주 반복되는 특정 환각 문구 집합**을 만든다. 이를 모은 **Bag of Hallucinations(BoH)**로 후처리하면 WER이 줄어든다(Barański et al., ICASSP 2025, https://arxiv.org/abs/2501.11378).
- Moonshine 모델 카드도 환각과 반복 생성을 명시한다. **짧은 클립이나 잘린 클립에서 더 심하다**(https://huggingface.co/UsefulSensors/moonshine-tiny-ko).

| 단계 | 방법 | 구현 위치 |
|---|---|---|
| ① VAD 게이트 | 비음성 구간은 디코더에 아예 넣지 않는다. Moonshine 내장 VAD와 `vad_threshold` 상향 | Moonshine 옵션 |
| ② 최소 에너지/길이 | RMS(dBFS)가 임계값 미만이거나 **발화 길이가 0.3~0.5초 미만**인 세그먼트는 버린다. 수치는 출발점이며 실측해 조정 | 앱(`LineCompleted`에서 `line.audio`/duration 검사) |
| ③ 토큰률 상한 | `max_tokens_per_second`: 반복 루프를 자른다. **한국어는 13.0** 권장(기본 6.5는 정상 출력도 자름) | Moonshine 옵션(https://github.com/moonshine-ai/moonshine/blob/main/docs/models/available-models.md) |
| ④ 반복/블랙리스트 | 같은 n-gram이 3번 넘게 반복되면 제거. 블랙리스트에 **완전 일치하는 문장**은 폐기 | 앱 후처리 |
| (참고) Whisper 계열 | faster-whisper `no_speech_threshold`(기본 0.6), `compression_ratio_threshold`(2.4), `log_prob_threshold`(-1.0), `hallucination_silence_threshold`, `vad_filter`. whisper.cpp `--no-speech-thold`, `--suppress-nst`, `--vad` | https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py , https://github.com/ggml-org/whisper.cpp/blob/master/examples/cli/cli.cpp |

블랙리스트 운영 방법:
- 블랙리스트는 **우리 데이터로 만든다**. 무음, 바람, 공사 소음, 발걸음, 장비음만 Moonshine-ko와 en에 넣고, 나온 문장을 수집해 `hallucination_blacklist.{ko,en}.txt`로 관리한다.
- 일반적으로 알려진 Whisper 환각 문구(예: 영상 자막 인사말류)가 Moonshine에서도 나오는지는 ❓다. 추측으로 목록을 채우지 않는다.
- 블랙리스트에 걸린 텍스트는 버리고, MQTT로 보내지 않는다. 디버그 로그에만 남긴다.

## 5. 마이크·오디오 하드웨어

| 항목 | 내용 | 출처 |
|---|---|---|
| Pi 5 오디오 단자 | Pi 4에는 "3.5 mm AV jack"이 있지만 **Pi 5 사양에는 없다**(micro-HDMI ×2만 있음). 기본 출력은 HDMI | https://www.raspberrypi.com/documentation/computers/raspberry-pi.html |
| 결론 | 마이크 입력과 이어폰 출력 모두 **USB 오디오 인터페이스(USB 사운드카드)** 또는 USB 헤드셋이 필요하다. I2S 오디오 HAT도 가능하나 GPIO와 AI HAT 사용 여부를 함께 고려해야 한다 | Moonshine Pi 가이드도 "USB microphone"을 요구(https://github.com/moonshine-ai/moonshine/blob/main/docs/quickstart.md) |
| USB 전류 | 5V/3A 어댑터를 쓰면 **USB 주변기기 600mA 제한**이 걸린다. 5V/5A(25W) 공식 어댑터를 권장. 팬 커넥터도 같은 한도를 공유 | https://www.raspberrypi.com/documentation/computers/raspberry-pi.html |
| 지향성 | Shure 자료 기준: 옴니 라발리어는 배경 소음 제거에 부적합하다. **카디오이드는 옴니보다 주변 소음이 약 2/3 감소**한다. 대신 단일지향성은 **바람 소리, 파열음, 근접효과에 더 민감**하므로 **윈드스크린(퍼 타입) 필수** | https://www.shure.com/en-US/insights/microphone-directionality-polar-pattern-basics , https://www.shure.com/en-EU/insights/how-to-choose-the-best-lavalier-microphone |
| 핀마이크 입력 | 일반 3.5mm(TRS/TRRS) 라발리어는 플러그인 전원(PiP)형이 많다. **USB 사운드카드의 마이크 입력 규격(TRRS·TRS)과 바이어스 전압 지원을 맞춰야** 한다. 구매 전 확인 필요(제품별로 다름 ❓) | — |
| 출력 장치 | 단일 이어폰이나 골전도 헤드셋. 골전도는 귀를 막지 않아 현장 안전에 유리하지만, 소음 환경에서는 음량 부족이 ❓. 실측 필요 | — |

## 6. "10초 무입력" 타임아웃 구현

요구사항(멘토): 마이크가 열린 상태에서 10초 동안 입력이 없으면 타임아웃 → 마이크 닫기(송신 종료), 상태 LED/알림, MQTT `talk/end` 발행.

설계(제안):

```python
import time, threading
IDLE_TIMEOUT = 10.0          # 요구사항
ENERGY_DBFS_MIN = -45.0      # 출발점. 현장 소음 측정 후 조정

class IdleWatchdog:
    def __init__(self, on_timeout):
        self.last_voice = time.monotonic()
        self.on_timeout = on_timeout
        self._stop = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def kick(self):                     # "말이 있었다" 신호
        self.last_voice = time.monotonic()

    def _loop(self):
        while not self._stop.wait(0.2):
            if time.monotonic() - self.last_voice >= IDLE_TIMEOUT:
                self.on_timeout(); self._stop.set()

# 연결 지점
# 1) Moonshine 리스너: on_line_started / on_line_text_changed → watchdog.kick()
# 2) (보조) 캡처 콜백에서 RMS dBFS > ENERGY_DBFS_MIN 이고 WebRTC VAD=speech → kick()
```

- **"입력"의 정의는 음성(VAD)이 기준**이다. 에너지만 보면 공사장 소음 때문에 타이머가 영원히 리셋된다. 반대로 VAD만 보면 작은 목소리를 놓칠 수 있으니 실측해 조정한다.
- 시간 계산은 `time.monotonic()`을 쓴다. 시스템 시계 변경에 영향을 받지 않는다.
- 발화 중(`LineStarted` 이후 `LineCompleted` 이전)에는 타이머를 멈추거나 계속 kick한다. 긴 발화 도중 타임아웃이 나지 않게 하기 위해서다.
- 타임아웃이 나면 `transcriber.stop()`을 호출한다. 이때 진행 중인 라인은 `LineCompleted`로 확정된다(Moonshine 보장 사항, https://github.com/moonshine-ai/moonshine/blob/main/docs/using/transcription.md). 그 결과를 발행한 뒤 종료 이벤트를 보낸다.

## 7. ALSA / PipeWire 기본 (Raspberry Pi OS)

| 항목 | 내용 | 출처 |
|---|---|---|
| Desktop(Bookworm 이후) | 오디오 스택이 PulseAudio에서 **PipeWire**로 바뀌었다. PulseAudio 인터페이스를 에뮬레이트하므로 `pactl`도 동작한다. raspi-config에서 PulseAudio로 되돌릴 수 있다 | https://www.raspberrypi.com/news/bookworm-the-new-version-of-raspberry-pi-os/ |
| **Lite 이미지** | **ALSA만 쓰고 PipeWire/PulseAudio는 없다** → 헤드리스 기기는 ALSA 직접 사용이 단순하다 | Raspberry Pi 오디오 백서: https://pip-assets.raspberrypi.com/categories/1259-audio-camera-and-display/documents/RP-008124-WP-1-Choosing%20an%20Audio%20option.pdf |
| 장치 확인 | `aplay -L | grep sysdefault`(공식 문서 예시), `arecord -l`, `aplay -l` | https://www.raspberrypi.com/documentation/computers/os.html |

권장(제안):
- **Pi OS Lite + ALSA 직결**을 쓴다. 지연과 구성 요소가 적다.
- USB 사운드카드를 기본 장치로 고정한다. `~/.asoundrc`나 `/etc/asound.conf`에서 `defaults.pcm.card`/`defaults.ctl.card`를 USB 카드 번호(또는 이름)로 지정한다. 카드 번호는 부팅 순서에 따라 바뀔 수 있으므로 **카드 이름(`hw:CARD=Device`)으로 지정**한다.
- 캡처 확인: `arecord -D plughw:CARD=Device -f S16_LE -r 16000 -c 1 test.wav`, 재생: `aplay -D plughw:CARD=Device test.wav`
- Python 캡처와 재생은 `sounddevice`(PortAudio)로 하고, 콜백 블록은 20~30ms로 둔다. Moonshine `MicTranscriber`도 기본 장치를 쓴다(미검증: 내부 백엔드 ❓).
- 리샘플링: RNNoise와 DeepFilterNet은 48kHz, ASR은 16kHz, TTS 출력은 22.05kHz(Piper)나 24kHz(Kokoro, Supertonic)다. ALSA `plughw`에 자동 변환을 맡기거나 `soxr`, `scipy.signal.resample_poly`로 처리한다.
- 진단: `alsamixer`로 캡처 게인을 확인한다. 클리핑이 생기면 환각과 오인식이 늘어나므로 피크가 -6dBFS 이하로 유지되게 맞춘다(출발점이며 실측 필요).

## 8. 1주차 체크리스트(오디오)
- [ ] USB 사운드카드와 핀마이크(카디오이드, 윈드스크린) 조합으로 `arecord` 녹음. 소음 환경(선풍기·드릴 소리 재생)에서 SNR 비교
- [ ] 무입력 10초 타이머 프로토타입: 소음만 있을 때 정상적으로 타임아웃되는지 확인(에너지 게이트가 오작동하지 않는지)
- [ ] RNNoise on/off에 따른 Moonshine-ko CER 비교(현장 소음 녹음 10~20개)
- [ ] 환각 블랙리스트 v0 수집(무음, 바람, 기계음 각 5분)
