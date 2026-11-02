# AGENTS.md — AI 파트 (`ai/`)

에이전트와 사람이 이 폴더에서 작업할 때 지킬 규칙. 짧게 유지하고, 결정이 바뀌면 이 파일부터 고친다.

## 1. 이 폴더가 하는 일
- 온디바이스 한↔영 실시간 통역 단말의 **AI 모듈**: ASR(음성 인식) · MT(번역) · TTS(음성 합성) · 용어집 · 성능 측정
- 기준 문서: **오니온에이아이 프로젝트 요구명세서**. 명세서와 다른 선택은 하지 않는다 (아래 2-2).
- 기반 오픈소스: `google-gemma/gemma-translator` (Apache-2.0). 가져온 코드에는 원본 저작권·라이선스 고지를 유지한다.

## 2. 개발 방향 (벗어나지 않을 규칙)
1. **완전 오프라인·온디바이스**: 모든 AI 처리는 Pi 5(8GB) CPU에서 돈다. 외부 API·인터넷을 호출하는 코드를 넣지 않는다 (모델 다운로드 스크립트만 예외).
2. **채택 스택 (2026-10-27)**: ASR = Silero VAD + SenseVoice(sherpa-onnx) + Kiwi, MT = LiteRT-LM 0.13.1 + Gemma 4 E2B(`.litertlm`) 기본, 대안으로 미세조정 quickmt(CTranslate2, 2026-10-29, S15P31E111-131), TTS = Supertonic 3(sherpa-onnx).
   명세서 초안의 Moonshine·Kokoro 는 비교 평가(../stt_eval, ../speech_pipeline/reports) 끝에 뺐다 (한국어 비상업·미지원). 바꾸려면 **비교 근거(eval) + 멘토 승인**이 먼저다.
3. **인터페이스 = 계약 v2** (`docs/model-wrapper-v2.md`, 10절이 우리 답). 엔진은 `*/base.py`를 구현하고 `factory.py` + `config/`로 고른다.
   진짜 엔진과 목(mock)은 부르는 법이 같아야 한다. 호출하는 쪽 코드에 엔진 이름을 쓰지 않는다. 시그니처를 바꾸면 10절도 고치고 백엔드에 알린다.
4. **공통 규약**: 소리는 int16 리틀엔디언·모노 바이트 (ASR 입력 16kHz, TTS 출력은 `samplerate`), 언어 코드는 `ko` `en` (`common/types.py`).
5. **경계**: "같은 말이면 번역 안 함", 구로 끊어 TTS 에 넘기기, 이어폰 출력, MQTT 는 백엔드가 한다. 래퍼는 글자·소리만 돌려준다.
6. **지연 시간이 핵심 지표**: 목표 1~2초 (발화 종료 → 첫 음성 출력). 단계를 추가하면 `StageTimer`로 시간을 남긴다.
   성능 수치는 **Pi 실측만** 공식 값으로 쓴다. PC 수치는 "PC 참고값"으로 표시한다.
7. **파트 경계**: ai는 세 래퍼만. MQTT·발언권·재생 큐·GPIO·마이크·스피커·WebSocket은 be, 화면은 fe, OS·배포·SoftAP는 infra 영역이다.
   경계를 넘는 변경은 하지 않고, 필요하면 사용자에게 담당 파트와 합의하자고 알린다.
8. **라이선스**: 모델·라이브러리를 추가하면 `THIRD_PARTY.md`를 갱신한다. 비상업 라이선스는 채택 전에 반드시 알린다
   (예: Moonshine 한국어 모델은 비상업용).
9. **git에 올리지 않는 것**: 모델 파일(`models/`는 `models.yaml`만), 녹음 파일, 로그, `.venv`. 평가 데이터·보고서는 이 폴더가 아니라 팀 저장소 루트 `eval/`(하네스는 infra 담당)에 둔다.

## 3. 명령
```bash
cd ai
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/pi.txt       # Pi. PC 는 requirements/pc.txt, 목만 쓰면 requirements/dev.txt
pytest                                   # 목 엔진 단위 테스트 (모델·네트워크 불필요)
INTERP_PROFILE=pi pytest -m integration -s   # 실제 모델 테스트 (Pi 또는 모델을 받은 PC: pc)
ruff check src tests
INTERP_PROFILE=pi python tools/check_e2e.py --wav 녹음.wav --lang ko   # 세 래퍼 이어 돌리기
python models/download.py                # models.yaml의 모델 받기
```
WSL 에서 개발할 때는 `~/.venvs/e111-ai` (이미 설치됨) 를 쓴다. Pi(ssafy-03)에는 `~/ai_dev/.venv` 에 설치돼 있다.

## 4. 코드 규칙
- 타입 힌트를 쓰고 `ruff`를 통과시킨다. 주석·docstring은 한국어로 쓰고, 이유가 필요한 곳에만 단다.
- 설정값(경로·스레드 수·걸러내기 기준)은 하드코딩하지 않고 `config/*.yaml` + `load_config()`로 읽는다.
- 밖으로 던지는 예외는 `common/errors.py`의 것만 쓴다. 백엔드가 잡는 건 `NotReady`·`WrapperError` 둘뿐이므로 새 예외는 둘 중 하나의 종류로 만든다.
- 로그는 `log_event()`로 JSON 한 줄에 남긴다. 발화 ID·단말 ID·단계·소요 시간을 넣는다.
- 새 엔진을 추가하면 목 엔진으로 도는 단위 테스트와 `models.yaml` 항목을 함께 추가한다.
- 모델이나 프롬프트를 바꾸면 `PROMPT_VERSION`을 올리고 측정해 보고서를 남긴다 (지금은 ai_dev/speech_pipeline/tools/run_check.py → 팀 저장소 `eval/reports/`).
- 측정 숫자는 코드 주석·docs 에 날짜와 함께 적는다. 재 보지 않은 값을 적지 않는다.

## 5. Git · GitLab · Jira
- 규칙은 여기 옮겨 적지 않는다. 정본은 팀 저장소의 `docs/05-plan/git-jira-convention.md`, Claude Code 규칙은 루트 `CLAUDE.md`,
  작업 순서는 `.claude/skills/e111-workflow` 스킬이다. 여기와 다르면 그쪽이 맞다.
- 요약만: 브랜치 `ai-{분야}/{이슈키}-{slug}` (`origin/develop`에서 따고 `develop`으로 MR), 커밋 `[ai-{분야}] 요약 ({이슈키})`,
  MR 본문은 `.gitlab/merge_request_templates/Default.md`, 라벨 `~ai` + 분야 1개, 마일스톤 1개, 리뷰어 1명, Squash 병합.
- Jira: 에픽·스토리만, AI 주 에픽 `S15P31E111-1`, 스토리 제목 `[ai] ...`. 상태는 사람이 옮긴다 (MR 생성 → In Progress, 병합 → Done).
- 커밋·MR에 Claude attribution 줄을 넣지 않는다. 다른 팀원의 Jira 이슈는 읽기만 한다.

## 6. 에이전트 작업 규칙
- 작업 전에 관련 Jira 스토리를 확인한다. 없으면 만들기 전에 사용자에게 제안하고 확인을 받는다.
- Jira에 쓸 때는 **작업자 본인 담당 이슈만** 만들고 고친다. 다른 사람의 이슈는 읽기만 한다
  (수정·댓글·상태 변경 금지). 만들기 전에 중복을 검색한다.
- 출처를 밝힌다: 명세서·Jira·팀 문서에서 가져온 표현은 출처를 함께 적고, 추정은 추정이라고 쓴다.
- 실행해 보지 않은 코드나 측정하지 않은 수치를 확인된 것처럼 보고하지 않는다.
- 명세서 지정 모델 교체, 파인튜닝, 외부 데이터셋(AI-Hub 등) 사용은 제안까지만 하고 결정은 사람에게 맡긴다 (멘토 승인 사항).

## 7. 문서 위치
- 프로젝트 공통 문서(요구사항, 회의록, 공통 설계, 발표 자료)는 팀 저장소의 `docs/`에 둔다 (팀 컨벤션: `common` 담당).
- 이 폴더의 `README.md`는 코드 구조와 실행 방법만 다룬다.
