> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# -156 rebase 지시 (2026-11-06)

!86(-167), !87(-168)이 develop 에 merge 됐다(`0b78394`). 무음 한도가 20초가 됐고, 첫 접속 전 조작 거부와 버튼 사건이 들어왔다. 사용자가 !88 merge 를 지시했다.

## 할 일

1. `git fetch origin develop` 후 `git rebase origin/develop`.
2. `backend/tools/floor_scenario/plan.py:30` 의 `SILENCE_LIMIT` 을 20.0 으로 고치고 주석을 지금 사실에 맞춘다. `TABLE_LIMIT` 은 그대로 둔다.
3. 시험은 전용 브로커 포트로 돌린다(`E111_TEST_MQTT_PORT`). 시스템 1883 은 다른 세션과 섞인다.
   - `.venv/bin/python -m pytest backend -q`
4. 노트북 baseline 을 develop 위에서 다시 한 번 돌린다(S1~S11). 전용 브로커를 쓴다.
   - FAIL 이 있으면 원인을 적는다. 도구 쪽 원인이면 최소로 고치고, 제품 쪽 원인이면 고치지 말고 적는다.
   - 기대값이 달라졌다고 판정을 느슨하게 만들지 않는다.
5. 수정은 별도 커밋으로 둔다. 형식: `[be-test] 요약 (S15P31E111-156)`. Claude 서명 금지.

## 이번에 하지 않는 것

- 리뷰 지적 수정(`judge.py:60` 칸 경계 HIGH, 시험 망가뜨리기 등). 후속으로 따로 한다.
- push, MR 수정, MR 댓글, Jira 쓰기. push 는 관제 세션이 diff 를 읽은 뒤 한다.

## 끝나면

`evidence/2026-11-06-s156/RESULT-rebase.md` 에 다음을 적는다. 맨 끝 줄은 `DONE`.

- rebase 후 HEAD, 바뀐 줄(path:line)
- 시험 결과 원문 한 줄(passed/failed 수)
- baseline 결과: PASS, FAIL, 관찰 수와 결과 폴더
- FAIL 이 있으면 원인, 도구 쪽인지 제품 쪽인지
- 확인하지 않은 것
