> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# LangGraph·DSPy 도입 검토 (S15P31E111-119)

2026-10-28 · 노트북(WSL2 Ubuntu 24.04, x86_64)에서 목 래퍼로 만든 원형 · 기준 develop `f667177`
대상 판: LangGraph 1.2.18 (2026-10-26), DSPy 3.4.1 (2026-10-12). 둘 다 PyPI 최신 안정판이다.

## 1. 결론: 도입 안 함

- **LangGraph는 단말에도, 개발에도 쓰지 않는다.** 파이프라인은 순서가 고정돼 있고, 발언권은 이미 순수 함수 상태 머신이다. 그래프로 바꿔도 얻는 것이 없다. 의존성은 26개 늘어난다. 단계마다 노드를 나누면 첫 소리가 늦어진다.
- **DSPy는 단말에 넣지 않는다.** 235 MB에 새 패키지가 48개다. 기본 프롬프트는 우리 v2의 8.6배라서 Gemma의 128토큰 한도를 넘는다.
- **DSPy를 개발 때 쓰는 것도 지금은 하지 않는다.** 로컬 서버에 붙고, 결과를 DSPy 없이 고정 프롬프트로 꺼낼 수도 있다. 이 두 가지는 원형으로 확인했다. 하지만 예시 넣기는 128토큰에 들어가지 않는다. 지시문 탐색에는 지시문을 써 줄 강한 LM이 따로 필요하다. 아래 세 조건이 모두 갖춰지면 DSPy만 다시 본다.
  1. 사람이 검수한 평가 문장 50개가 나온다. 지금은 검수하지 않은 임시 20문장이다(`eval/data/mt_v0.jsonl:2`, `eval/README.md:8`).
  2. 지시문을 써 줄 LM을 팀과 멘토가 정한다. 외부 API를 쓰면 AI 규칙과 부딪힌다(`ai/AGENTS.md:11`).
  3. 범위를 "예시 없이 지시문만"으로 좁힌다. 나온 프롬프트가 128토큰 안인지 Gemma `count_tokens()`로 확인한다.

## 2. 비교표

| | 단말에서 실행 | 개발 때 (프롬프트 평가) |
|---|---|---|
| **LangGraph** | **안 씀.** 대신할 것이 없다. 단말은 asyncio 루프 하나(`backend/control/node.py:1`)와 순수 함수 상태 머신(`backend/control/floor.py:15`)으로 돈다. 끼어들기 때 멈추는 일은 래퍼의 `cancel()`이 이미 한다. 그래프 오버헤드는 발화당 +1.8~2.8 ms(노트북)로 작다. 하지만 노드를 단계마다 나누면 구 단위로 흘려 보내기가 깨진다(목 지연 기준 첫 소리 0.60초 → 1.16초). | **안 씀.** 평가는 문장마다 번역하고 점수를 매기는 일이다. 그래프가 필요 없다. |
| **DSPy** | **안 씀.** aarch64 설치 235 MB(litellm 113 MB), 새 패키지 48개. 기본 ChatAdapter 프롬프트는 v2의 8.6배다. Gemma는 입력이 128토큰을 넘으면 첫 조각이 1.3초에서 10.5초로 늦어진다(`ai/docs/model-wrapper-v2.md:234`). | **지금은 안 씀(조건부).** 로컬 OpenAI 호환 서버에 붙는다. 우리 프롬프트 모양도 지킨다. 결과는 DSPy 없이 고정 문자열로 꺼낼 수 있다. 막히는 곳은 두 가지다. 예시는 128토큰에 안 들어간다. 지시문 탐색(MIPROv2, GEPA)에는 지시문을 써 줄 LM이 따로 필요하다. |

### 우리 조건에서 본 항목

| 항목 | LangGraph 1.2.18 | DSPy 3.4.1 | 근거 |
|---|---|---|---|
| aarch64 · Python 3.13 휠 | 있음 (38개 모두) | 있음 (66개 모두) | `spike/out/deps.out` (uv, `--python-platform aarch64-manylinux_2_40 --only-binary :all:`) |
| Pi 설치 크기 | 52 MB (zstandard 21 MB) | 235 MB (litellm 113 MB, botocore 29 MB) | `spike/out/deps.out` |
| 단말에 새로 들어갈 패키지 | 26개 (langchain-core, langsmith, pydantic …) | 48개 (litellm, openai, aiohttp, tokenizers …) | 기존 고정판 `backend/requirements.lock.txt`(4개) + `infra/gemma-translator/requirements.lock.txt`(41개)와 비교 |
| 해시 고정판과 충돌 | 없음. 기존 핀을 제약으로 걸어도 풀린다. 제약 없이 풀면 겹치는 7개가 새 판으로 오른다 | 없음. 겹치는 13개가 새 판으로 오른다 (huggingface-hub 1.21→1.33 포함) | `spike/out/deps.out` |
| 망 없이 동작 | 된다. LangSmith 추적은 환경변수를 켤 때만 보낸다 | 된다. 다만 처음 LM을 부를 때 모델 메타데이터를 받으려 한다(대기 5초, 실패하면 내장본 사용). litellm은 import 때 가격표를 받으려 한다(대기 5초) | `unshare -rn` 실행 기록 `spike/out/dspy_mt.out:1` · 출처 6, 10, 11 |
| import 시간 · 메모리 (노트북) | 0.46~0.48초, +59 MB | dspy 0.52~0.54초, +63 MB · litellm 2.0~2.6초, +157 MB | `spike/out/import.out` (비교: paho-mqtt 0.04초, +12.5 MB) |

## 3. 원형 측정

전부 노트북 값이다(PC 참고값). 망을 끊은 상태(`unshare -rn`)에서 돌렸다. 래퍼는 `ai/src`의 목 엔진을 그대로 썼다. 원형과 돌리는 법은 워크트리 `spike/README.md`에 있다.

### 3.1 LangGraph: 목 ASR → 목 MT → 목 TTS (`spike/lg_pipeline.py`)

입력은 무음 1초 하나다. 목 ASR이 문장 하나를 내면, 번역해서 구로 끊고 소리를 만든다.

| 방식 | 발화당 시간 (지연 0 목, 2000회 × 5) | 첫 소리 (목 지연 켬) | 끝 |
|---|---|---|---|
| 직접 부름 (지금 방식, `ai/tools/check_e2e.py:55`) | 3.41 ms | 0.60초 | 1.76초 |
| LangGraph 노드 3개 (asr → mt → tts) | 6.22 ms (+2.81) | **1.16초** | 1.76초 |
| LangGraph 노드 2개 (asr → listen, 소리는 `get_stream_writer`로 흘림) | 5.26 ms (+1.85) | 0.60초 | 1.76초 |

- 목 지연: 번역 조각 하나에 0.05초, TTS 구 하나에 0.3초(`ai/config/mock.yaml`과 같은 값).
- 노드 3개는 MT 노드가 번역을 다 끝내야 TTS가 시작된다. 그래서 첫 소리가 늦다. Pi 실측으로는 번역이 평균 2.8~3.2초 걸린다(`ai/README.md:76`). 이 경우 첫 소리가 더 늦어진다(추정).
- 노드 2개로 흘려 보내기를 지키면, 결국 지금 함수를 노드 하나로 감싼 것과 같다. LangGraph가 하는 일이 없다.
- 지연 목표는 말 끝 → 첫 음성 P50 2.0초이고(D-49, 지시 파일 기준), 지금 실측은 약 6초다(`ai/README.md:78`). 발화당 +2~3 ms는 이 차이에 비하면 작다. 문제는 오버헤드가 아니라 얻는 것이 없다는 점이다.

### 3.2 DSPy: 번역 프롬프트 최적화 흐름 (`spike/dspy_mt.py`)

litert-lm serve처럼 OpenAI 호환 `/v1/chat/completions`를 받는 작은 서버를 띄웠다. 이 서버는 목 번역으로 답한다. 여기에 `dspy.LM("openai/gemma4-e2b", api_base=…)`로 붙였다. 평가 세트는 `eval/data/mt_v0.jsonl` 20문장(train 10, dev 10)이다. 목 번역이라 점수에는 의미가 없다.

**된 것**

- 로컬 서버에 붙는다. DSPy 3.4.1은 `openai/` 모델을 자체 엔진으로 부르고, litellm을 import하지 않았다(`spike/out/dspy/report.json`의 `litellm_imported: false`). 서버로 가는 요청 키는 `model`, `messages`, `max_completion_tokens`, `temperature`다.
- 우리 프롬프트 모양을 지킨다. 직접 짠 어댑터(`PromptV2Adapter`)의 프롬프트는 20문장 모두 `build_prompt()`(`ai/src/interp/mt/prompt.py:20`)와 글자까지 같다.
- 지표는 우리 것을 쓴다. chrF와 형식 위반은 `eval/run_mt_eval.py` 코드를 그대로 썼다. 용어 누락은 `Glossary.missing()`(`ai/src/interp/mt/glossary.py:69`)으로 셌다.
- 최적화가 끝까지 돈다. 번역 모델 호출 수는 아래와 같다.

| 단계 | 번역 호출 | 예시 |
|---|---|---|
| Evaluate (dev 10문장) | 10 | – |
| LabeledFewShot k=2 | 0 | 2개 |
| BootstrapFewShot (예시 2개) | 3 | 2개 |
| MIPROv2, 예시 없이 지시문만 (후보 3개, 시도 4번) | 60 | 0개 |

- MIPROv2의 지시문 제안 LM은 `DummyLM`으로 흉내 냈다. 정해 둔 후보 3개를 돌려준다. 목 번역이라 세 후보 점수가 같았고, 기본 지시문이 뽑혔다.
- **단말에는 DSPy 없이 싣는다.** `program.save()`로 저장한 json을 표준 라이브러리로만 읽어 프롬프트를 다시 만들었다. 결과가 DSPy가 실제로 보낸 프롬프트와 글자까지 같았다(예시 2개 5턴, 지시문만 1턴 둘 다). 지시문만 바꾼 결과는 고정 문자열 하나다(`spike/out/dspy/prompt_mipro_ko-en.txt`). 그대로 `prompt.py`에 옮기고 `PROMPT_VERSION`을 올리면 된다(`ai/AGENTS.md:45`).

**막히는 것**

| 관찰 | 값 | 근거 |
|---|---|---|
| 프롬프트 크기 (o200k 대리 지표, dev 평균) | v2 27 · v2 + 예시 2개 104 (×3.8) · DSPy ChatAdapter 234 (×8.6) · ChatAdapter + 예시 2개 357 (×13.1) · JSONAdapter 231 (×8.5) | `spike/out/dspy_mt.out` |
| Gemma 토큰 예산 | 대화 표식 26 + 지시문 7~19 + 용어 5개 27~55 + 발화 최대 44. 가장 싼 조합이 이미 105/128이다. 긴 발화와 용어 5개가 들어가면 남는 자리가 20토큰 남짓이다. 예시 하나(원문 + 번역 + 대화 표식)도 들어가기 어렵다(추정) | `ai/docs/model-wrapper-v2.md:231-258` |
| 기본 ChatAdapter + 표식을 안 지키는 모델 | 10문장 모두 파싱 실패. 문장마다 2번 부른다(ChatAdapter 실패 → JSONAdapter로 다시) | `spike/out/dspy/report.json` · 출처 7 |
| 예시 방향이 섞인다 | 예시를 넣은 번역 요청 21건 중 11건이 지금 문장과 다른 방향의 예시를 받았다. 방향마다 프로그램을 따로 둬야 한다 | `spike/out/dspy/request_mixed_direction.json` |
| 지시문을 써 줄 LM | MIPROv2는 `prompt_model`이, GEPA는 `reflection_lm`이 지시문을 쓴다. GEPA는 이것이 필수이고 강한 모델을 권한다 | 출처 9, 12 |
| Pi로 돌릴 때 걸릴 시간 | 번역 한 번에 2.8~3.2초다. 50문장으로 평가 한 번에 약 2.3~2.7분 걸린다. 시도 10번이면 25분 남짓이다(계산) | `ai/README.md:76` |
| DSPy 어댑터 API가 바뀌는 중 | 어댑터 호출부에 "3.5에서 바꿈" 표시가 있다. 3.4 릴리스 노트에도 3.5에서 빠질 API(직접 만든 LM의 `forward()`)가 적혀 있다 | `dspy/adapters/base.py:231` (3.4.1) · 출처 8 |

### 3.3 같이 찾은 것: 평가 하네스가 단말 프롬프트를 재지 않는다

- 단말 프롬프트는 v2다(`ai/src/interp/mt/prompt.py:16, 20-29`). 용어는 `Terms: 크레인 -> crane` 한 줄로 넣는다.
- 평가 하네스는 `eval/prompts/mt_v1.txt`를 쓴다. 지시문 둘째 줄이 더 길고(`mt_v1.txt:2`), 용어는 `- 크레인 → crane` 여러 줄로 넣는다(`eval/run_mt_eval.py:66`).
- 마지막 보고서도 mt_v1로 쟀다(`eval/reports/README.md:7`). 그래서 보고서의 chrF와 TTFT는 단말 프롬프트의 값이 아니다.
- WP-38(프롬프트 형식 비교)과 WP-48(용어집 주입 vs 치환)을 하기 전에 이것부터 맞추는 것이 좋다(의견). 하네스가 `interp.mt.prompt.build_prompt()`를 불러 쓰면 된다. 원형의 어댑터가 그렇게 해도 글자까지 같다는 것을 보였다.

## 4. 도입하면 바뀌는 것

| 경우 | 바뀌는 파일 | 담당 |
|---|---|---|
| LangGraph를 단말에 | `backend/requirements.txt`와 해시 고정판(26개 추가, 겹치는 핀 재검토). 오프라인 wheel 묶음과 `infra/version-pin.md` 갱신, 두 단말 같은 판 확인. `node.py`·`floor.py` 구조 변경 | be · infra(손정민) |
| DSPy를 단말에 | `ai/pyproject.toml`과 `ai/requirements/pi.txt`, 단말 고정판(48개 추가). `mt/` 래퍼가 DSPy 프로그램을 부르도록 변경, 계약 v2 3절 재확인 | ai(권준선) · infra |
| DSPy를 개발 때만 (다시 볼 때) | 단말 고정판은 그대로다. 개발용 venv와 그 의존성 파일 하나만 새로 생긴다. 결과는 사람이 `prompt.py`에 옮기고 `PROMPT_VERSION`을 올린 뒤 하네스로 다시 잰다 | ai(권준선·차서영: 데이터·지표) · infra(손정민: 하네스) (`eval/README.md:8`) |
| 지시문 제안 LM으로 외부 API | `ai/AGENTS.md:11` 규칙 변경. 멘토 승인 필요 | ai · 멘토 |

## 5. 확인하지 않은 것

- **Pi 값.** import 시간, 메모리, 그래프 오버헤드는 노트북 값뿐이다. 지시대로 Pi에서는 돌리지 않았다.
- **Gemma 토크나이저로 센 토큰 수.** 프롬프트 크기는 o200k 대리 값이다. 128토큰 판단은 계약 v2에 적힌 Gemma 실측 예산으로 한 추정이다.
- **litert-lm serve가 `max_completion_tokens`, `temperature`를 받는지.** 하네스는 이 둘 없이 부른다(`eval/run_mt_eval.py:72`). 노트북에 모델이 없어 실제 서버에 붙여 보지 않았다.
- **업링크 없는 무선망에서 DNS가 바로 실패하는지.** 5초를 기다릴 수도 있다. 노트북 시험(`unshare -rn`)에서는 바로 실패했다.
- **실제 모델로 MIPROv2·GEPA를 돌렸을 때 번역 품질이 오르는지.** Gemma 4 E2B가 지시문 제안 LM 노릇을 할 수 있는지.
- **D-49, D-42, D-51, WP-38, WP-48의 원문.** 지시 파일에 적힌 내용대로 썼다. SRS 원문은 대조하지 않았다.

## 6. 출처

공식 문서와 릴리스 노트 (2026-10-28 열람)

1. LangGraph PyPI (1.2.18, 2026-10-26): https://pypi.org/project/langgraph/
2. LangGraph 릴리스 노트 (1.2.18이 최신 안정판): https://github.com/langchain-ai/langgraph/releases
3. LangGraph streaming (`stream_mode="custom"`, `get_stream_writer`, Python 3.11 미만 async 제약): https://docs.langchain.com/oss/python/langgraph/streaming
4. LangSmith 추적 (`LANGSMITH_TRACING`을 켜야 추적): https://docs.langchain.com/langsmith/trace-with-langchain , https://docs.langchain.com/langsmith/conditional-tracing
5. DSPy PyPI (3.4.1, 2026-10-12): https://pypi.org/project/dspy/
6. DSPy 릴리스 노트 (3.4.0 자체 LM 엔진 lm15·`engine="auto"`, LiteLLM은 호환 경로로 남음 · 3.4.1): https://github.com/stanfordnlp/dspy/releases
7. DSPy Adapters (ChatAdapter `[[ ## field ## ]]` 표식, 실패 시 JSONAdapter로 재시도, 작은 모델은 형식을 못 맞출 수 있음): https://dspy.ai/learn/programming/adapters/ (읽은 원문: https://raw.githubusercontent.com/stanfordnlp/dspy/main/docs/docs/learn/programming/adapters.md)
8. DSPy Language Models (OpenAI 호환 서버는 `openai/` 접두어와 `api_base`, `cache=False`): https://dspy.ai/learn/programming/language_models/ (읽은 원문: https://raw.githubusercontent.com/stanfordnlp/dspy/main/docs/docs/learn/programming/language_models.md)
9. DSPy MIPROv2 (`prompt_model`이 지시문 후보를 씀, 예시 0개면 지시문만 최적화): https://dspy.ai/current/api/optimizers/MIPROv2/
10. DSPy 저장·불러오기 (`save()`는 시그니처·예시 상태를 json으로): https://dspy.ai/current/tutorials/saving/
11. LiteLLM 가격표 (`LITELLM_LOCAL_MODEL_COST_MAP=True`면 내장본만 씀): https://docs.litellm.ai/docs/completion/token_usage
12. DSPy GEPA 개요: https://raw.githubusercontent.com/stanfordnlp/dspy/main/docs/docs/api/optimizers/GEPA/overview.md

설치한 패키지 소스 (판 고정, `spike/.venv-*` 안)

- `litellm/__init__.py:567` import 때 가격표 받기 · `litellm/litellm_core_utils/get_model_cost_map.py:623, 646` 대기 5초, 환경변수로 끄기 (litellm 1.106.2)
- `dspy/clients/model_metadata/__init__.py:62` 처음 쓸 때 메타데이터 받기, 대기 5초 (dspy 3.4.1)
- `dspy/teleprompt/gepa/gepa.py:262-263, 381` `reflection_lm` 필수, 강한 모델 권장 · `dspy/teleprompt/mipro_optimizer_v2.py:46-50` auto light/medium/heavy 설정
- `dspy/adapters/base.py:231` "TODO(3.5)" 표시
- `langsmith/utils.py:139` 추적은 환경변수가 `"true"`일 때만 (langsmith 0.14.14)

저장소 근거는 본문의 `파일:행`이다. 원형은 워크트리 `spike/`에 있다(커밋하지 않음).
