> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -168 MR 열기 (사용자 승인됨, 2026-11-06)
코드 리뷰는 조율 세션에서 끝냈다. 먼저 작은 수정 하나:
- 무음 값이 10초로 남은 주석: `backend/control/floor.py:8`, `:44`, `backend/contract/events.py:457`, `:464`. 값을 박지 말고 「무음 한도」로 고친다. `device/silence.py:35-47` 의 주석은 device 쪽이라 두고 MR 에 적는다. 별도 커밋.
1. `git fetch origin && git rebase origin/develop`, `.venv/bin/python -m pytest backend -q`(mosquitto 있는 상태, skipped 확인), `check.sh`.
2. RESULT.md 의 「MR 초안」을 본문 파일로 쓴다. 테스트 수를 rebase 뒤 값으로 고친다. 개인 도구 이름, 개인 폴더 경로를 넣지 않는다.
3. 리뷰 포인트에 넣는다: 늦은 문장 폐기는 10/28 결정(「끼어들기만 버린다」, F-07-R13)을 바꾼다. 멘토 질문 2번이 남았다. 무음 20초의 근거. 시간 초과 반납의 재개방은 남겼다. 화면 앱의 10 고정값은 별도 처리한다. AC 의 손정민 알림은 인프라 담당 변경으로 해당 없음.
4. `bash ~/.claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M3 --estimate 2h --body-file <파일>` 미리보기 뒤 `--apply`. 라벨 be·fix 확인.
5. 티켓 기록: ~/1557591/job/projects/S15P31E111/tickets/S15P31E111-168.md (S15P31E111-145.md 양식) + README 목록.
6. RESULT.md 끝의 DONE 앞에 MR URL 을 적고 터미널에도 낸다. Jira 쓰기, merge 는 하지 않는다.
