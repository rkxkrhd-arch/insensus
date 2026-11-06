> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-156 발언권 시나리오 노트북 baseline (브랜치 be-test/S15P31E111-156-floor-scenario-3pi, `f378652`)
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s156/RESULT.md

이 브랜치의 판정 도구(`backend/tools/floor_scenario/`)를 최신 develop 위로 올리고 노트북에서 다시 돌린다. Pi 금지. 11/03 RESULT 는 사라졌다. 표는 도구의 plan.py·judge.py 에서 다시 만든다.
1. `git fetch origin && git rebase origin/develop` (d8e1fb5 이후). 충돌은 RESULT 에 적는다.
2. `backend/tools/floor_scenario/local.py` 로 노트북(브로커 + 단말 3)에서 S1~S11 을 돌린다. 결과 PASS/FAIL/관찰 수와 원본 로그를 위 폴더에 남긴다. 11/03 값은 PASS 88 · FAIL 0 · 관찰 6.
3. S1~S11 표를 RESULT 에 쓴다: 조작 순서, 기대 결과, 판정 기준, 근거 코드 줄, 이번 결과. 기대값은 지금 develop 기준이다.
   - S4: 지금 무음 10초. -168 이 20초로 바꾼다. 판정 도구의 한도 값을 한 곳의 상수로 모아 나중에 바꾸기 쉽게 한다.
   - S11: 합격선 없이 관찰값만 적는다(문서 10.7~16.7초, 11/03 노트북 19~20초).
   - S9: 도착 순서 대기가 기대 동작이다. 상태 깜빡임은 관찰로 기록한다.
   - S8: 진행자 1명 고정 결정이라 경고만 확인한다. 가짜 진행자 이름 `ssafy-04` 는 실제 4호기와 겹치므로 `ssafy-99` 로 바꾼다.
   - S10: 「감지 뒤 mic 닫힘」으로 적는다.
4. 11/05 오프라인 시험 결과(`/mnt/c/Users/SSAFY/Downloads/2026-11-05-오프라인-실기기-시험.md`)와 겹치는 줄은 표에 메모만 남긴다.
5. `pytest backend -q`, `scripts/check.sh`, 커밋. push·MR 안 함.
## 공통 규칙
- 이 워크트리 브랜치에서만 고친다. develop 체크아웃은 읽기만 한다. CLAUDE.md 와 .claude/rules/evidence.md 를 따른다.
- Python: `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt` (없으면). 테스트: `.venv/bin/python -m pytest backend -q`. 브로커 테스트를 건너뛰지 않게 mosquitto 를 띄운 상태인지 확인하고, skipped 수를 보고한다.
- 커밋은 해도 된다: `[분류] 요약 (S15P31E111-N)`, Claude 서명 금지. **push, MR 생성, MR 댓글, Jira 쓰기, Pi 접속은 하지 않는다.**
- 코드 주석은 주변 코드 수준과 말투에 맞춘다. 범위 밖 파일을 고치지 않는다.
- 비밀번호·토큰을 파일과 명령줄에 쓰지 않는다.
- 보고 형식: 결론 → 근거(path:line, 명령과 출력) → 지시와 다르게 한 것 → 확인하지 않은 것. 결과는 지시문에 적힌 RESULT.md 에 쓰고 마지막 줄을 DONE 으로 한다. 같은 요약을 터미널에도 낸다.
- 다른 세션이 다른 스토리를 병렬로 고친다. 겹치는 파일은 최소로 고친다. 막히면 추측으로 넓히지 말고 RESULT.md 에 적고 멈춘다.
