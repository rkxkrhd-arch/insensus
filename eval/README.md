# eval/ — AI 모델 평가 하네스와 버전별 보고서

멘토(10/20): "세팅된 가상환경에서 녹음 음성을 넣어 원하는 번역을 하는지 보고 git에 보고서로 남기면 버전마다 성능이 어떻게 올랐는지 볼 수 있고 발표 때 좋은 평가지표가 된다."

| 경계 | 담당 |
|---|---|
| 하네스·CI·보고서 파이프라인·추이 표 | 인프라(손정민) |
| 지표 선택·합격선·평가 데이터(문장 50개 WP-40, 녹음 세트 WP-122) | AI(권준선·차서영) |

```
eval/
  run_mt_eval.py        MT 평가 (텍스트). litert-lm serve 의 OpenAI 호환 API 사용. 표준 라이브러리만
  term_suggest.py       의심 낱말 밑줄과 용어 후보(D-98 H2). 거리 방법 3개 비교 → reports/term-suggest-run-<일시>-<커밋>.md/.json. 표준 라이브러리만
  data/mt_v0.jsonl      임시 20문장 (v0). WP-40 나오면 mt_v1.jsonl
  data/suggest_*.jsonl  밑줄·후보 시험 문장(관측·합성 오인식 + 정상 문장)과 임시 용어 보충 (v0)
  prompts/mt_v1.txt     프롬프트 템플릿 (ID = 파일 이름 → 보고서에 기록)
  tts_gap.py            듣는 단말의 구 사이 끊김 (번역 + TTS, 구별 시각). ai/src/interp 를 쓴다 → reports/tts-gap-<일시>-<커밋>.md/.json (S15P31E111-96)
  data/tts_gap_v0.tsv   끊김 측정 문장 26개 (v2 xlong 6 + 새 문장 20)
  confirm_window.py     발화 확인 창(D-98) 시간 모델. mt-*.json 실측으로 확인 창이 번역 시간 뒤에 숨는지 계산. 표준 라이브러리만
  reports/              mt-<일시>-<커밋>.md/.json + README.md(추이 표). git 에 커밋한다
                        confirm-<일시>-<커밋>.md/.json (추이 표에는 안 넣는다)
```
예정: `run_asr_eval.py`(CER/WER, 녹음 세트), `run_e2e_eval.py`(말 끝 → 첫 음성, 래퍼 IF-A01~A03 나온 뒤)

## 돌리는 법

**Pi 에서 직접** (모델이 import 된 단말, 가장 정확한 지연)
```bash
~/e111/gemma-translator/venv/bin/litert-lm serve &      # 이미 떠 있으면 생략
python3 ~/e111/eval/run_mt_eval.py --label pi-03
```

**노트북에서 Pi 모델로** (품질만 볼 때; 지연에 네트워크 왕복 포함)
```bash
ssh -L 9379:127.0.0.1:9379 ssafy-03@192.168.30.94 -N &
uv run eval/run_mt_eval.py --label laptop-via-pi3
```

**모델 없이 파이프라인만** (CI, 데이터·보고서 형식 검증)
```bash
uv run eval/run_mt_eval.py --dry-run
```

옵션: `--runs 3`(지연 분산), `--limit 5`, `--prompt eval/prompts/mt_v2.txt`(프롬프트 비교), `--server`, `--model`.
chrF 는 `pip install sacrebleu` 가 있으면 그 값(표준), 없으면 내장 근사값. 보고서에 어느 쪽인지 적힌다.

**확인 창 시간 모델** (모델 없이, 노트북에서. MT 실측 보고서를 읽어 계산만 한다)
```bash
uv run eval/confirm_window.py                                   # reports/ 의 최신 mt-*.json
uv run eval/confirm_window.py --windows 1 1.5 2 --tts 1.5        # 확인 창 길이·구 합성 시간 바꿔 보기
```
새 MT 실측(mt-*.json)이 들어오거나 ASR·TTS 실측이 바뀌면 다시 돌린다. 입력 상수와 출처는 스크립트 머리에 있다.

## 보고서를 git 에 남기는 규칙
1. 모델·프롬프트·lock·데이터 중 하나라도 바뀌면 한 번 돌린다 (`--label` 에 어디서 돌렸는지)
2. `eval/reports/mt-*.md|json` 과 `reports/README.md` 변경을 **같은 MR** 에 넣는다 → 커밋 = 버전
3. 발표용 그래프는 `reports/README.md` 표에서 chrF·TTFT·완료 시간 열을 그대로 그린다
4. `--dry-run` 결과는 추이 표에 들어가지 않는다

## 밑줄·후보 시험 (D-98 H2, 모델 없이)
```bash
python3 eval/term_suggest.py                    # glossary.yaml + data/suggest_terms_v0.jsonl, 3분쯤 (처리 시간 재기가 대부분)
python3 eval/term_suggest.py --pad              # 용어를 늘린 처리 시간은 빼고 (빠르다)
python3 eval/term_suggest.py --no-extra-terms   # 진짜 용어집이 ai/glossary/glossary.yaml 에 들어온 뒤
```
STT 녹음 세트의 실제 오인식이 나오면 `data/suggest_v0.jsonl` 에 `"source":"관측"` 으로 더하고 다시 돌린다. 보고서는 추이 표에 넣지 않는다.

## CI (.gitlab-ci.yml)
| 잡 | 러너 | 언제 | 하는 일 |
|---|---|---|---|
| `lint` | 공유 | 모든 MR | `bash -n`, `python -m py_compile` |
| `eval-dry` | 공유 | 모든 MR | `--dry-run` 으로 데이터·프롬프트·보고서 코드 검증, 보고서를 artifact 로 |
| `eval-mt-pi` | **Pi 러너(tag `pi5`)** | 수동 / 스케줄(야간) | 실제 모델로 평가, 보고서 artifact. 커밋은 사람이 MR 로 |
| `portability` | 공유 | `infra/` 변경 MR | debian:trixie·ubuntu:24.04 컨테이너에서 읽기 전용 스크립트(`pi_check.sh`, `version_check.sh --dump`) 실행 |

Pi 를 러너로 등록(한 번, 3호기 추천 — 시연 때는 러너 중지):
```bash
curl -L https://packages.gitlab.com/install/repositories/runner/gitlab-runner/script.deb.sh | sudo bash   # ⚠️ 미검증
sudo apt-get install gitlab-runner
sudo gitlab-runner register --url https://lab.ssafy.com --token <프로젝트 러너 토큰> --executor shell --tag-list pi5
```
⚠️ SSAFY GitLab 에서 프로젝트 러너 등록이 허용되는지 미확인. 안 되면 `eval-mt-pi` 는 노트북에서 돌리고 보고서만 커밋.
