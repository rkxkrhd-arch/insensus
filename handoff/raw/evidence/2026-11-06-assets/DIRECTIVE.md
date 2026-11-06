> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 포트폴리오 자산 6문서 갱신과 추가 후보 조사 (개인 저장소 워크트리)
사용자: 김상해. 이 세션은 관제탑이 지시한 독립 작업이다. 결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-assets/RESULT.md (마지막 줄 DONE).

## 쓰는 곳
- 산출물은 **이 워크트리의** `job/projects/S15P31E111/` 에 쓰고 이 브랜치에 커밋한다. push 하지 않고 main 에 합치지 않는다. 다른 사람 작업 터미널이 main 체크아웃에 있으니 ~/1557591 의 파일을 고치지 않는다. 단 RESULT.md 는 위 경로에 쓴다.
- 읽기는 ~/1557591/job/projects/S15P31E111/ 의 절대 경로로 한다(tickets, evidence, decisions, reports/2026-11-06, backend-portfolio-analysis_1027.md). 오늘 것은 main 에 커밋되어 있지 않을 수 있다.
- 팀 저장소, Jira, GitLab, Pi, EC2 에 쓰지 않는다. 정본 ~/1557591/자기소개서/_정직상한/ 과 Notion 은 건드리지 않는다.

## 절차
~/.claude/skills/project-assets/SKILL.md, references/formats.md, references/e111-evidence.md 를 먼저 읽고 그대로 따른다. 판정은 참/거짓/조건부/확인 불가만 쓴다. 기준일 2026-11-06, 상태 진행 중.

## 사실 정보 (묻지 않아도 된다)
- 본인: 커밋 저자 `김상해`, `Sanghae`, GitLab `dev.pelikan`. evidence.sh 에 `--author '김상해|Sanghae' --gl-user dev.pelikan`. 저장소: /mnt/c/Users/SSAFY/orca/S15P31E111 (읽기 전용).
- 열린 MR: !86(-167), !87(-168), !88(-156). 진행 중: -181(CI·EC2 미리보기), -183(전 구간 로깅). 미머지는 미머지로 적는다.
- 11/05 핫스팟 실기기 시험은 권준선 시험: /mnt/c/Users/SSAFY/Downloads/2026-11-05-오프라인-실기기-시험.md
- 기술 스택 정리: /mnt/c/Users/SSAFY/Downloads/E111_내가한것_기술스택_김상해_1106.md, E111_백엔드_기술스택_김상해_이정범_1106.md. 수치와 귀속을 대조해 틀린 곳을 RESULT 에 적는다. 고치지 않는다.
- 11/06 손정민 이탈, 인프라 담당이 김상해로 바뀌었다. 끝낸 인프라 작업의 작성자는 그대로 손정민이다.
- 구현 대부분은 AI 도구로 했다. 범위를 티켓의 「정직 상한」 칸에서 확인한다. 직접 한 범위는 근거 없이 넓히지 않는다. 모르면 「확인 필요」.

## 꼭 지킬 것
- 사용자 기억보다 커밋. 머지 커밋 작성자로 귀속하지 않는다. 파일 최초 생성 커밋을 본다.
- 수치마다 조건(장비, n, 시점, 기준). 예: 12 ms 는 데모 도구 값, 6.18초는 옛 Gemma 구성.
- MR 리뷰로 찾은 결함(!54, !59~!62, !64 등)을 `glab api --hostname lab.ssafy.com` 로 읽어 경험으로 모은다(읽기만).
- 놓치기 쉬운 것: 기각한 대안, 짐작이 틀린 순간(6~12초 짐작 → 13.80초, Nagle 43 ms, flaky 원인), 남긴 문제.
- 「쓸 수 있는 문장」은 60자 이하, 가운뎃점·줄표 없음, 금지어(~/.claude/skills/jaso-verify/criteria.md F2) 없음.

## 추가 산출물: `추가로-챙길-것.md`
더 가져갈 수 있는 것을 우선순위로. 표: 후보 | 왜 면접에 값이 있나 | 지금 근거 | 무엇을 더 하면 말할 수 있나 | 시간(의견) | 정직 상한. 포함:
- 이미 했는데 정리 안 된 것 (리뷰 결함, 상태 머신 처리표, 끊김 실측, 측정 방법론)
- 조금만 더 하면 되는 것 (실제 경로 지연 측정, 부하 도구 -140, 성질 기반 시험, 로그 상관관계, 인프라 인수 뒤 CI·배포)
- 지금 말하면 위험한 것(금지)
마지막에 면접 대비 상위 5개 이야기와, 11/30 까지 할 만한 3가지 추천(의견 표시).

## 끝낼 때
6문서와 정직 상한을 대조해 어긴 곳을 고치고 커밋한다. RESULT: 만든·고친 파일, 거짓·조건부 판정 주요 주장, 팀 문서에서 틀린 곳, 상위 5개 이야기, 사용자에게 물을 것 하나. 터미널에도 요약.
