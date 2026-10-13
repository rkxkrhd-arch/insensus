# 온디바이스 LLM 추론 — Pi 5에서 Gemma 4 E2B 번역이 얼마나 걸리는가

> 작성일: 2026-10-12 · 대상 트랙: MT(번역) 주담당, ASR/TTS/백엔드 담당 필독(4·7·8절)

## 1. 먼저 숫자부터: 공식 벤치마크

| 출처 | 장치 | Prefill (tok/s) | Decode (tok/s) | TTFT | Peak 메모리 |
|---|---|---|---|---|---|
| Google Developers Blog (2026-08-11) | Pi 5 **8GB**, CPU | 99 | 9 | — | 1432 MB |
| LiteRT-LM Gemma 4 모델 페이지 | Pi 5 **16GB**, CPU | 133 | 8 | 7.8 s | 1546 MB |
| (비교) 같은 블로그, llama.cpp Q4_0 | Pi 5 8GB | 24 | 4 | — | 4406 MB |

- 출처: https://developers.googleblog.com/en/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma/ , https://developers.google.com/edge/litert-lm/models/gemma-4
- 블로그 검색 요약에 따르면 측정 조건은 "4 CPU threads, prefill 1024 / decode 256 tokens"(블로그 본문의 벤치마크 차트는 이미지라 직접 확인 못 함 → 조건 세부는 ❓).
- 모델 페이지의 TTFT 7.8s는 133 tok/s로 약 1000토큰 프롬프트를 처리한 시간과 맞아떨어집니다. **우리 프롬프트는 훨씬 짧으므로 TTFT도 훨씬 짧을 것**(5절 계산).
- 모델 파일 크기: Gemma-4-E2B 2.58 GB (같은 모델 페이지). 양자화 방식은 페이지에 명시 없음 → ❓ 확인불가, HF 모델 카드에서 확인 필요.
- 같은 블로그의 음성 데모(Reachy Mini)도 **Moonshine ASR(CPU) + Gemma 4 E2B(CPU) + TTS(CPU)** 구성 — 우리 구조와 거의 같은 레퍼런스입니다. 단 TTS 모델명은 블로그에 명시 없음.

## 2. Prefill vs Decode

LLM 생성은 두 단계입니다.

| 단계 | 하는 일 | 병목 | 지표 |
|---|---|---|---|
| **Prefill** | 입력 프롬프트 N개 토큰을 **한 번에** 처리해 KV cache 생성 | **연산량(compute)**. 행렬×행렬이라 SIMD/멀티코어 효율이 좋음 | prefill tok/s, **TTFT** |
| **Decode** | 토큰을 **하나씩** 생성. 매 토큰마다 전체 가중치를 한 번 훑음 | **메모리 대역폭**. 행렬×벡터라 연산은 적은데 읽을 데이터가 많음 | decode tok/s (또는 ms/token) |

그래서 Pi 5에서 prefill(99~133 tok/s)이 decode(8~9 tok/s)보다 10배 이상 빠릅니다. **입력이 길어지는 것보다 출력이 길어지는 것이 훨씬 비쌉니다.**

### 왜 decode는 메모리 대역폭에 묶이나 (어림 계산)

토큰 1개를 만들려면 모델 가중치(활성화되는 부분) 전체를 DRAM에서 CPU로 읽어야 합니다. 캐시(L2 512KB×4, L3 2MB — https://www.raspberrypi.com/products/raspberry-pi-5/)에 수 GB 모델은 안 들어갑니다.

```
decode 상한(tok/s) ≈ 메모리 대역폭(B/s) / 토큰당 읽는 바이트
```

- Pi 5 RAM: **LPDDR4X-4267** (공식 스펙). 버스 폭이 32bit라고 가정하면 이론 피크 ≈ 4267M × 4B ≈ **17 GB/s**. 버스 폭과 실측 대역폭은 공식 문서에서 확인하지 못함 → ❓ 확인불가 (수치는 가정 기반 계산).
- 토큰당 읽는 바이트를 1~2 GB라고 치면 상한은 8~17 tok/s. 실측 8~9 tok/s는 이 범위 안에 있어서 "대역폭 병목" 설명과 모순되지 않습니다. 단 Gemma "E2B"는 effective 2B 구조라 실제로 매 토큰 읽는 바이트 수는 ❓ 확인불가 — **설명용 어림값이지 예측 공식이 아님.**
- 결론: **스레드를 늘려도 decode가 비례해서 빨라지지 않습니다.** 대역폭이 포화되면 코어를 더 써도 그대로입니다. 오히려 ASR/TTS가 쓸 코어를 뺏습니다.

## 3. KV Cache

- Attention은 이전 모든 토큰의 Key/Value를 참조합니다. 매번 다시 계산하지 않도록 저장해 둔 것이 **KV cache**.
- 크기는 대략 `레이어 수 × 2(K,V) × KV head 수 × head 차원 × 토큰 수 × 바이트`. **컨텍스트(대화 길이)가 길어질수록 선형 증가** → 메모리·decode 속도 모두 악화.
- **우리에게 주는 시사점**: 통역은 문장마다 독립 번역이면 충분합니다. 대화 기록을 계속 쌓는 `conversation`을 재사용하면 KV cache가 커지고 느려집니다. **문장마다 새 conversation을 만들거나** 컨텍스트를 짧게 유지하세요. (반대로 고정 system prompt 부분의 KV를 재사용하면 prefill을 줄일 수 있는데, LiteRT-LM이 이를 어떻게 지원하는지는 ❓ 확인불가 → API 문서/실험으로 확인.)

## 4. 양자화 (Quantization)

| 방식 | 의미 | 효과 |
|---|---|---|
| FP32 / FP16 | 원본 정밀도 | 크고 느림 |
| **int8** | 가중치를 8bit 정수로 | 크기·읽는 바이트 ≈ FP16의 1/2 |
| **int4** | 4bit | ≈ 1/4. 품질 손실 가능성 ↑ |
| **weight-only** | 가중치만 양자화, 활성값(activation)은 float로 계산 | decode(대역폭 병목)에 특히 효과적 — 읽는 바이트가 줄기 때문 |
| dynamic range / full int | 활성값도 양자화 | 연산까지 정수화, 정확도 관리가 더 까다로움 |

- decode가 대역폭 병목이므로 **비트 수를 절반으로 줄이면 decode 속도가 크게 개선**되는 경향(정확히 2배는 아님).
- 번역 품질(특히 한국어 조사·어순)은 양자화에 민감할 수 있습니다. 팀에서 문장 30개 정도의 평가셋을 만들어 **양자화 버전별 품질을 직접 비교**하세요.
- 우리는 Google이 배포하는 `.litertlm` 파일을 그대로 쓰는 것이 기본. 직접 양자화는 6주 범위 밖.

## 5. XNNPACK, 스레드와 코어

- **XNNPACK**: LiteRT(구 TFLite)의 CPU 연산 가속 라이브러리. Arm NEON 등 SIMD 명령을 쓰는 최적화 커널 모음. 블로그: "sophisticated CPU acceleration via LiteRT and XNNPACK".
- LiteRT-LM Python: `pip install litert-lm-api`, `Backend.CPU()`가 기본 — https://developers.google.com/edge/litert-lm/python . 스레드 수 설정 옵션은 이 페이지에 없음 → ❓ 확인불가 (C++ API/CLI 옵션 확인 필요).
- Pi 5 CPU: **Cortex-A76 4코어 2.4GHz** (https://www.raspberrypi.com/products/raspberry-pi-5/).

스레드 수 가이드:
- 벤치마크는 4스레드 기준. 하지만 **우리는 같은 4코어에서 ASR, TTS, 오디오 콜백, 백엔드, Chromium까지 같이 돕니다.**
- LLM 4스레드 + 다른 작업 → 컨텍스트 스위칭으로 LLM도 느려지고 오디오 xrun 발생 가능.
- 실험 매트릭스: LLM 스레드 {2, 3, 4} × (ASR+TTS 동시 실행 여부)로 decode tok/s와 오디오 xrun을 측정해 결정. 스레드 수를 못 바꾸면 `taskset`으로 프로세스 CPU affinity를 제한하는 방법도 있음.

## 6. 열 스로틀링 (Pi 5)

공식 문서 (https://www.raspberrypi.com/documentation/computers/raspberry-pi.html):
- **80°C ~ 85°C**: Arm 코어 점진적 스로틀링
- **85°C**: Arm 코어 + GPU 모두 스로틀링 (85°C가 모든 모델의 hard limit)
- 공식 쿨러 팬 곡선: 50°C 30% → 60°C 50% → 67.5°C 70% → 75°C 100% (히스테리시스 5°C)

LLM decode는 4코어를 수 초간 풀로 쓰는 작업이라 **쿨러 없이 연속 통역하면 스로틀링으로 tok/s가 떨어질 수 있습니다.** Active Cooler 장착을 전제로 하고, 케이스 안 공기 흐름까지 확인하세요. 측정법은 `../system/raspberry-pi5-power-thermal.md`.

## 7. 20토큰 문장 번역 지연 추정 (손으로 계산해 보기)

가정 (전부 측정으로 교체해야 할 값):
- 프롬프트 = 지시문 + 원문 ≈ **80 토큰** (chat template 오버헤드 포함 ❓, 실제 토크나이저로 세어 볼 것)
- 출력 = **20 토큰** (+ 종료 토큰)
- prefill 99~133 tok/s, decode 8~9 tok/s (공식 수치, 단독 실행 조건)

```
TTFT        ≈ 80 / 133 ~ 80 / 99   ≈ 0.6 ~ 0.8 s
decode 20개 ≈ 20 / 9  ~ 20 / 8     ≈ 2.2 ~ 2.5 s
전체 번역   ≈ 2.8 ~ 3.3 s   (모델 로드 시간 제외 — 모델은 부팅 시 1회 로드 후 상주시킬 것)
```

**의미**: 번역 하나만으로 목표(1~2초)를 넘습니다. 따라서
1. 지연 목표를 "말 끝 → **첫 소리**"로 정의하고,
2. 번역 전체를 기다리지 말고 **앞부분이 나오는 대로 TTS로 흘려보내야** 합니다(8절).
3. 출력 토큰을 줄이는 프롬프트("번역문만 출력, 설명 금지")가 지연에 직결됩니다. 서두("Here is the translation:")가 5토큰이면 0.6초 손해.
4. 동시 실행(ASR/TTS)과 스로틀링을 고려하면 실제 decode는 더 느릴 수 있음 → 2주차에 실측.

## 8. 문장 청크 단위로 TTS에 스트리밍

LiteRT-LM Python은 `send_message_async`가 응답 청크 iterator를 돌려줍니다 (공식 예제):

```python
import litert_lm

with litert_lm.Engine("model.litertlm", backend=litert_lm.Backend.CPU()) as engine:
    with engine.create_conversation() as conv:
        for chunk in conv.send_message_async("Tell me a long story."):
            for item in chunk.get("content", []):
                if item.get("type") == "text":
                    print(item["text"], end="", flush=True)
```

이 토큰 스트림을 **문장(또는 구) 경계에서 잘라** TTS 큐에 넣습니다.

```python
import re
BOUNDARY = re.compile(r"([.!?。！？]|[,;:]\s)")   # 쉼표 분할은 길이 조건과 함께

def sentence_chunks(token_iter, min_chars=12, max_chars=80):
    buf = ""
    for text in token_iter:
        buf += text
        while True:
            m = BOUNDARY.search(buf)
            if not m:
                break
            end = m.end()
            if end < min_chars and len(buf) < max_chars:
                break                      # 너무 짧은 조각은 더 모음 ("Yes," 같은 것)
            yield buf[:end].strip()
            buf = buf[end:]
        if len(buf) >= max_chars:          # 경계가 안 나오면 강제 분할(공백 기준)
            cut = buf.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            yield buf[:cut].strip(); buf = buf[cut:]
    if buf.strip():
        yield buf.strip()
```

트레이드오프:
- 청크가 **짧을수록** 첫 소리가 빠르지만, TTS 억양이 부자연스럽고 청크마다 TTS 오버헤드 발생.
- 청크가 **길수록** 자연스럽지만 첫 소리 지연 증가.
- 한국어 출력은 마침표 대신 "~요", "~다" 뒤 공백 등으로 끝나는 경우가 있어 경계 규칙을 별도로 튜닝해야 함.
- 출력이 짧은 통역문(20토큰 내외)은 문장 1~2개라서, **쉼표/구 단위 분할**이 첫 소리 지연에 실질적 효과를 냅니다.

## 9. 메모리 예산 (8GB)

| 구성요소 | 추정 | 근거 |
|---|---|---|
| Gemma 4 E2B (LiteRT-LM) | ~1.4~1.5 GB peak | 공식 벤치마크 |
| Moonshine tiny-ko | 27M 파라미터 → 수백 MB 이하 예상 | 모델 카드(파라미터 수만 확인, 런타임 메모리는 ❓) |
| TTS (Kokoro 82M 등) | ❓ 측정 필요 | |
| Chromium kiosk | ❓ 측정 필요 (보통 수백 MB) | |
| OS + 백엔드 | ❓ | |

8GB면 여유가 있어 보이지만, **LLM은 메모리 용량보다 대역폭이 문제**라는 점을 기억하세요. Chromium 애니메이션, TTS 등이 같은 DRAM 대역폭을 나눠 씁니다.

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] venv에 `pip install litert-lm-api`, 공식 예제로 짧은 문장 번역 1회 실행 (aarch64 Linux wheel 제공 여부 확인 — 공식 페이지에 Linux aarch64 명시 여부가 불분명)
- [ ] 같은 문장을 10회 번역하며 `time.perf_counter()`로 **TTFT(첫 청크까지)** 와 **전체 시간**, 출력 토큰 수(대략 글자 수)를 기록 → 실측 decode tok/s 계산
- [ ] 프롬프트를 짧게/길게 바꿔 TTFT 변화 확인 (prefill이 프롬프트 길이에 비례하는지)
- [ ] 번역 중 다른 터미널에서 `watch -n1 'vcgencmd measure_temp; vcgencmd get_throttled'` 관찰
- [ ] 20회 연속 번역 후 decode 속도가 처음보다 떨어지는지(스로틀링) 확인
- [ ] `htop`으로 LLM 실행 중 코어 4개 점유율 확인, `taskset -c 0-2`로 3코어 제한 시 속도 비교
- [ ] 8절 `sentence_chunks`에 실제 출력 스트림을 넣어 첫 청크가 몇 초에 나오는지 측정
