> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -168 rebase 지시 (2026-11-06)

!86(-167)과 -178이 develop 에 merge 됐다(`250850e`). !87 이 `backend/control/floor.py` 에서 충돌한다. 사용자가 !87 merge 를 지시했다.

## 할 일

1. `git fetch origin develop` 후 `git rebase origin/develop`.
2. `backend/control/floor.py` 충돌을 MR 본문에 적은 해결대로 푼다. 양쪽 의미를 모두 살린다.
3. `backend/control/tests/test_button_press.py` 는 !87 의 `link_down=True` 초기값 때문에 51 fail 이 예상된다.
   - 원인부터 실제로 확인한다. 예상과 다르면 그대로 적는다.
   - `run()`·`moderator()` 의 준비 코드에서 `node.link_down = False` 로 두면 74 passed 였다(리뷰 기록 `evidence/2026-11-06-review/mr87.md:64`).
   - 시험을 약하게 만들어 통과시키지 않는다.
4. 시험은 전용 브로커 포트로 돌린다(`E111_TEST_MQTT_PORT`). 시스템 1883 은 다른 세션과 섞인다.
   - `.venv/bin/python -m pytest backend -q`
   - 브로커 시험이 흔들리면 단독 재실행 결과도 같이 적는다.
5. 시험 수정은 별도 커밋으로 둔다. 형식: `[be-fix] 요약 (S15P31E111-168)`. Claude 서명 금지.

## 하지 말 것

- push, MR 수정, MR 댓글, Jira 쓰기. push 는 관제 세션이 diff 를 읽은 뒤 한다.
- 이번 지시 밖의 기능 수정.

## 끝나면

`evidence/2026-11-06-s168/RESULT-rebase.md` 에 다음을 적는다. 맨 끝 줄은 `DONE`.

- rebase 후 HEAD, 충돌 해결 내용(path:line)
- 51 fail 의 실제 원인과 수정
- 시험 결과 원문 한 줄(passed/failed 수)
- 확인하지 않은 것
