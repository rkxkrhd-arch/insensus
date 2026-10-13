# 디지털 오디오 기초 — 마이크에서 ASR까지, TTS에서 이어폰까지

> 작성일: 2026-10-12 · 대상 트랙: ASR, TTS (MT 담당도 2·5·7절은 읽기 권장)

## 1. 소리를 숫자로 만들기: 샘플링과 양자화

마이크는 공기 압력 변화를 전압으로 바꾸고, ADC가 이 전압을 **일정 간격으로 측정(샘플링)** 해 **정수로 표현(양자화)** 합니다.

| 개념 | 의미 | 우리 프로젝트 값 |
|---|---|---|
| Sample rate (Hz) | 1초에 몇 번 측정하나 | ASR 입력 **16,000Hz**, 장치/PipeWire 기본 48,000Hz, Kokoro 출력 24,000Hz |
| Bit depth | 샘플 하나를 몇 비트로 표현하나 | 16bit 정수(int16) 또는 32bit float |
| Channels | 동시에 기록하는 트랙 수 | **mono(1)** — 음성인식에 스테레오는 불필요 |

- **나이퀴스트**: 샘플레이트의 절반까지의 주파수만 표현 가능. 16kHz면 8kHz까지. 사람 음성의 핵심 정보는 이 대역 안에 대부분 있어서 ASR 모델은 보통 16kHz로 학습됩니다.
- Moonshine 한국어 모델 GGUF 변환본 문서에 "16 kHz raw PCM 입력, 다른 샘플레이트는 `ffmpeg -ar 16000 -ac 1`로 변환"이라고 명시 — https://huggingface.co/handy-computer/moonshine-tiny-ko-gguf . 공식 모델 카드는 샘플레이트를 `processor.feature_extractor.sampling_rate`에서 읽도록 되어 있으니 코드에서도 하드코딩 말고 이 값을 쓰는 게 안전 — https://huggingface.co/moonshine-ai/moonshine-tiny-ko

### 데이터 크기 감 잡기

```
bytes/sec = sample_rate × channels × (bit_depth / 8)
16kHz, mono, int16  → 16000 × 1 × 2 = 32,000 B/s  (= 32KB/s)
48kHz, stereo, int16 → 48000 × 2 × 2 = 192,000 B/s
```

1초 음성 = 16kHz mono에서 16,000개 샘플. "샘플 개수 = 시간"이라는 감각이 중요합니다.

## 2. PCM과 포맷

- **PCM(Pulse Code Modulation)**: 압축 없이 샘플을 나열한 것. WAV 파일은 PCM + 헤더.
- 코드에서 흔한 dtype: `int16`(−32768~32767), `float32`(−1.0~1.0). 변환: `f32 = i16.astype(np.float32) / 32768.0`
- 대부분의 PyTorch/ONNX 음성 모델은 float32 [-1, 1] 입력을 기대합니다. 모델 문서를 확인할 것.
- **Endianness/interleaving**: 스테레오 raw PCM은 `L R L R ...` 순서로 섞여(interleaved) 있음. mono로 만들려면 채널 평균 또는 한 채널 선택.

## 3. Frame / Period / Buffer — 지연의 근원

ALSA 공식 위키 정의 (https://www.alsa-project.org/wiki/FramesPeriods):

- **Frame**: "한 시점의 샘플 한 세트" — 채널 수·비트 수와 무관하게 시간 한 칸. (stereo int16이면 1 frame = 4 bytes)
- **Period**: "하드웨어 인터럽트 사이의 frame 수". 드라이버가 이만큼 모일 때마다 깨어남.
- **Buffer**: ring buffer. 크기는 항상 period보다 커야 하며 위키 예시는 `buffer ≥ 2 × period`.

위키 예시: 44.1kHz에서 period 4410 frames → 인터럽트가 100ms마다 발생.

### 버퍼 크기와 지연

```
지연(ms) ≈ buffer_frames / sample_rate × 1000
예) 48kHz에서 1024 frames → 21.3ms,  16kHz에서 512 frames → 32ms
```

- 버퍼가 **작으면** 지연은 작지만 CPU가 제때 못 채우면 **xrun(underrun/overrun)** → 끊김·잡음.
- 버퍼가 **크면** 안정적이지만 지연 증가.
- 우리 파이프라인에서 오디오 버퍼 지연(수십 ms)은 LLM 지연(초 단위)에 비하면 작습니다. **안정성(끊김 없음)을 우선**하고 기본값 근처에서 시작하세요. 단, CPU를 LLM이 4코어 다 쓰고 있으면 오디오 콜백이 늦어져 xrun이 날 수 있음 → `speech-pipeline-latency.md` 5절.

PipeWire 기본값 (https://docs.pipewire.org/page_man_pipewire_conf_5.html):
`default.clock.rate = 48000`, `default.clock.quantum = 1024`, `min-quantum = 32`, `max-quantum = 8192`. quantum은 PipeWire 그래프가 한 번에 처리하는 frame 수(= 버퍼 단위)이며, 48kHz에서 1024 frames ≈ 21ms.

## 4. 리샘플링 (Resampling)

| 경로 | 변환 |
|---|---|
| USB 마이크(보통 48kHz 지원) → ASR | 48k → **16k** (정확히 1/3) |
| Kokoro(24kHz) → USB 오디오/PipeWire(48kHz) | 24k → 48k (×2) — PipeWire가 자동 변환해 주기도 함 |

- 단순히 3개 중 1개를 버리면(decimation) **aliasing**(8kHz 이상 성분이 저주파로 접힘)이 생깁니다. 반드시 low-pass 필터 포함 리샘플러 사용:
  - `scipy.signal.resample_poly(x, up=1, down=3)` — 정수비에 적합, 필터 내장
  - `soxr` 파이썬 패키지 — 스트리밍(청크 단위) 지원 리샘플러
- 가장 쉬운 방법: **입력 스트림을 처음부터 16kHz로 열기**. PipeWire(또는 ALSA `plug`)가 변환해 줍니다. 단 장치가 16kHz를 직접 지원하는지, 누가 변환하는지는 장치마다 다르므로 `arecord --dump-hw-params -D hw:X`로 확인.
- 청크 단위로 리샘플링하면 청크 경계에서 필터 상태가 끊겨 잡음이 생길 수 있음 → 상태를 유지하는 스트리밍 리샘플러(soxr의 `ResampleStream`) 사용 권장.

## 5. Linux 오디오 스택: ALSA vs PulseAudio vs PipeWire

```
[앱: sounddevice/pyaudio(PortAudio), Chromium, aplay]
          │  (ALSA API "default" 장치 → pipewire-alsa 플러그인으로 전달)
[PipeWire + WirePlumber(세션 매니저)]   ← PulseAudio 호환 서버(pipewire-pulse)도 제공
          │
[ALSA 커널 드라이버 (snd_usb_audio 등)]
          │
[하드웨어: USB 마이크, USB DAC, HDMI]
```

| 층 | 역할 |
|---|---|
| **ALSA** | 커널 드라이버 + 저수준 라이브러리. 한 번에 한 프로세스만 장치(`hw:`)를 잡을 수 있음 |
| **PulseAudio** | 예전 사운드 서버(믹싱, 장치 전환). Pi OS에서는 PipeWire로 대체됨 |
| **PipeWire** | 현재 사운드(+비디오) 서버. 여러 앱 동시 재생 믹싱, PulseAudio/JACK 호환 |

**Pi OS 기본값 (확인 결과)**
- Bookworm 출시 시 PulseAudio → **PipeWire로 교체**, raspi-config Advanced에서 PulseAudio로 되돌리는 옵션 제공 — https://www.raspberrypi.com/news/bookworm-the-new-version-of-raspberry-pi-os/
- **현재 최신 Raspberry Pi OS는 Debian Trixie 기반**이고 Bookworm은 "이전 버전"입니다 — https://www.raspberrypi.com/documentation/computers/os.html . Trixie에서도 PipeWire가 기본 오디오 스택(2차 출처: https://www.phoronix.com/news/Raspberry-Pi-OS-2025-11-24). 팀 이미지가 Bookworm/Trixie 중 무엇인지 **1주차에 확정**하세요.
- 공식 문서: 기본 출력은 HDMI이며, 출력 장치는 작업표시줄 스피커 아이콘 우클릭으로 변경 — https://www.raspberrypi.com/documentation/computers/os.html
- **Pi 5에는 3.5mm 아날로그 오디오 잭이 없음.** 공식 스펙 목록에 오디오 커넥터 항목이 없고(https://www.raspberrypi.com/products/raspberry-pi-5/), 포럼에서도 USB 오디오/HDMI/블루투스/HAT을 대안으로 안내(https://forums.raspberrypi.com/viewtopic.php?t=357073). → 이어폰 출력은 **USB 오디오 어댑터**(TRRS 헤드셋이면 마이크 겸용 가능) 또는 I2S DAC HAT.

### 실무 주의점

- **systemd 시스템 서비스(root)에서 오디오가 안 나오는 문제**: PipeWire는 보통 **로그인한 사용자 세션**에서 돕니다. root로 돌리는 서비스는 사용자 PipeWire에 접속하지 못해 `default` 장치가 안 보일 수 있습니다. 해결책: (a) 백엔드를 kiosk 사용자의 **user service**로 실행하거나, (b) PipeWire를 거치지 않고 `hw:` 장치를 직접 여는 방법(이 경우 다른 앱과 장치 공유 불가). 자세한 건 `../system/linux-systemd-deploy.md`.
- 장치 이름은 USB 꽂는 순서에 따라 카드 번호가 바뀔 수 있음 → 인덱스 대신 **장치 이름 문자열**로 선택.
- `pactl` 명령은 `pulseaudio-utils`(문서 표현으로는 pulseaudio 패키지) 설치가 필요하다고 공식 문서에 명시 — https://www.raspberrypi.com/documentation/computers/configuration.html . PipeWire 네이티브 도구는 `wpctl`, `pw-top`(quantum·xrun 확인에 유용).

## 6. Python 라이브러리

| 라이브러리 | 기반 | 특징 |
|---|---|---|
| **sounddevice** | PortAudio | NumPy 배열로 바로 받음, 콜백/블로킹 둘 다. **권장** |
| pyaudio | PortAudio | 오래된 표준, bytes로 다룸, API가 투박 |
| alsaaudio(pyalsaaudio) | ALSA 직접 | 저수준, PipeWire 우회 시 |

`sounddevice` 핵심 사실 (https://python-sounddevice.readthedocs.io/en/0.5.1/api/streams.html):
- 콜백 시그니처: `callback(indata, frames, time, status)`
- `blocksize=0`(기본)이면 콜백마다 frame 수가 가변. **ASR에 고정 크기 청크가 필요하면 blocksize를 명시**(예: 16kHz에서 512 = 32ms).
- `latency='high'`가 기본, `'low'` 선택 가능.
- dtype: float32, int32, int16, int8, uint8 (float64 불가).
- **콜백에서 메모리 할당, 파일 접근, 라이브러리 호출 등을 하지 말라**고 명시. 콜백은 높은 우선순위로 엄격한 시간 안에 끝나야 함.

Pi OS Bookworm 이후 시스템 Python에 `pip install`은 막혀 있음("externally managed") → **venv 사용** 또는 `apt install python3-xxx` — https://www.raspberrypi.com/documentation/computers/os.html . sounddevice는 시스템 라이브러리 `libportaudio2`가 필요(apt로 설치).

## 7. 스트리밍 오디오: 큐 + 스레드 패턴

콜백은 "데이터를 큐에 넣고 즉시 리턴"만 하고, 무거운 일(VAD, ASR)은 다른 스레드/프로세스에서 합니다.

```python
import queue, numpy as np, sounddevice as sd

SR = 16000
BLOCK = 512                      # 32ms
q: "queue.Queue[np.ndarray]" = queue.Queue(maxsize=200)   # ≈ 6.4초분 상한

def on_audio(indata, frames, time_info, status):
    if status:                   # overflow 등. print 대신 카운터 증가가 더 안전
        pass
    try:
        q.put_nowait(indata[:, 0].copy())   # mono 1채널만, 복사 필수(버퍼 재사용됨)
    except queue.Full:
        pass                     # 소비자가 밀리면 버림 — 정책은 팀에서 결정

def worker():
    while True:
        chunk = q.get()          # 여기서 VAD → 발화 구간 모으기 → ASR 호출
        ...

stream = sd.InputStream(samplerate=SR, channels=1, dtype="float32",
                        blocksize=BLOCK, callback=on_audio)
```

> 위 코드 중 `indata.copy()`처럼 numpy 배열 복사는 엄밀히는 메모리 할당입니다. sounddevice 공식 예제들도 콜백에서 `q.put(indata.copy())`를 쓰지만, 엄격하게 하려면 미리 할당한 ring buffer에 쓰는 방식이 있습니다. 우리 규모에서는 copy로 시작하고 xrun이 보이면 개선.

### 재생 쪽: "밀리면 오래된 것 drop" 큐

TTS는 문장 단위로 오디오 조각을 만듭니다. 번역이 빨리 쏟아지면 재생이 밀리고, 통역에서 **5초 전 말을 지금 듣는 것은 쓸모가 없습니다**.

```python
from collections import deque
import threading

class DropOldestQueue:
    def __init__(self, maxlen: int):
        self._dq = deque(maxlen=maxlen)      # 꽉 차면 append 시 왼쪽(가장 오래된 것) 자동 제거
        self._cv = threading.Condition()
        self.dropped = 0
    def put(self, item):
        with self._cv:
            if len(self._dq) == self._dq.maxlen:
                self.dropped += 1            # 몇 개 버렸는지 메트릭으로 남기기
            self._dq.append(item)
            self._cv.notify()
    def get(self):
        with self._cv:
            while not self._dq:
                self._cv.wait()
            return self._dq.popleft()
```

- 기준을 "개수"가 아니라 **"남은 재생 시간(초)"** 으로 잡는 것도 고려(예: 대기열 합계가 4초를 넘으면 오래된 것부터 drop).
- 재생 스레드는 `sd.OutputStream`(콜백) 또는 `sd.play(..., blocking=True)`를 문장마다 호출. 문장 사이 무음/클릭을 줄이려면 하나의 OutputStream을 계속 열어 두고 버퍼를 채우는 방식이 유리.

## 8. 자주 하는 실수

1. 샘플레이트 불일치(48k 데이터를 16k라고 믿고 ASR에 넣음) → 인식률 급락, 에러는 안 남. **입력 직후 shape/SR을 로그로 찍기.**
2. 스테레오 데이터를 mono로 착각 → 길이가 2배.
3. int16을 float로 정규화 안 함 → 모델 입력 범위 오류.
4. 콜백 안에서 ASR 호출 → overflow 폭발.
5. root 서비스에서 PipeWire 장치 안 보임 (5절).

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `arecord -l` / `aplay -l`로 USB 마이크·USB 오디오 카드 번호와 이름 확인
- [ ] `arecord -D default -f S16_LE -r 16000 -c 1 -d 5 test.wav && aplay test.wav` — 16kHz mono 녹음/재생
- [ ] `arecord --dump-hw-params -D hw:<카드>,0`로 마이크가 하드웨어적으로 지원하는 샘플레이트 확인(16000이 있는지)
- [ ] `wpctl status`로 기본 source/sink 확인, `pw-top`을 켜 둔 채 녹음하며 quantum·ERR 열 관찰
- [ ] venv에서 `pip install sounddevice numpy` 후 `python -m sounddevice`로 장치 목록 출력
- [ ] 7절 코드로 5초 녹음 → `len(전체 샘플)/16000 ≈ 5.0`인지 확인
- [ ] 48kHz로 녹음한 뒤 `resample_poly(x,1,3)`으로 16kHz 변환해 길이·음질 비교
- [ ] (TTS 담당) 24kHz 사인파를 OutputStream으로 재생하며 다른 프로그램 소리가 동시에 나는지(PipeWire 믹싱) 확인
