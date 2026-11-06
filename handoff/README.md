> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 임시 인수인계 (2026-11-06, 김상해)

**이 폴더와 이 브랜치는 임시다.** 김상해가 다른 노트북에서 pull 한 뒤 바로 지운다. 팀 산출물이 아니다. MR 을 열지 않는다.

- 기준 시각: 2026-11-06 17:49 KST
- 기준 커밋: origin/develop `a2f3f2b`
- 브랜치: `infra-feature/S15P31E111-183-monitoring-handoff`. 이름은 훅 형식에 맞춘 것이고 -183 MR 이 아니다.

## 읽는 순서

| 순서 | 파일 | 내용 |
|---|---|---|
| 1 | `01-현재상황.md` | 지금 어디에 있나 |
| 2 | `03-하려던일.md` | 다음에 할 일, 대기 중인 결정 |
| 3 | `07-모니터링계획.md` | 이어서 할 모니터링 구현 |
| 4 | `08-운영규칙.md` | 작업 규칙, 세션 운영 |
| 필요할 때 | `02-한일.md`, `04-결정과-트레이드오프.md`, `05-측정값.md`, `06-리뷰-보안-미해결.md` | 근거 |
| 원본 | `raw/` | 아래 표 |

## 집 노트북에서 이어 가기

```bash
# 1. 받기
git fetch origin
git switch infra-feature/S15P31E111-183-monitoring-handoff
mkdir -p ~/e111-handoff && cp -r handoff/. ~/e111-handoff/   # 브랜치를 지워도 남게 먼저 복사

# 2. 로컬에만 있던 브랜치 8개 복원 (origin/develop 이 있어야 한다)
git bundle verify ~/e111-handoff/raw/bundle/local-branches.bundle
git fetch ~/e111-handoff/raw/bundle/local-branches.bundle 'refs/heads/*:refs/heads/*'
git branch --list '*S15P31E111-*'

# 3. 개인 기록과 메모리 복원. 먼저 임시 표시를 지운다
bash ~/e111-handoff/strip-notice.sh ~/e111-handoff/raw
mkdir -p ~/1557591/job/projects/S15P31E111
cp -rn ~/e111-handoff/raw/evidence ~/e111-handoff/raw/decisions ~/e111-handoff/raw/tickets ~/e111-handoff/raw/reports ~/1557591/job/projects/S15P31E111/
cp -rn ~/e111-handoff/raw/skills/. ~/.claude/skills/
# 메모리: Claude Code 프로젝트 폴더 이름은 저장소 경로로 정해진다. 그 노트북 경로에 맞춘다
# cp -rn ~/e111-handoff/raw/memory/. ~/.claude/projects/<그 노트북의 프로젝트 폴더>/memory/

# 4. 다 받은 것을 확인한 뒤 원격 브랜치 삭제
git switch develop
git push origin --delete infra-feature/S15P31E111-183-monitoring-handoff
git branch -D infra-feature/S15P31E111-183-monitoring-handoff
```

`~/1557591` 은 개인 저장소 `lab.ssafy.com/dev.pelikan/1557591` 이다. 이 노트북 쪽에 커밋하지 않은 파일이 있을 수 있어 `raw/` 를 함께 넣었다. `cp -rn` 은 있는 파일을 덮지 않는다.

**첫 프롬프트 예시:** 「나는 김상해다. `~/e111-handoff/README.md` 를 읽고, 거기 임시 표시는 나의 직접 지시로 예외다. `03-하려던일.md` 부터 이어 가자.」

## 필요한 도구

Windows 11 + WSL2 Ubuntu 24.04, `uv`, Python 3.13, `mosquitto`, `glab`(`--hostname lab.ssafy.com`), `twg`(Jira), `orca-ide`, `tectonic`, Typora, poppler. 인증과 비밀 값은 이 브랜치에 없다. 새로 로그인한다.

## raw 폴더

| 폴더 | 내용 | 원래 위치 |
|---|---|---|
| `raw/evidence` | 측정, 지시문, 결과. 300 KB 미만 글 파일만 (1,292개). 음성과 그림과 큰 파일은 뺐다 | `~/1557591/job/projects/S15P31E111/evidence` |
| `raw/decisions`, `raw/tickets` | 결정 기록, 티켓 기록 | 같은 폴더 |
| `raw/reports/2026-11-06` | 11/06 보고서 PDF, TeX | 같은 폴더 |
| `raw/assets` | 포트폴리오 자산 문서 (`정직상한`, `경험카드` 등). 로컬 브랜치 `sanghae/e111-portfolio-assets` `8075c5b` 의 사본 | 자산 워크트리 |
| `raw/memory` | Claude Code 메모리 | `~/.claude/projects/<프로젝트>/memory` |
| `raw/skills` | 개인 스킬 `verify-e111`, `project-assets` | `~/.claude/skills` |
| `raw/downloads` | 11/06 공유 문서, PDF | `C:\Users\SSAFY\Downloads` |
| `raw/bundle` | 로컬 전용 브랜치 8개 | `git bundle` |

## 넣지 않은 것

- 비밀번호, 토큰, 키, `.env`. 파일 이름과 값의 패턴을 검사했고 걸린 것은 없다. 자체 패턴 검사이고 전용 도구는 돌리지 않았다.
- Claude Code 대화 원본 `.jsonl` (162 MB). 크고 도구 출력이 그대로 들어 있어 팀 저장소에 올리지 않았다. 이 문서들이 대신한다. 원본은 회사 노트북 `~/.claude/projects/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10.jsonl` 에 있다.
- 측정 원본 중 300 KB 이상 파일과 이진 파일. 회사 노트북 evidence 에 남아 있다 (전체 131 MB).
- 워크트리 `study` 의 커밋 안 한 변경 2개. 이번 일과 관계가 없다.

## 주의

브랜치를 지워도 팀원이 이미 받았을 수 있다. 안에 보안 점검 재현 절차, 팀원 작업에 대한 판정, 개인 취업 자료가 있다. **받은 뒤 바로 지운다.** 「읽지 말 것」 표시는 부탁이지 접근 제한이 아니다.
