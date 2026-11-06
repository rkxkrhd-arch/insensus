> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-167
- 이어지는 스토리: https://ssafy.atlassian.net/browse/S15P31E111-169 (DeviceB 입구 연결)

## 작업 내용

- 계약에 `ButtonPress`, `ButtonIntent`, `DeviceFault`, `FaultKind`, `wrong_state`, `device_fault` 를 추가했습니다. 이정범님 11/05 제안(사건 하나)에 화면 버튼의 뜻(`intent`)을 더한 모양입니다.
- 물리 버튼은 `intent` 없이 받아 A 가 상태로 뜻을 정합니다. 화면 버튼은 실은 뜻이 상태와 맞을 때만 받고, 아니면 `wrong_state` 로 거부합니다. 끊겼으면 `disconnected`, 세션 전이면 `no_session` 입니다. 화면 취소가 발언 중에 닿으면 반납입니다.
- 진행자 단말의 물리 버튼은 `ModeratorButton` 으로 처리하고, `intent` 가 있으면 거부합니다. `CommandResult` 는 화면 버튼에만 돌려줍니다.
- `DeviceFault` 는 지금 열린 마이크의 발언 번호일 때만 `device_fault` 로 반납합니다. 그 밖에는 로그만 남깁니다. 진행자에게는 기존 `FloorView.reason` 경로로 갑니다.
- 무음·장치 실패로 반납한 직후의 누름도 B 에 알린 상태로 판정하도록 `LocalFloor.gave_up()` 을 더했습니다. 없으면 진행자 확인 전에 온 종료·취소·물리 버튼이 반납을 한 번 더 보내고, 화면 신청은 거부됩니다. 이 때문에 stderr 의 「나: 대기」가 진행자 확인 뒤가 아니라 반납한 때 찍힙니다.
- `backend/device/`, `frontend/` 는 고치지 않았습니다.

## 완료 조건 (AC)

- [x] 계약에 `ButtonPress`, `ButtonIntent`, 장치 실패 사건을 추가하고 `ToControl`, `CommandResult.command` 에 넣는다
- [x] `RejectReason` 에 `wrong_state`, `EndReason` 에 `device_fault` 를 추가한다
- [x] 참여자 단말의 `ButtonPress` 를 처리한다. 화면 조작 일괄 거부 문구를 고친다
- [x] 진행자 단말의 물리 버튼은 `ModeratorButton` 으로 처리하고, `intent` 가 있으면 거부한다
- [x] 물리 버튼은 `CommandResult` 를 돌려주지 않는다
- [x] 입력 × 역할 × 상태 조합과 엇갈림 장면을 단위 테스트로 확인한다
- [x] 계약 MR 의 리뷰어에 이정범을 지정한다

## 검증

- `.venv/bin/python -m pytest backend -q -rs`: 1220 passed, skipped 0 (develop 6cc7930 위로 rebase 한 뒤, mosquitto 1883 실행 중). 깨진 device 테스트는 없습니다. 이 변경 전 기준선은 1134 passed 입니다 (d8e1fb5. 그 뒤 develop 의 변경은 frontend 뿐입니다).
- 재현 순서: 계약 전 ImportError, 계약만 넣은 뒤 69 failed, 구현 뒤 전부 pass.
- 한 줄 변이 24건 중 23건을 테스트가 잡습니다. 남은 1건(`node.link_down` 만 뺌)은 지금 도달할 수 없는 상태입니다. `LINK_DOWN` 이 `link_lost()` 도 함께 부릅니다.
- 전용 mosquitto 에 진행자·참여자를 붙여 B → A 입구로 사건을 넣어 봤습니다. 24개 항목이 통과했고 화면 봉투의 `lastEndReason` 이 `device_fault` 입니다. 노트북에서 스크립트로 넣은 것이고 저장소에는 없습니다. 변이와 이 실행은 rebase 전에 돌렸고, rebase 로 바뀐 backend 코드는 없습니다.
- 확인하지 않은 범위: 실물 버튼, 진짜 DeviceB·화면 앱을 거친 경로, 진짜 WebSocket 수신, 엇갈림 장면의 실제 빈도.

## 리뷰 포인트

- 이정범님: `contract/events.py` 는 함께 합의하는 자리입니다. 아래 둘은 -169 에 넘기는 것입니다.
- -169 ButtonPress 기본값: `ButtonPress` 만 기본값이 있습니다. 칸이 비어 있는 것이 물리 버튼이라는 뜻이라 계약 규칙에 예외를 적었습니다. 화면 변환에서 `intent` 를 빠뜨리면 조용히 물리 버튼이 됩니다. 그러면 `CommandResult` 도 안 돌아가 `_pending` 에 남습니다.
- -169 STT_LOAD: `DeviceFault(STT_LOAD, None)` 은 A 가 로그만 남깁니다. 그 뒤 승인된 발언을 바로 반납시키려면 `MicOpen` 을 받았을 때 `DeviceFault(STT_LOAD, turn)` 을 보내야 합니다. `None` 만 보내면 무음 한도까지 발언 중으로 남습니다.
- 화면 앱은 `lastEndReason` 을 그리는 곳이 없고 `wrong_state` 문구가 없습니다. 이 MR 뒤에도 진행자 화면에 장치 실패가 보이지 않습니다. 화면 쪽 스토리가 필요합니다.
- `turn` 없는 종료는 재승인 뒤 늦게 오면 새 발언을 끝냅니다. 테스트 `test_재승인_뒤_늦은_종료는_번호가_있어야_거른다` 가 이 한계를 적어 둡니다.
- -168 이 버튼 반납의 `_local` 처리를 바꾸면 `gave_up` 도 같은 표시를 남기게 맞춥니다. 나중에 병합되는 쪽에서 봅니다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
