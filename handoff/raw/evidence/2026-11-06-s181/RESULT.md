> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-181 결과 (2026-11-06)

## 결론

develop 화면을 공개 주소에서 볼 수 있고, MR !89 를 열었다. merge 는 하지 않았다.
`frontend-build` 는 MR 파이프라인에서 pass 다. 자동 배포 잡은 준비만 했고, 키를 등록하기 전에는 돌지 않는다.
sudo 비밀번호는 필요 없었다. EC2 의 `sudo -n` 이 통과했다.
FE 보고(-185)는 확인한 결과 설정 한 줄을 고쳐야 했다. `frontend-deploy` 의 `changes` 에 `backend/control/device_link.py` 를 더해 push 했다 (`3375ed6`).

## 근거

### 지시한 일

| 할 일 | 결과 | 근거 |
|---|---|---|
| CI `frontend-build` | MR 파이프라인 #274388 (`3375ed6`) pass, 11.9초, 러너 e111-ec2. 앞선 #274256 (`6b274a3`) 도 pass. dist 1주 보관 | `.gitlab-ci.yml:55,57,65`, `mr_pipeline_3375ed6.txt`, `mr_pipeline.txt` |
| 가짜 서버 | 상태 11개, 패널에 가짜 표시와 화면 조건. 화면 앱·백엔드 코드 변경 0 | `infra/preview/server.py:96,140,142`. `git diff --name-only origin/develop HEAD` 에 `frontend/`, `backend/` 없음 |
| 800x480 패널 | iframe 800x480, `scale(.6, .6667)`, 480x320 프레임. 재어 보니 안쪽 창 800x480, 표시 480.0x320.0 | `infra/preview/server.py:136-137`, `verify_summary.txt` |
| EC2 배포 | 컨테이너 127.0.0.1:8090, nobody, read-only, 128MB. 번들은 develop `6cc7930` | `infra/preview/compose.yaml:16,19,20,23` |
| EC2 nginx | 백업 뒤 `location /` 교체, `location = /ws` 추가, `nginx -t` 통과, reload | `nginx_change.txt` |
| `/grafana/` | 수정 전후 응답 동일 (아래 표) | `public_before.txt`, `public_after.txt` |
| 자동 배포 잡 | 키 없으면 잡 없음, 있으면 잡 있음 (CI lint dry-run). MR 파이프라인에는 없음. 키·authorized_keys·CI 변수는 안 건드림 (authorized_keys mtime 10/28 그대로) | `.gitlab-ci.yml:163,184-185`, `infra/preview/README.md:79` |
| Playwright | 공개 주소, 창 800x480, V1·V2 각 11개 상태와 설정. page error 0, 실패 요청 0, 응답 4xx·5xx 0 | `verify.json`, `shots_800x480/` (24장) |
| 패널 | 창 1280x720. 입장과 상태 버튼 11개를 실제 마우스 좌표로 눌렀다. 서버 값이 V1·V2 양쪽에 나왔다 | `panel/` (12장), `verify_summary.txt` |
| `/ws` | 101. 상태 변경 없이 75.1초 유지, ping 3회 (nginx 기본 60초를 넘겼다). 그 뒤 상태 변경 도착 | `ws_hold.txt` |
| MR | !89, 라벨 infra·feature, M3, 리뷰어 ljb8512, 예상 3h, mergeable | 아래 URL |
| 티켓 | `tickets/S15P31E111-181.md`, README 목록 | 저장소 밖 |

| 주소 | nginx 수정 전 | 수정 후 |
|---|---|---|
| `/grafana` | 301 | 301 |
| `/grafana/` | 302 → `/grafana/login` | 302 → `/grafana/login` |
| `/grafana/login` | 200 | 200 |
| `/grafana/api/health` | 200 | 200 |
| `/grafana/api/live/ws` (비로그인) | 401 | 401 |
| `http://…/grafana/` | 301 | 301 |
| `/` | 404 | 200 |
| `/ws` (업그레이드) | 404 (업그레이드 없이 잰 값) | 101 |

### FE 보고 (-185)

`bc561d5` 는 로컬에도 원격에도 없다. 그래서 보고서 코드를 임시 복사본에 넣고 `frontend-build` 와 같은 이미지·명령으로 돌렸다 (`fe185_sim.txt`).

| 경우 | build | 번들 값 |
|---|---|---|
| -185 없음, 저장소 전체 (오늘 develop) | pass | 없음 |
| -185 있음, 저장소 전체, 오늘 파일 (`backend/control/device_link.py:24` = 10.0) | pass | 10 |
| -185 있음, 저장소 전체, -168 파일 (20.0) | pass | 20 |
| -185 있음, `frontend` 만 받음 | fail (`ENOENT`) | 없음 |
| -185 있음, 상수 이름 변경 | fail (「찾지 못했다」) | 없음 |

- **전체 체크아웃: 설정 변경 없음.** 저장소에 `GIT_STRATEGY`·sparse 설정이 없고, 잡은 저장소를 통째로 받는다 (로그 `Checking out 3375ed66`). 깊이 20 은 커밋 이력만 줄인다. 일부만 받는 설정을 넣지 말라고 주석을 달았다.
- **`frontend-build` 조건: 설정 변경 없음.** `changes` 가 없어 모든 MR·develop 에서 돈다 (`.gitlab-ci.yml:66-68`). 일부러 안 걸었다. 걸면 `frontend-deploy` 의 `needs` 가 잡을 못 찾는 경우가 생긴다.
- **`frontend-deploy` 조건: 고쳤다.** `.gitlab-ci.yml:185`. 이 줄이 없으면 -168 처럼 한도만 바꾼 merge 에서 미리보기가 옛 값으로 남는다.
- **`frontend-deploy` 자체는 `device_link.py` 를 안 읽는다.** dist 는 산출물로 받고, `infra/preview` 파일만 체크아웃에서 쓴다.
- **-185 없이도 돈다.** 위 표 첫 줄과 파이프라인 #274388 이 근거다. 스크립트에 그 파일을 요구하는 검사를 넣지 않았다.

### 화면 앱에서 본 것 (고치지 않았다, FE 담당)

- 800x480 에서도 V1 설정 화면이 잘린다. 뿌리 `scrollHeight` 515, 창 480 (`verify_summary.txt`, `shots_800x480/V1_800x480_00_설정.png`). 입장 줄은 프레임 안이라 누를 수 있다.
- V1 대기열 2명일 때 2번째 승인 버튼이 영역 밖이다 (`panel/panel_09_진행자_대기열_2명.png`).
- V2 는 「참여자 세션 전」과 「참여자 대기」, 「진행자 세션 전」과 「진행자 세션 중」 화면이 픽셀까지 같다 (`verify_summary.txt` 의 sha).
- 화면 문구에 PTT 가 남아 있다 (「PTT 눌러서 발언 요청」). 저장소 용어 규칙은 "버튼"이다 (`CLAUDE.md` 3절).

## 지시와 다르게 한 것

1. **서버를 그대로 옮기지 않았다.** 공개 주소에 맞지 않는 곳을 고쳤다: 하트비트 20초(`infra/preview/server.py:27`), 메시지 크기 제한, 없는 상태 404, 끊긴 소켓이 다른 화면을 안 막게 함, 받은 명령을 메모리에 안 쌓음. `/__state` 는 GET 에서 POST 로, `/__names` 응답은 `{names, current}` 로 바꿨다. 그래서 옛 `shots.py` 는 이 서버에 안 맞는다.
2. **계약에 맞게 값을 고쳤다.** 세션 전에는 `sessionElapsedSec` 를 안 보낸다(`server.py:66-67`, 정본 `backend/device/screen_ws.py:632`). 그래서 V1 「세션 전」은 0:00, 「세션 중」은 2:14 로 갈린다. `seq` 증가와 진행자 쪽 `fromRole` 도 맞췄다.
3. **저장소 nginx 파일과 monitoring README 도 고쳤다.** 지시는 EC2 사본만 말했다. 저장소가 「`/` 는 404」로 남으면 문서대로 복사한 사람이 미리보기를 지운다. EC2 사본은 지시대로 다시 복사하지 않았다. `location /` 교체와 `/ws` 블록 외에 주석 2줄이 더 들어갔다.
4. **CI 변수가 하나가 아니라 셋이다.** `PREVIEW_DEPLOY_USER`, `PREVIEW_DEPLOY_KNOWN_HOSTS` 를 더했다. EC2 사용자를 저장소에 안 넣는 규칙(`infra/monitoring/README.md:39`)과 호스트 키 검증 때문이다. 건너뛰는 조건은 지시대로 `PREVIEW_DEPLOY_KEY` 하나다.
5. **테스트를 더했지만 CI 에서 안 돈다.** `infra/preview/tests` 17 pass (로컬). 기존 잡을 건드리지 말라는 지시를 지켰다. MR 리뷰 포인트에 적었다.
6. **`/grafana/` 200 은 넘겨받은 200 이다.** 비로그인이면 `/grafana/` 는 302 이고 `/grafana/login` 이 200 이다. 수정 전에도 같았다.
7. **스크린샷은 11장보다 많다.** V1·V2 각 12장(설정 포함)과 패널 12장이다.
8. **조사 제안 하나를 안 넣었다.** 「눌림 없는 800x480 원본을 옆에 둔다」는 추가 지시와 수정본에 없어서 뺐다.
9. **접속 값을 한 번 출력했다.** 첫 ssh 명령이 zsh 오류를 내면서 EC2 사용자·호스트·키 파일 경로가 이 세션 출력에 찍혔다. 키 내용은 아니다. 커밋·MR 에는 없다. 그 뒤로는 값을 내지 않는 래퍼로 접속했다.
10. **더 한 일.** 결정 기록 `decisions/2026-11-06-fe-preview-root-and-size.md` 를 썼다. MR 본문을 파이프라인 결과와 -185 내용에 맞춰 두 번 고쳤다.

## 사람이 할 일

1. 자동 배포를 켠다: 제한 키 생성, rrsync 등록, CI 변수 셋 등록. 절차는 `infra/preview/README.md:79` 아래다.
2. `server.py`·`compose.yaml`·`Dockerfile` 이 바뀌면 EC2 에서 `cd /srv/e111-preview && sudo docker compose up -d --build`. 배포 키는 재시작을 못 한다.
3. 키를 등록하기 전에는 -185·-168 이 merge 되어도 미리보기가 안 바뀐다. 손으로 올린다 (`infra/preview/README.md` "손으로 배포").
4. `/spend`, 리뷰, merge. Jira 는 이미 In Progress 다 (조회만 했다).

## EC2 되돌리기

실행해 보지는 않았다. 끝나면 `/` 가 다시 404 다.

```bash
sudo cp -a /etc/nginx/sites-available/e111-grafana.conf.bak.20261106-023819 /etc/nginx/sites-available/e111-grafana.conf
sudo nginx -t && sudo systemctl reload nginx
cd /srv/e111-preview && sudo docker compose down --rmi local
cd / && sudo rm -rf /srv/e111-preview
```

EC2 에 더한 것은 `/srv/e111-preview`, 컨테이너 `e111-preview-preview-1`, 이미지 `e111-preview-preview:latest`, nginx 사본 변경, 백업 파일 하나다. Grafana·Loki·Alloy 컨테이너는 그대로다 (Up 8 days).

## 확인하지 않은 것

- **`frontend-deploy` 실제 실행.** 키가 없다. 대신 EC2 의 실제 `rrsync -wo` 에 같은 옵션을 넣어 봤다 (`rrsync_sim.txt`): 쓰기와 옛 파일 삭제는 통과, 읽기·셸 명령·폴더 밖 쓰기는 막혔다. 이 모의는 ssh 를 빼고 EC2 의 rsync 3.2.7 로 돌렸다. 실제 ssh 강제 명령, File 형식 변수, 잡 이미지의 rsync 3.5.0 조합은 안 돌렸다. 컨테이너에서 EC2 ssh 포트까지 닿는 것은 봤다.
- **`changes` 가 develop 에서 `device_link.py` 변경에 반응하는지.** lint dry-run 은 그 변경으로 돌린 것이 아니다. 잡은 develop 에서만 생겨 merge 전에는 못 본다.
- **develop 파이프라인의 `frontend-build`.** merge 뒤 처음 돈다.
- **실제 -185 코드.** `bc561d5` 가 로컬·원격에 없다. 시뮬레이션은 보고서 발췌(`vite.config.ts`)로 했고, `src/config/floor.ts` 등 나머지는 안 봤다. -185 가 올라오면 그 MR 파이프라인의 `frontend-build` 가 실제 확인이다.
- **Pi 의 실제 CSS 뷰포트.** 800x480 은 `infra/os-install.md:236` 의 10/15 기록이다. Pi 에 접속하지 않았다.
- **로그인한 Grafana.** 로그인하지 않았다. 대시보드와 `/grafana/api/live/ws` 101 은 안 봤다. 비로그인 응답만 비교했다.
- **`/` 첫 요청 404.** reload 직후 한 번 404 였고, 곧바로 이어진 요청들은 200, 약 50초 뒤 30/30 200 이다. 원인은 이전 nginx 워커로 보지만 의견이다.
- **그 밖.** 사용자 웹 브라우저(Playwright Chromium 151 로만 봤다), 휴대전화 폭 패널, 동시 접속 부하, 컨테이너 실제 메모리, 본인 GitLab 계정의 CI 변수 등록 권한.

URL: https://k15e111.p.ssafy.io/__panel
MR: https://lab.ssafy.com/s15-final/S15P31E111/-/merge_requests/89
DONE
