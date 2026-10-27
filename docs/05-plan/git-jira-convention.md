# Git · Jira 컨벤션 (S15P31E111)

- 작성일: 2026-10-13 · 기존 두 문서(일반판 + GitLab×Jira 자동연동판)를 합쳐 우리 프로젝트에 맞게 고친 것
- 이슈: **Jira** (ssafy.atlassian.net, 프로젝트 키 `S15P31E111`, 10/13 확인)
- 코드: **SSAFY GitLab** (lab.ssafy.com/s15-final/S15P31E111) — GitHub 사용 불가 (명세서)
- 브랜치·커밋·MR에 **Jira 이슈 키**를 넣으면 Jira 이슈의 Development 패널에 자동 연결된다 (이전 프로젝트에서 실측, 동기화 최대 약 1분)

## 0. 시작 전에 할 일 (Maintainer)

- [x] GitLab 기본 브랜치 `main` (10/13. 처음 생긴 `master`는 삭제됨)
- [x] `main`에서 `develop` 분기 (10/14. 10/13에 만든 `dev`는 Git Flow 이름에 맞춰 `develop`으로 교체하고 삭제)
- [x] `main`, `develop` 보호 브랜치: push = No one, merge = Developers + Maintainers (10/13)
- [x] MR 기본값: Squash commits 켜짐, 병합 후 source branch 삭제 켜짐 (10/13)
- [x] `Settings > Integrations > Jira issues` 연동 (10/13). Jira Cloud 범위 지정 API 토큰(scope: `read:jira-work`, `write:jira-work`, `read:jira-user`)이라 **Jira API URL에 `https://api.atlassian.com/ex/jira/<cloudId>`를 넣어야 동작**한다. 자동 상태 전환은 끔 (상태는 §7대로 직접 옮김)
- [x] Jira 프로젝트 키 확인: `S15P31E111` (10/13)

## 1. 라벨 — 담당 부분 × 작업 분야

**담당 부분** (팀 구성과 1:1, 레포 폴더와 1:1)

| 라벨 | 담당 | 레포 폴더 | 포함하는 일 |
|---|---|---|---|
| `be` | 상해, 이정범 | `backend/` | MQTT·발언권·오케스트레이터, WS API, 재생 큐, **GPIO(버튼·LED)** |
| `ai` | 권준선, 차서영 | `ai/` | MT(gemma 이식·용어집), ASR, TTS, 모델 래퍼, 성능 측정 |
| `infra` | 손정민 | `infra/` | OS 이미지·버전 고정, systemd, 배포 스크립트, SoftAP·mosquitto 설정, **전원·하드웨어 구성** |
| `fe` | 이승현 | `frontend/` | React 키오스크 UI |
| `common` | 전원 | `docs/` | 요구사항, 회의록, 공통 설계 문서, 발표 자료 |

> 기존 문서의 `hw`는 사람이 아니라 영역이라 쓰지 않는다. GPIO 코드는 `be`, 전원·배선·케이스는 `infra`. `de`는 `infra`로 바꿨다.

**작업 분야**: `feature` `fix` `refactor` `test` `docs` `chore`

**분류** = `{담당}-{분야}` (예: `be-feature`, `ai-docs`, `infra-chore`, `common-docs`)

## 2. 이슈 (Jira) — 에픽과 스토리만

| | 에픽 (Epic) | 스토리 (Story) |
|---|---|---|
| 의미 | 기능 덩어리 (명세서 기능 단위) | 실제로 하는 일 |
| 크기 | 며칠~몇 주, 여러 명 | 1~2일, 한 명 |
| 생성 위치 | 타임라인 | 스프린트 |
| 브랜치 | ❌ | ⭕ 스토리에서만 |
| 스토리 포인트 | ❌ | ⭕ 1, 2, 3, 5, 8 (8 초과 시 분할) |

- 활성 스프린트에 에픽을 만들지 않는다
- 스토리는 반드시 **Parent에 에픽 지정**
- 제목
  - 에픽: `{기능명}` (예: `발언권 제어`)
  - 스토리: `[{담당}] {스토리명}` — 담당은 소문자 (예: `[be] 발언권 서버 승인·회수 로직`)
- Assignee: 작업자 1명

### 에픽 목록 (명세서 기능 단위)

에픽은 사람이 아니라 **명세서 요구사항 묶음**으로 만든다. 최종 점검이 "요구사항이 전부 구현됐는가"이므로, 에픽 진척도가 곧 [traceability.md](../01-requirements/traceability.md) 진척도가 된다.

| 에픽 | 키 | 요구사항 | 주 담당 |
|---|---|---|---|
| 온디바이스 통역 파이프라인 | S15P31E111-1 | F-01, F-02, F-03, F-13, N-02 | ai |
| 1:N 브로드캐스트 | S15P31E111-2 | F-04, F-05, F-06 | be |
| 발언권 제어 | S15P31E111-3 | F-07, F-09 | be, fe |
| 오프라인 무선망 · 끊김 감지 | S15P31E111-4 | F-12, F-14, N-03 | be, infra |
| 버튼 · LED | S15P31E111-5 | F-08 | be, infra |
| 단말 화면 · 설정 | S15P31E111-6 | F-10, F-11 | fe |
| 단말 이미지 · 배포 · 전원 | S15P31E111-7 | N-05, N-07, N-08 | infra |
| 실환경 검증 · 시연 | S15P31E111-8 | N-04, N-06 | 전원 |
| 문서 · 멘토링 | S15P31E111-9 | — | common |

### 스토리 본문

```markdown
관련 요구사항: F-07, F-09

## 배경
왜 이 작업이 필요한지 1~2줄

## 완료 조건 (AC)
- [ ] ...
- [ ] ...
- [ ] (해당되면) test-plan.md의 T-FLOOR-01 통과
```

- AC는 3~5개. `버튼 만들기` 같은 잔업은 이슈로 만들지 말고 AC 체크박스로
- MR 설명에 AC를 그대로 붙이면 리뷰 체크리스트가 된다
- **조사·측정 작업도 스토리**로 만든다 (Pi 도착 전 작업이 많음). AC에 산출물을 적는다
  - 예) `[ai] Pi 5 LiteRT-LM 디코드 속도 측정` — AC: 측정표를 `docs/04-architecture/latency-budget.md`에 기록 / 버전 고정표 갱신

### 스토리 쪼개기 기준

"머지하면 이 스토리는 끝났다"고 말할 수 있는 크기.

| ❌ | 이유 | ⭕ |
|---|---|---|
| 발언권 버튼 만들기 | 혼자서는 의미 없음 | 스토리의 AC로 |
| 발언권 기능 개발 | 5일짜리, 브랜치가 너무 오래 뜸 | 서버 로직(be) / 단말 상태 머신(be) / 대기열 UI(fe) / LED 연동(be) 4개로 분리 |

## 3. 스프린트

- 1주, **월요일 시작** — [roadmap.md](roadmap.md)의 W1~W7과 같다
- **금요일 멘토링 = 스프린트 리뷰.** 멘토링 전에 이번 주 Done 스토리와 traceability 상태를 정리하고, 결과를 [meetings/](../meetings/)에 기록한다

## 4. 브랜치

- 형식: `{분류}/{이슈키}-{짧은설명}` (짧은설명은 영문 kebab-case)
  - 예) `be-feature/S15P31E111-12-floor-server`, `ai-test/S15P31E111-20-litert-benchmark`, `common-docs/S15P31E111-3-mentoring-02`
- `develop`에서 분기 → `develop`으로 MR. `develop` → `main`은 마일스톤(중간·최종 점검) 때만
- 이슈 키를 브랜치에 넣는 이유: 브랜치가 Jira 개발 패널에 바로 뜨고, 커밋에 키를 빼먹어도 연결이 유지된다
- 스토리 1개 = Orca 워크트리 1개 = 브랜치 1개. `start-story.sh <키> <분류> <slug> --orca`로 만들고, develop·main 체크아웃에서는 파일을 고치지 않는다. Claude Code 훅(`.claude/hooks/e111_guard.py`)이 검사한다 → [dev-env.md](dev-env.md) 6절

## 5. 커밋

- 형식: `[{분류}] {요약} ({이슈키})`
  - 예) `[be-feature] 발언권 요청 대기열 구현 (S15P31E111-12)`
- 키는 메시지 어디에 있어도 인식되지만 **끝에 괄호로 통일**

## 6. Merge Request

- 제목: `[{분류}] {제목} ({이슈키})`
- 설명: **템플릿 [`.gitlab/merge_request_templates/Default.md`](../../.gitlab/merge_request_templates/Default.md)** 를 쓴다. 관련 이슈 → 작업 내용 → AC → 검증 → 리뷰 포인트 → 체크리스트 순서
  - GitLab은 **기본 브랜치(`main`)에 있는 템플릿**만 MR 화면에 띄운다. `main`에 들어가기 전까지는 파일 내용을 복사해서 쓴다
- 라벨: **담당 1개 + 분야 1개** (§1). 예) `~be ~feature`, `~common ~docs`
- 마일스톤: 그 작업이 완성에 기여하는 마일스톤 하나 (§6-1)
- 시간 추적: 만들 때 `/estimate`, 병합 전에 `/spend` (§6-2)
- Reviewers: 코드·문서 MR 모두 **1명 승인** (10/21 변경, 전에는 코드 MR 2명)
  - SSAFY GitLab(무료 판)은 필수 승인 수를 강제하지 않고 리뷰어 칸에도 한 명만 들어간다. 팀 규칙으로 지킨다
- Assignee: 작업자
- 리뷰: Changes 탭에서 줄 코멘트 → **Start a review**로 묶어 제출
- 병합: **Squash commits** ✅, **Delete source branch** ✅

### 6-1. 마일스톤

[roadmap.md](roadmap.md)의 마일스톤을 GitLab Milestones에 그대로 만들었다. 각 마일스톤 설명에 완료 기준과 요구사항 ID가 있다.

| 마일스톤 | 기간 | 명세 단계 | 완료 기준 요약 |
|---|---|---|---|
| M0 기반 고정 | 10/12 ~ 10/16 | 선행 검증 | 버전 고정표, 전원 검증, 인터페이스 계약 v1 |
| M1 중간 점검 | 10/19 ~ 10/30 | ①② | Pi 5에서 gemma-translator, 1단말 E2E |
| M2 2단말 실통역 | 11/2 ~ 11/4 | ③ | 1:N 브로드캐스트, 자기 발화 필터 |
| M3 발언권·대기열 | 11/5 ~ 11/10 | ④ | 발언권·대기열·화면 표시, T-FLOOR |
| M4 버튼·LED·무선망 | 11/11 ~ 11/13 | ⑤ | 버튼·LED, SoftAP, 이탈 경고, 10대 부하 |
| M5 실환경·최종 점검 | 11/16 ~ 11/30 | ⑥ | 소음·야외, 30분 시연, 요구사항 전부 |

- MR마다 마일스톤 하나를 붙인다. 마일스톤 화면의 진척률(병합된 MR 비율)과 시간 합계가 곧 그 마일스톤의 진행 상황이다
- 마일스톤이 끝나면 `develop` → `main` MR을 만든다 (§4). 그 MR에도 같은 마일스톤을 붙인다
- 날짜가 바뀌면(예: 중간 점검 날짜 확정) roadmap.md와 GitLab 마일스톤을 함께 고친다

### 6-2. 시간 추적

MR 설명이나 코멘트에 quick action을 쓴다. 단위: `m` `h` `d`(8h) `w`(5d).

| 언제 | 명령 | 예 |
|---|---|---|
| MR 만들 때 | `/estimate <예상>` | `/estimate 3h` |
| 작업할 때마다 또는 병합 전 | `/spend <실제>` | `/spend 1h30m` |
| 잘못 적었을 때 | `/remove_estimate`, `/spend -<시간>` | `/spend -30m` |

- Jira 스토리 포인트는 크기(상대값), GitLab 시간은 실제 걸린 시간이다. 금요일 스프린트 리뷰에서 둘을 비교해 다음 주 계획을 조정한다

## 7. Jira 상태 동기화

- GitLab `Closes #12`는 GitLab 이슈 전용이라 Jira 이슈는 닫히지 않는다. GitLab Issues는 쓰지 않는다
- 기본: MR 생성 → Jira `In Progress`, MR 병합 → Jira `Done` (**작업자가 직접 이동**). 우리 Jira 워크플로에는 `In Review`가 없다
- GitLab Jira 연동의 **자동 전환은 쓰지 않는다** (10/13 결정). 자동 전환은 `Closes` 키워드가 있는 MR이 **기본 브랜치(`main`)에 병합될 때만** 동작하는데, 우리는 `develop`에 병합하고 `main`은 마일스톤마다 병합한다. M1처럼 2주짜리 마일스톤이면 끝난 스토리가 스프린트 종료 때 미완료로 집계된다
- Smart Commit(`S15P31E111-12 #close`)은 우리 인스턴스에서 활성화 여부 미확인 → 1건 테스트 후 사용

### 자동 연동이 안 될 때 (수동 규칙)

SSAFY GitLab은 Integrations가 막혀 있는 경우가 있다 (404). 그럴 때는 아래를 손으로 지킨다.

- 브랜치·커밋·MR 규칙은 위와 똑같이 유지 (나중에 연동되면 그대로 연결됨)
- Jira 스토리 코멘트에 MR URL을 붙여 양방향 링크 유지
- `In Review`로 옮길 때 MR 링크가 달려 있는지 확인

## 8. GitHub ↔ GitLab 용어

| 항목 | GitHub | GitLab |
|---|---|---|
| 병합 요청 | Pull Request | **Merge Request (MR)** |
| 이슈 자동 종료 | `Closes #12` | GitLab 이슈 전용 — 우리는 Jira에서 종료 |
| Squash | Squash and merge | 병합 시 Squash commits 체크 |
| 브랜치 자동 삭제 | 수동 | Delete source branch 체크 |

## 기존 문서에서 바꾼 점

| 바꾼 점 | 이유 |
|---|---|
| 프로젝트 키를 `S15P31E111`로 통일 | 원문에 `S15P21E204`, `S15P11E204`, `S15P11E205`, `DRIP`가 섞여 있었음 |
| 브랜치에 이슈 키 추가 (`{분류}/{키}-{설명}`) | 두 문서의 브랜치 규칙이 서로 달랐음. 키가 있어야 브랜치까지 자동 연결 |
| 담당 라벨에 `infra`, `common` 추가, `hw`·`de` 제거 | 팀에 인프라 담당이 있고, 문서·회의록은 공통 작업 |
| 에픽을 명세서 기능 단위로 고정, 스토리에 `관련 요구사항` 추가 | 최종 점검 기준(요구사항 충족)과 바로 연결 |
| 조사·측정도 스토리로 | Pi 도착 전 작업 대부분이 조사·측정 |
| docs MR 승인 1명 | 6명·6주에서 리뷰 병목 방지 |
| 코드 MR도 승인 1명 (10/21) | 2명을 기다리는 동안 다음 작업을 열린 MR 위에 쌓게 됐고, 앞 MR이 squash로 병합되자 뒤 MR이 충돌했다(!6·!7) |
| 금요일 멘토링 = 스프린트 리뷰 | 정기 멘토링 일정과 맞춤 |
| 기준 브랜치 `main` + `develop` 확정, 둘 다 보호 | 직접 push를 막고 MR로만 병합 |
