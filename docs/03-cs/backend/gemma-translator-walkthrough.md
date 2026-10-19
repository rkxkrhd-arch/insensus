# gemma-translator 코드 읽기 — 백엔드 관점

- 작성일: 2026-10-13
- 대상: 백엔드 (상해, 이정범)
- 원본: `google-gemma/gemma-translator` HEAD `47f9b3b`. 로컬 사본은 팀 레포 바깥인 `/mnt/c/Users/SSAFY/orca/gemma-translator`에 있다.
- 읽는 법: 이 문서를 옆에 띄우고 `backend/server.py`를 **줄 번호대로** 따라간다 (약 1시간)

---

## 0. 용어 먼저 — "오케스트레이션"은 두 층이다

| 층 | 무엇을 정하나 | 우리 시스템에서 누가 정하나 (명세서 근거) |
|---|---|---|
| **단말 간: 대화 흐름** | 지금 **누가 말할지** (발언권 요청·승인·회수) | **진행자 단말** (F-07 "진행자가 승인·회수 및 우선권 보유") |
| **단말 안: 처리 순서** | 원문을 받으면 번역할지 바로 TTS할지, 녹음 → 인식 → 송신 순서 | **각 단말이 스스로** (F-04 "각 단말이 자체 판단하여 번역·재생", "번역 부하는 각 단말에 분산") |

진행자 단말은 발언권만 통제하고, 번역을 대신해 주지 않는다. 이 문서에서 말하는 오케스트레이션은 **아래쪽 층(단말 안 처리 순서)**이다. 원본은 1대짜리 데모라서 위쪽 층(발언권)은 아예 없다.

## 0-1. 원본의 발견 — 단말 안 처리 순서를 "화면 앱"이 정한다

원본은 Pi 1대 안에 프로세스 3개가 돈다. 여기서 **화면 앱**은 Pi가 부팅될 때 자동으로 뜨는 **Chromium 키오스크(480x320 화면) 안의 React 코드**다 (`deploy-pi.sh` L95, `http://localhost:3000`). 인터넷 브라우저가 아니라 Pi 자기 자신(localhost)에 붙는 화면 프로그램이라 **오프라인에서 그대로 동작한다.** 명세서의 "Chromium 키오스크 모드"와 같은 구조다.

원본의 `server.py`는 **상태가 없는 API 서버**이고, "녹음 → 인식 → 번역 → 재생" 순서를 지휘하는 쪽은 **화면 앱**(`frontend/src/TranslatorApp.jsx`)이다.

```
 [ Raspberry Pi 1대 안 — 전부 localhost, 인터넷 불필요 ]

   화면 앱 (Chromium 키오스크 안의 React, TranslatorApp.jsx) ← 처리 순서를 정하는 쪽
     │ ① 마이크 녹음 (getUserMedia, Float32 16kHz)
     │
     ├─② POST /api/stt  ───────────▶ server.py :3000 ── moonshine STT ──▶ {"text": "..."}
     │                                    (L227 handle_stt)
     │
     ├─③ POST /proxy?url=localhost:9379/v1/chat/completions
     │                    ──────────▶ server.py :3000 ──중계──▶ litert-lm serve :9379 (Gemma 4 E2B)
     │                                    (L118 handle_proxy)           └▶ {"translation": "..."} (JSON 강제)
     │
     └─④ GET /api/tts?text=...&lang=  (180자 단위로 쪼개서 여러 번)
                          ──────────▶ server.py :3000 ── moonshine-voice TTS ──▶ WAV
                                          (L183 handle_tts)
```

| 단계 | 화면 앱 코드 위치 | 서버 코드 위치 |
|---|---|---|
| ② STT 호출 | `TranslatorApp.jsx` L210 `transcribeAudio(...)` | `server.py` L227 `handle_stt` |
| ③ 번역 호출 + 시스템 프롬프트 | `TranslatorApp.jsx` L222~225 `translateText(...)` | `server.py` L118 `handle_proxy` |
| ④ TTS 재생 | `TranslatorApp.jsx` L88~105 (180자 청크 반복) | `server.py` L183 `handle_tts` |
| API 클라이언트 | `frontend/src/utils/api.js` | — |

**우리 시스템에서 이게 왜 중요한가:** 우리 단말은 버튼(GPIO)으로 말하고, 다른 단말의 원문을 MQTT로 받고, 진행자의 승인·회수를 따른다. 이 이벤트가 전부 **Python 백엔드**로 들어온다. 그래서 **단말 안 처리 순서를 정하는 역할을 화면 앱에서 각 단말의 Python 백엔드로 옮기는 것**이 백엔드 작업의 핵심이다. 화면 앱은 처리 순서를 정하지 않고 상태를 보여 주기만 한다 (WebSocket push). 단말 간 발언권은 진행자 단말의 백엔드가 정한다.

## 1. 프로세스 구성 — `start.sh`

| 프로세스 | 명령 | 포트 | 역할 |
|---|---|---|---|
| LLM 서버 | `venv/bin/litert-lm serve` | 9379 | Gemma 추론. OpenAI 호환 API (`/v1/chat/completions`) |
| API 서버 | `venv/bin/python3 backend/server.py` | 3000 | STT·TTS·프록시·정적 파일 |
| 개발 UI | `npm run dev` (dev 모드에서만) | 5173 | Vite 개발 서버 |

- `start.sh` L94~107: litert-lm 포트가 열릴 때까지 최대 60초 기다린 뒤 API 서버를 띄운다 (`nc -z`)
- `start.sh` L134 `wait -n`: 자식 하나라도 죽으면 전체 종료 → systemd가 재시작 (`deploy/gemma-translator.service`)
- ⚠️ `start.sh` L64~71: 시작할 때 `ping 8.8.8.8`로 네트워크를 최대 15초 기다린다. **오프라인에서는 매번 15초를 허비**한다

> LLM을 **별도 프로세스(HTTP 서버)**로 띄운 구조는 우리도 그대로 가져갈 만하다. 모델이 무거워도 API 서버가 멈추지 않는다.

## 2. `server.py` 줄 단위 투어

### L15~31 import — 프레임워크 없이 표준 라이브러리만

- `http.server`, `socketserver`, `urllib`: Flask·FastAPI 없이 **파이썬 표준 라이브러리만**으로 HTTP 서버를 만들었다
- Java로 치면 Spring 없이 `com.sun.net.httpserver`로 짠 것과 같다
- 우리는 WebSocket이 필요하므로 FastAPI(또는 aiohttp)로 간다. 표준 `http.server`는 WebSocket을 지원하지 않는다

### L33~101 모델 캐시 — LRU + 재진입 락

```python
_stt_recognizers = OrderedDict()   # L39  언어 → 인식기
_stt_lock = threading.RLock()      # L42
MAX_MODELS = 2                     # L38  언어별 모델을 최대 2개만 메모리에 유지
```

| 줄 | 하는 일 | 파이썬 포인트 |
|---|---|---|
| L39, L60 | 언어별로 모델을 하나씩 캐시 | `OrderedDict` = 넣은 순서를 기억하는 dict. LRU 캐시 직접 구현에 사용 |
| L70, L91 | 캐시 적중 시 맨 뒤로 이동 | `move_to_end()` → "최근에 씀" 표시 |
| L76~79, L95~98 | 2개를 넘으면 가장 오래된 것 제거 | `popitem(last=False)` = 맨 앞(가장 오래된 것) 꺼내기 |
| L72, L93 | 함수 안에서 `from moonshine_voice import ...` | **지연 import**: 처음 쓸 때 라이브러리를 로드해서 서버 시작을 빠르게 함 |
| L40~42 주석 | `Lock` 대신 `RLock`을 쓴 이유 | `handle_stt`가 락을 잡은 채 `get_stt_recognizer`를 부르고, 그 안에서 같은 스레드가 락을 **또** 잡는다. 일반 `Lock`이면 스스로 교착(deadlock)한다 |

> **우리 시스템에서:** 단말 언어가 부팅 때 정해지므로(F-10) 단말당 ASR 1개, TTS 2개(한·영) 정도면 된다. 언어 전환 LRU는 필요 없고, **부팅 때 전부 미리 로드**한다.

### L104~116 핸들러 클래스와 CORS

- `BaseHTTPRequestHandler`를 상속하고, `do_GET` / `do_POST` 메서드가 요청을 받는다 (L383, L397)
- 라우팅은 `self.path.startswith('/api/stt')` 같은 **if 문 나열**이다. 프레임워크의 `@app.get()` 데코레이터를 손으로 구현한 셈이다
- `end_headers()`를 오버라이드해 모든 응답에 CORS 헤더를 붙인다 (L107~112)

### L118~181 `/proxy` — LLM 중계

- 화면 앱이 9379 포트(LLM)에 직접 붙지 않고 3000 포트를 거치게 한다 (같은 출처 → CORS 문제 없음)
- L130~136: **대상을 `localhost:9379`로만 제한**한다. 아무 URL이나 중계하면 SSRF 취약점이 되기 때문이다
- L159 `timeout=300`: LLM 응답을 최대 5분 기다린다. 응답 전체를 `response.read()`로 한 번에 받는다 → **비스트리밍**

> **우리 시스템에서:** 백엔드가 직접 LLM을 부르므로 프록시는 필요 없다. 대신 `"stream": true`로 토큰을 받아 문장 단위로 TTS에 넘긴다 ([tech/gemma-translator.md](../../02-research/tech/gemma-translator.md) §7).

### L183~225 `/api/tts` — 텍스트 → WAV

```python
with _tts_lock:                                   # L198  한 번에 1건만 합성
    engine = get_tts_engine(lang)
    audio, sample_rate = engine.synthesize(text)  # L200  전체 문장을 한 번에 합성 (비스트리밍)
samples = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
pcm16 = (samples * 32767.0).astype('<i2')         # L205  float [-1,1] → 16bit 정수
```

| 줄 | 포인트 |
|---|---|
| L203~205 | **오디오 기초가 그대로 나온다.** 모델 출력은 -1~1 실수, 스피커·WAV는 16bit 정수. 32767을 곱해 변환. `'<i2'` = little-endian 2바이트 정수 ([digital-audio-basics.md](../audio-ai/digital-audio-basics.md)) |
| L207~213 | `io.BytesIO` = 메모리 안의 파일. 디스크에 쓰지 않고 WAV를 만든다 |
| L208 | `with` 문 = Java의 try-with-resources. 블록이 끝나면 자동으로 닫힌다 |

### L227~261 `/api/stt` — 오디오 → 텍스트

```python
raw_data = base64.b64decode(audio_b64)                       # L241
audio_np = np.frombuffer(raw_data, dtype=np.float32)          # L244  바이트 → float 배열
with _stt_lock:
    recognizer = get_stt_recognizer(language)
    transcript = recognizer.transcribe_without_streaming(audio_np, 16000)   # L248
text = " ".join([line.text for line in transcript.lines])    # L249
```

- 화면 앱이 녹음 전체를 base64 JSON으로 보낸다 → 말이 **끝난 뒤에야** 인식이 시작된다
- L249 `[line.text for line in transcript.lines]`: **리스트 컴프리헨션**. Java의 `stream().map().collect()`와 같다
- L246 락: 요청이 여러 개 와도 STT는 한 번에 하나만 돈다

> **우리 시스템에서:** 마이크는 백엔드가 직접 잡는다 (`sounddevice`). 영어는 스트리밍 인식이 가능하지만, 한국어 모델은 비스트리밍이라 이 코드와 같은 방식이 된다 ([tech/asr-moonshine.md](../../02-research/tech/asr-moonshine.md)).

### L263~381 `/api/volume` — 시스템 볼륨

- L265: localhost에서 온 요청만 허용
- L290~360: `wpctl`(PipeWire) → `pactl`(PulseAudio) → `amixer`(ALSA) 순서로 **될 때까지 시도**하는 폴백 체인. Pi OS 버전마다 오디오 스택이 달라서 생긴 코드다 (멘토가 말한 "버전 호환성"의 실제 예)
- L283~288: systemd로 띄우면 `XDG_RUNTIME_DIR`이 없어서 PipeWire를 못 찾는다 → 직접 채워 넣는다. **우리도 systemd로 띄우므로 같은 문제를 겪는다**
- L290, L326: 함수 안에 함수 정의 (중첩 함수). 바깥 변수 `env`를 그대로 쓴다 (클로저)

### L397~465 정적 파일 서빙

- 빌드된 React(`frontend/dist`)를 같은 3000 포트에서 서빙한다 → 키오스크 Chromium은 `localhost:3000` 하나만 열면 된다
- L425~432: `realpath`로 경로를 정규화한 뒤 `dist` 바깥이면 403. **경로 탐색(`../../etc/passwd`) 공격 방어**

### L467~508 `main`

| 줄 | 하는 일 | 우리 시스템에서 |
|---|---|---|
| L473~475 | `8.8.8.8`로 UDP connect해서 내 IP를 알아냄 (실제 패킷은 안 보냄) | 오프라인에서는 실패한다. 예외 처리돼 있어 죽지는 않지만 의미가 없다 → 제거 |
| L482 | `ThreadingTCPServer` = **요청마다 스레드 하나** | 우리는 asyncio 이벤트 루프 하나로 간다 ([python-backend.md](python-backend.md) §3) |
| L495~504 | 영어 STT·TTS만 백그라운드 스레드로 미리 로드 (`daemon=True`) | 한국어는 첫 요청 때 **다운로드**한다 → 오프라인이면 실패. **모든 모델을 사전 캐시 + 부팅 시 로드** |

---

## 3. 원본 → 우리 시스템: 무엇이 바뀌나

| 항목 | 원본 | 우리 | 담당 |
|---|---|---|---|
| 단말 안 처리 순서 | 화면 앱 (React) | **각 단말의 Python 백엔드** | 상해 |
| 단말 간 발언권 | (없음, 1대 데모) | **진행자 단말 백엔드** | 상해 |
| 통신 | HTTP 요청-응답 (1대 안에서) | **MQTT 이벤트 (단말 간)** + WebSocket push (UI) | 상해 / 이정범 |
| 동시성 | 요청마다 스레드 + 전역 락 | asyncio 루프 1개 + 모델별 워커 프로세스 | 상해 |
| 번역 | 비스트리밍, JSON 출력 강제 | 스트리밍, 평문 출력, 문장 단위로 TTS에 전달 | 권준선 + 상해 |
| TTS | 180자 청크를 화면 앱이 순서대로 요청 | 백엔드 재생 큐 (적체 시 오래된 것 폐기) | 이정범 |
| 녹음 | 화면 앱 `getUserMedia` | 백엔드 `sounddevice` + 버튼 PTT | 차서영 + 이정범 |
| 모델 로드 | 영어만 프리웜, 나머지는 첫 요청 때 다운로드 | 전부 사전 캐시, 부팅 시 로드 | 손정민 + 차서영 |
| 네트워크 의존 | `ping 8.8.8.8`, `8.8.8.8` UDP | 제거 | 손정민 |
| 그대로 가져갈 것 | LLM을 별도 프로세스로 분리, 정적 파일 같은 포트 서빙, `XDG_RUNTIME_DIR` 처리, systemd 템플릿 | | |

## 4. 확인 질문 — 답할 수 있으면 이해한 것

1. 원본에서 "인식 → 번역 → 재생" 순서를 정하는 코드는 어느 파일에 있는가? 그 코드는 Pi의 어디에서 실행되는가?
2. `Lock` 대신 `RLock`을 쓰지 않으면 어떤 상황에서 멈추는가?
3. 번역 요청 2개가 동시에 들어오면 STT는 어떻게 처리되는가? 우리 시스템에서는 이게 문제가 되는가?
4. 오프라인 Pi에서 한국어 화자가 처음 말하면 어떤 일이 생기는가?
5. 프록시가 대상 URL을 `localhost:9379`로 제한하는 이유는?
6. 우리 시스템에서 `server.py`의 어떤 엔드포인트가 사라지고, 무엇이 새로 생기는가?

<details>
<summary>답 보기</summary>

1. `frontend/src/TranslatorApp.jsx` (L210 STT → L222 번역 → L88~105 TTS). Pi에서 부팅 시 자동 실행되는 Chromium 키오스크 안에서 돈다. `server.py`는 각 단계를 따로 처리할 뿐이다.
2. `handle_stt`가 `_stt_lock`을 잡은 상태에서 `get_stt_recognizer`를 부르고, 그 안에서 같은 스레드가 `_stt_lock`을 다시 잡으려 할 때. 일반 `Lock`은 같은 스레드라도 두 번 잡을 수 없어 영원히 기다린다.
3. `_stt_lock` 때문에 하나씩 순서대로 처리된다. 우리는 동시 발화가 1명뿐이라 단말당 처리량은 문제가 아니다. 다만 **추론이 도는 동안 같은 프로세스의 다른 일(MQTT, UI)이 막히지 않게** 해야 해서 워커 프로세스로 분리한다.
4. `get_model_for_language("ko")`가 모델을 내려받으려다 실패해 500 에러가 난다. 사전 캐시가 필요하다.
5. 아무 URL이나 중계하면 외부에서 이 서버를 통해 내부망의 다른 주소를 호출하는 SSRF 공격이 가능해지기 때문이다.
6. `/proxy`, `/api/stt`, `/api/tts`는 백엔드 내부 함수 호출로 바뀌어 사라진다. 대신 UI용 WebSocket(`/ws`), 설정 API(역할·언어), 진행자 대기열 조작 API(승인·회수)가 생기고, 단말 간에는 MQTT 토픽이 생긴다.

</details>

## 5. 다음 단계

- [python-backend.md](python-backend.md) §1~3 → [README.md](README.md)의 실습 1~3
- 시간이 있으면 원본을 노트북에서 직접 실행해 본다. 단, 원본 `setup.sh`는 해시 문제로 그대로는 실패하니 [porting-checklist.md](../../02-research/tech/porting-checklist.md)를 먼저 볼 것 (권준선님과 같이 하면 좋다)
