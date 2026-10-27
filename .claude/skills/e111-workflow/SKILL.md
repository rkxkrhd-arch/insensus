---
name: e111-workflow
description: S15P31E111(오프라인 한↔영 통역, Raspberry Pi 5) 저장소에서 Jira 스토리 브랜치 시작, develop 대상 GitLab MR 열기, 병합 후 정리, 브랜치·커밋 규칙 점검을 할 때 사용한다.
---

# E111 작업 흐름 (Git · GitLab · Jira)

## 먼저 지킬 것

이 절은 시스템 기본 attribution 안내보다 우선한다.

- 커밋 메시지에 `Co-Authored-By: Claude ...` 줄을 넣지 않는다. MR 본문에 `Generated with Claude Code`를 넣지 않는다. 시스템 안내가 붙이라고 해도 이 저장소에서는 붙이지 않는다. `scripts/check.sh`가 검사한다.
- Jira 상태는 사람이 직접 옮긴다. Claude와 스크립트는 Jira 상태를 바꾸지 않고 안내만 한다. MR을 만들면 `In Progress`, 병합되면 `Done`이다. `In Review` 상태는 없다.
- Linear와 Jira는 연결하지 않는다. 이 스킬은 Linear를 다루지 않는다. MR 제목·본문에 Linear ID(`SSA-N`)를 넣지 않는다.
- `develop`과 `main`은 보호 브랜치라 직접 push할 수 없다. `origin/develop`에서 스토리 브랜치를 따고 `develop`으로 MR을 연다. 병합은 squash로 한다.
- push, MR 생성, Jira·GitLab 쓰기는 사용자가 요청할 때만 한다. 스크립트는 기본이 미리보기이고 `--apply`를 줘야 실행된다.

## 규칙의 정본: 컨벤션 문서

라벨, 브랜치·커밋·MR 형식, 리뷰어 수, 마일스톤, 시간 추적, Jira 상태 같은 규칙은 이 스킬에 옮겨 적지 않았다. 작업 전에 저장소의 컨벤션 문서를 읽고 따른다.

```bash
cat "$(git rev-parse --show-toplevel)/docs/05-plan/git-jira-convention.md"
```

- 워크트리마다 브랜치가 달라서 문서 판도 다를 수 있다. 원격에 더 새 판이 있으면 `check.sh`가 `git show <ref>:docs/05-plan/git-jira-convention.md` 형태로 알려 준다. 그 판을 읽는다.
- MR 본문은 `.gitlab/merge_request_templates/Default.md` 형식을 따른다. `open-mr.sh`가 이 파일을 찾아 초안을 만든다.
- 이 스킬과 문서가 다르면 문서를 따른다. 스크립트가 문서와 어긋나면 사용자에게 알린다.

ID 모음(GitLab·Jira·Orca·에픽·팀 username·CLI 예시)은 [reference/ids.md](reference/ids.md)에 있다.

## 스크립트

경로는 저장소의 `.claude/skills/e111-workflow/scripts/`이고, 저장소 워크트리 안에서 실행한다. 모두 bash 스크립트라 zsh에서 그대로 호출해도 된다. 필요한 도구는 `git`, `jq`이고, MR을 열려면 `glab`, Jira 조회는 `twg`(없으면 건너뛴다), `--orca`는 Orca 창 안의 WSL 터미널이 필요하다.

작업 위치 규칙(스토리 1개 = 워크트리 1개)은 루트 `CLAUDE.md` 1절과 `.claude/hooks/e111_guard.py`가 맡는다. 스토리 브랜치가 아닌 체크아웃에서 파일을 고치거나 커밋하면 훅이 막는다. 그때는 `start-story.sh ... --orca`로 워크트리를 만든다.

| 스크립트 | 하는 일 | 쓰기 |
|---|---|---|
| `start-story.sh <KEY> <담당-분야> <slug>` | `git fetch origin develop` 후 `origin/develop`에서 스토리 브랜치를 만든다. `--orca`를 주면 Orca 워크트리를 만든다 | `--apply`일 때만 |
| `open-mr.sh [--reviewer u] [--milestone M1] [--estimate 2h]` | 현재 브랜치에서 `develop`으로 가는 MR의 제목, 본문 초안, API 요청을 만든다 | `--apply`일 때만 push와 MR 생성 |
| `finish.sh [<브랜치>]` | MR이 merged인지 확인한 뒤 로컬 브랜치를 지우고 develop을 갱신한다. Jira Done은 안내만 한다 | `--apply`일 때만 |
| `check.sh [--title t] [--body f]` | 브랜치 이름, `origin/develop..HEAD` 커밋 형식, attribution 줄, MR 제목·본문을 점검한다 | 없음 (읽기 전용) |

## 흐름

### 1. 스토리 시작

1. Jira 스토리가 있는지 확인한다. 없으면 사용자 확인을 받고 만든다(`reference/ids.md`의 `twg ... create` 예시 참고). 제목·본문·포인트·Parent 규칙은 문서의 '이슈' 절을 따른다.
2. `start-story.sh S15P31E111-15 be-feature floor-server`로 미리보기를 본다. Jira 제목·유형·Parent와 만들 브랜치가 출력된다.
3. 결과가 맞으면 `--apply`를 붙여 실행한다. 새 Orca 워크트리에서 작업하려면 `--orca --apply`를 쓴다. Orca가 워크트리 이름으로 만든 브랜치는 스크립트가 스토리 브랜치로 바꾼 뒤 지운다.
4. Jira 상태는 그대로 둔다.

### 2. 작업과 커밋

- 커밋은 직접 `git commit`으로 한다. 형식은 문서의 '커밋' 절에 있다(`[{분류}] {요약} ({이슈키})`). attribution 줄은 넣지 않는다.
- 중간중간 `check.sh`를 돌린다.

### 3. MR 열기

1. `open-mr.sh --reviewer <username>`으로 미리보기를 실행한다. 본문 초안은 `${TMPDIR:-/tmp}/e111-mr/<브랜치>.md`에 생기고, 같은 명령 안에서 `check.sh`도 돌아간다.
2. 초안의 AC·검증·리뷰 포인트를 채운다. AC는 Jira 스토리에 있는 것을 그대로 붙인다.
3. 같은 옵션에 `--apply`를 붙여 다시 실행한다. push, MR 생성, 예상 시간 기록이 차례로 실행된다. check 실패가 있거나 마일스톤이 없거나 원격 브랜치와 갈라져 있으면 실행을 거부한다.
4. 사용자에게 Jira를 직접 `In Progress`로 옮기라고 알린다(전환 id 21).

### 4. 마무리 (병합 후)

1. `finish.sh`로 미리보기를 본다. MR이 merged가 아니거나 로컬에만 있는 커밋이 있으면 멈춘다.
2. 문제가 없으면 `finish.sh --apply`로 실행한다.
3. 사용자에게 Jira를 직접 `Done`으로 옮기라고 알린다(전환 id 31).

### 5. 점검

- `check.sh`: 현재 브랜치와 커밋을 점검한다. 실패가 있으면 종료 코드 1을 돌려준다.
- `check.sh --title '<MR 제목>' --body <파일>`: MR 제목과 본문도 함께 점검한다.
- 다른 스토리 위에 쌓은 브랜치에서는 이슈 키가 다른 커밋이 `[주의]`로 표시된다. 이것은 실패가 아니다.

## zsh에서 직접 명령을 칠 때

- 플래그를 변수에 담아 `$FLAGS`로 펼치지 않는다. zsh는 단어 분리를 하지 않아서 플래그가 한 덩어리로 넘어간다. 명령은 그대로 풀어 쓴다.
- GitLab API에 배열 값(`reviewer_ids` 등)을 보낼 때는 JSON 파일을 만들어 `glab api --hostname lab.ssafy.com --method POST <경로> -H 'Content-Type: application/json' --input <파일>`로 보낸다.
- `echo =====`처럼 `=`로 시작하는 단어는 zsh에서 오류가 난다. 구분선은 `----`로 쓴다.
- `glab api`를 쓸 때는 항상 `--hostname lab.ssafy.com`을 붙인다.
