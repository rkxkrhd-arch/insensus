> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-168 발언권·설정 수정 (브랜치 be-fix/S15P31E111-168-floor-settings, 기준 develop d8e1fb5)
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s168/RESULT.md

Jira -168 에 표와 AC 가 있다(`twg jira workitem get` 읽기는 해도 된다). 항목마다 재현 테스트 먼저 → fail 기록 → 수정. 항목별 커밋을 권한다.

| 항목 | 수정 | 재현 테스트 |
|---|---|---|
| 무음 한도 | `control/device_link.py:24` SILENCE_LIMIT_S=20.0. `device/silence.py:35-47` 주석이 10초를 전제하면 맞춰 달라 적지 말고 RESULT 에 보고 | MicOpen 의 한도 값 |
| 반납 후 mic 재개방 | `control/floor_link.py:247` 반납한 turn 의 speaker=나 인 상태가 오면 _local 을 유지. 시간 초과 쪽 `device_link.py:119` held 를 참고. 상태가 다음으로 넘어가면 해제 | 반납 후 같은 turn 의 상태 수신 → 재개방 없음, 그 뒤 반영 |
| 접속 전 조작 | `control/node.py:149` link_down=True. 첫 LINK_UP 에서 False (`:500`) | 첫 접속 전 세션 시작 거부 |
| 늦은 발화 | `control/receive_filter.py:253-254` BARGE_IN 에 DISCONNECT 추가. 주석 「끼어들기만 버린다」와 사유 값 갱신 | 끊김 회수 뒤 도착한 발화 DROP, 본인 반납·시간 초과는 그대로 PLAY |
| common.json | `control/settings.py:88`, `:98`: 틀린 키만 기본값 + 경고, 나머지 키 유지. `read_config` 는 전체 무시 유지. `infra/device-config.md:88` 문구 수정 | keepalive 오류에서 host 유지 |

- 다른 세션이 -167 에서 `control/node.py`, `contract/events.py` 를 고친다. 이 스토리는 node.py 에서 `:149` 부근만 고친다.
- 화면 앱의 10초 고정값(frontend)은 고치지 않는다. 지금 develop 의 위치를 path:line 으로 RESULT 에 적는다.
- `link_down=True` 로 바뀌며 깨지는 테스트는 의도된 변경인지 하나씩 판단해 적는다.
- 끝날 때 `pytest backend -q`, `scripts/check.sh`, 커밋. MR 초안 본문은 RESULT.md 에 적되 만들지 않는다. 리뷰어 ljb8512, 라벨 be·fix, 마일스톤 M3.
- 미해결로 적을 것: D-03 원문 미확인, 20초가 Pi 에서 충분한지 미측정.
## 공통 규칙
- 이 워크트리 브랜치에서만 고친다. develop 체크아웃은 읽기만 한다. CLAUDE.md 와 .claude/rules/evidence.md 를 따른다.
- Python: `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt` (없으면). 테스트: `.venv/bin/python -m pytest backend -q`. 브로커 테스트를 건너뛰지 않게 mosquitto 를 띄운 상태인지 확인하고, skipped 수를 보고한다.
- 커밋은 해도 된다: `[분류] 요약 (S15P31E111-N)`, Claude 서명 금지. **push, MR 생성, MR 댓글, Jira 쓰기, Pi 접속은 하지 않는다.**
- 코드 주석은 주변 코드 수준과 말투에 맞춘다. 범위 밖 파일을 고치지 않는다.
- 비밀번호·토큰을 파일과 명령줄에 쓰지 않는다.
- 보고 형식: 결론 → 근거(path:line, 명령과 출력) → 지시와 다르게 한 것 → 확인하지 않은 것. 결과는 지시문에 적힌 RESULT.md 에 쓰고 마지막 줄을 DONE 으로 한다. 같은 요약을 터미널에도 낸다.
- 다른 세션이 다른 스토리를 병렬로 고친다. 겹치는 파일은 최소로 고친다. 막히면 추측으로 넓히지 말고 RESULT.md 에 적고 멈춘다.
