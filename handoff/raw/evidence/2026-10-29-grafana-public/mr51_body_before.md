> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-123
- 관련 요구사항: 없음 (개발 도구)
- ⚠️ **!44(-115) 위에 쌓은 MR입니다.** 대상 브랜치를 `infra-feature/S15P31E111-115-grafana-logs`로 두어 이 MR의 변경만 보이게 했습니다. !44가 develop에 머지되면 이 MR의 대상을 develop으로 바꾸겠습니다. 그 전에는 머지하지 말아 주세요.

## 작업 내용

팀원이 키와 ssh 터널 없이 브라우저로 Grafana를 보게 합니다. 주소는 `https://k15e111.p.ssafy.io/grafana/`이고, 도메인 뿌리(`/`)는 다른 개발 도구용으로 비워 둡니다.

- `infra/monitoring/ec2/nginx/e111-grafana.conf` (새 파일): EC2에 apt로 까는 nginx 설정. `/grafana/`만 `127.0.0.1:3000`으로 넘기고, 실시간 갱신용 웹소켓 헤더를 따로 둡니다. `/`는 404. TLS 줄은 `certbot --nginx`가 EC2 사본에 넣습니다.
- `infra/monitoring/ec2/compose.yaml`: Grafana를 `/grafana/` 하위 경로로 열고(`GF_SERVER_ROOT_URL`, `GF_SERVER_SERVE_FROM_SUB_PATH`), 비밀번호 규칙을 켭니다(12자 이상, 대·소문자·숫자·기호). Grafana는 계속 127.0.0.1에만 열립니다.
- `infra/monitoring/ec2.env.example`: `GRAFANA_ROOT_URL` 이름만 더함(값 없음).
- `infra/monitoring/README.md`: "공개 주소" 절. 여는 순서(비밀번호부터 바꾸기 → nginx·certbot → 80·443 열기 → 인증서 → 확인)와 닫는 법. 터널 주소가 `/grafana/`로 바뀐 것도 고침.

## 완료 조건 (AC)

- [x] `https://k15e111.p.ssafy.io/grafana`로 로그인 화면이 열린다 — EC2에 아직 안 깔았습니다. 머지 전에 깔고 확인하겠습니다
- [x] 인증서는 Let's Encrypt, 자동 갱신 — 위와 같음
- [x] Grafana는 127.0.0.1:3000에만 열고 nginx가 `/grafana/`만 넘긴다. 웹소켓 헤더 있음
- [x] 하위 경로 설정과 비밀번호 규칙
- [x] 열기 전에 admin 비밀번호를 바꾼다 (README 순서 2, 비밀번호는 파일·명령줄에 넣지 않음)
- [x] README: 공개 주소, 여는 법·닫는 법, 터널 주소 변경

## 검증

- 노트북 Docker: compose와 nginx 컨테이너(HTTP)로 붙여 봤습니다. `/grafana/` 로그인 화면, `/grafana/api/health`, `/grafana` → `/grafana/` 넘김, `/` 404를 확인했습니다.
- EC2 실기는 아직입니다. 지금 EC2의 ufw는 22번만 열려 있고, 80·443·3000은 닫혀 있습니다(10/28 확인).

## 리뷰 포인트

1. **공개해도 되는가.** 로그인 화면이 인터넷에 열립니다. 비밀번호는 바꿨고 규칙도 켭니다. 그래도 팀 안에서만 볼 것이라면 SSAFY 망 IP로만 열어 두는 것도 방법입니다.
2. **nginx를 컨테이너가 아니라 EC2에 apt로 깝니다.** certbot의 자동 갱신(systemd 타이머)을 그대로 쓰려는 것입니다. 그래서 EC2의 nginx 설정 사본은 이 파일과 달라집니다(certbot이 TLS 줄을 넣음).
3. SSAFY 쪽 보안 그룹이 80·443을 막고 있으면 인증서 발급이 실패합니다. 그때는 SSAFY에 열어 달라고 해야 합니다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
