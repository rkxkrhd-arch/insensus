# S15P31E111 — Claude Code 규칙

오프라인 한↔영 통역 단말(Raspberry Pi 5, 진행자 1 : 참여자 N). 문서 지도는 docs/README.md, 용어는 docs/GLOSSARY.md.
Claude Code는 이 파일을 세션마다 읽는다. 사람이 읽는 정본은 docs/05-plan/git-jira-convention.md 와 docs/05-plan/dev-env.md 다. 다르면 그 문서가 맞다.

## 1. 작업 위치: 스토리 1개 = 워크트리 1개 = 브랜치 1개

- 파일을 고치기 전에 `git branch --show-current`로 브랜치를 본다.
- 스토리 브랜치(`{담당}-{분야}/S15P31E111-N-slug`)에서만 고친다. develop·main 체크아웃은 보기 전용이다.
- 새 작업이면 사용자에게 Jira 키·담당-분야·slug를 확인하고 `bash .claude/skills/e111-workflow/scripts/start-story.sh <키> <담당-분야> <slug> --orca`로 미리보기를 보여 준다. 사용자가 승인하면 `--apply`로 Orca 워크트리를 만들고, 그 워크트리에서 이어 간다.
- `claude --worktree`는 쓰지 않는다. 기준이 main이고 브랜치 이름이 규칙과 다르다.
- `.claude/hooks/e111_guard.py`가 이 규칙을 검사한다. 훅이 막으면 우회하지 말고 사용자에게 알린다.

## 2. Git · GitLab · Jira

- 브랜치·커밋·MR·라벨 형식은 컨벤션 문서를 따른다. 커밋은 `[{담당}-{분야}] 요약 (S15P31E111-N)`.
- 커밋·MR에 Claude 서명을 넣지 않는다. `.claude/settings.json`의 `attribution`이 끈다.
- push, MR 생성, MR 댓글, Jira 쓰기는 사용자가 시킬 때만 한다. Jira 상태는 사람이 옮긴다.
- 스크립트(start-story·open-mr·finish)는 미리보기가 기본이다. `--apply`는 사용자가 결과를 본 뒤에 붙인다.
- 개인 할 일 도구의 이슈 번호(SSA-N 등)는 저장소·MR·Jira에 쓰지 않는다.

## 3. 답과 문서

- 근거 규칙: .claude/rules/evidence.md. docs/ 아래 문서를 쓸 때: .claude/rules/docs.md.
- 용어: "화면 앱"(브라우저 아님), "버튼"(PTT 아님), "진행자/참여자"(Host/Guest 아님), 단말 번호 `ssafy-NN`.

## 4. 환경

- 노트북 작업은 WSL2 Ubuntu 24.04 안에서 한다 (docs/05-plan/dev-env.md).
- Python은 워크트리마다 `.venv`(3.13, uv). 없으면 `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt`.
- 시험: `.venv/bin/python -m pytest backend -q`.
- 단말에 올라가는 의존성은 backend/requirements.lock.txt(해시 고정), 노트북 개발용은 requirements-dev.txt. 섞지 않는다.

## 5. 단말(Pi)과 비밀

- Pi에 쓰는 명령(설치·설정·재시작)은 사용자가 보는 터미널에서만 보낸다. 다른 팀원이 쓰는 Pi는 읽지도 않는다.
- `apt upgrade`를 단말 한 대에만 하지 않는다 (infra/version-pin.md).
- 비밀번호·토큰은 파일·커밋·명령줄에 쓰지 않는다.
