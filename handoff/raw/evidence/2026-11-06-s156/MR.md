> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -156 MR 열기 (사용자 승인됨, 2026-11-06)
지금 일을 끝내고 RESULT 를 쓴 뒤 이어서 한다. 판정 도구는 저장소 안의 시험 도구다. Pi 3대 실행은 아직이라 이 MR 로 스토리가 끝나지 않는다고 본문에 적는다.
1. `git fetch origin && git rebase origin/develop`, `pytest backend -q`, `check.sh`.
2. 본문: 노트북 결과 PASS/FAIL/관찰, S1~S11 표 요약. 개인 도구 이름, 개인 폴더 경로를 넣지 않는다.
3. `bash ~/.claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M3 --estimate 3h --body-file <파일>` 미리보기 뒤 `--apply`. 라벨 be·test.
4. 티켓 기록 S15P31E111-156.md, README 목록. RESULT.md 끝의 DONE 앞에 MR URL. Jira 쓰기, merge 안 함.
