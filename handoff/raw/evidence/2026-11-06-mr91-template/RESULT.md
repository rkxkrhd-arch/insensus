> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# !91 MR 템플릿 조사 결과 (2026-11-06)

읽기 전용 조사다. 코드·커밋·MR·Jira 를 바꾸지 않았다. 저장소 인용 기준은 origin/develop `66fe017` 이다. MR 값은 GitLab API 로 11/06 16:40 이후에 읽었다.

## 1. 결론

!91 은 템플릿을 안 쓴 MR 이 아니다. 15:59 본문은 템플릿 6절 중 4절을 갖춘 2,657자였고, 16:39:07 에 이승현 계정이 132자 한 문장으로 바꿨다.
바꾼 이유는 어떤 기록에도 없어 모른다. 이승현에게 물어야 한다.
이렇게 바꿔도 막는 것이 없다. 템플릿은 develop 에만 있어 GitLab 이 MR 화면에 채우지 못하고, CI·훅·merge 조건은 절을 검사하지 않는다.

## 2. 근거 표

템플릿 6절은 관련 이슈, 작업 내용, 완료 조건(AC), 검증, 리뷰 포인트, 체크리스트다 (`.gitlab/merge_request_templates/Default.md:1,6,10,16,22,28`). 사용 여부는 현재 본문의 절 수다. MR 목록 API 로 !1~!92 를 모두 읽고 절 이름을 대조했다.

사람별 합계 (!3~!92, 90건). !1·!2 는 템플릿이 들어오기 전이라 뺐다.

| 작성자 | 건수 | 6/6 | 일부 | 0/6 |
|---|---:|---:|---:|---:|
| 김상해 (`dev.pelikan`) | 38 | 37 | 1 | 0 |
| 이정범 (`ljb8512`) | 27 | 26 | 0 | 1 |
| 손정민 (`thswjdals258`) | 9 | 6 | 0 | 3 |
| 권준선 (`rkxkrhd`) | 4 | 4 | 0 | 0 |
| 차서영 (`sherry107`) | 2 | 2 | 0 | 0 |
| 이승현 (`ynmeea`) | 10 | 1 | 4 | 5 |
| 합계 | 90 | 76 | 5 | 9 |

이승현의 MR 전부 (최신순):

| MR | 작성자 | 생성일 | 사용 여부 | 근거 |
|---|---|---|---|---|
| !91 (-186) | 이승현 | 11/06 | 15:59 4/6 → 지금 0/6 | 3절 |
| !85 (-180) | 이승현 | 11/06 | 5/6 | 체크리스트 없음 |
| !84 (-165) | 이승현 | 11/06 | 3/6 | 검증·리뷰 포인트·체크리스트 없음 |
| !83 (-164) | 이승현 | 11/05 | 5/6 | 체크리스트 없음 |
| !76 (-159) | 이승현 | 11/03 | 6/6 | 체크리스트가 옛 문구다 (GLOSSARY, 코드 MR 2명) |
| !69 (-151) | 이승현 | 11/02 | 5/6 | 체크리스트 없음 |
| !65 (-146) | 이승현 | 10/30 | 0/6 | target `dev-front`, 두 줄 |
| !27 (-82) | 이승현 | 10/26 | 0/6 | target `dev-front`, 서술형 |
| !23 (-83,87) | 이승현 | 10/26 | 0/6 | target `dev-front`, 자체 절 「배경」 |
| !5 (-15) | 이승현 | 10/19 | 0/6 | target `dev-front`, 서술형 |

다른 팀원 (최근 건과 0/6·일부 건):

| MR | 작성자 | 생성일 | 사용 여부 | 근거 |
|---|---|---|---|---|
| !92 | 이정범 | 11/06 | 6/6 | 6절 모두 있음 |
| !90 | 이정범 | 11/06 | 6/6 | 6절 모두 있음 |
| !82 | 이정범 | 11/05 | 6/6 | 6절 모두 있음 |
| !75 | 이정범 | 11/03 | 0/6 | 자체 절, Jira 링크는 있음 |
| !80 | 권준선 | 11/04 | 6/6 | 6절 모두 있음 |
| !71 | 권준선 | 11/02 | 6/6 | 절 이름은 같고 머리글 서식만 깨짐 (`## **\`) |
| !68 | 권준선 | 11/02 | 6/6 | 6절 모두 있음 |
| !67 | 차서영 | 11/02 | 6/6 | 6절 모두 있음 |
| !43 | 차서영 | 10/28 | 6/6 | 6절 모두 있음 |
| !89 | 김상해 | 11/06 | 6/6 | 6절 모두 있음 |
| !88 | 김상해 | 11/06 | 6/6 | 6절 모두 있음 |
| !74 | 김상해 | 11/03 | 5/6 | 체크리스트 없음 |
| !62 | 손정민 | 10/30 | 0/6 | 자체 절 (반영, 확인, 알아 둘 것) |
| !61 | 손정민 | 10/30 | 0/6 | 자체 절 (뭘 했나, 확인한 것 등) |
| !59 | 손정민 | 10/29 | 0/6 | 자체 절 (왜, 바뀐 것, 확인) |

손정민은 지시서 목록에 없다. 0/6 이 있어 넣었다.

읽는 법:

- FE 만의 문제인지 가릴 수 없다. `fe` 라벨·`fe-` 브랜치 MR 은 전부 이승현의 MR 이다. 다만 0/6 9건 중 4건은 FE 가 아니다 (!59, !61, !62, !75).
- 이승현의 흐름은 「계속 안 쓴다」가 아니다. `dev-front` 대상 4건은 0/6 이다. develop 대상으로 옮긴 !69 부터 !85 까지 5건은 모두 절을 썼다. !91 도 15:59 까지는 썼다.

## 3. !91 과 템플릿 대조

```
14:19:20  MR 생성. 라벨·마일스톤 없음. 담당자·리뷰어는 rkxkrhd
14:42     권준선 리뷰. 본문의 "백엔드가 아직 안 보낸다"와 "헤드리스 확인"을 인용한다
15:54:42  마지막 파이프라인 (275547, cb1d5df7)
15:59:37  본문 변경 → 2,657자 (version 248258)
16:39:07  같은 초에 넷이 바뀐다: 제목 줄임, 본문 132자, 라벨 fe·feature, 마일스톤 M3
```

근거: !91 notes (GraphQL `systemNoteMetadata.descriptionVersion`), `merge_requests/91/resource_label_events`, `resource_milestone_events`, `merge_requests/91/pipelines`.

| 템플릿 절 | 15:59 본문 | 지금 본문 (16:39) |
|---|---|---|
| 관련 이슈 | 있음 (Jira 링크 포함) | 없음. 문장 끝에 `(Jira S15P31E111-186)` 만 |
| 작업 내용 | 있음 (제목 뒤에 설명을 덧붙임) | 없음. 한 문장 요약 |
| 완료 조건 (AC) | 있음 (6항목, 체크 5개) | 없음 |
| 검증 | 절은 없음. 결과는 AC 항목 안에 씀 | 없음 |
| 리뷰 포인트 | 있음 | 없음 |
| 체크리스트 | 없음 | 없음 |
| 템플릿 밖 절 | 배경, 실기 확인 부탁, 알려진 한계 | 없음 |

- 14:19 본문 전문은 복원하지 못했다. 권준선의 인용으로 내용이 있었던 것만 확인했다 (!91 note 14:42, 14:57).
- 16:39 판은 지금 본문과 같다. 15:59 판은 15:46 커밋 `cb1d5df` 를 언급한다. 그래서 두 판 모두 수정 뒤의 글이다.
- 15:59 본문 사본은 같은 폴더의 `mr91-description-1559.md` 에 저장했다.
- 16:39 수정으로 리뷰어가 AC 와 알려진 한계 3건, 실기 확인 요청을 볼 수 없게 됐다.
- 브랜치 기준 커밋 `6cc7930` 에 템플릿과 `open-mr.sh` 가 있다 (`git cat-file -e`, !91 `diff_refs.base_sha`).

## 4. 원인

### 질문 전제와 다른 곳

- 「승현님이 안 쓰고 있다」는 패턴이 아니다. develop 대상 6건 모두 절을 썼다 (!69, !76, !83, !84, !85, !91 의 15:59 판).
- 「템플릿을 올려 뒀다」는 develop 기준으로만 맞다. GitLab 이 읽는 main 에는 없다.

### 확인한 것

**템플릿 위치**

- `Default.md` 1개가 origin/develop 에 있다. main 에는 없다. main 은 `README.md` 1개, 커밋 1개(`c22b7d4`, 10/13)다.
- 처음 커밋은 `55e3fa2` 다. 10/13 16:51, 작성자 Sanghae(김상해), !3 (10/19 10:30 merge). 이후 수정은 `a1df5b1`, `c3be2bb` 다.
- 규칙 문장은 `.claude/skills/e111-workflow/SKILL.md:26` 과 `:63-65`, `ai/AGENTS.md:52` 에 있다. `CLAUDE.md:20` 은 SKILL.md 로 보낼 뿐 템플릿을 말하지 않는다. `.claude/rules/` 에는 없다.

**GitLab 이 채우지 못하는 이유**

- 기본 브랜치가 `main` 이다 (`projects/:id` 의 `default_branch`).
- 템플릿은 기본 브랜치에 있어야 한다. "Present on the default branch." ([공식 문서](https://docs.gitlab.com/user/project/description_templates/), [18.11.5 원문 52행](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/doc/user/project/description_templates.md#L48-52))
- 서버가 읽는 곳도 같다[^1]. 이 프로젝트의 `templates/merge_requests` 는 `[]` 을 돌려준다. 이 API 는 웹 경로와 같은 `TemplateFinder.all_template_names` 를 쓴다 ([project_templates.rb:47](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/lib/api/project_templates.rb#L47)).
- 프로젝트 설정의 기본 설명은 쓸 수 없다. 서버가 CE 다 (`version`: 18.11.5, `enterprise: false`). `merge_requests_template` 은 Premium·Ultimate 전용이고 ([projects.md:299](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/doc/api/projects.md#L299)), 응답에 이 키가 없다.
- 팀은 이 조건을 10/13 에 알고 있었다. 옛 컨벤션 문서가 "GitLab은 기본 브랜치(`main`)에 있는 템플릿만 MR 화면에 띄운다. `main`에 들어가기 전까지는 파일 내용을 복사해서 쓴다" 고 적었다 (`c3be2bb~1:docs/05-plan/git-jira-convention.md:119`).
- 이 문장은 10/28 `c3be2bb` 로 문서와 함께 저장소에서 사라졌다. SKILL.md 에는 옮겨 오지 않았다.
- main 은 "마일스톤마다 병합" 예정이었다 (같은 문서 `:162`). main 커밋은 지금도 1개다. 그래서 템플릿이 main 에 닿지 못했다.

**경로별 적용 여부** (템플릿 자동 채움)

| MR 만드는 경로 | 적용 | 근거 |
|---|---|---|
| 웹 화면 | 기본 브랜치에 있고 본문이 비었을 때. 지금은 안 된다 | [application_controller.rb:131](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/app/controllers/projects/merge_requests/application_controller.rb#L125-131) → [build_service.rb:323-352](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/app/services/merge_requests/build_service.rb#L323-352)[^2] |
| push 옵션 | 웹과 같은 조건. 지금은 안 된다 | [push_options_handler_service.rb:114](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/app/services/merge_requests/push_options_handler_service.rb#L114-128), [옵션 문서](https://docs.gitlab.com/topics/git/commit/#push-options-for-merge-requests) |
| API POST | 적용 없음. `description` 값만 쓴다 | [merge_requests.rb:384](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/lib/api/merge_requests.rb#L384-386)[^3], [API 문서](https://docs.gitlab.com/api/merge_requests/) |
| `glab mr create` | 서버 적용 없음. 대화식이면 로컬 파일 목록에서 고른다. `--fill`·`-d` 는 안 묻는다 | [glab 1.36 mr_create.go:364-427](https://gitlab.com/gitlab-org/cli/-/blob/v1.36.0/commands/mr/create/mr_create.go#L364-427), [cmdutils.go:39-73](https://gitlab.com/gitlab-org/cli/-/blob/v1.36.0/commands/cmdutils/cmdutils.go#L39-73). 최신판은 [`--template`](https://gitlab.com/gitlab-org/cli/-/blob/main/internal/commands/mr/create/mr_create.go#L245) |
| `open-mr.sh` | 워크트리의 `Default.md` 로 초안을 만든다 | `open-mr.sh:107-108,125-140` |

API·push 옵션 문서에는 템플릿 언급이 없다. 그래서 이 두 줄은 18.11.5 소스로 확인했다.

**도구 위치**

- `open-mr.sh` 는 저장소에 있다 (`.claude/skills/e111-workflow/scripts/open-mr.sh`, `bc561c1`, 10/27). 개인 폴더 전용이 아니다. `~/.claude/skills/` 사본은 저장소 판과 같다 (`diff` 0줄).
- `dev-front` 계열에는 템플릿과 `open-mr.sh` 가 없다 (`git ls-tree origin/dev-front` 빈 결과). `dev-front` 는 `c22b7d4` 에서 갈라졌다 (`git merge-base`). !5·!23·!27·!65 의 0/6 은 파일이 없는 계열에서 나왔다.
- !91 은 `open-mr.sh --apply` 로 만들지 않았다[^4]. 이 스크립트는 라벨을 항상 보내고 담당자를 작성자로 둔다. !91 의 라벨은 16:39:07 에 붙었고, 생성 때 담당자는 `rkxkrhd` 다. !69·!83·!84·!85 도 라벨 기록이 없고 담당자가 리뷰어다.

**검사하는 곳**

- 훅: `e111_guard.py` 에 템플릿·MR 본문 검사가 없다 (`git grep` 0건). `.claude/settings.json:12` 는 `glab mr create` 때 허락을 물을 뿐이다.
- CI: `.gitlab-ci.yml` 에 본문 검사 잡이 없다 (`CI_MERGE_REQUEST_DESCRIPTION` grep 0건).
- `check.sh`: 본문에서 attribution, Linear ID, Jira 링크, 빈 항목만 본다 (`check.sh:139-160`). 절 이름은 보지 않는다. 지금 !91 본문을 넣어 돌리면 Jira 링크 항목이 fail 이다[^5]. !85 본문은 이 항목이 pass 다. 이 검사는 `open-mr.sh:224` 나 손으로 돌릴 때만 실행된다.
- merge 조건: `only_allow_merge_if_pipeline_succeeds=false` (`projects/:id`).

### 모르는 것

- 16:39 에 왜 줄였는지. !91 댓글에 요청이 없다. 권준선의 "본문" 언급은 내용에 대한 말이다. !82~!92 댓글을 검색한 결과와 Jira -186 댓글 7건(전부 연동 자동 글)에도 없다.
- 16:39 수정을 사람이 손으로 했는지 도구로 했는지. 시스템 노트에는 계정만 남는다. 같은 초에 넷이 바뀌었으므로 수정 요청 1번으로 본다 (의견).
- !91 을 어떤 경로로 만들었는지 (웹·API·`glab`·push 옵션). API 에 생성 경로 값이 없다. `open-mr.sh --apply` 만 제외했다.
- !69·!83·!84·!85 본문의 절이 어디서 왔는지. !69 의 기준 커밋 `c22b7d4` 에는 템플릿이 없다. !76 체크리스트는 기준 커밋 판이 아니라 옛 문구다 (`a1df5b1` diff). 복사본을 쓴 것으로 본다 (의견).

## 5. 고치는 방법과 추천

| 순서 | 고치는 것 | 크기 | 효과 | 못 막는 것 |
|---|---|---|---|---|
| 1 | 10/28 에 사라진 안내를 `SKILL.md:26` 에 복구 | 몇 줄 | 자동으로 안 채워진다는 사실을 다시 알린다 | 강제 없음 |
| 2 (추천) | `Default.md` 를 main 에도 넣기 | 파일 1개, MR 2건 | 웹·push 옵션 MR 에 템플릿이 채워진다 | API·`glab`, 나중 편집 |
| 3 | CI 경고 잡 추가 (`allow_failure: true`) | 잡 1개 | API·`glab` 경로도 경고한다 | 나중 편집, 2,700자 뒤 |

**추천은 2번이다.** 처음 계획과 같고 (옛 문서 `:119`), main 의 다른 동작을 바꾸지 않는다 (의견).

2번 전에 할 일이 있다.

- `Default.md:42-45` 의 기본값을 지운다. 이 줄은 MR 을 만들 때 실행된다 (`Default.md:36`). 그대로 자동으로 채우면 FE MR 에 `~be ~feature` 와 M0, 2h 가 붙는다.
- `/estimate` 줄을 지우면 `open-mr.sh:206` 의 기본값이 사라진다. 그때는 `--estimate` 를 직접 준다.
- main 은 push 가 막혀 있다 (`protected_branches`: push No one). main 에서 딴 브랜치로 main 대상 MR 을 연다. `SKILL.md:24` 의 예외가 된다.
- 두 사본이 다르면 나중 develop→main merge 에서 add/add conflict 가 난다 (의견). 이때는 develop 판을 고른다.

대안은 기본 브랜치를 develop 으로 바꾸는 것이다. 설정 1개이고 사본이 1벌로 끝나며 MR 기본 대상도 develop 이 된다. 추천하지 않는 이유는 둘이다.

- 10/13 팀 결정을 뒤집는다 (옛 문서 `:10`).
- Jira 동작을 읽기만으로 확정하지 못했다. Jira 연동이 켜져 있고, 옛 문서 `:162` 는 `Closes` 자동 전환이 기본 브랜치 merge 에서 동작한다고 적었다. 지금 전환 값은 비어 있다 (`integrations/jira`: `jira_issue_transition_id` 빈 값, `jira_issue_transition_automatic` null). `Closes S15P31E111-N` 을 쓴 본문도 있다 (!23, !27, !65).

세 방법 모두 16:39 같은 편집을 막지 못한다.

- CI 잡도 잡지 못한다. 본문 수정은 파이프라인을 만들지 않았다 (!91 파이프라인은 14:19, 15:34, 15:54 뿐).
- `CI_MERGE_REQUEST_DESCRIPTION` 은 앞 2,700자만 담는다 ([predefined_variables.md:195](https://gitlab.com/gitlab-org/gitlab/-/blob/v18.11.5-ee/doc/ci/variables/predefined_variables.md#L195)). 최근 20건 중 13건이 2,700자를 넘는다.
- !91 은 답글로 푼다. 줄인 이유가 「템플릿이 길다」라면 고칠 대상은 템플릿 자체다. 그래서 답을 먼저 듣고 2번을 진행한다 (의견).

## 6. 이승현에게 보낼 답글 초안

게시하지 않았다. 첨부는 `mr91-description-1559.md` 다. 「어떻게 해결하는지」 줄은 2번 추천 기준이다.

```
승현님, !91 본문이 오늘 16:39 수정에서 한 문장으로 바뀌어 AC와 알려진 한계가 안 보여서 여쭙니다.
왜 생기는지: MR 템플릿이 develop에만 있고 GitLab은 기본 브랜치(main)의 템플릿만 MR 화면에 채웁니다. CI에도 본문 검사가 없어 어떻게 고쳐도 알림이 없습니다. 팀 구조 문제입니다.
어떻게 해결하는지: 템플릿을 main에도 넣어 MR 화면에서 바로 채워지게 하려고 합니다. https://lab.ssafy.com/s15-final/S15P31E111/-/blob/develop/.gitlab/merge_request_templates/Default.md
요청 사항: 15:59 본문(첨부)으로 되돌려 주실 수 있을까요? 줄인 이유가 있으면 알려 주세요. 템플릿이 길어서라면 템플릿을 줄이는 것도 같이 보겠습니다.
```

## 7. 확인하지 않은 것

- 16:39 수정 이유. Mattermost·개인 대화는 읽지 못했다.
- 14:19 본문 전문. GraphQL `DescriptionVersion` 에서 `diff` 필드를 쓸 수 없고, 시스템 노트는 수정 뒤 판만 준다.
- GitLab 웹 MR 화면 자체. 열지 않았다. 시험 MR 도 만들지 않았다 (쓰기 금지). 근거는 문서, 18.11.5 소스, `templates/merge_requests` 빈 응답이다.
- API·push 옵션으로 MR 을 실제로 만드는 동작. 소스만 읽었다.
- 기본 브랜치를 바꿀 때 Jira 연동(`jira`, `jira-cloud-app`)의 실제 동작.
- 이승현 PC 의 WSL·`glab`·`jq` 설치 여부와 `glab` 버전. 이 PC 는 1.36.0 이다.
- docs.gitlab.com 현재 판의 문구. 응답 200 만 봤다. 문구는 `v18.11.5-ee` 태그에서 읽었다.
- !3~!92 의 생성 시점 본문. 사용 여부는 현재 본문 기준이다. 이승현의 MR 만 수정 이력을 봤다.

[^1]: GitLab `v18.11.5-ee`, `lib/gitlab/template/finders/repo_template_finder.rb:15`. `head_commit` 은 기본 브랜치의 최신 커밋이다.
    ```ruby
    @commit         = @repository.head_commit if @repository&.exists?
    ```
[^2]: GitLab `v18.11.5-ee`, `app/services/merge_requests/build_service.rb:323-334`. 본문이 비었을 때만 `Default` 를 찾고, 없으면 그냥 돌아간다.
    ```ruby
    def assign_description_from_repository_template
      return unless merge_request.description.blank?
      ...
      templates = TemplateFinder.all_template_names(target_project, :merge_requests)
      template = templates.values.flatten.find { |tmpl| tmpl[:name].casecmp?('default') }

      return unless template
    ```
[^3]: GitLab `v18.11.5-ee`, `lib/api/merge_requests.rb:384-386`. API 는 `BuildService` 를 거치지 않는다. `create_service.rb` 에 템플릿 처리가 없다.
    ```ruby
    merge_request = ::MergeRequests::CreateService
                      .new(project: user_project, current_user: current_user, params: mr_params)
                      .execute
    ```
[^4]: origin/develop `66fe017`, `.claude/skills/e111-workflow/scripts/open-mr.sh:232-235`. `labels` 는 항상 보내고, `$a` 는 현재 사용자 id 다 (`:190`).
    ```bash
    {source_branch: $sb, target_branch: $tb, title: $t, description: $d, labels: $l,
     squash: true, remove_source_branch: true}
    + (if $ms then {milestone_id: $ms} else {} end)
    + (if $a then {assignee_id: $a} else {} end)
    ```
[^5]: origin/develop `66fe017`, `.claude/skills/e111-workflow/scripts/check.sh:148,154`. 실행 출력은 `[실패] Jira 이슈 링크(https://ssafy.atlassian.net/browse/S15P31E111-N)가 없다` 다. 본문 항목만 봤다. 전체 실패 수에는 이 조사 워크트리의 브랜치 이름 항목이 섞여 있다.
    ```bash
    if grep -qE "https://$E111_JIRA_SITE/browse/$E111_JIRA_PREFIX-[0-9]+" "$body"; then
    ...
      fail "Jira 이슈 링크(https://$E111_JIRA_SITE/browse/$E111_JIRA_PREFIX-N)가 없다"
    ```

DONE
