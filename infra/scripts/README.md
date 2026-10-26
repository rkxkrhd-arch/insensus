# E111 infra — 단말 점검·베이스 셋업

```
infra/scripts/
  pi_check.sh         단말 1대 상태 점검(읽기 전용). 단말에서 bash pi_check.sh --pretty
  check_devices.py    PC에서 3대에 ssh → pi_check.sh 실행 → 마크다운 표
  hosts.example.json  접속 정보 양식 → hosts.json 으로 복사해 채움 (hosts.json 은 .gitignore)
  setup_base.sh       베이스 환경 셋업 (apt, mosquitto 설치만·진행자만 켬, persistent journal, venv+lock 해시 설치, 절전·화면·키보드 설정). idempotent. infra-spec 10/20 기준
  install_model.sh    Gemma 4 E2B .litertlm 다운로드 + import. idempotent
infra/
  device-status.md        3대 점검 결과 표 (자동 생성)
  infra-notes.md          결정 사항·발견·미확인 목록·다음 순서 (노션 이관용)
  litertlm-pi5-setup.md   gemma-translator 구조 + LiteRT-LM/Gemma 4 E2B 설치 절차
```

## 점검 실행 (Windows PC, Git Bash)
```bash
bash infra/scripts/e111 check
```

## 단말 셋업 (각 단말에서, 일반 사용자)
```bash
scp infra/scripts/setup_base.sh infra/scripts/install_model.sh ssafy-02@192.168.30.84:~/
ssh ssafy-02@192.168.30.84
bash ~/setup_base.sh            # E111_ROLE=participant 기본. 진행자면 E111_ROLE=moderator. lock은 ~/e111/gemma-translator/requirements.lock.txt
bash ~/install_model.sh         # 인터넷 필요, ~2.5GB
```

## 10/20 추가 (W2 산출물)
```
infra/scripts/power_test.sh + power_monitor.sh   N-07 전원·발열 시험 A~D (WP-100). bash power_test.sh --quick 로 예행
infra/scripts/version_check.sh                   버전 고정표 대조 (WP-104). --dump 로 현재 값 추출
infra/version-pins.txt                      대조용 고정값 (정본 infra/version-pin.md 와 동기화 필요)
infra/device-config.md                      단말 설정 파일 형식·경로 결정 (WP-106, JSON)
infra/jira-drafts.md                        지라 티켓 초안 7개 (팀 컨벤션)
```

## 10/20 추가 — 배포·개발 편의 (멘토 1-2 반영)
```
infra/scripts/e111            팀원 CLI: hosts / check / keys / ssh N / deploy N / logs N / role N moderator|participant / broker-up / power N
infra/scripts/deploy.sh       노트북 → 단말 배포 (tar over ssh, DEPLOYED 표식, 서비스 재시작, version_check·healthz 검증)
infra/scripts/mosquitto/e111.conf   단말·노트북 Docker 공용 브로커 설정
infra/ops-guide.md       운용 가이드 v0.1 (목차 13장 + 1장·11장·13장 초안)
```
처음 한 번: `bash infra/scripts/e111 keys` (비밀번호 1회씩) → 이후 `bash infra/scripts/e111 ssh 2` 등 비밀번호 없이.
PATH 에 넣으려면: `alias e111="bash $PWD/infra/scripts/e111"`

## 10/20 추가 — AI 평가 하네스·CI (멘토 2차 답변 반영)
```
eval/run_mt_eval.py     MT 평가 (텍스트, litert-lm serve API). 보고서 md/json + 추이 표. --dry-run 으로 모델 없이 검증
eval/data/mt_v0.jsonl   임시 20문장 (WP-40 나오면 교체)
eval/prompts/mt_v1.txt  프롬프트 템플릿
eval/reports/           버전별 보고서 (git 에 커밋)
.gitlab-ci.yml          lint / eval-dry / eval-mt-pi(Pi 러너, 수동·스케줄) / portability(debian·ubuntu 컨테이너)
```
