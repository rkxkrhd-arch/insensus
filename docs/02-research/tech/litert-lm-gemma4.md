# LiteRT-LM 런타임 + Gemma 4 E2B 조사

| 항목 | 내용 |
|---|---|
| 작성일 | 2026-10-12 |
| 담당 트랙 | MT / 단말 백엔드 |
| 출처 검증 여부 | LiteRT-LM GitHub(README, `docs/getting-started/build-and-run.md`, releases, issues), 공식 문서(developers.google.com/edge/litert-lm), Hugging Face 모델 카드(`litert-community/gemma-4-E2B-it-litert-lm`, `google/gemma-4-E2B-it`), PyPI wheel 내부 코드를 직접 확인함. Pi 5 8GB 실측값은 아직 없으므로 공식 수치는 **Pi 5 16GB 기준**임에 유의. 확인 못 한 항목은 "❓ 확인불가"로 표시 |

> 핵심 수치: 공식 벤치마크 **Raspberry Pi 5 16GB / CPU / Gemma 4 E2B: prefill 133 tok/s, decode 7.6 tok/s, TTFT 7.8 s(1024 토큰 prefill 기준), 메모리 1546 MB, 파일 2583 MB**.
> decode 7.6 tok/s로는 번역문 30–40 토큰 생성에만 **4–5초**가 걸린다. **목표 1–2초는 문장 전체 기준으로는 불가능하다.** "첫 음성 출력까지 1–2초(스트리밍)"로 목표를 다시 정의해야 한다(§6).

---

## 1. LiteRT-LM 개요

| 항목 | 내용 | 출처 |
|---|---|---|
| 저장소 | https://github.com/google-ai-edge/LiteRT-LM (Apache-2.0) | [GitHub](https://github.com/google-ai-edge/LiteRT-LM) |
| 위치 | LiteRT(구 TFLite) 위에 GenAI 계층(KV-cache 관리, 프롬프트 템플릿, function calling)을 얹은 오케스트레이션 레이어. CPU 가속은 **XNNPack**, GPU는 ML Drift | [HF 모델 카드](https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm) |
| 최신 릴리스 | v0.18.0 (2026-10-06). gemma-translator가 고정한 버전은 **v0.13.1 (2026-06-03)** | [Releases](https://github.com/google-ai-edge/LiteRT-LM/releases), GitHub API |
| 플랫폼 | README: "Android, iOS, Web, Desktop, and IoT (e.g. Raspberry Pi)". 공식 문서 백엔드 표의 IoT 열은 CPU ✅, GPU –, NPU – | [README](https://github.com/google-ai-edge/LiteRT-LM), [Overview](https://developers.google.com/edge/litert-lm/overview) |
| 언어 API | Python(Stable), Kotlin(Stable), C++(Stable), Swift·JS(Early Preview), Flutter(Community) | README |

### 1.1 Linux aarch64 / Raspberry Pi 지원 상태

| 항목 | 확인 결과 | 출처 |
|---|---|---|
| Python wheel | `litert_lm_api-0.13.1-py3-none-manylinux_2_27_aarch64.whl` 존재. 포함된 `liblitert-lm.so`는 "ELF 64-bit LSB shared object, ARM aarch64" (`file` 명령으로 확인) | [PyPI 0.13.1 files](https://pypi.org/project/litert-lm-api/0.13.1/#files) |
| glibc 요구 | manylinux_2_27 이상. Debian Bookworm은 glibc 2.36, Trixie는 2.41이라 둘 다 충족 | [sources.debian.org glibc](https://sources.debian.org/api/src/glibc/?suite=bookworm) |
| Pi 5 (Cortex-A76) | 공식 벤치마크에 "Raspberry Pi 5 16GB"가 있음 → 동작 확인된 플랫폼 | HF 모델 카드 IoT 표 |
| **Pi 4 (Cortex-A72)** | **"illegal hardware instruction"으로 실패**(v0.10.1, 이슈 open). 소스 빌드도 실패했다는 댓글이 있고, `libGemmaModelConstraintProvider.so`가 클로즈드 소스라 다시 빌드할 수 없다는 지적도 있음 | [Issue #1847](https://github.com/google-ai-edge/LiteRT-LM/issues/1847) |
| Pi 5 GPU | 메인테이너 댓글: "I have tried the Python API to inference with GPU on Raspberry Pi 5 ... It works, although slower than its CPU." → **CPU 사용이 정답** | [Issue #2001](https://github.com/google-ai-edge/LiteRT-LM/issues/2001) |
| 사전 빌드 C++ 바이너리 | GitHub Releases 자산은 `litert_lm_main.macos_arm64`와 iOS xcframework뿐이고 **Linux aarch64용 `litert_lm_main` 바이너리는 없음** → C++ CLI를 쓰려면 Pi에서 직접 빌드해야 함 | Releases 자산 목록(GitHub API) |

## 2. 인터페이스: Python API vs CLI vs C++

### 2.1 `litert-lm` Python CLI (gemma-translator가 쓰는 방식)

설치: `uv tool install litert-lm` 또는 `pip install litert-lm` ([README](https://github.com/google-ai-edge/LiteRT-LM)). 아래는 0.13.1 wheel(`litert_lm_cli/commands/*.py`)을 직접 확인한 명령 목록이다.

| 명령 | 용도 | 주요 옵션 |
|---|---|---|
| `litert-lm import --from-huggingface-repo <repo> <file> <model_id>` | HF에서 받아 `~/.litert-lm/models/<id>`에 등록 | `--huggingface-token`, `LITERT_LM_DIR` 환경변수 |
| `litert-lm list` / `delete` / `rename` | 모델 관리 | |
| `litert-lm run <model>` | 대화/단발 실행 | `--prompt`, `--backend`, `--max-num-tokens`, `--top-k/--top-p/--temperature/--seed`, `--cache {disk,memory,no}`, `--enable-speculative-decoding {auto,true,false}`, `--no-template` |
| `litert-lm benchmark <model>` | prefill/decode 측정 | `--prefill-tokens`(기본 256), `--decode-tokens`(기본 256), `--max-num-tokens`, `--backend`, `--cache` |
| `litert-lm serve` | OpenAI 호환 HTTP 서버 | `--host 0.0.0.0`, `--port 9379`. 엔드포인트는 `/v1/models`, `/v1/chat/completions`. `"stream": true`면 SSE(`text/event-stream`) 응답. `temperature/top_p/top_k/seed`를 body로 받음 |

- 주의: 0.13.1의 `serve`에는 `--max-num-tokens` 옵션이 없다(run/benchmark에만 있음). KV 캐시 크기를 조절하려면 Python API를 직접 써야 할 수 있다. ❓ 실측 필요
- 0.18.0 README는 `serve`에 `/v1/embeddings`가 추가되었다고 설명한다([README](https://github.com/google-ai-edge/LiteRT-LM)).

### 2.2 Python API (`litert-lm-api`)

설치: `pip install litert-lm-api` ([Python 가이드](https://developers.google.com/edge/litert-lm/python)). 아래 코드는 공식 문서 예시를 우리 용도에 맞게 줄인 것이다.

```python
import litert_lm
with litert_lm.Engine("path/to/model.litertlm", backend=litert_lm.Backend.CPU()) as engine:
    messages = [litert_lm.Message.system("Translate Korean to English. Output only the translation.")]
    with engine.create_conversation(messages=messages) as conv:
        for chunk in conv.send_message_async("안녕하세요"):          # 스트리밍
            for item in chunk.get("content", []):
                if item.get("type") == "text":
                    print(item["text"], end="", flush=True)
```

0.13.1 wheel의 `interfaces.py`에서 확인한 Engine 필드는 `model_path`, `backend`, `max_num_tokens`, `cache_dir`, `vision_backend`, `audio_backend`, `enable_speculative_decoding`이다. `SamplerConfig`에는 `top_k`, `top_p`, `temperature`, `seed`가 있다.
- **CPU 스레드 수 지정 파라미터는 Python API에서 찾지 못했다.** ❓ 확인불가. 공식 벤치마크는 "XNNPACK delegate with 4 threads" 조건이다([HF 모델 카드](https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm)).
- 장점: HTTP 홉이 없어지고 프로세스 하나로 ASR/MT/TTS를 관리할 수 있음. 단점: gemma-translator 구조(serve + 프록시)와 달라짐.
- **권장**: 1–2주차에는 원본 그대로(`serve`)로 재현하고, 3주차 이후 지연을 줄일 때 Python API로 직접 호출하는 방식을 검토한다.

### 2.3 C++ (`litert_lm_main`) 빌드

출처: [build-and-run.md](https://github.com/google-ai-edge/LiteRT-LM/blob/main/docs/getting-started/build-and-run.md)

```bash
# 사전 준비: git, git-lfs, Bazel 7.6.1(.bazelversion으로 고정되어 있으므로 Bazelisk 권장), clang
git clone https://github.com/google-ai-edge/LiteRT-LM.git && cd LiteRT-LM
git fetch --tags && git checkout -b pi v0.13.1    # release tag로 checkout 권장
git lfs pull                                       # prebuilt 바이너리 내려받기
bazel build //runtime/engine:litert_lm_main        # "Linux, Raspberry Pi, macOS (host)"
bazel-bin/runtime/engine/litert_lm_main --backend=cpu --model_path=$MODEL_PATH
# 벤치마크
bazel-bin/runtime/engine/litert_lm_main --backend=cpu --model_path=$MODEL_PATH \
  --benchmark --enable_profiling --benchmark_prefill_tokens=1024 --benchmark_decode_tokens=256 --async=false
```

- `--backend`의 기본값이 `gpu`이므로 **반드시 `--backend=cpu`를 지정**해야 한다.
- `--report_peak_memory_footprint` 플래그로 최대 메모리를 측정할 수 있다.
- Pi 5 위에서 Bazel 빌드에 걸리는 시간과 메모리 사용량은 ❓ 확인불가(상당히 오래 걸릴 것으로 예상). **Python wheel로 충분하면 C++ 빌드는 하지 않는다.**

## 3. `.litertlm` 포맷

| 항목 | 내용 | 출처 |
|---|---|---|
| 정의 | 여러 섹션(TFLite 모델(prefill_decode 등), tokenizer(SentencePiece/HF), LLM 메타데이터 protobuf, system metadata)을 묶은 컨테이너. 헤더는 FlatBuffers 스키마(`litertlm_header_schema.fbs`) | [schema/core](https://github.com/google-ai-edge/LiteRT-LM/tree/main/schema/core), [litert_lm_builder.md](https://github.com/google-ai-edge/LiteRT-LM/blob/main/docs/litert_lm_builder.md) |
| 도구 | `litert-lm-builder`(생성/`unpack`), `litert-lm-peek`(헤더·메타데이터 조회) | litert_lm_builder.md |
| 메모리 | "runtime uses memory mapping to support the 1.12GB of embedding parameters". 텍스트만 쓸 때 가중치 메모리는 "as low as 0.8 GB". Vision/Audio 인코더는 필요할 때만 로딩 | [HF 모델 카드](https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm) |

## 4. Gemma 4 E2B `.litertlm` 다운로드와 변형

HF 저장소: **[litert-community/gemma-4-E2B-it-litert-lm](https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm)** (Apache-2.0, lastModified 2026-08-31)

| 파일 | 용도 | Pi 5 사용 여부 |
|---|---|---|
| `gemma-4-E2B-it.litertlm` | 범용 CPU 빌드(크기 2583 MB) | **사용** (gemma-translator `download_model.sh`도 이 파일 사용) |
| `gemma-4-E2B-it-gpu.litertlm` | GPU용 | ✗ |
| `gemma-4-E2B-it-web.litertlm` / `-web.task` | WebGPU / MediaPipe(텍스트 전용) | ✗ |
| `*_Google_Tensor_G5/G6`, `*_intel_LNL/PTL`, `*_qualcomm_qcs8275/sm8750` | NPU 전용 | ✗ |

- **양자화**: 별도의 int4/int8 파일을 고르는 방식이 아니다. 모델 카드에 따르면 "Gemma-4 mobile quantization scheme that uses a mixture of 2bit, 4bit and 8 bit weights"(QAT)가 적용된 단일 CPU 빌드다. **우리가 추가로 양자화할 여지는 거의 없다**(직접 변환하려면 `litert-torch` 등 별도 파이프라인이 필요하고 일정상 비현실적).
- 모델 카드 원문: "if you download this model before May 5, 2026, you should re-download the model if you want to use speculative decoding."
- 디스크: `download_model.sh` 주석 기준 HF 캐시 약 2.6GB + import 사본 약 2.6GB가 필요하고, 스크립트는 여유 공간 6GB 이상을 요구한다.

## 5. 공개 벤치마크 수치

조건: "1024 prefill tokens and 256 decode tokens with a context length of 2048", "XNNPACK delegate with 4 threads", TTFT는 로딩 시간 제외, 캐시가 준비된 상태(두 번째 실행 이후), 메모리는 Linux/Pi에서 `ru_maxrss`로 측정 ([HF 모델 카드](https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm), [Overview](https://developers.google.com/edge/litert-lm/overview)).

| 기기 | Backend | Prefill tok/s | Decode tok/s | TTFT(s) | CPU 메모리(MB) |
|---|---|---|---|---|---|
| **Raspberry Pi 5 16GB** | CPU | **133** | **7.6** | **7.8** | **1546** |
| Jetson Orin Nano | CPU | 109 | 12.2 | 9.4 | 3681 |
| Linux Arm 2.3 & 2.8GHz | CPU | 260 | 35.0 | 4.0 | 1628 |
| Samsung S26 Ultra | CPU | 557 | 46.9 | 1.8 | 1733 |
| MacBook Pro M4 Max | CPU | 901 | 41.6 | 1.1 | 736 |

- **Pi 5 8GB 수치는 공개된 것이 없다.** 메모리 대역폭은 같으므로 8GB에서도 비슷할 것으로 추정하지만 ❓ 실측 필요.
- 명세의 "약 1.4GB peak memory"와 공식 Pi 5 수치(1546 MB)는 약간 다르다. 실측해서 기록한다.
- 3rd-party 사례: Jetson Orin NX + Python API(0.10.1) CPU에서 "Decode throughput: ~3 tok/s", "A single short command takes > 5 s end-to-end" ([Issue #2001](https://github.com/google-ai-edge/LiteRT-LM/issues/2001)). 버전이나 설정에 따라 공식 수치보다 훨씬 느릴 수 있다는 신호다.
- 알려진 성능 버그: `--max-num-tokens`(KV 캐시 할당 크기)를 늘리면 decode 속도가 떨어진다는 보고가 있다(open). **번역 용도라면 `max_num_tokens`를 512–1024 수준으로 작게 잡는 것이 유리할 수 있다** ([Issue #2568](https://github.com/google-ai-edge/LiteRT-LM/issues/2568)).
- Speculative decoding(MTP): 모델 카드에 "available on CPU and GPU on Mobile and Desktop"이라고 되어 있다. **IoT/Pi에서 효과가 있는지는 ❓ 확인불가.** S26 CPU 기준으로도 작업 종류에 따라 36.3–47.5 tok/s(기준선 40.7)로 효과가 크지 않다.

## 6. 지연 시간 추정 (계산값, 실측 아님)

가정: 시스템 프롬프트 + 용어집 약 120 토큰, 입력 문장 약 25 토큰, 출력 약 30 토큰. 공식 Pi 5 수치(prefill 133, decode 7.6)를 적용함.

| 구간 | 계산 | 추정치 |
|---|---|---|
| Prefill(145 tok) | 145 / 133 | ≈ 1.1 s |
| Decode(30 tok) | 30 / 7.6 | ≈ 3.9 s |
| 원본 JSON 래핑 오버헤드(`{"translation": "..."}` 약 8 토큰) | 8 / 7.6 | ≈ 1.0 s |
| **MT 합계(원본 방식)** | | **≈ 6 s** |
| **첫 토큰까지(스트리밍, JSON 제거)** | prefill + 1 tok | **≈ 1.2 s** |
| 첫 절(약 8 토큰) TTS 투입 시점 | 1.1 + 8/7.6 | ≈ 2.2 s |

결론: **"문장 전체 번역 1–2초"는 달성 불가**하고, **"첫 토큰 또는 첫 음성까지 1–2초"는 조건부로 가능**하다. 지연을 줄이는 방법은 다음과 같다.
1. JSON 출력 제거, `stream: true` 사용
2. 시스템 프롬프트를 짧게 유지(용어집은 문장에 등장하는 항목만 동적으로 주입)
3. 시스템 프롬프트 KV prefix 재사용. Conversation을 유지하면 이전 KV가 남는데, 이력이 쌓이면 prefill이 늘어난다는 trade-off가 있음. ❓ 프리픽스 캐시 API 존재 여부는 확인불가
4. 절 단위 TTS
5. 수신기는 MT만 하므로 ASR과 CPU 경합이 없다는 점 활용

## 7. Gemma 4 E2B / Gemma 3n "E2B" 아키텍처 기초

| 항목 | 내용 | 출처 |
|---|---|---|
| 파라미터 | E2B는 "2.3B effective (5.1B with embeddings)", 35 layers, sliding window 512, context 128K. 모달리티는 Text, Image, Audio. Vision encoder 약 150M, Audio encoder 약 300M | [google/gemma-4-E2B-it 모델 카드](https://huggingface.co/google/gemma-4-E2B-it) |
| "E"의 의미 / PLE | "The 'E' in E2B and E4B stands for 'effective' parameters. The smaller models incorporate **Per-Layer Embeddings (PLE)** ... PLE gives each decoder layer its own small embedding for every token. These embedding tables are large but are only used for quick lookups, which is why the effective parameter count is much smaller than the total." | 같은 모델 카드 |
| PLE의 메모리 이점 (Gemma 3n 문서) | "The PLE data can be generated separately, outside the operating memory of the model ... allows PLE parameters to be kept out of the model memory space". E2B는 "over 5 billion parameters are loaded" 대신 "effective memory load of just under 2 billion (1.91B) parameters"로 동작 가능 | [Gemma 3n 개요](https://ai.google.dev/gemma/docs/gemma-3n) |
| **MatFormer** | Gemma 3n 문서: "contains nested, smaller models within a single, larger model" (E4B 안에 E2B 파라미터가 포함됨). **Gemma 4 모델 카드에는 MatFormer 언급이 없다** → Gemma 4 E2B가 MatFormer 구조인지는 ❓ 확인불가 | Gemma 3n 개요, Gemma 4 모델 카드(grep 결과 없음) |
| Attention | local sliding window와 global attention을 교차 배치하고 마지막 층은 항상 global. global 층은 unified K/V와 p-RoPE 사용 | Gemma 4 모델 카드 |
| 다국어 | "Out-of-the-box support for 35+ languages, pre-trained on 140+ languages". **한국어가 35+ 목록에 들어 있는지는 모델 카드에 명시되어 있지 않다** ❓ | Gemma 4 모델 카드 |
| 번역 품질 지표 | E2B MMMLU 67.4%. 음성 번역 CoVoST 33.47. **한↔영 텍스트 번역 벤치마크(BLEU/COMET)는 공개되지 않음** ❓ → 자체 평가셋 필요 | Gemma 4 모델 카드 |
| 권장 샘플링 | `temperature=1.0, top_p=0.95, top_k=64` (범용 권장값). 번역은 결정적으로 출력하는 편이 유리하므로 **temperature를 낮춰 실험할 것**(우리 판단, 검증 필요) | Gemma 4 모델 카드 |
| Thinking | system prompt 시작 부분에 `<|think|>`가 있으면 활성화되고 없으면 비활성화. "For all models except for the E2B and E4B variants, if thinking is disabled, the model will still generate the tags" → **E2B는 thinking을 끄면 빈 태그도 출력하지 않는다**(토큰 낭비 없음) | Gemma 4 모델 카드 |
| 오디오 입력 | E2B는 ASR과 음성 번역(speech-to-translated-text)을 네이티브로 지원하며 최대 30초. 대안 경로로 쓸 수 있지만 명세는 Moonshine ASR로 고정되어 있음 | Gemma 4 모델 카드 |
| 라이선스 | Apache 2.0 | Gemma 4 모델 카드 |

## 8. 대안/보조 런타임 (fallback)

| 옵션 | 확인 내용 | 판단 |
|---|---|---|
| llama.cpp + GGUF | [ggml-org/gemma-4-E2B-it-GGUF](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF)에 `BF16`, `Q8_0`, `Q4_0` 본체와 `mtp-*`(MTP 드래프터), `mmproj-*`가 있음. Google 공식 llama.cpp 가이드도 이 저장소를 사용([ai.google.dev llamacpp](https://ai.google.dev/gemma/docs/integrations/llamacpp)) | LiteRT-LM이 실패하면 1순위 대안. Pi 5에서의 tok/s는 ❓ 실측 필요. `llama-server`도 OpenAI 호환이라 gemma-translator 프론트/프록시를 거의 그대로 쓸 수 있음 |
| Raspberry Pi AI HAT+ 2 (Hailo-10H) | 2차 출처 기준 공식 LLM 지원은 Llama 3.2 1B, Qwen2.5 1.5B, DeepSeek-R1 1.5B이고 HEF 포맷이 필요함. 독립 테스트에서는 CPU보다 느린 경우도 보고됨([hardware-corner](https://www.hardware-corner.net/local-llms-raspberry-pi-ai-hat-plus-2/)). 1차 출처는 ❓ 확인 못 함 | **Gemma 4 E2B와 `.litertlm`을 쓸 수 없으므로 고정 스택과 충돌**. 멘토가 "가속기 HAT 환영"이라고 했지만 MT 경로에는 부적합. ASR/TTS 오프로딩 용도로만 검토 |
| GPU backend(Pi 5 VideoCore) | 메인테이너: "works, although slower than its CPU" | 사용하지 않음 |

## 9. 1주차에 확인할 항목

- [ ] Pi 5 8GB에서 `litert-lm benchmark gemma4-e2b --prefill-tokens 256 --decode-tokens 64` 실측(공식 수치와 비교)
- [ ] `max_num_tokens` 512 / 1024 / 2048별 decode 속도 비교(Issue #2568 재현 여부)
- [ ] 한→영, 영→한 예문 30개로 품질 확인(temperature 0 vs 1.0)
- [ ] `ru_maxrss`, `free -m`으로 실제 메모리 확인. ASR + MT + TTS를 동시에 로딩했을 때 8GB 안에 들어가는지
- [ ] 발열/스로틀링: 연속 10분 추론 중 `vcgencmd measure_temp`, `vcgencmd get_throttled` 기록(능동 쿨러 필수 여부 판단)
