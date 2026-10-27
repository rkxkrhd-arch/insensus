# 고정 ID (S15P31E111)

2026-10-14에 조회했다. 값이 바뀌면 이 파일과 `scripts/_lib.sh` 맨 위 값을 함께 고친다. 규칙은 여기 적지 않는다. 규칙은 컨벤션 문서(`docs/05-plan/git-jira-convention.md`)에 있다.

## GitLab

| 항목 | 값 |
|---|---|
| 호스트 | `lab.ssafy.com` (무료 등급) |
| 프로젝트 | `s15-final/S15P31E111` (id `1457102`) |
| API 경로 | `projects/s15-final%2FS15P31E111` |
| 기본 브랜치 | `main` |
| 작업 기준 브랜치 | `develop` |
| 보호 브랜치 | `main`, `develop` (직접 push 불가, MR로만 병합) |
| 병합 설정 | squash 기본 켬, 병합 후 source 브랜치 삭제 켬 |
| 라벨 | 담당 `be` `ai` `infra` `fe` `common`, 분야 `feature` `fix` `refactor` `test` `docs` `chore` |

마일스톤:

| id | 제목 | 기간 |
|---|---|---|
| 827 | M0 기반 고정 | 10/12 ~ 10/16 |
| 828 | M1 중간 점검 | 10/19 ~ 10/30 |
| 829 | M2 2단말 실통역 | 11/02 ~ 11/04 |
| 830 | M3 발언권·대기열 | 11/05 ~ 11/10 |
| 831 | M4 버튼·LED·무선망 | 11/11 ~ 11/13 |
| 832 | M5 실환경·최종 점검 | 11/16 ~ 11/30 |

팀 계정 (리뷰어는 `open-mr.sh --reviewer <username>`으로 지정):

| 이름 | username | id | 담당 |
|---|---|---|---|
| 김상해 | `dev.pelikan` | 30859 | be |
| 이정범 | `ljb8512` | 30848 | be |
| 권준선 | `rkxkrhd` | 30810 | ai |
| 차서영 | `sherry107` | 30829 | ai |
| 손정민 | `thswjdals258` | 30866 | infra |
| 이승현 | `ynmeea` | 30822 | fe |

프로젝트 멤버 중 `scorve5322`(김재호, id 33730)는 컨벤션 문서의 팀 표에 없어 역할을 확인하지 못했다.

CLI 예시 (zsh에서는 플래그를 변수로 펼치지 말고 그대로 쓴다):

```bash
glab api --hostname lab.ssafy.com 'projects/s15-final%2FS15P31E111/merge_requests?state=opened'
glab api --hostname lab.ssafy.com 'projects/s15-final%2FS15P31E111/milestones?state=active'
# 배열 값(reviewer_ids 등)은 JSON 본문으로 보낸다
glab api --hostname lab.ssafy.com --method POST 'projects/s15-final%2FS15P31E111/merge_requests' \
  -H 'Content-Type: application/json' --input body.json
```

## Jira

| 항목 | 값 |
|---|---|
| 사이트 | `ssafy.atlassian.net` |
| 프로젝트 키 | `S15P31E111` (프로젝트 id `23882`) |
| 보드 | `16664` |
| Story Points 필드 | `customfield_10031` |
| Sprint 필드 | `customfield_10020` |
| 스프린트 id | W1 `58916`(닫힘) · W2 `59046`(닫힘) · W3 `59138`(10/26~10/30). 목록: `twg jira board sprints query --id 16664 --site ssafy.atlassian.net` |
| 전환 id | To Do `11`, In Progress `21`, Done `31` (`In Review` 없음) |

상태는 사람이 직접 옮긴다. MR을 만들면 In Progress, 병합되면 Done이다.

에픽:

| 키 | 에픽 |
|---|---|
| S15P31E111-1 | 온디바이스 통역 파이프라인 |
| S15P31E111-2 | 1:N 브로드캐스트 |
| S15P31E111-3 | 발언권 제어 |
| S15P31E111-4 | 오프라인 무선망 · 끊김 감지 |
| S15P31E111-5 | 버튼 · LED |
| S15P31E111-6 | 단말 화면 · 설정 |
| S15P31E111-7 | 단말 이미지 · 배포 · 전원 |
| S15P31E111-8 | 실환경 검증 · 시연 |
| S15P31E111-9 | 문서 · 멘토링 |

CLI는 `~/.local/bin/twg`이다.

```bash
# 읽기
twg jira workitem get S15P31E111-12 --site ssafy.atlassian.net

# 상태 전환: 사람이 직접 실행한다 (21 = In Progress, 31 = Done)
twg jira workitem transition --id S15P31E111-12 --transition-id 21 --site ssafy.atlassian.net

# 스토리 생성: 사용자 확인을 받은 뒤 실행한다. 제목·본문·포인트 규칙은 컨벤션 문서 '이슈' 절에 있다
twg jira workitem create --site ssafy.atlassian.net --space 23882 --type Story --assignee me \
  --parent S15P31E111-3 --labels be-feature --summary '[be] ...' \
  --description-format markdown --description '...' \
  --fields-json '{"customfield_10031":2,"customfield_10020":59138}'
```

## Orca

| 항목 | 값 |
|---|---|
| CLI | Orca 창 안의 WSL 터미널에서 `$ORCA_CLI_COMMAND` (보통 `orca-ide`) |
| 저장소 선택자 | 사람마다 id가 다르다. 경로로 찾는다: `path:<메인 체크아웃의 Windows 경로>` |

```bash
orca-ide worktree create --name <이름> --repo "path:$(wslpath -w ~/orca/S15P31E111)" \
  --base-branch origin/develop --agent claude --prompt '...'
```

`start-story.sh`는 `E111_ORCA_REPO`가 비어 있으면 위 경로를 스스로 계산한다(`_lib.sh`의 `e111_orca_repo`).

Orca는 워크트리 이름과 같은 브랜치를 만든다. 그래서 워크트리를 만든 뒤 스토리 브랜치로 switch하고, 워크트리 이름으로 생긴 브랜치는 지운다. `start-story.sh --orca`가 이 순서대로 처리한다.
