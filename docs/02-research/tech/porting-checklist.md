# Pi 5 포팅 체크리스트 (1–2주차)

| 항목 | 내용 |
|---|---|
| 작성일 | 2026-10-12 |
| 담당 트랙 | MT / 단말 백엔드 |
| 목표 | **중간 점검: gemma-translator가 Raspberry Pi 5 8GB에서 동작**(멘토 요구) + 지연 기준선 측정 |
| 출처 검증 여부 | 명령어와 버전은 `gemma-translator.md`, `litert-lm-gemma4.md`에서 검증한 1차 출처(저장소 파일, PyPI, 공식 문서, HF 모델 카드)를 근거로 함. 빈칸(`____`)은 **실측 후 채울 값**이며 추정값을 넣지 않음 |

관련 문서: [gemma-translator.md](./gemma-translator.md), [litert-lm-gemma4.md](./litert-lm-gemma4.md)

---

## 0. 먼저 알아야 할 함정 (검증 완료)

| # | 함정 | 근거 | 대응 |
|---|---|---|---|
| 1 | `setup.sh`가 `pip install --require-hashes`를 쓰는데 `requirements.txt`에 hash가 없어 **즉시 실패** | 저장소 HEAD `47f9b3b`, pip 26.0.1에서 재현 | fork 첫 커밋에서 수정(§2-B) |
| 2 | `numpy==2.5.1`은 Python **>=3.12**가 필요. README의 "Python 3.10+"는 틀림 | [PyPI numpy 2.5.1](https://pypi.org/project/numpy/2.5.1/) | **Trixie 기반 Pi OS(Python 3.13.5)** 사용. Bookworm(3.11.2)이면 uv로 3.12 이상 설치 |
| 3 | Pi 4/CM4(Cortex-A72)에서는 LiteRT-LM이 "illegal hardware instruction"으로 실패 | [LiteRT-LM #1847](https://github.com/google-ai-edge/LiteRT-LM/issues/1847) | 예비 기기도 Pi 5만 사용 |
| 4 | 한국어 STT/TTS 모델은 **첫 요청 때 인터넷에서 다운로드** | `backend/server.py` 지연 로딩, moonshine-voice `download.py` | 인터넷이 될 때 미리 받아 두고, 오프라인 상태에서 재검증 |
| 5 | `start.sh`가 `ping 8.8.8.8`로 최대 15초 대기 | `start.sh` | SoftAP 환경에서는 부팅 지연. fork에서 제거 |
| 6 | LiteRT-LM GPU backend는 Pi 5에서 CPU보다 느림 | [LiteRT-LM #2001](https://github.com/google-ai-edge/LiteRT-LM/issues/2001) 메인테이너 댓글 | `--backend=cpu` 고정 |

## 1. 버전 고정 표 (Version Pin Table)

> "원본 고정값" 열은 검증된 값이다. "실측(Pi #1)" 열은 설치 후 명령 출력을 그대로 붙여 넣는다. 다른 Pi에서 값이 다르면 열을 추가한다.

| 구성 요소 | 원본 고정값 / 권장 | 확인 명령 | 실측(Pi #1) |
|---|---|---|---|
| 하드웨어 | Raspberry Pi 5 **8GB** | `cat /proc/device-tree/model; free -m` | ____ |
| 저장장치 | microSD 또는 NVMe(여유 공간 6GB 이상 필요, `download_model.sh` 검사 기준) | `df -h ~` | ____ |
| OS 이미지 | Raspberry Pi OS 64-bit (**Trixie 기반 권장**) | `cat /etc/os-release; uname -a` | ____ |
| 커널 | – | `uname -r` | ____ |
| 펌웨어/EEPROM | – | `rpi-eeprom-update` | ____ |
| glibc | Bookworm 2.36 / Trixie 2.41 (wheel 요구 조건: manylinux_2_27, 2_31/2_34) | `ldd --version` | ____ |
| Python | **>= 3.12** (numpy 2.5.1 요구) | `python3 --version` | ____ |
| pip | – | `venv/bin/pip --version` | ____ |
| litert-lm / litert-lm-api | **0.13.1 / 0.13.1** | `venv/bin/pip show litert-lm litert-lm-api` | ____ |
| litert-lm-builder | 0.13.0 | 〃 | ____ |
| moonshine-voice | **0.0.65** | `venv/bin/pip show moonshine-voice` | ____ |
| numpy | 2.5.1 | 〃 | ____ |
| 모델 파일 | `litert-community/gemma-4-E2B-it-litert-lm` / `gemma-4-E2B-it.litertlm` (2583 MB) | `litert-lm list; ls -l ~/.litert-lm/models/*` | ____ |
| 모델 HF revision(commit) | – (재현성을 위해 기록) | `huggingface-cli`/HF 웹 | ____ |
| Moonshine ko STT 모델 | `tiny-ko` (moonshine-voice 0.0.65 매핑) | 다운로드 캐시 경로 확인 | ____ |
| Moonshine en STT 모델 | `medium-streaming-en` | 〃 | ____ |
| TTS ko / en voice | 기본 voice (`ko-kr`, `en-us`) | 서버 로그 `[TTS] Loading ...` | ____ |
| Node.js / npm | 18+ (20 LTS 권장) | `node -v; npm -v` | ____ |
| vite / react | 5.4.21 / 18.3.1 (lock) | `npm ls vite react` | ____ |
| mosquitto | – (원본에 없음, 우리가 추가) | `mosquitto -h \| head -1` | ____ |
| gpiozero | – (원본에 없음) | `pip show gpiozero` | ____ |
| 오디오 스택 | PipeWire(wpctl) 또는 PulseAudio | `wpctl status` | ____ |
| 쿨러 | 능동 쿨러(Active Cooler) 권장 | – | ____ |

## 2. 1주차 체크리스트 (10/12–10/18): "원본 그대로 Pi에서 동작"

### A. 기기 준비
- [ ] Pi 5 8GB에 Raspberry Pi OS 64-bit(Trixie) 설치. 이미지 파일명과 SHA256 기록
- [ ] SSH 활성화, 호스트명 규칙 지정(`tr-01` 등), `sudo apt update && sudo apt full-upgrade`
- [ ] 능동 쿨러 장착. `vcgencmd get_throttled`가 `0x0`인지 확인
- [ ] (권장) swap/zram 상태 기록: `swapon --show`
- [ ] Python 3.12 이상 확인. 아니면 `uv python install 3.12` 후 venv 생성 경로를 바꿈

### B. fork 및 설치 문제 수정
- [ ] `google-gemma/gemma-translator` fork. upstream HEAD `47f9b3b`를 태그로 기록(`upstream-base`)
- [ ] `setup.sh` 수정. 둘 중 하나를 선택:
  - (권장) PC에서 `pip-compile --generate-hashes`로 **aarch64 wheel hash를 포함한** requirements 생성
  - (임시) `--require-hashes` 옵션 제거
- [ ] `./setup.sh` 성공 여부 확인. 실패하면 오류 로그를 이 문서 §6에 기록
- [ ] `venv/bin/litert-lm --help`가 출력되는지 확인(`illegal instruction`이 나오면 §5 fallback으로)

### C. 모델 준비
- [ ] `./download_model.sh` 실행. 내부적으로 `litert-lm import --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm gemma4-e2b`가 실행됨
- [ ] `litert-lm list`에 `gemma4-e2b`가 보이는지 확인
- [ ] 단발 테스트: `litert-lm run gemma4-e2b --backend cpu --prompt "Translate to English: 안녕하세요, 만나서 반갑습니다."`
- [ ] 한국어 STT/TTS 사전 다운로드(인터넷 연결 상태에서 아래 실행):
  ```bash
  venv/bin/python -c "from moonshine_voice import get_model_for_language, TextToSpeech; print(get_model_for_language('ko')); TextToSpeech('ko-kr'); TextToSpeech('en-us')"
  ```
  캐시 경로를 기록: ____
- [ ] **오프라인 검증**: Wi-Fi/이더넷을 끈 상태에서 아래 D 단계 전체를 재실행

### D. 원본 앱 동작 (= 중간 점검 데모 후보)
- [ ] `npm --prefix frontend install && npm --prefix frontend run build`
- [ ] `./start.sh --prod` → `http://localhost:3000` 접속
- [ ] 설정에서 Lane 1 = Korean, Lane 2 = English로 지정한 뒤 Z 키 PTT로 한→영, 영→한 각 5회 성공
- [ ] `./deploy-pi.sh`로 systemd 등록 후 재부팅하면 자동 실행되는지 확인(키오스크 autostart가 안 되면 기록만 하고 넘어감)
- [ ] 데모 영상 녹화(중간 점검 증빙)

### E. 기준선 측정 (§4 방법 사용)
- [ ] `litert-lm benchmark` 실행 결과를 §4.4 표에 기록
- [ ] 원본 앱 기준 E2E 지연 10회 측정(STT / MT / TTS 구간별)

## 3. 2주차 체크리스트 (10/19–10/25): "우리 구조로 전환하기 위한 최소 개조"

### A. MT 지연 최적화(측정하면서 진행)
- [ ] `/v1/chat/completions` 요청에 `"stream": true`를 넣고 SSE 수신 확인(litert-lm 0.13.1 `openai_handler.py`가 SSE 지원)
- [ ] 시스템 프롬프트에서 **JSON 출력 요구 제거**, "번역문만 출력"으로 변경. 출력 토큰 수 비교
- [ ] 프롬프트 길이별(50 / 150 / 300 토큰) TTFT 측정. 용어집 주입 예산 결정
- [ ] `temperature` 0 vs 1.0 품질 비교(예문 30개)
- [ ] Python API(`litert_lm.Engine` + `send_message_async`)로 직접 호출하는 프로토타입을 만들고 HTTP 경유와 TTFT 비교
- [ ] `max_num_tokens` 512 / 1024 / 2048 decode 속도 비교([#2568](https://github.com/google-ai-edge/LiteRT-LM/issues/2568))

### B. 백엔드 구조 전환
- [ ] 파이프라인 오케스트레이션을 JSX에서 Python 백엔드로 이전(브라우저 없이 동작)
- [ ] mosquitto 설치, 기기 2대 간 `source_text` 토픽 pub/sub 확인(MQTT 설계는 별도 문서)
- [ ] 수신기: 언어가 다를 때만 MT 수행, 같으면 바로 TTS
- [ ] 스트리밍 토큰을 절/구두점 단위로 잘라 TTS 큐에 넣는 chunker 프로토타입
- [ ] `start.sh`에서 `ping 8.8.8.8` 대기 제거, 프리웜 대상에 `ko` 추가
- [ ] gpiozero 버튼으로 PTT(브라우저 키보드 대체) 확인

### C. 재현성
- [ ] 1번 Pi 설치 절차를 스크립트화(`provision.sh`)하고 2번 Pi에서 처음부터 재현. §1 표의 값이 같은지 대조
- [ ] SD 카드 골든 이미지 백업(`rpi-clone` 또는 `dd`). 3–4대 복제 시간 단축

## 4. 지연 측정 방법

### 4.1 정의

| 지표 | 정의 | 측정 지점 |
|---|---|---|
| **TTFT** | MT 요청 전송 → 첫 텍스트 토큰 수신 | 클라이언트(백엔드)에서 `time.perf_counter()` |
| **Decode tok/s** | (출력 토큰 수 − 1) / (마지막 토큰 시각 − 첫 토큰 시각) | 〃 |
| **Prefill tok/s** | 입력 토큰 수 / TTFT (근사값) | 〃 |
| **ASR 지연** | 발화 종료(PTT 해제) → 원문 확정 | 송신기 |
| **네트워크 지연** | 송신 publish 시각 → 수신 on_message 시각(두 기기 NTP/chrony 동기화 필요, 또는 RTT/2로 근사) | MQTT |
| **E2E** | 발화 종료 → 수신기 이어폰 **첫 음성 샘플 출력** | 송신 측 타임스탬프를 메시지에 실어 보냄 |
| E2E(완료) | 발화 종료 → 번역 음성 재생 완료 | 참고용 |

### 4.2 엔진 단독 측정(공식 벤치마크와 비교)
```bash
# Python CLI (0.13.1)
venv/bin/litert-lm benchmark gemma4-e2b --backend cpu --prefill-tokens 1024 --decode-tokens 256   # 공식 조건 재현
venv/bin/litert-lm benchmark gemma4-e2b --backend cpu --prefill-tokens 150  --decode-tokens 40    # 번역 실사용 조건
# C++ 바이너리를 직접 빌드한 경우
litert_lm_main --backend=cpu --model_path=$M --benchmark --benchmark_prefill_tokens=1024 \
  --benchmark_decode_tokens=256 --async=false --report_peak_memory_footprint
```
- 첫 실행은 캐시가 만들어지므로 **버리고**, 2회차부터 5회 측정해 중앙값을 기록한다(공식 수치도 "caches enabled and initialized" 조건).
- 측정 중 `vcgencmd measure_temp`와 `vcgencmd get_throttled`를 함께 기록한다.

### 4.3 서버 경유 측정(스트리밍) 스니펫
```python
import time, json, requests
t0 = time.perf_counter(); first = None; n = 0
r = requests.post("http://localhost:9379/v1/chat/completions", stream=True, json={
    "model": "gemma4-e2b", "stream": True, "temperature": 0,
    "messages": [{"role": "system", "content": "Translate Korean to English. Output only the translation."},
                 {"role": "user", "content": "오늘 회의는 세 시에 시작합니다."}]})
for line in r.iter_lines():
    if not line.startswith(b"data:") or line.strip() == b"data: [DONE]": continue
    delta = json.loads(line[5:])["choices"][0].get("delta", {}).get("content")
    if delta:
        n += 1; first = first or time.perf_counter()
t1 = time.perf_counter()
print(f"TTFT={1000*(first-t0):.0f}ms  chunks={n}  decode≈{(n-1)/(t1-first):.1f} chunk/s  total={1000*(t1-t0):.0f}ms")
```
- SSE chunk 1개가 토큰 1개라는 보장은 없다. 정확한 tok/s가 필요하면 Python API 또는 `benchmark` 결과를 함께 본다. SSE 응답의 정확한 필드 구조는 ❓ 실측 시 확인한다(`openai_handler.py`의 `format_delta`).

### 4.4 기록 표

| 날짜 | 기기 | 버전(litert-lm) | 조건(prefill/decode) | Prefill tok/s | Decode tok/s | TTFT ms | Peak MEM MB | 온도 °C / throttled |
|---|---|---|---|---|---|---|---|---|
| (공식) | Pi 5 16GB | – | 1024/256 | 133 | 7.6 | 7800 | 1546 | – |
| ____ | Pi #1 8GB | 0.13.1 | 1024/256 | ____ | ____ | ____ | ____ | ____ |
| ____ | Pi #1 8GB | 0.13.1 | 150/40 | ____ | ____ | ____ | ____ | ____ |

| 날짜 | 시나리오 | ASR ms | MQTT ms | MT TTFT ms | MT 완료 ms | TTS 첫 음성 ms | **E2E 첫 음성 ms** | E2E 완료 ms |
|---|---|---|---|---|---|---|---|---|
| ____ | 원본 앱(단일 기기, 비스트리밍) | ____ | – | ____ | ____ | ____ | ____ | ____ |
| ____ | 스트리밍 + JSON 제거 | ____ | ____ | ____ | ____ | ____ | ____ | ____ |

참고(계산값, `litert-lm-gemma4.md` §6): 원본 방식 MT는 약 6초, 스트리밍 시 첫 토큰까지 약 1.2초로 추정된다. 목표는 **E2E 첫 음성 2초 이내**로 재정의할 것을 제안한다(팀/멘토 합의 필요).

## 5. 리스크와 fallback

| 리스크 | 감지 신호 | 1차 대응 | Fallback |
|---|---|---|---|
| litert-lm wheel이 Pi 5에서 실행 안 됨 | `illegal instruction`, `.so` 로딩 오류 | 다른 버전(0.14–0.18) wheel 시도, 소스 빌드(`bazel build //runtime/engine:litert_lm_main`, Bazel 7.6.1) | **llama.cpp + GGUF**: [ggml-org/gemma-4-E2B-it-GGUF](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF)의 `Q4_0`/`Q8_0` + `llama-server`(OpenAI 호환이라 프론트/프록시 변경 최소화). **모델은 Gemma 4 E2B를 유지하므로 명세 위반 범위가 런타임으로 한정됨** → 멘토 승인 필요 |
| decode가 너무 느림(< 5 tok/s) | §4.4 표 | 프롬프트 축소, `max_num_tokens` 축소, 스로틀링 제거(쿨러), 0.18 업그레이드(MTP) 실험 | llama.cpp `Q4_0` 비교. 그래도 안 되면 문장을 짧게 분할하는 UX(발화 단위 축소) |
| 메모리 부족(ASR + MT + TTS 동시 로딩) | OOM, swap 폭증 | 수신기는 ASR을 로딩하지 않고, 송신기는 MT를 로딩하지 않음(역할별 로딩). 단, 화자가 바뀔 때 역할 전환 비용 측정 필요 | zram 설정 |
| 한국어 ASR(tiny-ko) 품질 부족 | CER 측정 | moonshine-voice 최신 버전의 ko 모델 확인(ASR 트랙) | Gemma 4 E2B 오디오 입력 직접 사용(❓ LiteRT-LM에서 Pi 오디오 경로 동작 여부 확인불가) |
| Python 버전 문제 | `setup.sh` 실패 | Trixie 이미지 | uv로 Python 3.12/3.13 설치 |
| 버전이 자동으로 올라감 | `pip install`로 최신 버전 설치 | hash 포함 lock 사용, `pip install --no-deps`, wheel 오프라인 미러(`pip download -d wheels/`) | 골든 SD 이미지 |
| 발열로 인한 성능 저하 | `get_throttled != 0x0` | 능동 쿨러, 케이스 통풍 | `arm_freq` 변경 금지(안정성 우선) |
| HF 다운로드 불가(현장/네트워크) | – | 모델·STT·TTS 캐시를 USB/NAS로 배포 | 골든 이미지 |

## 6. 이슈 로그 (실측 중 기록)

| 날짜 | 기기 | 증상 | 원인 | 조치 | 담당 |
|---|---|---|---|---|---|
| ____ | ____ | ____ | ____ | ____ | ____ |
