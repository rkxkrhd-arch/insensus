> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-10-29 D-91 의 "끊긴 동안"은 LINK_DOWN 부터 LINK_UP 까지다. 켠 뒤 첫 접속 전은 넣지 않는다. 다시 붙으면 같은 epoch 의 snapshot 이 상태를 다시 알린다

| 스토리·커밋·MR | S15P31E111-137 · `8275fb4` · 브랜치 `be-feature/S15P31E111-137-screen-ops` · MR 모름 (금요일에 채움) |
| 누가 정했나 | -137 작업 세션 추천안 (속도 모드). 상해 확인 전. 화면 쪽은 이정범이 MR 리뷰에서 합의해야 한다 |
| 바뀐 파일 | 6개 (+356/-13) `backend/control/fake_b.py`, `backend/control/node.py`, `backend/control/tests/test_device_link.py`, `backend/control/tests/test_fake_b.py`, `backend/control/tests/test_node.py`, `backend/control/tests/test_node_broker.py` |

## 상황
D-91 추천 ①은 "진행자 백엔드와 자기 브로커 연결만 끊기면 세션은 유지하고, 끊긴 동안 버튼·화면 조작은 거부"다. 진행자 단말의 LocalFloor 는 켠 직후 첫 floor_state 전에도 연결 끊김으로 보인다. 그것까지 끊김으로 치면 기존 진행자 시험 다수가 LINK_UP 없이 /start 를 쳐서 깨진다.

## 고른 것
Node.link_down 을 LINK_DOWN 에 True, LINK_UP 에 False 로 둔다. 그동안 표준 입력 진행자 명령(/btn /start /grant …)과 화면 조작을 disconnected 로 거부한다. 다시 붙으면 기존대로 같은 epoch 의 snapshot 을 보낸다.

## 버린 것
- LocalFloor.status == DISCONNECTED 로 가린다 → 켠 뒤 첫 접속 전도 거부한다. paho 가 QoS 1 을 쌓았다가 보내고 접속 때 snapshot 이 상태를 다시 알리므로 그때 받는 것은 해가 없다.
- 화면 조작만 거부한다 → D-91 은 버튼도 적는다.

## 근거
srs.md D-91 행. control/node.py moderate·consume(LINK_UP·LINK_DOWN), test_node.py 끊긴 동안 거부 시험. 커밋 8275fb4.

## 다시 볼 조건
D-91 이 "열림"에서 정해질 때. 진행자 단말의 mosquitto 만 죽는 경우(D-99)를 다룰 때.
