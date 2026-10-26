# gemma-translator 구조 + LiteRT-LM / Gemma 4 E2B를 Pi 5에 올리는 절차

작성 2026-10-19. 출처: upstream 레포 파일 직접 확인, 3호기에서 실제 동작 중인 litert-lm 0.13.1 의 `--help`·API 응답, Google/Raspberry Pi 공식 글. 표시: **확정** / 추측 / 미확인

## 0. 한 줄 결론
3호기에 이미 "gemma-translator 원본 그대로" 올라가 동작 중이므로, **LiteRT-LM + Gemma 4 E2B 는 Pi 5 (trixie, Python 3.13) 에서 돌아가는 것이 확인됨**. 우리가 할 일은 이 절차를 스크립트화해서 나머지 단말에 동일하게 복제하고, 서비스 구조를 1인 1디바이스용으로 재배치하는 것.

## 1. gemma-translator 레포 구조 (upstream main 47f9b3b, 2026-08-14)

```
gemma-translator/
├─ setup.sh            venv 생성 + pip install --require-hashes -r backend/requirements.txt
├─ download_model.sh   litert-lm import --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm gemma4-e2b
├─ start.sh            venv/bin/litert-lm serve (9379) → backend/server.py (3000) → vite dev(5173) | --prod 는 dist 서빙
├─ deploy-pi.sh        apt(python3-venv python3-pip ffmpeg libasound2-dev pulseaudio-utils alsa-utils) → nodejs/npm → setup.sh
│                      → npm build → download_model.sh → systemd 등록 → LXDE autostart에 chromium --kiosk 추가
├─ deploy/gemma-translator.service   단일 유닛: ExecStart=start.sh --prod, Restart=always, XDG_RUNTIME_DIR=/run/user/UID
├─ backend/
│   ├─ server.py       ThreadingTCPServer, 포트 3000. /api/stt(Moonshine), /api/tts(moonshine-voice), /api/volume,
│   │                  /proxy?url= → localhost:9379 로 그대로 전달 (LLM 호출 형식은 프론트가 정함), 정적 파일 서빙
│   └─ requirements.txt  litert-lm==0.13.1, moonshine-voice==0.0.65, sounddevice, soundfile, numpy, huggingface_hub 등 45개 핀
├─ frontend/           React + Vite, 480x320 레트로 터미널 UI. LLM은 localhost:9379/v1 (OpenAI 호환) 직접/프록시 호출
└─ stl/                3D 케이스
```

**포트**: LiteRT-LM 9379 / 백엔드+프로덕션 UI 3000 / Vite dev 5173
**ASR/TTS 모델**: moonshine-voice 가 첫 호출 시 자동 다운로드 → `~/.cache/moonshine_voice` (3호기에 존재). 오프라인 이미지에는 이 캐시도 포함시켜야 함. STT/TTS 각각 최근 2개 언어만 메모리 캐시, 한국어(ko-kr) 지원.

### 우리 포크에서 바뀌어야 할 것 (인프라 관점)
| upstream | 우리 | 이유 |
|---|---|---|
| 단일 systemd 유닛(start.sh) | litert-lm / backend / mosquitto / kiosk 분리 유닛 | 역할 전환·개별 재시작·로그 분리 |
| LXDE autostart + `--ozone-platform=x11` | labwc autostart(`~/.config/labwc/autostart`) 또는 systemd user 유닛, wayland | 단말 OS가 trixie labwc(확정) |
| 2레인(한 기기 두 사람) | 1인 1디바이스 + MQTT 브로드캐스트 | 명세 |
| 모델 download 를 배포 시 | 베이스 이미지에 사전 포함 | 현장 인터넷 없음 |

## 2. LiteRT-LM 설치 절차 (Pi 5, 단말 1대 기준)

### 2.1 전제 (확정)
- 64bit OS (`uname -m` = aarch64). 세 대 모두 충족
- Python ≥3.10 (litert-lm 요구). 3.13.5 로 동작 확인(3호기)
- 디스크 여유 ≥6GB: HF 캐시 2.5GB + import 본 2.5GB
- 인터넷(다운로드 시에만). HF 토큰: 이 레포는 공개라 **토큰 없이 받아짐**(3호기 사례, 추정)

### 2.2 설치
```bash
# scripts/setup_base.sh 가 아래를 idempotent 하게 수행
python3 -m venv --system-site-packages ~/e111/venv
~/e111/venv/bin/pip install litert-lm==0.13.1 paho-mqtt huggingface_hub
```
패키지 구성(3호기 확인): `litert-lm` 0.13.1 (CLI, pure python) + `litert-lm-api` 0.13.1 (네이티브 런타임, aarch64 wheel) + `litert-lm-builder` 0.13.0. 최신은 0.18.0 — 바꾸려면 별도 검증.

### 2.3 모델 다운로드·import
```bash
# scripts/install_model.sh
litert-lm import --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm gemma4-e2b
litert-lm list
#  ID           SIZE     MODIFIED
#  gemma4-e2b   2.4 GB   ...
```
- 저장 위치(확정): `~/.litert-lm/models/gemma4-e2b/model.litertlm` (2,588,147,712 bytes)
- `.litertlm` 파일은 CPU 범용 빌드. `*_Google_Tensor/*_intel/*_qualcomm` 변형은 쓰지 말 것
- 오프라인 복제: 이 디렉터리를 그대로 복사해도 됨(`litert-lm import ./model.litertlm gemma4-e2b` 로 로컬 파일 import 가능 — 확정, `import --help`)

### 2.4 동작 확인
```bash
litert-lm run gemma4-e2b --prompt "Translate to Korean: Good morning."
litert-lm serve                      # 0.0.0.0:9379, 엔드포인트 /v1/models, /v1/chat/completions
curl -s http://127.0.0.1:9379/v1/models
# {"object":"list","data":[{"id":"gemma4-e2b",...},{"id":"gemma4-e2b,gpu",...}]}
curl -s http://127.0.0.1:9379/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model":"gemma4-e2b",
  "messages":[{"role":"user","content":"Translate to Korean: Good morning."}],
  "stream":false }'
```
- 모델 ID 뒤 `,gpu` 는 GPU 백엔드 선택. Pi 5 는 **CPU(XNNPACK)만 사용**
- 서버는 `--host`/`--port`/`--verbose` 만 받음(0.13.1). 스레드·max tokens 등은 `~/.litert-lm/config.json` (§2.5)
- 스트리밍 응답 지원(문서). 동시 요청 처리 한계는 **미확인** — 단말당 1 요청이므로 문제 없을 것(추측)

### 2.5 config.json (선택)
위치 `~/.litert-lm/config.json` (`--config` 로 교체 가능). `default` 블록 + `models.<id>` 블록, 요청의 model 이름으로 병합. 우선순위: 런타임 인자 > models.<id> > default > 모델 메타데이터 > 엔진 기본(backend=cpu).

주요 키: `backend`(cpu/gpu/npu), `cpu_thread_count`(≥1), `cache`(disk/memory/no), `max_num_tokens`, `temperature`, `top_p`, `top_k`, `seed`, `speculative_decoding`(MTP), `thinking`, `thinking_budget`, `activation_data_type`.

```json
{ "default": { "backend": "cpu", "cpu_thread_count": 4 },
  "models":  { "gemma4-e2b": { "max_num_tokens": 2048 } } }
```
**주의(확정)**: 공식 문서상 이 키들은 **0.15.0 에서 추가**. 지금 쓰는 0.13.1 에서는 config.json 이 무시되거나 일부만 먹을 수 있음 → 스레드·컨텍스트 튜닝이 필요해지면 0.18.0 으로 올리는 근거가 됨. 3호기엔 config.json 없음(기본값). Pi 5 는 4코어라 일단 기본값으로 시작.

### 2.6 벤치마크·전원 검증
```bash
litert-lm benchmark gemma4-e2b           # prefill/decode tok/s, 피크 메모리
watch -n1 'vcgencmd get_throttled; vcgencmd pmic_read_adc | grep -E "VDD_CORE_A|EXT5V_V"; vcgencmd measure_temp'
```
참고 수치 (Pi 5 8GB, CPU 4스레드):
| 출처 | prefill | decode | 피크 메모리 |
|---|---|---|---|
| Google/Raspberry Pi 공식 (1024/256 tok) | 99 tok/s | 9 tok/s | 1,432 MB |
| 커뮤니티 벤치 (muralimani, 2026-09) | 40~85 tok/s | 8~8.7 tok/s | RSS 2.1 GB, 최고 85.9°C, throttle 없음 |
| 3호기 관측 (2026-10-19) | 미측정 | 미측정 | 유휴 serve 프로세스 RSS 88MB, 추론 중 VDD_CORE 2.37A / EXT5V 5.09V, throttled 0x0 |

→ 공식 전원으로는 OK. **배터리+부스트 모듈에서 재측정 필수**(선행 검증 항목).

### 2.7 systemd 유닛 초안 (우리 구조용)
```ini
# /etc/systemd/system/e111-llm.service
[Unit]
Description=E111 LiteRT-LM server (Gemma 4 E2B)
After=network.target

[Service]
User=%i            # 또는 고정 사용자
WorkingDirectory=/home/%i/e111
ExecStart=/home/%i/e111/venv/bin/litert-lm serve --host 127.0.0.1 --port 9379
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```
- `--host 127.0.0.1`: LLM 은 단말 내부에서만 호출 (upstream 은 0.0.0.0)
- 백엔드·mosquitto·kiosk 유닛은 systemd 단계에서 추가. 템플릿 유닛(`e111-llm@ssafy-02`)으로 할지 고정 사용자로 할지는 이미지 복제 설계와 함께 결정

### 2.8 트러블슈팅
- `import` 가 401/403: gated 레포일 때 `HUGGING_FACE_HUB_TOKEN` 또는 `hf auth login`
- 1MB 미만 파일이 받아지면 에러 페이지가 저장된 것 — 삭제 후 재시도
- `litert-lm serve` 가 안 뜨면 `litert-lm list` 에 모델이 있는지, 9379 포트 점유(`ss -ltnp | grep 9379`) 확인
- 메모리: 8GB 에서 LLM 2GB + Moonshine/TTS + Chromium(≈1GB) 여유 충분. 4GB 보드는 비권장

## 출처
- https://github.com/google-gemma/gemma-translator (setup.sh, download_model.sh, start.sh, deploy-pi.sh, backend/server.py, deploy/*.service)
- https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm
- https://developers.google.com/edge/litert-lm/cli/openai_server , https://developers.google.com/edge/litert-lm/cli/configuration
- https://www.raspberrypi.com/news/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma/
- https://github.com/muralimani/litertm-benchmark
- https://pypi.org/project/litert-lm/ , https://pypi.org/project/moonshine-voice/
