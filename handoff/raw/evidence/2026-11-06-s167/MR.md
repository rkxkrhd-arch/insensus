> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -167 MR 열기 (사용자 승인됨, 2026-11-06)
코드 리뷰는 조율 세션에서 끝냈다. 막을 문제 없음.
1. `git fetch origin && git rebase origin/develop`, `.venv/bin/python -m pytest backend -q`(mosquitto 있는 상태, skipped 확인), `check.sh`.
2. RESULT.md 의 「MR 초안」을 본문 파일로 쓴다. 맨 위 테스트 수를 rebase 뒤 값으로 고친다. 개인 도구 이름, 개인 폴더 경로, 「확인 못 한 것」 절을 넣지 않는다. 사실대로 「확인하지 않은 범위」는 검증 절에 한 줄로 적는다.
3. `bash ~/.claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M3 --estimate 3h --body-file <파일>` 미리보기 뒤 `--apply`. 라벨 be·feature 가 붙는지 확인한다.
4. -169 에 넘길 것(ButtonPress 기본값 함정, STT_LOAD turn None)을 MR 리뷰 포인트에 넣는다.
5. 티켓 기록을 만든다: ~/1557591/job/projects/S15P31E111/tickets/S15P31E111-167.md (S15P31E111-145.md 양식) + 같은 폴더 README 목록.
6. RESULT.md 끝의 DONE 앞에 MR URL 을 적고 터미널에도 낸다. Jira 쓰기, merge 는 하지 않는다.
