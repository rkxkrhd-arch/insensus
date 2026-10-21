# 자료 추출 보고서 ① AI 파이프라인 (ASR·MT·TTS·오디오·지연·이식) (2026-10-14)

> 에이전트 추출 결과 원본. SRS 작성 재료이며 MR 전에 지운다.

## 0. 범위와 표기

기준 경로: `docs/`

| 약어 | 파일 |
|---|---|
| GT / LL / AM / TO / AF / PC | `02-research/tech/` gemma-translator / litert-lm-gemma4 / asr-moonshine / tts-options / audio-frontend / porting-checklist |
| AR / DA / OD / SL | `03-cs/audio-ai/` README / digital-audio-basics / on-device-llm-inference / speech-pipeline-latency |
| WT | `03-cs/backend/gemma-translator-walkthrough.md` |
| RM / RS / P:이름 | `02-research/papers/` README-mt / README-speech / 개별 논문 노트 |
| SS / TR / GL | spec-summary / traceability / GLOSSARY |
| 교차확인 | TP test-plan, SC scenarios, FC floor-control, ADR1·ADR3, MN 멘토링 #1, RR risk-register, PB python-backend, MQ mqtt-deep-dive, RD roadmap |

- 수치 출처: [조사] 벤더·논문 공개값, [계산] 문서 안 추정 계산, [팀확인] 팀이 재현하거나 파일을 열어 확인한 사실
- **팀 성능 실측값은 아직 0건.** PC §1 버전 고정표와 §4.4 기록표의 측정 칸은 모두 빈칸

## 공통 전제

### 하드웨어
- Pi 5: Cortex-A76 4코어 2.4GHz, L2 512KB×4, L3 2MB, LPDDR4X-4267 (OD §2·§5). 대역폭 약 17GB/s는 "버스 폭 32bit" 가정 계산값 ❓
- 열: 80~85°C 점진적 스로틀링, 85°C hard limit. 공식 쿨러 팬 곡선 50°C 30% → 60°C 50% → 67.5°C 70% → 75°C 100% (OD §6)
- 오디오: 3.5mm 잭·아날로그 마이크 입력 없음 → USB 오디오(또는 I2S HAT) (AF §5, DA §5)
- USB 전류: 5V/3A 어댑터면 USB 주변기기 600mA 제한, 5V/5A 권장 (AF §5)
- CPU 공유: 4코어를 ASR·LLM·TTS·오디오 콜백·백엔드·Chromium이 함께 씀. 공개 벤치는 단독 실행 기준이라 상한 (OD §5, SL §5)

### 단말 안 처리 순서
- 원본은 화면 앱(`TranslatorApp.jsx`)이 처리 순서를 정함 → 우리는 **각 단말 Python 백엔드**로 옮기고, 화면 앱은 WebSocket으로 상태만 받아 표시 (WT §0-1, §3)

### 업스트림 코드: 재사용 / 제거 / 신규 (GT §7, WT §1~3)

| 구분 | 내용 |
|---|---|
| 재사용 | `download_model.sh`(`litert-lm import`) |
| 재사용 | `start.sh` 프로세스 관리: LLM 포트 `nc -z`로 최대 60초 대기(L94~107), `wait -n`(L134) |
| 재사용 | systemd 템플릿(`{{USER}}`, `{{PROJECT_DIR}}`, `{{UID}}`, `Restart=always`) |
| 재사용 | LLM 별도 프로세스 구조 |
| 재사용 | `server.py`의 moonshine 사용 예, float→int16 변환(L203~205), `XDG_RUNTIME_DIR` 처리(L283~288), 볼륨 폴백 체인 wpctl→pactl→amixer(L290~360) |
| 재사용 | 정적 파일 같은 포트 서빙, 경로 탐색 방어(L425~432) |
| 제거 | `/proxy`, `/api/stt`, `/api/tts` → 백엔드 내부 호출 |
| 제거 | `ping 8.8.8.8` 대기(start.sh L64~71), `8.8.8.8` UDP 접속(server.py L473~475) |
| 제거 | 언어 전환 LRU(`MAX_MODELS=2`), 전역 RLock 직렬 처리 |
| 신규 | 백엔드 마이크 캡처(sounddevice), 스트리밍 MT, 백엔드 프롬프트 템플릿, 용어집 주입 |
| 신규 | 토큰 → TTS 조각 분할기, 재생 큐, MQTT 송수신, 언어 비교 분기, 버튼 연동 |
| 신규 | 모든 모델 사전 캐시 + 부팅 시 로드, asyncio + 모델별 워커 프로세스 |

---

## F-01 ASR

### 사실·수치
- 한국어: moonshine-voice `language("ko")` → **Korean Tiny 비스트리밍**. "Korean and Ukrainian have no streaming model yet" (https://github.com/moonshine-ai/moonshine/blob/main/docs/models/available-models.md) (AM §2.1)
- 0.0.65 내부 매핑 [팀확인, wheel `download.py` L81–89]: ko → `base-ko`, `ModelArch.TINY`, URL `https://download.moonshine.ai/model/tiny-ko/quantized/tiny-ko` / en → `medium-streaming-en` (GT §4.1)
- 한국어 정확도 [조사] 논문 Table 9 (https://arxiv.org/abs/2509.02523): CER CV17 14.94 / FLEURS 8.9 / Zeroth 5.72, WER 35.22 / 20 / 16.38. 비교 whisper-small CER 12.32 / 8.47 / 8.82. 학습 72.0k시간. available-models의 "6.46%(FLEURS)"는 character-weighted라 CER에 가까울 수 있음(AM 경고)
- 잡음 강건 구간: 입력 게인 약 -20dB, SNR 20dB까지 (P:asr-flavors)
- 영어 [조사] (https://github.com/moonshine-ai/moonshine/blob/main/docs/moonshine-vs-whisper.md): Medium Streaming 245M WER 6.65% Pi 5 802ms / Small Streaming 123M 7.84% 527ms / Tiny Streaming 34M 12.00% 237ms / Base 58M 10.07% / Tiny 26M 12.66% / Whisper Small(faster-whisper) 10,397ms / Whisper Tiny 5,863ms. 지연 = VAD 발화 종료 판정 → 최종 텍스트, 빌드 최적화 전 측정("read pessimistically")
- **한국어 Tiny의 Pi 5 지연·RTF·메모리 ❓ 공개 없음**
- 런타임: C++ 코어 + OnnxRuntime, `.ort` flatbuffer, Silero VAD 내장(`core/silero-vad.cpp`)
- 환각: 모델 카드 "texts not actually spoken", "prone to generating repetitive texts". `max_tokens_per_second` 기본 6.5, 한국어 같은 비라틴 문자는 **13.0 권고**
- 라이선스: 코드·영어·모든 스트리밍 모델 MIT. 비영어 레거시 비스트리밍(Korean Base/Tiny 포함)은 **Moonshine Community License(비상업)**: 상업 사용 등록, 연매출 100만 달러 초과 시 종료, Notice와 "Powered by Moonshine AI" 표기, foundation 모델 개선 사용 금지. wheel이 경고를 출력 [팀확인 `download.py` L417–421]
- 참고: Gemma 4 E2B 내장 ASR FLEURS 한국어 CER 0.066, 오디오 최대 30초

### 구현 정보
- 패키지 `moonshine-voice`: 원본 고정 0.0.65, 최신 0.1.5, aarch64 wheel, Python ≥3.8
- 원본 호출(0.0.65): `get_model_for_language(lang)` + `Transcriber(...).transcribe_without_streaming(audio_np, 16000)`, 입력 base64 → `np.frombuffer(..., float32)`, 출력 `" ".join(line.text for line in transcript.lines)` (WT L227~261)
- main(0.1.5) API(AM §4, AF §6): `MicTranscriber().language("ko").options({"max_tokens_per_second": 13.0, "vad_threshold": 0.5}).on_text(cb).on_line(cb)` → `load()` → `start()` ("메서드 형태는 실측 시 확인")
  - 직접 입력: `Transcriber(model_path, model_arch).add_audio(chunk, sample_rate)`, 청크·샘플레이트 자유, **mono만**
  - 이벤트: `LineStarted` → `LineUpdated`/`LineTextChanged` → `LineCompleted`. Started·Completed는 세그먼트마다 정확히 1회
  - `transcriber.stop()` → 진행 중 라인을 `LineCompleted`로 확정
  - `load()`는 첫 실행 때 다운로드. 오프라인은 `models_from()`으로 로컬 경로
- VAD 옵션: `vad_threshold` 0.5(0이면 끔, 현장 0.6~0.7부터 실측) / `vad_window_duration` 0.5s / `vad_look_behind_sample_count` 8192 / `vad_max_segment_duration` 15s(넘으면 강제 확정) / `update_interval` 0.5s / `skip_transcription` false
- 입력: 16kHz mono float32 [-1,1], int16 → `/32768.0`. 샘플레이트는 `processor.feature_extractor.sampling_rate`에서 읽으라는 공식 안내
- 캡처: sounddevice(PortAudio, apt `libportaudio2`). 콜백은 `q.put_nowait(indata[:,0].copy())`만. `blocksize` 명시(16kHz 512=32ms, AF는 20~30ms 권장). 큐 `Queue(maxsize=200)` ≈ 6.4초
- 권장 파이프라인(AF §1): cardioid 핀마이크 + 윈드스크린 → USB 오디오(48kHz/16bit mono) → (옵션) RNNoise → 16kHz 리샘플 → 에너지 게이트 + 10초 타이머 → `add_audio()`(내장 Silero VAD 분절) → `LineCompleted` → 환각 필터 → MQTT 발행
- 후처리(AF §4): 0.3~0.5초 미만 또는 RMS 임계 미만 폐기(`line.audio`/duration 가정 ⚠️ 미검증), 같은 n-gram 3회 초과 반복 제거, 블랙리스트(`hallucination_blacklist.{ko,en}.txt`) 완전 일치 시 폐기·MQTT 미발행·디버그 로그. 블랙리스트는 우리 녹음으로만
- 계측용 필드: `utt_id`, `t:{speech_end, asr_done}` (SL §3.1)
- 측정: 코어 `benchmark --model-arch --wav-path`
- 대안(AM §6): sherpa-onnx `streaming-zipformer-korean-2024-06-16`(스트리밍, KsponSpeech, int8) / `zipformer-korean-2024-06-24`(비스트리밍) / SenseVoice-Small(int8 약 163MB, FunASR 커스텀) / sherpa `moonshine-tiny-ko-quantized-2026-02-27`(49MB, 비상업) / whisper.cpp(실시간 부적합). 결론: 1순위 tiny-ko, 영어 Tiny/Small Streaming, 백업 zipformer A/B

### 미정
| # | 질문 | 선택지·추천 | 필요 실측·의존 |
|---|---|---|---|
| A1 | moonshine-voice 버전 | 0.0.65(고정) vs 0.1.5(문서 API 기준) | 0.0.65에 MicTranscriber·options·add_audio·이벤트 API가 있는가 (N-08) |
| A2 | 영어 ASR 모델 | Medium Streaming(802ms) vs Small(527ms) / Tiny Streaming(237ms) | 지연·WER 맞교환 |
| A3 | 한국어 ASR 모델 | tiny-ko vs sherpa zipformer | 2주차까지 현장 소음 CER·지연 |
| A4 | 쉼 길이·발화 최대 길이 | 후보 300~700ms(SL), 0.3~0.8s(P:eval-simuleval), 실험 200/400/600/800ms(P:noise-silero-vad). 최대 길이 기본 15s | ⚠️ Moonshine 옵션에 무음 대기(min_silence/hangover) 파라미터가 직접 없음 |
| A5 | `vad_threshold` | 0.5 → 0.6~0.7 | 현장 오검출률 |
| A6 | `max_tokens_per_second` | 13.0 vs 정상 발화 분포 | 잘림·반복 비교 |
| A7 | 최소 길이·에너지 | 0.3~0.5s, RMS | 현장 녹음 |
| A8 | 잠정 결과 송신 | 잠정 송신 후 덮어쓰기 vs 확정 후 전송(ADR1) | 한국어 비스트리밍이라 해당 없음 |
| A9 | Gemma E2B 오디오 입력 대안 | PC §5 fallback | LiteRT-LM Pi 오디오 경로 ❓, 명세는 Moonshine 고정 |
| A10 | 비상업 라이선스 표기 | — | 멘토 확인 |

### 어긋남
- 파라미터 수 26M / 27M / 27.1M
- 한국어 정확도 6.46% "WER" vs FLEURS CER 8.9
- HF 경로 `UsefulSensors/moonshine-tiny-ko` vs `moonshine-ai/moonshine-tiny-ko`
- 모델 이름: GT는 `base-ko`(arch TINY), PC는 "tiny-ko"
- ASR 지연 시작점: "발화 종료(PTT 해제)"(PC) / "VAD 종료 판정"(AM) / "마지막 음성 샘플"(SL)
- **PTT 전제와 발언권 설계 충돌 ⚠️**: GT §7, PC §3B("gpiozero 버튼으로 PTT"), SL §2("버튼으로 발화 종료")는 누르는 동안 말하기(PTT) 전제. ADR1·F-08에서는 버튼이 발언의 끝만 표시 → 발언 중간 발화 경계는 VAD로만
- Pi 실측 유무: P:asr-moonshine-v2-streaming "Pi 실측 없음" vs AM §3 저장소 Pi 5 열 인용
- P:llm-gemma4 적용점 "ASR(Whisper 계열)과 상주" vs 채택은 Moonshine

### 빈 곳
- 한국어 Tiny Pi 5 지연·RTF·메모리 / 0.0.65 스트리밍·이벤트 API 유무 / 비스트리밍 한국어에서 발화 도중 이벤트가 나오는지(10초 타이머 리셋 신호용) / `LineCompleted`에서 오디오 길이·RMS·log-prob 접근 / `speech_end` 얻는 법 / `MicTranscriber` 장치 선택 ❓ / 단말 언어와 실제 말한 언어가 다를 때 / hotword / ASR 목표 수치 / 한국어 정규화 규칙(`eval/normalize_ko.py` 제안만)

### 학습
샘플레이트·PCM·dtype DA §1~2 / 리샘플 DA §4 / 콜백+큐 DA §6~7 / 실수 DA §8 / VAD 대기=지연 SL §2, P:noise-silero-vad / Moonshine 구조 P:asr-moonshine / 한국어 tiny P:asr-flavors-of-moonshine / 스트리밍 인코더 P:asr-moonshine-v2-streaming / Whisper 기준선 P:asr-whisper / CER·WER 정규화 P:eval-wer-cer-normalization / 원본 STT WT L227~261

---

## F-02 MT

### 사실·수치
- 모델 파일 `gemma-4-E2B-it.litertlm` 2583MB(범용 CPU 빌드), HF `litert-community/gemma-4-E2B-it-litert-lm`(Apache-2.0, lastModified 2026-08-31). GPU·web·NPU 변형 안 씀
- 양자화: 2/4/8bit 혼합 QAT 단일 빌드 → 추가 양자화 여지 거의 없음. Table 3: int2/int4 혼합 per-channel + int8 activation, 가중치 0.8GB(int8 KV 포함 0.85GB). 텍스트만 쓰면 가중치 "as low as 0.8 GB", 임베딩 1.12GB 메모리 매핑
- 공개 벤치 [조사]

| 출처 | 기기 | Prefill tok/s | Decode tok/s | TTFT | 메모리 |
|---|---|---|---|---|---|
| HF 모델 카드 | Pi 5 16GB | 133 | 7.6 | 7.8s | 1546MB |
| LiteRT-LM Gemma 4 페이지 | Pi 5 16GB | 133 | 8 | 7.8s | 1546MB |
| Google Developers Blog 2026-08-11 | Pi 5 **8GB** | 99 | 9 | — | 1432MB |
| 같은 블로그 llama.cpp Q4_0 | Pi 5 8GB | 24 | 4 | — | 4406MB |
| 3rd party Python API 0.10.1 (#2001) | Jetson Orin NX | — | ~3 | 짧은 명령 >5s | — |

  - HF 조건: 1024 prefill / 256 decode, context 2048, XNNPACK 4 threads, 캐시 준비 후, `ru_maxrss`. 블로그 조건 ❓
  - 성능 버그(open): `--max-num-tokens`를 늘리면 decode가 느려짐(#2568)
- 아키텍처: 2.3B effective / 5.1B, 35층, sliding window 512, context 128K, KV 공유 20/35, local:global 4:1
- 다국어 35+ 기본, 140+ 사전학습. 한국어 명시 여부 ❓. **한↔영 텍스트 MT 벤치 공개 없음** ❓
- 샘플링 권장 temperature 1.0, top_p 0.95, top_k 64. `<|think|>`로 thinking, **E2B는 꺼 두면 빈 태그도 안 나옴**
- MTP(76M drafter): 모바일 CPU 최대 1.5배, CPU에서는 E4B에만 권장, Pi 효과 ❓. 2026-05-05 이전 모델은 재다운로드 필요
- 플랫폼: Pi 4/CM4 illegal instruction(#1847), Pi 5 GPU가 CPU보다 느림(#2001), Linux aarch64 C++ 바이너리 릴리스 없음
- 원본 MT: 프론트가 비스트리밍 호출, system prompt JSX 하드코딩 "You are a high-performance translator... valid JSON object {"translation": ...}"(TranslatorApp.jsx L222~226), 프록시 `timeout=300`
- 지연 계산 [계산]: LL §6(프롬프트 145, 출력 30) prefill ≈1.1s + decode ≈3.9s + JSON 래핑 ≈1.0s → **MT ≈ 6s**, 스트리밍 첫 토큰 ≈1.2s, 첫 절(8토큰) ≈2.2s / OD §7(프롬프트 80, 출력 20) TTFT 0.6~0.8s + decode 2.2~2.5s = 2.8~3.3s. 서두 "Here is the translation:" 5토큰만으로 약 0.6s 손해

### 구현 정보
- (a) `litert-lm serve`: `--host`, `--port 9379`, `/v1/models`, `/v1/chat/completions`, `"stream": true`면 SSE. body로 temperature/top_p/top_k/seed. **0.13.1 serve에 `--max-num-tokens` 없음**. 모델 id `gemma4-e2b`, 위치 `~/.litert-lm/models/`(`LITERT_LM_DIR`). SSE 청크=토큰 보장 없음, `format_delta` 구조 ❓
- (b) Python API `litert-lm-api`: `litert_lm.Engine(path, backend=litert_lm.Backend.CPU())` → `engine.create_conversation(messages=[litert_lm.Message.system(...)])` → `conv.send_message_async(text)`, 청크 `chunk["content"]` 중 `type=="text"`의 `text`. Engine 필드 `model_path`, `backend`, `max_num_tokens`, `cache_dir`, `vision_backend`, `audio_backend`, `enable_speculative_decoding`. SamplerConfig `top_k`, `top_p`, `temperature`, `seed`. **CPU 스레드 수 지정 없음** ❓
- CLI 옵션: `--max-num-tokens`, `--cache {disk,memory,no}`, `--enable-speculative-decoding {auto,true,false}`, `--no-template`, `--prefill-tokens` / `--decode-tokens`
- 권고: 1~2주차 serve로 재현, 3주차 이후 Python API 검토
- 원본에서 고칠 것: `stream: true`, JSON 래핑 제거("번역문만 출력"), 프롬프트 백엔드 템플릿, 프록시 제거, 같은 언어면 MT 건너뛰고 TTS, 부팅 때 한 번 로드 상주
- 프롬프트 출발점: TranslateGemma Figure 3 템플릿(약 70토큰, "Produce only the {target_lang} translation...") / 축약형 "Translate Korean to English. Output only the translation."
- conversation: 발화마다 새로 또는 짧게(OD §3) vs system prompt KV 재사용 맞교환, API ❓
- 프로세스: asyncio 메인 + MT 워커 프로세스(모델 상주), `multiprocessing.Queue`로 조각 전달, 취소용 `multiprocessing.Event`를 토큰마다 확인, 워커 1개, 한 번에 1건 (SL §4.3~4.4, PB §6)
- 후처리: 앞 군더더기 제거, 출력 길이 비율 1.2 초과 시 과생성 표시 (P:eval-laal)
- 튜닝: `max_num_tokens` 512~1024, LLM 스레드 {2,3,4} × ASR·TTS 동시 실행, `taskset`
- 평가: 주 COMET `wmt22-comet-da`(`comet-score -s -t -r`), 보조 chrF(signature 기록), BLEU 비권장, paired bootstrap p<0.05만 "개선", 사람 평가 1~4점 + 누락/추가/고유명사/문법, 방향별 보고, 프롬프트 ID 버전 관리. T-MT-01 현장 문장 50개
- 대안: llama.cpp + `ggml-org/gemma-4-E2B-it-GGUF`(BF16/Q8_0/Q4_0) + `llama-server`. Hailo-10H 부적합

### 미정
| # | 질문 | 선택지 | 실측·의존 |
|---|---|---|---|
| M1 | 런타임 인터페이스 | serve+SSE vs 워커 안 Python API | TTFT 비교 |
| M2 | litert-lm 버전 | 0.13.1 vs 0.18.0 | 실측 이득 있을 때만 업그레이드 |
| M3 | 프롬프트 | TranslateGemma 원형 vs 축약형 | 50/150/300토큰 TTFT·품질 |
| M4 | temperature | 0 vs 1.0 | 30문장 |
| M5 | MTP | 켬/끔 | CPU+E2B 비권장 |
| M6 | `max_num_tokens` | 512/1024/2048 | decode 속도 |
| M7 | conversation 재사용 | 새로 vs 재사용 | — |
| M8 | 스레드·affinity | {2,3,4} | xrun 동시 측정 |
| M9 | MT 위치 | ⚠️ F-04·WT §0으로 받는 쪽이 하는 것으로 사실상 정해짐 | — |
| M10 | 입력 청크 길이 | 방향별 비대칭 가설, 무제한/15어절/8어절 | P:mt-stacl-wait-k |
| M11 | llama.cpp fallback | 멘토 승인 | — |
| M12 | MT 품질 목표 | "측정 후 확정" | — |

### 어긋남
- decode 7.6 / 8 / 9(블로그 8GB). AR "decode 8~9, peak 1.4~1.5GB". SS "약 1.4GB"는 블로그 8GB(1432MB)와 일치
- LL §5 "Pi 5 8GB 공개 없음" vs OD §1 블로그 인용
- llama.cpp: LL §8 "Pi 5 tok/s ❓" vs OD §1 decode 4, 4406MB → PC §5가 1순위로 둔 대안이 공개값상 decode 절반·메모리 약 3배
- MTP 켜는 법·기대치 문서마다 다름 (0.13.1에 플래그 있음 vs "페이지에 없음", "MTP 켜고" vs "CPU E2B 비권장")
- 지연 추정 가정이 문서마다 다름(145/30, 80/20, 6토큰, 프롬프트 200 ≈ 1.5s)
- CoVoST 33.47 vs 35.4

### 빈 곳
한↔영 E2B 품질 기준값·자체 평가셋 / SSE 필드, KV 프리픽스 캐시 API, 스레드 수, GIL 해제 ❓ / MT 실패 처리(워커 사망, 빈 출력, 이상 출력, 시간 제한) / 최종 프롬프트 문자열, 언어 코드 규약(`ko` vs `ko_KR`) / 앞뒤 발화 문맥 / 번역문 스트리밍 화면 표시 여부 / 모델 콜드스타트 시간

### 학습
Prefill·decode·대역폭 OD §2 / KV cache OD §3 / 양자화 OD §4, P:llm-awq, P:llm-gptq / XNNPACK·스레드 OD §5 / 스로틀링 OD §6 / 지연 손계산 OD §7, LL §6 / LiteRT-LM LL §1~4 / E·PLE·MatFormer LL §7, P:llm-gemma3n-ple, P:llm-matformer / MTP P:llm-speculative-decoding / 번역 프롬프트 P:mt-translategemma, P:mt-vilar2023 / wait-k P:mt-stacl-wait-k / 평가 P:eval-* / 원본 MT WT L118~181, GT §4 / 워커 SL §4

---

## F-03 스트리밍 TTS

### 사실·수치
- **Kokoro는 한국어 미지원.** VOICES.md: 미·영 영어, 일, 중, 스페인, 프랑스, 힌디, 이탈리아, 브라질 포르투갈. Kokoro-82M Apache-2.0 v1.0, G2P misaki + 일부 espeak-ng(GPL) 폴백, 출력 24kHz
- moonshine-voice TTS(https://github.com/moonshine-ai/moonshine/blob/main/docs/using/text-to-speech.md): `TextToSpeech`, `list_tts_languages()`에 `ko-kr`. 엔진 Kokoro, Piper VITS, ZipVoice(느림). **한국어 음성은 `ko_KR-melotts-medium` 1종**(MeloTTS 합성 데이터로 학습한 Piper VITS, 22.05kHz, int8 `.ort`), **가중치 라이선스 ❓**. 자체 MIT G2P(`ipa-dict` + `KoreanRuleG2p`, `korean-numbers.cpp`). 명료도 CER ko 25.0% vs 기준 18.6%, en 12.6% vs 9.8%
- 번들 Kokoro(int8, 83MB) Pi **4** 4스레드에서 7토큰 문장 4.0배, 130토큰 2.1배 빨라짐, WER 2.2%, 피크 메모리 506MB
- **Pi 5 RTF·첫 청크 지연은 모든 엔진 ❓**
- 원본 TTS: `TextToSpeech(moon_lang[, voice])`, `ko-kr` 기본 voice, `synthesize(text)` 문장 전체 WAV(비스트리밍), float×32767 → `'<i2'`, `_tts_lock` 직렬, 프론트가 180자 단위로 잘라 요청
- 한국어 대안: Supertonic 3(약 99M, 31개 언어, 24kHz, 10화자, sherpa int8 약 129MB, 스트리밍 ❓, OpenRAIL-M) / Supertonic 2(66M) / MeloTTS-Korean(PyTorch 무거움, 제외) / Piper `ko_KR-kss-medium`(약 63MB, GPL-3.0 엔진 + CC BY-NC-SA 데이터) / sherpa `vits-mimic3-ko_KO-kss_low`(비상업 추정 ❓). 영어용 kokoro-onnx 0.6.1(`create_stream`), sherpa `kokoro-int8-multi-lang-v1_1`
- 청크 경고(P:tts-speakstream): 기존 TTS를 잘게 쪼개면 WER 3.28 → 68.18. 스트리밍 보코더 40ms vs 비스트리밍 180ms

### 구현 정보
- 스트리밍 API(main): `tts = TextToSpeech().language("ko-kr"); tts.load()` → `with tts.say_stream() as speech:` 안에서 `tts.push_text(token)` 반복 → `tts.end_input()` → `speech.wait()`. 기타 `flush()`, `cancel_stream()`(끼어들기용), `stream()`, `synthesize()`. 첫 청크는 짧게, Piper sample-exact, Kokoro 크로스페이드. `say()` 연속 호출 시 장치 유지(0.1.5)
- TTS 조각 분할기(OD §8): `sentence_chunks(token_iter, min_chars=12, max_chars=80)`, 경계 정규식 `([.!?。！？]|[,;:]\s)`, 없으면 공백 강제 분할. 한국어 "~요", "~다" 튜닝 필요
- 재생: `sd.OutputStream` 하나를 계속 열어 둠. 22.05k/24k → 48k는 PipeWire 자동 변환, `soxr`(`ResampleStream`), `resample_poly`
- 장치: ALSA `plughw:CARD=Device`처럼 카드 이름. `~/.asoundrc` 또는 `/etc/asound.conf`의 `defaults.pcm.card`/`defaults.ctl.card`. PipeWire면 user service, systemd에서 `XDG_RUNTIME_DIR`
- TTS 워커 프로세스, PCM은 int16 또는 `shared_memory`(24kHz float32 1초 = 96KB)
- 사전 다운로드: `TextToSpeech('ko-kr')`, `TextToSpeech('en-us')`

### 미정
| # | 질문 | 선택지 | 실측 |
|---|---|---|---|
| T1 | 한국어 TTS 엔진 | ① moonshine `ko-kr` ② Supertonic 3 ③ Piper kss | RTF·첫 청크(5/20/50자), 숫자·단위·현장 용어 청취 |
| T2 | 영어 TTS | Kokoro(`kokoro_af_heart` 등) > Piper `en_US` > kokoro-onnx | voice |
| T3 | 조각 크기 | `min_chars`, `max_chars`, 쉼표, 한국어 경계 | — |
| T4 | 재생 주체 | moonshine `say_stream` 직접 재생 vs PCM을 받아 우리가 재생 | ⚠️ F-06 큐·폐기 구현이 여기에 달림 |
| T5 | 오디오 스택 | ALSA 직결(Lite) vs PipeWire | — |
| T6 | 출력 장치 | 단일 이어폰 vs 골전도, 소음 속 음량 ❓ | — |

### 어긋남
- 한국어 TTS 엔진: GT "Kokoro/Piper 확정 불가 ❓"(0.0.65) vs TO `ko_KR-melotts-medium`(main)
- API: 생성자 `TextToSpeech('ko-kr')` vs 빌더 `.language().load()` (버전 차이 추정)
- 메모리: TO Kokoro 약 0.5GB vs OD "측정 필요"
- 오디오 스택: AF "Pi OS **Lite** + ALSA 직결" vs DA·AR·PC·원본 볼륨 코드 PipeWire 전제. **명세 Chromium 키오스크와 Lite(데스크톱 없음)의 관계를 정리한 문서 없음 ⚠️**. GT "헤드리스 수신기에는 Chromium 불필요"이지만 명세상 모든 단말이 화면 표시
- 단말당 TTS 개수: WT "2개(한·영)" vs ⚠️ 출력은 항상 자기 언어라 1개면 충분

### 빈 곳
Pi 5 모든 엔진 RTF·첫 청크·메모리 / moonshine 한국어 가중치 라이선스 / 0.0.65에 say_stream·push_text·cancel_stream 유무 / 출력 채널(mono를 한쪽 귀) 규정, 음량 기준·조절, 소음 속 가청성 / TTS 실패 시 동작 / MT 오류·취소와 TTS 관계

### 학습
DA §1, §4, §5, §6~7 / OD §8 / P:tts-styletts2, P:tts-speakstream / WT L183~225 / TO 전체

---

## F-06 TTS 순차 재생 큐

- 명세: "적체되면 오래된 항목부터 폐기". T-TTS-02 10개 수신 → 순서대로, 상한 초과 시 가장 오래된 것 폐기
- 이유: "5초 전 말을 지금 듣는 것은 쓸모가 없다" (DA §7)
- 이미 정한 것: 폐기한 발화도 화면 앱에는 원문 표시 / 끼어들기 회수 때만 회수된 단말의 재생 대기 발화를 버림 / 본인 반납·시간 초과·단순 회수는 끝까지 재생
- 구현: `DropOldestQueue` = `deque(maxlen)` + `threading.Condition` + `dropped` 카운터(DA §7), asyncio 버전 `deque` + `asyncio.Event`(PB §7), 시간 기준 대안 "남은 재생 시간 합계 4초 초과 시 폐기"(DA §7), 취소 `multiprocessing.Event`(SL §4.4), `cancel_stream()`. 원본은 전역 Lock 직렬 → 큐와 워커로 재설계. MQTT Message Expiry·timestamp로 오래된 발화 버리는 안(MQ). 담당 이정범
- 미정: Q1 한도 개수 vs 시간과 값 / Q2 큐에 무엇을(MT 전 발화 텍스트 / 번역 조각 / PCM, ⚠️ TTS 뒤에서 버리면 MT 낭비) / Q3 재생 중 항목도 끊는가 / Q4 정렬 키(발언·발화 번호) / Q5 폐기 시 화면 알림·로그 / Q6 MQTT 만료와 관계
- 용어 충돌: GL "대기열" = 발언권 요청 목록, "큐"는 쓰지 않는 말 vs 명세 "TTS 순차 재생 큐", SC "재생 대기열"
- 빈 곳: 적체 조건 정량화(발화 도착률 vs MT+TTS 처리율)

---

## F-13 고유명사 용어집

- 멘토: "프롬프트 주입 생각. 정확도가 높으면 방식 무관" → 1안 주입, 2안 번역 후 치환
- 근거: Dinu 2019 constrained decoding P99 0.19s → 0.68s, append 90.7/92.9, replace 93.4/94.5(baseline 76.9/76.3) / Moslem 2023 용어 사용률 0.67→0.94 등, 최대 5개 vs 10개 차이 작음, 모순 용어 시 품질 하락 / WMT23 대부분 60~70% / TranslateGemma 일→영 회귀 원인이 고유명사 / DiPMT +9.4 BLEU(175B)
- 비용 [계산]: 용어 1개(약 10토큰)마다 TTFT 약 75ms
- T-MT-02 용어 20개, 일치율 ≥95%(팀 목표). 원본 gemma-translator에 용어집 없음
- 구현(RM 시사점): 원문 1~5-gram 매칭 용어만, 긴 것 우선, 최대 5개, **전체 주입 금지**. 한국어는 조사 고려 접두 매칭 또는 Kiwi 형태소. 용어당 번역 1개 고정, 등록 시 중복·모순 검증
- 형식 후보: (A) 블록 `Terms: 홍길동 = Hong Gil-dong` (B) 자연어 `In this context, the word X means A` (C) 인라인 `홍길동[Hong Gil-dong]`. 삽입 위치 지시문 뒤 vs 원문 앞
- 인터페이스: `translate(text, src, tgt, glossary)`
- 지표: Term Success Rate(fuzzy 90%, `rapidfuzz`), 세션 Term Consistency, chrF, COMET, TTFT, 길이 비율. 한국어 목표어는 조사 제거 또는 부분 fuzzy
- 실험: 없음 / 실제 용어집 / 무작위 구절 3모드, baseline이 틀리는 부분집합, 같은 고유명사 5회 이상 스크립트. ASR 용어 인식률 따로
- 미정: 형식 A/B/C, 위치, 용어 수(1/3/5), 매칭(접두 vs Kiwi), 주입 vs 치환(ADR 후보), 2.3B가 힌트를 따르는지(1주차 smoke 30문장), ⚠️ 95% 타당성(문헌 60~97%)
- 어긋남: 형식 라벨 문서마다 다름, ⚠️ Moslem completion형 vs Gemma IT chat template 결합 미정
- 빈 곳(산출물 "용어집 모듈"): 데이터 모델(원어, 대상어, 언어쌍, 방향), 저장소, 편집 UI·권한, 단말 간 배포·동기화, 세션별 여부, 초기 목록, 양방향 엔트리, 영→한 조사, 치환 설계, 고유명사 TTS 발음·ASR 오인식, hotword ❓
- 학습: RM 시사점, P:mt-moslem2023, P:mt-dinu2019, P:mt-wmt23, P:mt-dipmt, P:mt-translategemma, OD §2

---

## N-02 지연

- 멘토: "번역 지연 1~2초. 목표 시간을 먼저 맞추고 품질을 개선"
- 결론: 문장 전체 1~2초 번역은 불가능, 첫 토큰·첫 음성 1~2초는 조건부 가능(LL §6). 재정의안 "E2E 첫 음성 2초 이내" 협의 중, R-02 "확정에 가까움"
- 구간 예산(SL §2): ① VAD 무음 대기 300~700ms ② ASR ❓ ③ MQTT 수~수십 ms ❓ ④ MT TTFT ≈0.6~0.8s ⑤ 첫 조각 decode 6토큰 ≈0.7s ⑥ TTS 첫 조각 ❓ ⑦ 재생 버퍼 수십 ms → 합계 ≈ 2초 + ASR + TTS
- VAD 연산 자체는 무시(Silero 30ms 청크 1ms 미만). 재생 버퍼 지연 ≈ `buffer_frames / sample_rate`, PipeWire quantum 1024@48kHz ≈ 21ms
- 지표: PC §4.1 TTFT, decode tok/s(=(n−1)/(last−first)), prefill, ASR 지연, 네트워크 지연, E2E 첫 음성, E2E 완료 / SL §1 E2E first-audio(주, 발화 종료 기준), E2E full
- 계측: `time.monotonic_ns()`/`perf_counter_ns()`, JSON 한 줄 로그 `{utt_id, stage, mono_ns, wall_ns, device}`, MQTT payload에 `t`, p50/p90/max, 녹음 재생 입력
- 시계(SL §3.2): A 한 장치 루프백(1순위) / B 구간별 + 네트워크 RTT/2 / C chrony 로컬 NTP(진행자 `local stratum 10`, `allow 192.168.50.0/24`, 나머지 `server 192.168.50.1 iburst`, `makestep 1 -1`, `chronyc tracking` 오프셋 기록)
- 벤치(PC §4.2): `litert-lm benchmark gemma4-e2b --backend cpu --prefill-tokens 1024 --decode-tokens 256`(공식 재현), `--prefill-tokens 150 --decode-tokens 40`(실사용). 첫 실행 버리고 5회 중앙값, 온도·`get_throttled` 기록
- 레버: VAD 대기 단축, ASR 스트리밍, 프롬프트 단축, 번역문만 출력(필수), 쉼표 단위 TTS 조각, 스레드·affinity
- 미정: 지표 시작·끝점, 목표값(P50/P95), 측정 방식 A/B/C, SimulEval 사용(2주차), 멘토 재정의
- 어긋남: **주 KPI 정의 4종** — 발화 종료 → 이어폰 첫 음성(PC, SL, TP) / 발화 종료 → 번역 첫 토큰 **화면 표시**(P50 ≤1.0s, P95 ≤2.0s, 완료 P50 ≤2.0s)(P:eval-simuleval) / 발화 종료 → 번역 완료(P:eval-laal) / ASR 확정 → TTS 첫 소리(TO §4). VAD 대기 범위 300~700 / 0.3~0.8 / 200~800. CPU 경합 서술 엇갈림(수신 단말은 ASR 안 함 vs A 발화 중 ASR+번역+TTS 겹침 vs 역할별 로딩 vs 부팅 때 전부 로드 vs 발화 중 MT 휴지)
- 빈 곳: 팀 실측 0건, ASR·TTS 구간, 품질 희생 기준, 30분 스로틀링 영향, 배터리 성능, ⚠️ 루프백 측정은 F-05 때문에 별도 테스트 모드 필요(정의 없음)
- 학습: SL 전체, OD §2·§7·§8, DA §3, P:eval-simuleval-average-lagging, P:eval-laal, P:mt-stacl-wait-k, P:asr-moonshine-v2-streaming, PC §4

---

## N-04 소음 강건성

- 멘토: "현장의 가장 큰 문제는 소음. 잡음 → 할루시네이션. 지향성 마이크로 입 소리만"
- 근거: Moonshine 한국어 SNR 20dB까지 / Whisper SNR 10dB 미만에서 앞섬 / Barański(ICASSP 2025) 비음성 입력 40.3% 환각(9.1% 반복 루프), 9dB SNR 비음성 덧붙이면 1초 0.3~0.4%, 30초 44.5~46.1% / 대책별 환각: 없음 21.3%, WebRTC VAD 12.5%, **Silero VAD 0.2%**, 반복 제거+BoH 0%, Silero+반복 제거+BoH 0%(WER 6.5%) / Careless Whisper 환각 약 1.4%, 그중 38% 해로움, 긴 쉼이 환각 유발 가설
- 마이크(AF §5): 카디오이드는 옴니보다 주변 소음 약 2/3 감소, 바람·파열음·근접효과 민감 → **퍼 윈드스크린 필수**, 핀마이크 PiP 바이어스·TRRS/TRS를 USB 사운드카드와 맞출 것 ❓
- 잡음 억제·VAD 후보: RNNoise v0.2(48kHz, 480샘플 10ms 프레임, 87,503 가중치, 약 40 MFLOPS, Pi 3 코어 14%, VAD 확률, BSD-3) / DeepFilterNet2(2.31M, PESQ 3.08, Pi 4 RTF 0.42, DFN3 0.19, LADSPA, MIT/Apache) / speexdsp(denoise+AGC+VAD, 최경량) / WebRTC VAD 2.0.10(10/20/30ms, 0~3, MIT) / Silero VAD(약 2MB, 8/16kHz, `silero-vad[onnx-cpu]`, MIT·CC BY-NC 표기 혼재)
- 4중 방어(AF §4): VAD 게이트 / 최소 에너지·길이 / 토큰률 상한 / 반복 제거 + 블랙리스트. 하드웨어 대책 우선, 억제는 RNNoise·speexdsp부터, 캡처 게인 피크 ≤ -6dBFS(`alsamixer`)
- 테스트: T-ASR-03 할루시네이션 0회, 지표 0회/5분
- 실험: SNR 20/10/5/0dB × (없음/RNNoise/DFN) → CER, 환각률, 지연, CPU% / 현장 녹음 10~20개 억제 켬·끔 / 블랙리스트 v0 무음·바람·기계음 각 5분 / 환각 KPI 2종(비음성 입력 출력 발생률, 지어낸 구절 비율)
- 미정: 억제 채택·종류(ADR 후보), 억제를 VAD 앞/뒤, 캡처 48k vs 16k, 마이크·USB 사운드카드 모델, VAD threshold·에너지 임계·블랙리스트 운영, **강건성 합격 기준**
- 어긋남: 캡처 48kHz(AF, RNNoise 필요) vs "처음부터 16kHz"(DA) / 블록 32ms vs 20~30ms vs WebRTC 10/20/30만 / 별도 Silero vs Moonshine 내장 VAD에 분절 위임 ⚠️ / Silero 라이선스 표기 혼재
- 빈 곳: 정량 합격 기준(SNR 몇 dB에서 CER 몇 %), 현장 소음 데이터 출처·녹음 계획, 마이크 구매 사양, Pi 5 RNNoise·DFN 처리 시간, 풍절음 정량 근거
- 학습: AF §2~5, RS 순서 2~8, DA §4

---

## (F-08 연계) 무음 10초 시간 초과

- 멘토 "마이크에 입력 없이 10초" → VAD 기준. ADR3: 발언 단말 자기 VAD로 판정해 사유 "시간 초과"로 반납. 진행자 발언 적용은 멘토 확인(FC Q2). 담당 ③④
- 구현(AF §6): `IdleWatchdog` 스레드 0.2초마다, `time.monotonic()`, `IDLE_TIMEOUT=10.0`, `ENERGY_DBFS_MIN=-45.0`(출발점). 리셋 신호 `on_line_started`/`on_line_text_changed`, 보조로 RMS + WebRTC VAD. **에너지만 쓰면 공사장 소음 때문에 타이머가 영원히 리셋됨.** 발화 중(`LineStarted`~`LineCompleted`)에는 타이머 멈춤 또는 계속 리셋. 시간 초과 시 `transcriber.stop()` → 마지막 라인 확정 → 원문 발행 → 종료 이벤트. asyncio 대안 `loop.call_later` + `TimerHandle.cancel()`
- 미정: 리셋 기준(VAD만 vs VAD+에너지), 타이머 시작 시점(승인 즉시?), 마지막 발화 발행과 반납 메시지 순서
- 어긋남: AF "MQTT `talk/end` 발행" vs FC·SC `floor_release`(사유 시간 초과) / 토픽 이름 GT `floor/request|grant|revoke`, PC `source_text`, SC `utterance` / AF "타임아웃"(GL은 "시간 초과")
- 빈 곳: 비스트리밍 한국어에서 발화 도중 이벤트가 나오는지

---

## N-08 이식·버전 고정

- 멘토: "이식 여부에서 가장 많이 막힌다. 버전이 조금만 달라도 안 된다. 호환성 체크가 가장 힘들다" → W1 버전 고정표·이미지 스냅샷
- 함정 6가지(PC §0, GT §8): ① `setup.sh` `--require-hashes`인데 hash 없음 [팀확인 pip 26.0.1] ② `numpy==2.5.1`은 Python ≥3.12(README "3.10+" 틀림), Bookworm 3.11.2 ✗, Trixie 3.13.5 ✓ ③ Pi 4/CM4 LiteRT-LM 실패 ④ 한국어 STT/TTS를 첫 요청 때 다운로드 ⑤ `ping 8.8.8.8` 최대 15초 대기 ⑥ GPU가 CPU보다 느림
- 버전 표(PC §1, GT §5): litert-lm / litert-lm-api 0.13.1(2026-06-03), 최신 0.18.0(2026-10-06), api wheel `manylinux_2_27_aarch64`, `liblitert-lm.so` 약 122MB / litert-lm-builder 0.13.0 / moonshine-voice 0.0.65(최신 0.1.5, `manylinux_2_31`/`2_34_aarch64`) / numpy 2.5.1 / huggingface_hub 1.21.0 / sounddevice 0.5.5 / soundfile 0.14.0 / protobuf 7.35.1 / react 18.3.1, vite 5.4.21, @vitejs/plugin-react 4.7.0 / Node.js 18+(20 LTS 권장) / glibc Bookworm 2.36, Trixie 2.41 / 모델 `gemma-4-E2B-it.litertlm` 2583MB / 기본 매핑 ko STT tiny-ko, en STT medium-streaming-en, TTS `ko-kr`/`en-us` 기본 voice / Bazel 7.6.1(C++ 빌드 시만)
- `requirements.txt` 42개 패키지 모두 `==`, hash 없음. apt: `python3-venv python3-pip ffmpeg libasound2-dev pulseaudio-utils alsa-utils` (+`nodejs npm`), `libportaudio2`. 디스크: HF 캐시 약 2.6GB + import 사본 약 2.6GB, 여유 6GB 이상 요구
- 업스트림: HEAD `47f9b3b`(2026-08-14), 커밋 11개, 코드 변경은 Init 1회, 유지보수 없음, 기여에 CLA → fork 후 독자 개발
- 구현(PC §2~3, §5): fork 후 업스트림 HEAD를 `upstream-base` 태그 / `pip-compile --generate-hashes`(권장) 또는 임시로 `--require-hashes` 제거 / Python 3.12 미만이면 `uv python install 3.12` / `litert-lm import --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm gemma4-e2b` / `litert-lm run gemma4-e2b --backend cpu --prompt ...` / STT·TTS 사전 다운로드 후 네트워크 끄고 재검증 / `provision.sh`로 2번 Pi에서 재현 / 골든 이미지(`rpi-clone` 또는 `dd`) / 오프라인 wheel 미러 `pip download -d wheels/`, `pip install --no-deps` / HF revision 기록 / 능동 쿨러, `get_throttled` `0x0`, `arm_freq` 변경 금지 / 키오스크 autostart는 LXDE(rpd-x) 전제, labwc 분기 / systemd, `XDG_RUNTIME_DIR`, `8.8.8.8` 제거, 프리웜에 `ko` 추가 / fallback: 다른 버전 wheel, Bazel 빌드, llama.cpp + GGUF(멘토 승인)
- 미정: OS Trixie vs Bookworm + uv / Desktop vs Lite(오디오 스택·키오스크와 연동) / moonshine-voice 0.0.65 vs 0.1.5, litert-lm 0.13.1 vs 0.18.0 / hash 고정 방식 / 저장장치 SD vs NVMe(PLE 캐시·콜드스타트 가설) / 이미지 복제 도구
- 어긋남: GT "멘토 지침대로 0.13.1 고정"이지만 멘토는 특정 버전을 지정하지 않았음 ⚠️ / 고정 0.0.65 vs 문서 API(0.1.5) / 오디오 스택 PipeWire·PulseAudio vs Lite+ALSA
- 빈 곳: Moonshine 모델 캐시 경로·파일명·크기, 대안 엔진 버전, OS 이미지 파일명·SHA256, 완성된 오프라인 설치 절차, 동일 구성 검증 절차
- 학습: PC 전체, GT §3·§5·§8, LL §1~4, DA §5~6, WT §1, L263~381

---

## O-03 추가 언어

- 원본 지원: ar, en, es, ja, zh, ko
- ASR: 일본어 Small/Tiny Streaming MIT(CER 17.2 / 19.7), 비영어 레거시 비스트리밍은 Community License
- TTS: Kokoro ja, zh, es, fr, hi, it, pt-br(중국어 `kokoro_zf_xiaoxiao`), Supertonic 3 31개 언어. SenseVoice ASR zh, en, ja, ko, yue
- MT: Gemma 4 35+ 기본, 140+ 사전학습
- ⚠️ 단말 언어 1개 고정 → 단말당 ASR 1, TTS 1, MT는 (원문 → 내 언어) 여러 방향. 프롬프트 `{source_lang}` 변수화
- 빈 곳: 언어 코드 규약, 메시지 `language` 값, 용어집 다국어 컬럼, F-10 언어 선택 확장, 언어별 품질·라이선스·메모리

---

## 공통: 용어 위반과 정의 공백

- 쓰지 않는 말 사용: "사회자"(GT §7), "모더레이터"(SL §3.2) → 진행자 / "브라우저"(GT §4) → 화면 앱 / "세그먼트·문장·청크·utterance"(AM, AF, SL) → 발화 / "타임아웃"(AF) → 시간 초과 / "재생 대기열"(SC) → 대기열은 발언권 요청 목록 전용
- 새 용어 필요: 발화보다 작은 **TTS 투입 단위(번역문 조각)**, **TTS 재생 큐**, **LLM 토큰**(GL은 "토큰"을 발언권 뜻으로 쓰지 말라고만 함), **송신 단말 / 수신 단말 / 화자 / 청자**

## 요약: SRS에 바로 걸리는 쟁점

1. 지연 KPI 정의 4종, 멘토 재정의("첫 음성 2초") 합의 없음
2. moonshine-voice 0.0.65(고정)와 문서 API(0.1.5) 불일치 → ASR 이벤트, 스트리밍 TTS, `cancel_stream` 사용이 이 결정에 달림
3. 한국어 TTS 미선정 (Kokoro 불가, Moonshine `ko-kr` 명료도·라이선스 리스크)
4. PTT 전제(여러 문서) vs ADR-0001(쉼으로 분절) 충돌. 쉼 길이와 Moonshine 조절 파라미터 미정
5. llama.cpp fallback은 공개값상 decode 4 tok/s, 메모리 4.4GB → PC의 1순위 대안 재검토 필요
6. 용어집 모듈 데이터·저장·배포 사양, TTS 재생 큐 사양(한도·단위·위치) 문서 없음
7. 팀 실측 0건, 모든 성능 수치는 조사값·계산값
