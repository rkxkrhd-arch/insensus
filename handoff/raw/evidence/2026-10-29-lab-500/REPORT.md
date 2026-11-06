> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# lab.ssafy.com 500·502 조사 (2026-10-29)

**결론**: [뒷받침] lab.ssafy.com은 오늘 내내 죽어 있지 않았습니다. 14:30~15:53에는 git fetch만 가끔 실패했고, 매번 1분 넘게 기다린 뒤 500이나 502가 왔습니다. 16:34에는 웹과 API 모두 0.1초 만에 502를 냈습니다. **16:40:07부터 정상**이고, 17:02까지 다시 실패하지 않았습니다. [추론] 서버 안쪽(Rails나 Gitaly)이 느려지다가 다시 시작된 모양입니다. 서버 기록이 없어서 원인은 확정하지 못합니다.

출처 줄임말:
- [L] = findings/local-probes-and-transcripts.md
- [G] = findings/gmail.md
- [A] = findings/atlassian.md
- [W] = findings/web.md
- 줄임말 뒤의 숫자는 그 파일의 항목 번호입니다. raw/는 같은 폴더의 원자료입니다.
- "조율 세션"은 Claude 세션 1407f68b입니다.

용어 (이 이름으로만 씁니다):
- **git fetch 500**: `error: RPC failed; HTTP 500 curl 22 …` 다음에 `fatal: expected flush after ref listing`이 나온 실패
- **git fetch 502**: 15:11에 나온 `The requested URL returned error: 502`
- **빠른 502**: 16:34에 0.1초 만에 온 502

## 근거

```
노트북 → nginx(앞단) → Workhorse → Puma(Rails) → Gitaly(저장소)
빠른 502 (16:34)          : Rails까지 못 감. nginx→Workhorse인지 Workhorse→Puma인지는 못 가림
git fetch 500 (14:30·15:52): 뒤가 받았지만 약 1분 뒤 실패. Rails인지 Gitaly인지 못 가림
16:40 이후                 : X-Runtime 헤더 있음 = Rails가 답함
```

**잰 것**
- [직접] 14:30:55에 -139 세션(0149ac88)이 `git fetch origin --quiet`를 실행했습니다. 약 57초 뒤(14:31:52) git fetch 500이 났습니다. [L 1], raw/timeline-all-sessions.txt
- [직접] 조율 세션의 배경 작업 bpdjrs4ok가 15:11:56에 시작했습니다. 출력 파일(15:14:48)에 `fatal: unable to access 'https://lab.ssafy.com/s15-final/S15P31E111.git/': The requested URL returned error: 502`가 있습니다. [L 2]
- [직접] 배경 작업 be1k3arcp가 15:52:21에 시작해 15:53:45 전에 끝났습니다. git fetch 500이 났고 60초를 넘겼습니다. 같은 명령 안의 `glab api`는 바로 뒤에 열린 MR 목록(!53~!58)을 받았습니다. [L 3]
- [직접] 16:34:02에 `glab api …/merge_requests/54`의 출력이 JSON이 아니었습니다(`JSONDecodeError`). [L 4]
- [직접] 16:34:45~16:34:54의 `curl` 결과입니다. 헤더와 본문은 남기지 않았습니다. [L 5]
  - `502 0.115520s /`
  - `502 0.109866s /api/v4/version`
  - `502 0.083008s /-/health`
- [직접] 16:40:07에 `GET /`는 `302`를 받았습니다. `Server: nginx`, `X-Runtime: 0.034822`, `X-Request-Id`가 있었습니다. 16:40:24에 `/-/health`는 `404`를 받았고 X-Runtime은 0.0012였습니다. raw/164006-laptop-root-v.txt, [L 6, 7]
- [직접] 모니터는 16:40:56~17:02:01에 22번 쟀습니다. 22번 모두 `401`이었습니다. X-Runtime은 0.014~0.032초, 전체 시간은 0.09~0.27초였습니다. monitor.log
- [직접] 16:43:45에 `glab api version`은 `"version":"18.11.5"`, `"enterprise":false`를 돌려줬습니다. 16:43:51에 `git ls-remote`는 0.59초 만에 성공했습니다. 16:44에 EC2(AWS 망)에서 잰 값도 정상이었습니다. [L 8–10]
- [직접] 16:52:28~16:52:33에 조율 세션의 `curl /`가 302를 받았습니다. 16:52:39~16:52:45에 `git fetch`가 6초 만에 성공했습니다. 조율 세션 기록
- [직접] 16:45:34에 `/502.html`을 요청하니 nginx가 GitLab 모양 404 페이지를 냈습니다. X-Runtime은 없었고 `ETag: "6a28df23-637"`이 붙었습니다. raw/164534-laptop-page502.txt, 헤더는 raw/body-502page.html

**읽어 낸 것**
- [추론] 빠른 502 때 요청은 Rails까지 가지 못했다고 봅니다.
  - 같은 `/-/health`가 16:40:24에는 Rails의 404를 냈습니다.
  - 이 검사는 Rails 미들웨어가 처리합니다. [W 3]
  - 502는 정상 응답(약 0.10초)만큼 빨리 왔습니다. 시간 초과를 기다린 흔적이 없습니다. 뒤쪽 프로세스가 연결을 받지 않은 것으로 봅니다.
- [추론] git fetch 500 때 서버는 일부는 답했다고 봅니다.
  - `RPC failed`는 git이 POST 요청이 실패할 때 쓰는 문구입니다.
  - `expected flush after ref listing`은 ref 목록이 끝나기 전에 끊겼다는 뜻입니다.
  - 그래서 첫 GET(info/refs)은 통과했고, 다음 POST가 500을 받은 것으로 봅니다.
- [추론] 뒤쪽 무언가가 느려서 시간 제한에 걸렸다고 봅니다.
  - git fetch 500 두 번은 약 57초 뒤와 60~84초 뒤에 왔습니다.
  - GitLab 문서는 "The default Puma timeout is 60 seconds."라고 씁니다 (https://docs.gitlab.com/administration/operations/puma/).
  - 그것이 Rails인지, Gitaly인지, DB인지는 가리지 못합니다.
- [추론] git fetch 502는 약 2분 기다린 뒤 왔다고 봅니다. 같은 명령의 다른 단계는 모두 로컬 작업이라 빨리 끝납니다. 그 명령은 120초 도구 대기를 넘겼습니다. 그 시간은 fetch가 쓴 것으로 봅니다.
- [뒷받침] 서버에 깔린 패키지는 6월 판입니다.
  - GitLab 공지 기준으로 18.11.5는 2026-06-10에 나왔습니다 (https://docs.gitlab.com/releases/patches/patch-release-gitlab-19-0-2-released/).
  - nginx ETag는 "파일 수정 시각-크기"를 16진수로 씁니다. 6a28df23은 2026-06-10 12:50:59 KST입니다. 637은 Content-Length 1591과 맞습니다.

## 타임라인

| 시각 (KST) | 어디서 | 무엇 | 결과 |
|---|---|---|---|
| 08:42–12:40 | 노트북, 조율·작업 세션 | git fetch·push, glab api 수십 번 | 모두 정상 (raw/timeline-gitlab-commands.txt) |
| 10:55:15→10:59:37 | GitLab CI 메일 | pipeline #249503 failed → fixed | 원인 모름, 오늘 일과 연결 근거 없음 [G] |
| 12:40–14:22 | 노트북 | GitLab 호출 없음 | 자료 없음 |
| 12:33–15:05 | Jira·Gmail 연동 | GitLab 알림 공백 | 활동이 없었을 뿐, 장애 근거 아님 [A][G] |
| 14:27:27–14:28:14 | -137·-138 세션 | glab api, `git fetch`(14:28:05, 3초) | 정상 [L] |
| 14:29:52–14:30:49 | 조율 세션 | start-story -139 (fetch 실패 시 멈춤, start-story.sh 90행) | 정상 |
| 14:30:12 | -138 세션 | `git fetch -q` (6초) | 정상 (오류 줄 없음) |
| **14:30:55→14:31:52** | -139 세션 | `git fetch` | **git fetch 500, 약 57초**. 처음 본 실패 |
| 14:50:54, 15:02:20 | -139, 조율 세션 | `git fetch` | 정상 (3초, 6초) |
| 15:04:57–15:05:16 | 조율 세션 | push 새 브랜치 3개 | 정상, Jira 연동 15:05:07–26 [A] |
| 15:05:18–15:06:00 | -137·-138·-139 | fetch, ls-remote, glab | 정상 |
| **15:11:56→≤15:14:48** | 조율 세션 bpdjrs4ok | `git fetch -q` | **git fetch 502, 약 2분 뒤로 추정** |
| 15:27:00–15:32:56 | 조율 세션 | glab으로 MR !56–!58 생성 | 정상 [L][G] |
| 15:39:33 | 이정범 (Jira·Gmail) | -117 / !54에 커밋 6개 push | 정상 [A][G] |
| **15:52:21→≤15:53:45** | 조율 세션 be1k3arcp | `git fetch -q` | **git fetch 500, 60~84초** |
| ≤15:53:45 | 같은 명령 | glab api MR 목록 | 정상 [L 3] |
| 16:05:48–16:05:55 | 이정범 (Jira·Gmail) | push 31c83e2, 댓글 | 정상. 마지막 GitLab 알림 [A][G] |
| 16:34:02→16:34:17 | 조율 세션 | glab api MR !54 | JSON 아님 [L 4] |
| **16:34:45→16:34:54** | 조율 세션 | curl `/`, `/api/v4/version`, `/-/health` | **빠른 502 (0.08–0.12초)**. 마지막 실패 |
| 16:34:54–16:40:07 | — | 관측 없음 | **회복은 이 5분 13초 사이** |
| **16:40:07**–16:40:42 | 노트북 | `/` 302, health 404, version 401, readiness 404, sign_in 200 | **정상, Rails가 답함 (살아난 것을 처음 본 시각)** |
| 16:40:56–17:02:01 | 노트북 모니터 | `/api/v4/version` 22번 | 모두 401, X-Runtime 0.014–0.032초 |
| 16:43:45–16:43:51 | 노트북 | glab version, ls-remote | 18.11.5, 0.59초 성공 |
| 16:44:07–16:44:13 | EC2 (AWS) | sign_in, version | 200, 401 |
| 16:52:28–16:52:45 | 조율 세션 | `curl /`, `git fetch` | 302, 6초 성공 |

## 사실과 다른 곳

- **"오늘 500·502를 낸다"**: [직접] 계속된 상태가 아닙니다. 실패 네 번 사이에 성공이 있습니다(표 참고). 16:40:07부터 정상입니다.
- **"앞단은 응답하고 뒤가 안 받는 모양"**: [추론] 빠른 502에만 맞습니다.
  - "뒤"가 Workhorse인지 Puma인지는 모릅니다. nginx와 Workhorse 둘 다 같은 GitLab 모양 오류 페이지를 낼 수 있습니다 [W 3], [L 12]. 그때 헤더와 본문을 남기지 않았습니다.
  - git fetch 500 때는 뒤가 요청을 받았습니다. 느렸고, 응답이 중간에 끊겼습니다.
- **"git fetch가 502로 실패"**: [직접] 한 번뿐입니다(15:11). 화면에 보인 도구 결과에는 없습니다. 배경 작업 출력 파일 bpdjrs4ok.output에만 있습니다. 16:34의 502는 git이 아니라 curl의 결과입니다.
- **조사자 사이 어긋남**:
  - raw/timeline-net-commands.txt는 14:30:12 -138 fetch를 `ERR`로 적었습니다. [L]은 성공으로 적었습니다.
  - -138 세션 기록을 다시 봤습니다. `is_error=False`였고 git 오류 줄이 없었습니다. `ERR`은 낱말을 맞춰 붙인 표시로 보고 [L]을 따릅니다.
  - raw/timeline-gitlab-commands.txt는 15:11:56과 15:52:21을 `ok`로 적었습니다. 이 값은 도구 호출 상태입니다. fetch 자체는 실패했습니다.
- **[W] 안의 어긋남**: CVE 원인 설명이 출처마다 다릅니다(Org-mode 렌더러 대 정규식). GitLab 공식 글은 "Integer Overflow issue in Regular Expression Compiler"라고 씁니다. 오늘 장애와 직접 관계는 없습니다.

## 경쟁 가설

**(a) 뒤쪽(Rails, Gitaly, DB)이 느려져 60초 안팎에서 끊기고, 다시 시작된 뒤 회복했다**
- 근거:
  - git fetch 500은 약 57초와 60~84초 뒤에 왔습니다. Puma 기본 제한은 60초입니다(문서 확인).
  - 같은 문서에 "502 Gateway Timeout after Puma spins at 100% CPU" 절이 있습니다.
  - 실패 사이에 성공이 섞였습니다.
  - [추론] 빠른 502 뒤 5분 안에 회복했습니다. 재시작 모양입니다.
- 반대이거나 빈 곳:
  - 서버 지표가 없습니다.
  - git fetch 502는 60초보다 오래 걸렸습니다.
  - 회복 뒤 응답 시간은 정상입니다.
  - 누가 재시작했는지, 재시작이 있었는지 모릅니다.

**(b) SSAFY의 점검이나 업그레이드**
- 근거:
  - [직접] 10/21에 CVSS 10 패치가 나왔습니다. 공지는 "upgraded … immediately"를 권합니다. 단일 서버는 "will cause downtime"이라고 씁니다 (https://docs.gitlab.com/releases/patches/patch-release-gitlab-19-5-1-released/, 확인함).
  - [추측] "Puma 부팅 동안 약 2.5분 502"라는 블로그 글이 하나 있습니다 [W 2]. 출처는 약합니다.
- 반대:
  - [뒷받침] 16:43:45의 판은 18.11.5입니다. 패치된 18.11 판은 18.11.13입니다(공지 확인). 패키지 날짜도 06-10입니다. 그래서 16:43 시점에 10/21 패치는 깔리지 않았습니다.
  - 공지를 찾지 못했습니다(Gmail, Jira, 웹).
  - 14:30~15:53의 느린 git 실패는 업그레이드 때 보이는 모양이 아닙니다.
  - 업그레이드 없는 재시작이나 설정 점검은 배제하지 못합니다.
- [직접] 공지는 CVE-2026-110264의 대상을 "all versions from 7.0 before 18.11.13"으로 적습니다. [추론] 그래서 앞으로 업그레이드 점검이 있을 수 있습니다.

**(c) Puma가 죽고 다시 뜨기를 반복했거나, 서버 자원(메모리, 디스크)이 모자랐다**
- 근거:
  - 빠른 502가 `/-/health`에도 났습니다. "connection refused", "instantly" 사례와 같은 모양입니다 [W 4].
  - 문서에 따르면 Puma memory killer는 worker를 재시작합니다. 그동안 잠시 처리 능력이 줍니다(확인함).
  - [추측] 메모리가 모자라면 느림과 죽음이 둘 다 날 수 있습니다.
- 반대:
  - 로그가 없습니다.
  - 빠른 502는 9초 동안 한 번만 봤습니다.
  - 16:40~17:02에는 반복이 없었습니다.

**(d) git 경로 문제와 16:34의 전체 502는 별개 사건이다**
- 근거: 16:34 전에는 git fetch만 실패했습니다. glab API는 15:27~15:30과 15:53에 됐습니다. 16:34에는 웹과 API가 다 실패했습니다. 두 모양이 다릅니다.
- 반대: 둘을 잇거나 가를 서버 기록이 없습니다. 한 사건의 두 단계일 수도 있습니다.

**(e) 망이나 앞단(Azure, nginx) 문제**
- 반대: 모든 실패가 HTTP 상태 코드로 왔습니다. 요청은 nginx까지 닿았습니다. DNS와 TLS는 정상입니다 [L].
- 빈 곳: 실패하던 시각에 다른 망(EC2)에서는 재지 않았습니다.

**(f) 우리 요청이 원인**
- [추측] 가능성은 낮습니다. 우리 요청은 몇 분에 몇 번 수준입니다. 다른 팀이 준 부하는 모릅니다.

## 확인하지 않은 것

- 500·502 응답의 헤더와 본문이 남아 있지 않습니다. 그래서 어느 층에서 끊겼는지 못 가립니다.
- 서버 로그(nginx error.log, gitlab-workhorse, puma, gitaly)는 SSAFY GitLab 관리자만 볼 수 있습니다.
- Mattermost(meeting.ssafy.com)의 공지는 보지 못했습니다. MCP가 없고 로그인이 필요합니다. 가장 먼저 볼 곳입니다. edu.ssafy.com 공지도 로그인이 필요해서 보지 않았습니다.
- 다른 팀도 같은 일을 겪었는지 모릅니다.
- 실패는 노트북(캠퍼스 망)에서만 봤습니다. EC2는 회복한 뒤에만 쟀습니다.
- 시작 시각을 모릅니다. 12:40~14:22에는 자료가 없습니다.
- 빠른 502가 언제 시작했는지 모릅니다. 15:53:45~16:34:02 사이 자료는 16:05의 이정범 push 하나뿐입니다.
- 이정범 커밋 31c83e2:
  - [직접] 커밋 시각은 15:53이고 push는 16:05:48입니다 (조율 세션 16:52:45 git log, [A]).
  - [추측] 15:52 실패와 시각이 겹칩니다. 재시도했는지, HTTPS로 했는지 SSH로 했는지는 본인에게 물어야 합니다.
- Orca 터미널에서 사람이 직접 친 git 명령은 훑지 않았습니다.
- pipeline #249503의 job 로그는 보지 않았습니다.
- 오늘 전에 서버가 어느 판이었는지 모릅니다.

## 우리가 할 일

**(a) 기다림**
- 지금은 기다릴 일이 없습니다. 16:40:07부터 정상입니다. 이 조사의 1분 모니터는 17:03:01에 멈췄습니다.
- 다시 터지면 상태는 한 사람만 봅니다. `GET /api/v4/version` 하나를 5분에 1번 넘지 않게 부릅니다.
- git이 실패하면 2분, 5분, 10분 간격으로 다시 시도합니다. 세 번 실패하면 멈추고 공지를 봅니다.
- 자동 재시도 루프는 쓰지 않습니다. 여러 세션이 동시에 fetch하지 않게 합니다.
- Claude 세션의 git 명령에는 시간 제한을 둡니다. 예: `timeout 90 git fetch -q origin`. [직접] 오늘 120초와 60초 도구 대기에 걸린 일이 한 번씩 있었습니다 [L 2, 3].

**(b) SSAFY 문의 문구 초안** (Mattermost에서 교육 담당이나 반 채널로 보냅니다. 공개 채널에는 서버 판과 CVE 번호를 쓰지 않습니다.)

```
안녕하세요, S15P31E111 팀입니다. 오늘(10/29) 오후 lab.ssafy.com 오류를 알려 드리고 몇 가지 여쭙습니다.

저희가 본 것 (KST)
- 14:30, 15:52 git fetch 실패: error: RPC failed; HTTP 500 / fatal: expected flush after ref listing (1분쯤 기다린 뒤 실패)
- 15:12~15:14 git fetch 실패: The requested URL returned error: 502
- 16:34 웹과 API(/, /api/v4/version) 모두 502 (바로 응답)
- 실패 사이사이 성공도 있었고, 16:40부터는 정상입니다.

여쭙고 싶은 것
- 오늘 서버 쪽 장애나 재시작이 있었는지, 원인을 알 수 있는지
- 10/21 GitLab 보안 패치와 관련해 점검(업그레이드) 일정이 있는지
- GitLab 점검·장애 공지는 어느 채널에서 보면 되는지

저희는 그동안 로컬 커밋으로 작업을 이어 가겠습니다. 감사합니다.
```

**(c) 그동안 쓸 우회**

되는 것:
- 로컬 커밋, 브랜치, rebase는 원격 없이 됩니다. push만 미룹니다.
- 팀원과 나눌 때는 다음처럼 합니다.
  - 보내는 쪽: `git bundle create e111-137.bundle origin/develop..be-feature/S15P31E111-137-screen-ops`
  - 받는 쪽: `git fetch ./e111-137.bundle be-feature/S15P31E111-137-screen-ops:tmp-137`
  - 또는 `git format-patch origin/develop..HEAD`
- 테스트는 로컬 `pytest`로 돌립니다. [추론] 파이프라인은 GitLab이 일을 나눠 줘야 돕니다. 러너가 우리 EC2(`e111-ec2`, raw/timeline-gitlab-commands.txt 09:23:53)여도 같습니다.

안 되는 것:
- SSH는 믿을 만한 우회가 아닙니다.
  - [추론] gitlab-shell은 Puma에게 `/api/v4/internal/allowed`를 묻는다는 공개 보고가 둘 있습니다 [W 6]. 그래서 Puma가 죽어 있으면 SSH도 실패한다고 봅니다.
  - [추론] Gitaly가 느릴 때는 SSH git도 같은 Gitaly를 거칩니다.
  - 우리가 lab.ssafy.com에 SSH를 쓸 수 있는지는 확인하지 않았습니다.

규정을 먼저 확인할 것:
- GitHub 같은 외부 호스트에 프로젝트 코드를 push하는 일.
- 팀 EC2에 임시 bare 저장소를 두는 일.
- [W 7] GitHub 미러는 100MB 넘는 파일에서 실패한 사례가 있습니다.

**다음에 다시 터지면 남길 것**

```
ts=$(date +%H%M%S)
curl -sS -D lab-$ts.headers -o lab-$ts.html \
  -w 'http=%{http_code} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://lab.ssafy.com/users/sign_in | tee lab-$ts.timing
GIT_TRACE_CURL=1 GIT_TRACE_CURL_NO_DATA=1 timeout 90 git ls-remote --heads origin develop 2> git-$ts.trace
```

- 시각(초 단위), 걸린 시간, `Server`, `X-Request-Id`, `X-Runtime`, 본문 `<title>`을 남깁니다. 같은 시각에 EC2에서도 한 번 잽니다.
- 읽는 법:
  - [뒷받침] `X-Runtime`이 있으면 Rails가 답한 것입니다. 16:40 응답에는 있었고, 정적 404에는 없었습니다 [L 6, 12].
  - [추론] 502가 0.1초 만에 오고 `X-Runtime`이 없으면 Rails 앞에서 끊긴 것입니다.
  - [추론] 60초 안팎 기다린 뒤 실패하면 뒤가 느린 것입니다.
  - [추측] `X-Request-Id`가 있으면 Workhorse까지 간 것일 수 있습니다. 문서로 확인하지 않았습니다.
- trace 파일은 남에게 주기 전에 `Authorization` 줄이 가려졌는지 봅니다.

## 조사한 곳

- 소스 관리와 세션 기록: 오늘 이 PC의 Claude 세션(조율 세션, -137, -138, -139, -140), 배경 작업 출력 4개, start-story.sh. Orca 터미널 기록은 보지 않았습니다.
- 노트북 직접 측정: 16:40:06~17:02:01에 30번 (requests.log). 같은 자리 요청 간격은 최소 6초입니다.
- EC2 직접 측정: 16:44에 2번 (curl만). 서버에서 바꾼 것은 없습니다.
- Jira: JQL 여러 개를 돌렸습니다. 장애 언급은 0건입니다 [A].
- Confluence: 404가 납니다. 이 사이트에 설정되어 있지 않습니다.
- Linear: "GitLab", 최근 3일로 찾았고 0건입니다.
- Notion: "lab.ssafy.com GitLab 장애 점검"으로 찾았습니다. 10건이 나왔고 관련은 없습니다.
- Gmail: 10/20부터 점검·장애·SSAFY 관련 검색을 했습니다. 공지가 없습니다 [G].
- 공개 웹: 검색어 약 37개를 썼고 장애 글이 없습니다 [W]. 종합 단계에서 공식 문서 5쪽을 다시 열어 확인했습니다: 패치 19.5.1, 19.0.2, Omnibus MR !3594, Puma, Gitaly timeouts.
- Mattermost: MCP가 없고 로그인이 필요해서 건너뛰었습니다.
- Slack, Datadog: MCP가 인증되지 않았습니다. lab.ssafy.com은 우리 서버가 아니라서 지표도 없습니다.
- 오류 추적, 분석 저장소: 쓸 수 있는 것이 없습니다. SSAFY 것에는 접근 권한이 없습니다.
- 보고서를 쓰기 전에 다음 주장을 원자료와 다시 맞춰 봤습니다: ETag 시각 풀이, start-story.sh 90행, 러너 이름 `e111-ec2`, 16:52 조율 세션 결과, 31c83e2 커밋 시각, 패치 공지의 "18.11.13".

원자료: requests.log(우리 요청 32번 목록), monitor.log, raw/(curl 출력, 세션 기록에서 뽑은 시각표 4개), findings/(조사자 4명의 결과).

## 확신 정도

시각표와 "계속이 아니라 간헐적"이라는 점은 직접 기록으로 확신이 높습니다. 16:43 시점에 10/21 패치가 깔리지 않았다는 점도 판 정보, 공지, 파일 날짜가 맞아서 확신이 높습니다. 빠른 502가 Rails 앞에서 끊겼다는 점은 응답 시간과 `/-/health`로 추론한 것이라 중간입니다. 원인(느림과 재시작, 점검, 자원 문제)은 서버 기록과 Mattermost 공지가 없어서 확신이 낮습니다.

DONE
