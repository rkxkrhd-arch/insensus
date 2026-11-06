> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-181 화면 앱 CI 빌드와 EC2 미리보기 배포 (브랜치 infra-feature/S15P31E111-181-fe-preview)
사용자 승인: EC2 에 올려 확인, MR 생성까지. 인프라 담당은 김상해다. 결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s181/RESULT.md (마지막 줄 DONE, 그 앞에 URL 과 MR URL)

## 사실 (11/06 조사)
- 러너 `e111-ec2` 온라인, 태그 없는 잡 실행. `.gitlab-ci.yml` 은 python 잡뿐. 화면 앱 빌드 1.8초, 2.0MB, `npm ci`·`npm run lint`·`npm run build` 동작.
- 공개 도메인 https://k15e111.p.ssafy.io : `/` 404, `/grafana/` 200. 저장소 nginx 는 `infra/monitoring/ec2/nginx/e111-grafana.conf`, EC2 사본은 certbot 이 TLS 줄을 더해 다르다. 다시 복사하지 말고 EC2 사본의 `location /` 만 고친다.
- 화면 앱은 `location.host/ws` 로 붙고(`frontend/src/net/screenSocket.ts:12`, `:29-30`), 번들 경로는 뿌리 기준이다. 그래서 도메인 뿌리에 올린다.
- 목업이 없다. 백엔드가 없으면 설정 화면과 「연결 중」만 보인다. 미리보기 서버 원본: /tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/preview/server.py. 이것을 저장소 `infra/preview/` 로 옮긴다. 노트북 5199 서버는 건드리지 않는다.
- EC2 접속: `~/.config/e111/ec2.env` (값을 출력·커밋하지 않는다). 기존 구성 `infra/monitoring/ec2/compose.yaml` 을 참고한다.

## 할 일
1. `.gitlab-ci.yml`: `frontend-build` 잡 (node 이미지 버전 고정, lint·build, dist 1주 보관, MR·develop). 기존 잡을 건드리지 않는다.
2. `infra/preview/`: 가짜 서버, compose, README. 데이터가 가짜임을 패널에 적는다. 화면 앱 코드는 고치지 않는다.
3. EC2 수동 배포: 지금 develop 번들로 서비스를 127.0.0.1 포트에 띄우고, EC2 nginx 사본의 `location /` 를 그 포트로 프록시한다. `/ws` 는 WebSocket 업그레이드(같은 파일 grafana 절 참고). 고치기 전에 사본을 백업하고 `nginx -t` 뒤 reload. `/grafana/` 200 을 고친 뒤 확인한다. **sudo 비밀번호가 필요하면 멈추고 RESULT 에 적는다. 비밀번호를 받거나 쓰지 않는다.**
4. CI 자동 배포 잡만 만든다: develop 에서 `frontend/**` 또는 `infra/preview/**` 가 바뀌면 산출물을 rsync 하는 `frontend-deploy` 잡. 변수 `PREVIEW_DEPLOY_KEY` 가 없으면 건너뛴다. **SSH 키를 만들거나, EC2 authorized_keys 를 고치거나, GitLab CI 변수를 설정하지 않는다.** 사람이 할 절차(제한 키 생성, rrsync 등록, 변수 등록)를 README 에 적는다.
5. 검증: 공개 URL 에서 패널, V1, V2, 상태 전환, `/ws` 동작을 Playwright 로 확인한다(11개 상태 스크린샷을 결과 폴더에). `frontend-build` 가 MR 파이프라인에서 도는지 확인한다.
6. 끝나면 `check.sh`, 커밋, `open-mr.sh --reviewer ljb8512 --milestone M3 --estimate 3h --body-file <파일>` 미리보기 뒤 `--apply`, 라벨 infra·feature. 티켓 기록 tickets/S15P31E111-181.md, README 목록. merge 는 하지 않는다.

## 규칙
CLAUDE.md, .claude/rules/evidence.md 를 따른다. 커밋 `[infra-feature] 요약 (S15P31E111-181)`, Claude 서명 금지. Pi 접속 금지. 개인 도구 이름·개인 경로를 MR 에 쓰지 않는다. 보고: 결론 → 근거 → 지시와 다르게 한 것 → 확인하지 않은 것. EC2 를 되돌리는 명령도 RESULT 에 적는다.
