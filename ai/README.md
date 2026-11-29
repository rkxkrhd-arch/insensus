# ai — 온디바이스 통역 AI 모듈 (ASR · MT · TTS 래퍼)

**백엔드 ↔ 모델 래퍼 계약 v2** (`docs/model-wrapper-v2.md`) 의 "만드는 쪽". 백엔드가 같은 프로세스에서 import 해서 부른다.
마이크·이어폰·화면·버튼·MQTT 는 백엔드 몫이고, 이 폴더는 **말 → 글자 → 다른 나라 말 → 소리(바이트)** 까지만 한다.

| 래퍼 | 모델 | 부르는 법 (계약 v2) |
|---|---|---|
| `Transcriber` (ASR) | Silero VAD → SenseVoice int8 (sherpa-onnx) → 걸러내기 7가지 → Kiwi 띄어쓰기 | `start(lang, on_utterance)` · `feed(pcm)` · `stop()` |
| `Translator` (MT) | Gemma 4 E2B `.litertlm`, LiteRT-LM 0.13.1 (기본) · 또는 미세조정 quickmt 185M, CTranslate2 int8 (`mt.engine: quickmt`, Pi 0.4~0.55초) | `translate(text, src, tgt, glossary) → Iterator[str]` · `count_tokens(…)` · `cancel()` |
| `Synthesizer` (TTS) | Supertonic 3 int8 (sherpa-onnx), 44100Hz | `synthesize(text, lang) → Iterator[bytes]` · `samplerate` · `cancel()` |

셋 다 `load()` · `is_ready` 가 있고, 실패는 `NotReady`(기다림) 와 `WrapperError`(그 발화를 버림) 둘로만 온다.

## 백엔드에서 쓰는 법

```python
from interp import load_config, create_transcriber, create_translator, create_synthesizer, Glossary
from interp.errors import NotReady, WrapperError

config = load_config("pi")                       # 또는 환경변수 INTERP_PROFILE=pi
asr, mt, tts = create_transcriber(config), create_translator(config), create_synthesizer(config)
for w in (asr, mt, tts):                         # 부팅 때 한 번 (Pi 약 10초). 백그라운드 스레드에서 돌려도 된다
    w.load()

# 말하는 단말 — 발언권을 받으면 열고, 마이크 블록을 넣고, 놓으면 닫는다
asr.start("ko", on_utterance)                    # on_utterance(Utterance(text, lang)) — 작업 스레드에서 불림
asr.feed(pcm_block)                              # 16kHz·모노·int16, 20~30ms. 바로 돌아온다
asr.stop()                                       # 하던 문장을 마저 확정해 한 번 더 내고 끝 (블록)

# 듣는 단말 — 받은 글자가 내 말과 다르면 번역, 구로 끊어 소리로
glossary = Glossary.load("glossary/glossary.yaml")
for piece in mt.translate(text, "ko", "en", glossary):   # 조각을 모아 구(쉼표·마침표)로 끊는다 → tools/check_e2e.py 참고
    ...
for pcm in tts.synthesize(clause, "en"):                 # int16·모노·tts.samplerate 조각
    speaker.write(pcm)
mt.cancel(); tts.cancel()                                # 진행자가 끼어들면. 같은 래퍼를 이어서 쓴다
```

- `on_utterance` 는 asyncio 루프 밖 스레드에서 불린다 → `loop.call_soon_threadsafe` 로 넘긴다.
- `mt.count_tokens(text, src, tgt, glossary)` 는 지시문·대화 표식·용어집까지 **실제로 모델에 넣는 전부**를 센다. `mt.max_input_tokens`(128) 를 넘으면 용어를 줄이고, 그래도 넘으면 느리더라도 번역한다.
- 모델 없이 흐름만 붙여 볼 때는 프로필 `mock` (전부 목 엔진, 부르는 법은 같다).

## 폴더
```
ai/
├── config/        default(전부 목) · mock · pi · pc  — 엔진 선택, 모델 경로, 스레드 수, 걸러내기 기준
├── docs/          model-wrapper-v2.md (계약 + 10절 "받는 쪽 답변")
├── glossary/      현장 용어집 (yaml). Glossary.load() 로 읽는다
├── models/        models.yaml + download.py. 모델 파일은 git 에 올리지 않는다
├── src/interp/
│   ├── common/    types(Lang·Utterance·소리 형식) · errors · config · audio · logging · registry
│   ├── asr/       base · sensevoice · filters · spacing · mock · factory
│   ├── mt/        base · gemma · quickmt(미세조정, 용어 치환) · prompt(v2, 토큰 예산) · glossary · mock · factory
│   └── tts/       base · supertonic · clauses(구 나누기) · mock · factory
├── tools/         check_e2e.py — 세 래퍼를 백엔드 순서대로 이어 돌리는 참고 구현
├── tests/         unit(목, 모델 불필요) / integration(실제 모델)
├── (평가·보고서는 팀 저장소 루트 `eval/` 에 둔다. 측정 코드·보고서는 아직 ai_dev/speech_pipeline 에 있음)
└── logs/          실행 로그 (git 밖)
```

## 설치·실행
```bash
cd ai
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/pi.txt          # Pi.  PC 는 requirements/pc.txt, 목만 쓰면 requirements/dev.txt
python models/download.py                   # SenseVoice · VAD · Supertonic (Gemma 는 Pi 에 이미 있음 → config/pi.yaml)
pytest                                      # 목 엔진 단위 테스트 (53개)
INTERP_PROFILE=pi pytest -m integration -s  # 실제 모델
INTERP_PROFILE=pi python tools/check_e2e.py --wav 녹음.wav --lang ko
```

## 실측 (Pi 5, 2026-10-27, ai_dev/speech_pipeline/reports · 팀 저장소 `eval/reports` 로 옮길 예정)
| 항목 | 값 |
|---|---|
| 말 끝 → 확정 문장 | 0.25~0.4초 (VAD 대기 0.5초 별도) |
| 번역 (평균 / p90) | 2.8~3.2초 / 4.0초 — 목표 1~2초 미달 |
| 구 하나 합성 | 1~2초, 앞 무음 0.4초 잘라 냄 |
| 말 끝 → 첫 음성 | 약 6초 |
| 메모리 | 최대 3.3GB / 8GB (ASR 1.0 + 번역 1.2 + TTS 0.2) |
| CPU · 온도 | 처리 중 4코어 100%, 28분 연속 최대 70°C, 스로틀링 없음 |
