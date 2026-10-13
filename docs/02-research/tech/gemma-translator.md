# gemma-translator 저장소 분석

| 항목 | 내용 |
|---|---|
| 작성일 | 2026-10-12 |
| 담당 트랙 | MT / 단말 백엔드 |
| 분석 대상 | https://github.com/google-gemma/gemma-translator (HEAD `47f9b3b`, 2026-08-14) |
| 출처 검증 여부 | 저장소를 직접 clone해 README, `setup.sh`, `download_model.sh`, `start.sh`, `deploy-pi.sh`, `backend/server.py`, `backend/requirements.txt`, `frontend/` 소스를 읽고 확인함. PyPI 메타데이터와 실제 wheel 내용도 대조함. 실측하지 않은 항목은 "❓ 확인불가" 또는 "실측 필요"로 표시함 |

> 요약: 저장소는 실제로 있고 회사 명세와 대체로 일치한다(Gemma 4 E2B + LiteRT-LM + Moonshine, Pi 5 8GB 대상, Apache-2.0).
> 다만 원본은 **1:1 대면형 키오스크(사람 2명, 화면 1대)**이고 **비스트리밍 요청-응답 구조**다. 우리 시스템(1→N 방송, MQTT, 스트리밍 TTS, 발언권 제어)과는 구조가 많이 다르다.
> 또한 **HEAD 상태 그대로는 `setup.sh`가 실패한다**(아래 §8 참고).

---

## 1. 저장소 정체

| 항목 | 확인 내용 | 출처 |
|---|---|---|
| 설명 | "on-device, fully offline voice translator powered by Gemma 4 and LiteRT-LM". 480x320 같은 소형 디스플레이용 웹 프론트엔드와 Python API 서버(`http.server`)로 구성 | [README](https://github.com/google-gemma/gemma-translator/blob/main/README.md) |
| 제작 | Google Creative Lab(Alan Yam, Shashwath Santosh, Dan Motzenbecker). "not an officially supported Google product" | README Credits/Disclaimer |
| 개발 방식 | "built with the assistance of Google Antigravity" | README 1행 |
| 라이선스 | Apache-2.0 (`LICENSE`, 각 소스 헤더 "Copyright 2026 Google LLC") | [LICENSE](https://github.com/google-gemma/gemma-translator/blob/main/LICENSE) |
| 커밋 이력 | 11개 커밋. `af06b51 Init`(2026-08-04)부터 `47f9b3b`(2026-08-14)까지 README 수정뿐이고 코드 변경은 없음 | `git log` |
| 활동성 | 열린 이슈는 하드웨어 질문(배터리, 부품, CM4)뿐이고 열린 PR은 dependabot과 문서 수정뿐. 유지보수 활동은 사실상 없음 | [Issues](https://github.com/google-gemma/gemma-translator/issues) |
| 기여 | Google CLA 필요(`CONTRIBUTING.md`). 업스트림 PR이 아니라 fork 후 독자 개발이 현실적 | CONTRIBUTING.md |

## 2. 디렉터리 구조

```
gemma-translator/
├── backend/
│   ├── server.py          # 508줄. http.server 기반 API + 정적 파일 + LLM 프록시
│   └── requirements.txt   # 42개 패키지, 모두 == 고정 (hash 없음)
├── frontend/              # React 18 + Vite 5
│   ├── src/TranslatorApp.jsx   # 오케스트레이터 (STT→MT→TTS 순차 호출, 시스템 프롬프트 위치)
│   ├── src/utils/api.js        # /api/stt, /proxy → /v1/chat/completions, /api/tts 클라이언트
│   ├── src/hooks/useAudioRecorder.js  # Web Audio로 녹음 후 16kHz mono Float32를 base64로 변환
│   └── src/components/ (LanguageLane, SettingsOverlay, Visualizer, ResponseDrawer)
├── deploy/gemma-translator.service   # systemd 템플릿 ({{USER}}, {{PROJECT_DIR}}, {{UID}})
├── stl/                   # 3D 프린팅 케이스 (main-body, front-face, speaker-support)
├── setup.sh               # venv 생성 + pip install --require-hashes
├── download_model.sh      # litert-lm import (HF → ~/.litert-lm)
├── start.sh               # litert-lm serve + server.py (+ vite dev) 동시 실행
└── deploy-pi.sh           # apt 설치 → setup → npm build → 모델 → systemd → LXDE Chromium 키오스크
```

## 3. 진입점과 프로세스 구성

`start.sh`가 프로세스 3개를 띄운다([start.sh](https://github.com/google-gemma/gemma-translator/blob/main/start.sh)).

| 프로세스 | 명령 | 포트 | 역할 |
|---|---|---|---|
| LLM 서버 | `venv/bin/litert-lm serve` | 9379 (litert-lm 기본값) | OpenAI 호환 `/v1/models`, `/v1/chat/completions` |
| API 서버 | `venv/bin/python3 backend/server.py` | 3000 | `/api/stt`, `/api/tts`, `/api/volume`, `/proxy`, prod 모드에서는 `frontend/dist` 정적 서빙 |
| Web UI(dev) | `npm --prefix frontend run dev` | 5173 | `--prod`이면 생략 |

- systemd: `ExecStart={{PROJECT_DIR}}/start.sh --prod`, `Restart=always`, `After=network.target sound.target` ([deploy/gemma-translator.service](https://github.com/google-gemma/gemma-translator/blob/main/deploy/gemma-translator.service))
- 키오스크: `deploy-pi.sh`가 `~/.config/lxsession/rpd-x/autostart`에 `@chromium --kiosk ... http://localhost:3000`을 추가한다. **LXDE(rpd-x) 세션을 전제**한다. Wayland/labwc 기반 최신 Pi OS 데스크톱에서는 이 단계가 건너뛰어질 수 있다(스크립트에 "LXDE rpd-x session not detected. Skipping" 분기가 있음). ❓ 우리 Pi OS 이미지에서 확인 필요
- `litert-lm serve`의 모델 선택: 요청 body의 `model`(`gemma4-e2b`)을 `~/.litert-lm/models/`에서 찾는다(litert-lm 0.13.1 wheel의 `litert_lm_cli/model.py`, `LITERT_LM_DIR` 환경변수로 변경 가능).

## 4. ASR / MT / TTS 연결 방식 (실제 코드 기준)

```
[브라우저: Z키 누르고 말하기]
  └─ useAudioRecorder: ScriptProcessorNode로 녹음 → 16 kHz mono Float32 → base64
     └─ POST /api/stt {audio_base64, language}
         └─ server.py: moonshine_voice.Transcriber.transcribe_without_streaming(audio, 16000)   ← 비스트리밍
     └─ POST /proxy?url=http://localhost:9379/v1/chat/completions
         └─ litert-lm serve (Gemma 4 E2B, stream 미사용, 전체 응답 대기)
         └─ 응답 JSON {"translation": "..."} 파싱
     └─ GET /api/tts?text=...&lang=ko  (180자 단위로 나눠 순차 재생)
         └─ server.py: moonshine_voice.TextToSpeech(lang).synthesize(text) → WAV 전체 반환   ← 비스트리밍
```

| 단계 | 구현 | 출처 |
|---|---|---|
| ASR | `moonshine_voice.get_model_for_language(lang)` + `Transcriber(...).transcribe_without_streaming()`. 언어별 인식기를 지연 로딩하고 LRU 방식으로 최대 2개만 유지(`MAX_MODELS = 2`) | `backend/server.py` L37–L101 |
| MT | 프론트엔드에서 OpenAI 호환 `chat/completions`를 `stream` 없이 호출. **system prompt가 JSX 안에 하드코딩**되어 있음: "You are a high-performance translator... You MUST format your response as a valid JSON object {"translation": ...}" | `frontend/src/TranslatorApp.jsx` L222–L226, `frontend/src/utils/api.js` |
| TTS | `moonshine_voice.TextToSpeech(moon_lang[, voice])`. 코드 주석은 "Kokoro / Piper backed". 한국어는 `ko-kr`이고 voice override 없이 기본 voice 사용. 중국어만 `kokoro_zf_xiaoxiao` 지정 | `backend/server.py` L43–L80 |
| 지원 언어 | ar, en, es, ja, zh, **ko** (STT·TTS·UI 모두) | `server.py` `SUPPORTED_STT_LANGS`, `TranslatorApp.jsx` `AVAILABLE_LANGUAGES` |
| 동시성 | STT와 TTS 각각에 전역 `RLock`이 걸려 있어 요청이 직렬 처리됨 | `server.py` |
| 프리웜 | 서버 시작 시 영어 STT/TTS만 미리 로딩. **한국어 모델은 첫 요청 때 다운로드·로딩됨**(오프라인이면 실패) | `server.py` `_prewarm_models` |

### 4.1 한국어 관련 확인 사항 (moonshine-voice 0.0.65 wheel 내부 확인)

- `ko` → 모델명 `base-ko`, **아키텍처 `ModelArch.TINY`**, URL `https://download.moonshine.ai/model/tiny-ko/quantized/tiny-ko`. 영어는 `medium-streaming-en`인데 **한국어는 tiny이면서 비스트리밍**이다 (`moonshine_voice/download.py` L81–L89).
- 영어가 아닌 언어를 요청하면 다음 경고를 출력한다: "Using a model released under the **non-commercial Moonshine Community License**" (`download.py` L417–L421). Moonshine README에도 "legacy non-streaming models for languages other than English ... stay under the non-commercial Moonshine Community License"라고 되어 있다([moonshine README](https://github.com/moonshine-ai/moonshine)). 교육용 프로젝트라 문제는 없겠지만 **상용화 시 라이선스 제약이 있음**을 기록해 둔다.
- Moonshine 최신 버전은 0.1.5다(PyPI 기준). 최신 버전의 한국어 모델 구성이 바뀌었는지는 ❓ 확인불가이며 ASR 트랙에서 확인해야 한다.
- 한국어 TTS가 Kokoro인지 Piper인지는 코드상으로 확정할 수 없다(wheel 주석에 "Piper CLI alias; canonical tag is `ko-kr`"만 있음). ❓ 실측 필요(`TextToSpeech("ko-kr")` 로딩 로그로 확인).

## 5. 의존성 및 정확한 버전 (HEAD `47f9b3b` 기준)

### 5.1 Python (`backend/requirements.txt`, 전부 `==` 고정, 주요 패키지만 발췌)

| 패키지 | 고정 버전 | PyPI 최신(2026-10-12 조회) | aarch64 wheel | 비고 |
|---|---|---|---|---|
| litert-lm | 0.13.1 | 0.18.0 | py3-none-any | CLI(`litert-lm serve/import/list/run/benchmark`) |
| litert-lm-api | 0.13.1 | 0.18.0 | `manylinux_2_27_aarch64` 있음 | 네이티브 `liblitert-lm.so`(약 122MB, ARM aarch64 ELF) 포함 |
| litert-lm-builder | 0.13.0 | – | – | `.litertlm` 빌드/언팩 도구 |
| moonshine-voice | 0.0.65 | 0.1.5 | `manylinux_2_31`/`2_34_aarch64` 있음 | MIT(코드). 비영어 모델은 Community License |
| numpy | 2.5.1 | – | cp312/cp313 aarch64 | **`requires_python >=3.12`** |
| huggingface_hub | 1.21.0 | – | – | 모델 다운로드 |
| sounddevice / soundfile | 0.5.5 / 0.14.0 | – | – | PortAudio/libsndfile |
| protobuf | 7.35.1 | – | abi3 aarch64 | |

출처: [requirements.txt](https://github.com/google-gemma/gemma-translator/blob/main/backend/requirements.txt), [PyPI litert-lm](https://pypi.org/project/litert-lm/), [PyPI litert-lm-api 0.13.1](https://pypi.org/project/litert-lm-api/0.13.1/#files), [PyPI moonshine-voice 0.0.65](https://pypi.org/project/moonshine-voice/0.0.65/#files), [PyPI numpy 2.5.1](https://pypi.org/project/numpy/2.5.1/)

### 5.2 Frontend (`frontend/package.json` + `package-lock.json`)

| 패키지 | 범위 | lock 버전 |
|---|---|---|
| react / react-dom | ^18.3.1 | 18.3.1 |
| vite | ^5.3.4 | 5.4.21 |
| @vitejs/plugin-react | ^4.3.1 | 4.7.0 |
| Node.js | README 기준 18+ (20 LTS 권장) | – |

dependabot의 vite 8.2.0 업그레이드 PR(#3, #4)은 **merge되지 않고 닫혔다**. vite 5 고정을 유지하는 편이 안전하다.

### 5.3 OS / 시스템

- README Prerequisites: "Python 3.10+", "Node.js 18+", "Linux or macOS". 필요 하드웨어: "Raspberry Pi 5 with 8GB RAM"
- `deploy-pi.sh`가 apt로 설치하는 패키지: `python3-venv python3-pip ffmpeg libasound2-dev pulseaudio-utils alsa-utils` (+ 필요하면 `nodejs npm`)
- 볼륨 제어는 `wpctl`(PipeWire) → `pactl` → `amixer` 순으로 시도

## 6. 지원 플랫폼

| 플랫폼 | 근거 | 판정 |
|---|---|---|
| Raspberry Pi 5 8GB (Linux aarch64) | README "Required Hardware", `deploy-pi.sh`, `download_model.sh` 주석 "The plain .litertlm file is the generic CPU build (correct for Raspberry Pi)" | 공식 대상 |
| Raspberry Pi 4 / CM4 (Cortex-A72) | LiteRT-LM 이슈 [#1847](https://github.com/google-ai-edge/LiteRT-LM/issues/1847): Pi 4에서 "illegal hardware instruction". gemma-translator 이슈 #12(CM4 지원 여부)는 답변 없음 | **불가로 간주**. 예비 기기로 Pi 4를 쓰면 안 됨 |
| macOS (arm64) | README "Linux or macOS". litert-lm-api macOS arm64 wheel 있음 | 개발 PC용으로 가능 |
| Windows | README에 없음. litert-lm-api win_amd64 wheel은 있음 | 공식 지원 아님(WSL 권장, ❓) |

## 7. 우리 시스템과의 차이 → fork 후 수정/확장할 부분

| 원본 동작 | 우리 요구 | 해야 할 작업 | 우선순위 |
|---|---|---|---|
| 기기 1대에 사람 2명(lane 2개), 키보드 PTT | 화자 1명 → 청자 N명(기기 N대) | 송신/수신 역할 분리. 송신기는 ASR 후 원문을 MQTT로 publish하고, 수신기는 subscribe한 뒤 자기 언어와 다를 때만 MT 수행 | 최우선 |
| 브라우저(JSX)가 STT→MT→TTS 순서를 조율 | Python 백엔드가 파이프라인 주도(헤드리스 동작, GPIO 버튼) | 오케스트레이션을 `backend/`로 이전. 프론트엔드는 상태 표시와 사회자 UI만 담당 | 최우선 |
| 녹음은 브라우저 `getUserMedia` + ScriptProcessorNode | gpiozero 버튼 PTT, 이어폰 출력 | 백엔드에서 `sounddevice`로 직접 캡처(moonshine-voice에 `mic_transcriber.py` 있음) | 높음 |
| `chat/completions` **비스트리밍**, JSON 출력 강제 | 지연 1–2초 목표 | `"stream": true` SSE 사용(litert-lm serve의 `openai_handler.py`가 SSE 지원) 또는 Python API `send_message_async` 직접 호출. **JSON 래핑 제거**(출력 토큰 낭비 방지) | 최우선 |
| TTS는 문장 전체를 WAV로 받아 재생 | 스트리밍 TTS | MT 토큰 스트림을 구두점/절 단위로 끊어 TTS 큐에 넣는 chunker 구현 | 높음 |
| 시스템 프롬프트가 JSX에 하드코딩 | 용어집 프롬프트 주입 | 백엔드 템플릿화 + glossary 삽입 + 프롬프트 길이(prefill 비용) 관리 | 높음 |
| 발언권 개념 없음 | 사회자 승인/회수 | MQTT 토픽 설계(`floor/request`, `floor/grant`, `floor/revoke` 등). 별도 문서에서 설계 | 높음 |
| `start.sh`가 `ping 8.8.8.8`로 네트워크 대기(최대 15초) | 오프라인 SoftAP | 해당 루프 제거 또는 생략 처리(부팅 15초 지연) | 중간 |
| 한국어 STT/TTS 모델을 첫 요청 때 다운로드 | 완전 오프라인 | 설치 단계에서 ko/en 모델을 미리 받아 캐시 경로를 고정하고, 프리웜 대상에 `ko` 추가 | 높음 |
| 전역 Lock으로 STT/TTS 직렬 처리 | 수신 중 TTS와 다음 문장 MT 겹침 | 큐/워커 구조로 재설계 | 중간 |
| 볼륨 API, 3D 케이스 STL | – | 볼륨 API는 재사용 가능. STL은 불필요 | 낮음 |

재사용 가치가 큰 부분은 `download_model.sh`(`litert-lm import`), `start.sh`의 프로세스 관리 패턴, systemd 템플릿, `server.py`의 moonshine-voice 사용 예시다.

## 8. 알려진 문제와 리스크

| # | 문제 | 근거 | 영향/대응 |
|---|---|---|---|
| 1 | **`setup.sh`가 HEAD 그대로는 실패한다.** `pip install --require-hashes`를 쓰는데 `requirements.txt`에 `--hash`가 하나도 없다 | `grep -c sha256 backend/requirements.txt` → 0. pip 26.0.1에서 재현됨: "ERROR: Hashes are required in --require-hashes mode, but they are missing from some requirements." | fork에서 `--require-hashes`를 빼거나 `pip-compile --generate-hashes`로 hash를 생성한다. hash 생성 쪽이 버전 고정 취지에 맞다 |
| 2 | **README의 "Python 3.10+"와 실제 요구사항이 다르다.** `numpy==2.5.1`은 `requires_python >=3.12` | [PyPI numpy 2.5.1](https://pypi.org/project/numpy/2.5.1/) | Debian Bookworm 기반 Pi OS의 기본 Python은 **3.11.2**라 설치 실패. Debian Trixie 기반은 **3.13.5**라 가능([sources.debian.org bookworm](https://sources.debian.org/api/src/python3-defaults/?suite=bookworm), [trixie](https://sources.debian.org/api/src/python3-defaults/?suite=trixie)). **Trixie 기반 Pi OS 64-bit를 쓰거나, Bookworm이면 uv로 Python 3.12/3.13을 별도 설치해야 함** |
| 3 | litert-lm 0.13.1(2026-06-03) 고정, 최신은 0.18.0(2026-10-06) | [LiteRT-LM releases](https://github.com/google-ai-edge/LiteRT-LM/releases) | 멘토 지침대로 일단 0.13.1을 고정해 재현한다. 업그레이드는 성능 이득(MTP 등)이 실측으로 확인될 때만 검토 |
| 4 | 비스트리밍 + JSON 출력 강제 | `api.js`, `TranslatorApp.jsx` | 지연 목표(1–2초) 달성에 직접적인 장애. §7 참고 |
| 5 | 한국어 ASR이 tiny 비스트리밍 모델 | moonshine-voice 0.0.65 `download.py` | 한국어 인식 품질과 지연 모두 리스크. ASR 트랙에서 CER 측정 필요 |
| 6 | 첫 요청 시 모델 다운로드(STT/TTS) | `server.py` 지연 로딩 | 오프라인 현장에서 실패. 사전 캐시 필수 |
| 7 | `server.py`가 시작 시 `8.8.8.8`로 UDP connect해 로컬 IP를 구함 | `server.py` `__main__` | 예외 처리되어 있어 치명적이지는 않음 |
| 8 | Pi 4 / CM4 미지원 | LiteRT-LM #1847 | 기기는 Pi 5만 사용 |
| 9 | 유지보수 없음(코드 커밋은 Init 1회) | git log | 버그는 우리가 직접 고쳐야 함 |
| 10 | LXDE 키오스크 전제 | `deploy-pi.sh` | Pi OS 데스크톱 환경 확인 필요. 헤드리스 수신기에는 Chromium이 필요 없음 |

## 9. 결론 (MT/단말 백엔드 관점)

1. **명세와 일치하는 부분**: Gemma 4 E2B(`gemma-4-E2B-it.litertlm`), LiteRT-LM CPU, Moonshine STT, moonshine-voice TTS(Kokoro/Piper), React+Vite, Python 백엔드, systemd, Pi 5 8GB, Apache-2.0.
2. **명세와 다른 부분**: MQTT/1→N 방송, gpiozero, 스트리밍 TTS, 발언권 제어, 용어집은 **원본에 전혀 없다**. 원본은 "2인 대면 키오스크 데모"이므로 fork는 "기반 코드"가 아니라 **"동작이 검증된 레퍼런스 + 설치 스크립트"**로 보는 것이 맞다.
3. **중간 점검(Pi에서 gemma-translator 동작) 달성 조건**: (a) Trixie 기반 OS 또는 Python 3.12 이상, (b) `--require-hashes` 문제 수정, (c) 모델 사전 다운로드. 절차는 `porting-checklist.md` 참고.
