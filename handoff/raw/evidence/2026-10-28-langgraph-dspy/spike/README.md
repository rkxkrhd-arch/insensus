> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# spike/ — LangGraph·DSPy 도입 검토 원형 (S15P31E111-119)

노트북 전용이다. 커밋하지 않는다. 저장소 의존성 파일과 Pi 는 건드리지 않는다.
래퍼는 `ai/src` 의 목 엔진을 그대로 쓴다. 모델이 없어서 번역 점수에는 의미가 없다.

## 준비 (venv 두 개, 이 폴더 안)

```bash
uv venv --python 3.13 spike/.venv-langgraph
VIRTUAL_ENV=$PWD/spike/.venv-langgraph uv pip install -r spike/requirements-langgraph.txt numpy PyYAML soundfile paho-mqtt==2.1.0
uv venv --python 3.13 spike/.venv-dspy
VIRTUAL_ENV=$PWD/spike/.venv-dspy uv pip install -r spike/requirements-dspy.txt numpy PyYAML soundfile sacrebleu
```

`requirements-*.txt` 는 아래 `deps_aarch64.sh` 가 기존 고정판 핀을 제약으로 걸어 푼 판(x86 노트북용, 해시 없음)이다.

## 돌리기

망을 끊고 돌린다. `unshare -rn` 안에서는 loopback 도 내려가 있어서 `lo` 만 올린다.

```bash
bash spike/deps_aarch64.sh                                    # Pi 조건 의존성·크기·고정판 충돌 → spike/out/deps.out
spike/.venv-langgraph/bin/python spike/rt_import.py langgraph.graph   # import 시간·메모리 (새 프로세스 하나)
unshare -rn sh -c "ip link set lo up && spike/.venv-langgraph/bin/python spike/lg_pipeline.py"
unshare -rn sh -c "ip link set lo up && TIKTOKEN_CACHE_DIR=$PWD/spike/out/tiktoken_cache spike/.venv-dspy/bin/python spike/dspy_mt.py"
```

| 파일 | 하는 일 | 결과 |
|---|---|---|
| `deps_aarch64.sh` | aarch64 · cp313 · 휠만 · 해시로 풀고, 설치 크기와 기존 고정판과의 차이를 센다 | `out/deps.out`, `lock/` |
| `rt_import.py` | 모듈 하나 import 시간과 최대 RSS | `out/import.out` |
| `lg_pipeline.py` | 목 ASR → MT → TTS 를 직접 부를 때와 LangGraph 노드 3개·2개로 이을 때 비교 | `out/lg_pipeline.out` |
| `dspy_mt.py` | 목 서버(OpenAI 호환)에 DSPy 를 붙여 평가·최적화, 결과를 DSPy 없이 프롬프트로 다시 만들기 | `out/dspy_mt.out`, `out/dspy/` |

tiktoken(o200k) 은 Gemma 토크나이저 대신 쓰는 대리 지표다. 처음 한 번은 망이 있을 때 받아 `out/tiktoken_cache` 에 둔다.
