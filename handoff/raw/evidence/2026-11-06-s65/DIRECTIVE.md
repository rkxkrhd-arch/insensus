> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-65 외부 접속 차단 설정
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s65/RESULT.md (마지막 줄 DONE). 인프라 담당은 11/06부터 김상해다(손정민님 이탈). 끝낸 작업의 작성자는 그대로 둔다.
먼저 `twg jira workitem get S15P31E111-65 --site ssafy.atlassian.net` 로 AC 를 읽는다(읽기만). 기존 `infra/` 와 `infra/scripts/README.md`, `infra/device-config.md`, `infra/version-pin.md` 를 읽고 그 관습을 따른다. 요구사항 원문은 `git show c3be2bb^:docs/01-requirements/srs.md`.

## 이번 범위
끄는 항목(Pi Connect, NM 연결성 검사, timesyncd, apt 타이머, Chromium 백그라운드 요청)을 멱등 스크립트와 되돌리기로 만든다. 개발망 프로필 방침은 AC 대로 적는다. 외부 접속 0건 확인 절차와 도구(ss, tcpdump 필터, 로그 판정 스크립트)를 만든다. 판정 스크립트는 표본 입력으로 시험한다. 실제 0건 측정은 Pi 몫이다. 시간 동기가 꺼질 때 단말 간 시계 비교(-183 로깅)에 미치는 영향을 적는다.

## 공통
- 노트북에서 끝낼 수 있는 만큼만 끝낸다. Pi 나 하드웨어가 필요한 AC 는 하지 말고 「Pi 에서 확인할 명령」을 복사해 쓸 수 있게 적는다. 그 AC 를 끝났다고 쓰지 않는다.
- **Pi 접속 금지, EC2 접속 금지, 노트북 시스템 설정 변경 금지.** 스크립트 시험은 가짜 명령(PATH 앞에 둔 fake nmcli 등)이나 컨테이너, 임시 폴더로 한다. 쉘은 `bash -n`, shellcheck 가 있으면 돌린다.
- 멱등: 두 번 돌려도 같아야 하고, 미리보기 또는 확인 모드를 둔다. 되돌리는 방법을 적는다.
- 비밀번호·PSK·토큰을 파일·커밋·명령줄·로그에 쓰지 않는다. 저장소에는 빈 예시만 둔다.
- 커밋: `[infra-…] 요약 (S15P31E111-65)`, Claude 서명 금지. **push, MR 생성, Jira 쓰기는 하지 않는다.** MR 초안은 RESULT 에 적는다(리뷰어 ljb8512, 마일스톤 M4, 라벨 infra + 분야). 관제 세션이 diff 를 읽은 뒤 올린다.
- 다른 세션이 병렬로 돈다. 범위 밖 파일을 고치지 않는다. `.gitlab-ci.yml` 은 -181 이 고치고 있다.
- 티켓 기록 ~/1557591/job/projects/S15P31E111/tickets/S15P31E111-65.md (S15P31E111-145.md 양식: 트레이드오프, 지표, 정직 상한, 면접 한 줄) + README 목록. 결정이 나면 decisions/ 에 한 장.
- 보고: 결론 → 근거(path:line, 명령, 출력) → AC 별 끝남/Pi 필요 → 확인하지 않은 것.
