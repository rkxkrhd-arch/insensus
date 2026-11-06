> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-183 단말 전 구간 로깅 (브랜치 infra-feature/S15P31E111-183-e2e-logging)
결과: ~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s183/RESULT.md (마지막 줄 DONE). 사용자가 포트폴리오로 가져갈 작업이다. 그래서 실제로 돌려 측정값과 조건을 남긴다. 과장하지 않는다.

## 목표
발화 하나를 같은 키로 따라간다:
화면 앱 명령 → B → A → MQTT → 다른 단말 A → B → MT → TTS → 이어폰. 그 결과로 **실제 경로의 말 끝 → 첫 소리**를 구간별로 낼 수 있게 한다(-166, -157 의 측정 기반).

## 먼저 읽고 현황표부터 쓴다
`backend/contract/eventlog.py`, `backend/control/mqtt_log.py`, `backend/device/`(device_b, asr_in, play, log_gate), `backend/tools/e2e_demo/`, `infra/monitoring/`(e111-logship, alloy, grafana), `frontend/src/net/screenSocket.ts`, 티켓 ~/1557591/job/projects/S15P31E111/tickets/ 의 -55. 표: 층 | 지금 남는 줄 | 키 | 어디에 저장 | 빠진 구간. **있는 것을 재사용한다.** 새 프레임워크를 들이지 않는다(OpenTelemetry 등 제외. 이유를 결정 기록에 적는다). 표준 라이브러리 우선.

## 만들 것
1. 공통 줄: 기존 eventlog 형식을 넓혀 (session, turn, device, utt, stage, ts_mono, ts_wall) 를 맞춘다. 단말 간 비교의 시계 문제를 구간 표에 적는다(같은 단말 안 구간은 monotonic, 단말 간은 wall + NTP/RTT 주의. 핫스팟은 NTP 가 없을 수 있다).
2. 진짜 B 경로 계측: 말 끝(VAD 구간 끝), STT 결과, MT 첫 조각, TTS 첫 소리, 재생 시작·끝. `--log` 또는 설정으로 켜고, 꺼져 있으면 비용이 거의 없게 한다. device/ 는 이정범 코드다. 필요한 줄만 넣고 동작을 바꾸지 않는다.
3. 화면 앱: 명령 전송과 상태 수신, WS 연결·끊김을 `cmd_id` 로 남긴다. 작은 배치로 `/ws` 에 `client.log` 를 보내고 B 가 같은 JSON 줄로 적는다. 서버가 모르면 조용히 무시되어 지금 계약을 깨지 않는다(`screen_ws.py` 는 모르는 type 을 버린다). 화면 동작을 바꾸지 않는다. 비율·레이아웃은 건드리지 않는다.
4. 모으기 도구: `backend/tools/` 에 여러 단말 로그 파일을 합쳐 발화별 구간 표와 p50·p95 를 내는 도구. 인터넷 없이 돈다. 잃은 줄은 잃었다고 표시한다. 시험 포함.
5. 대시보드: `infra/monitoring/ec2/grafana/` 에 발화 추적 패널. Alloy 라벨은 카디널리티가 낮게 둔다. 저장소만 고친다. **EC2 에 배포하지 않는다**(다른 세션이 EC2 작업 중).
6. 개인정보: 발화 원문을 로그에 남기는 범위를 정한다. 기본은 글자 수와 키만, 켤 때만 원문. 결정 기록을 쓴다.

## 검증
- 노트북 mock 엔진으로 브로커 + 단말 3 + 화면 WS 클라이언트를 띄워 발화 수십 개를 돌리고, 도구로 구간 표를 낸다. 원본 로그를 결과 폴더에 둔다. mock 값은 mock 이라고 적는다.
- 로그 비용을 잰다: 줄당 시간, 발화당 줄 수, 하루치 추정 크기, 켜고 끈 차이. 조건을 적는다.
- 줄 하나를 빼면 도구가 잃은 줄로 표시하는지 시험한다. 한 줄씩 망가뜨려 fail 하는지 몇 곳 확인한다.
- `pytest backend infra/monitoring -q`, `frontend` 는 `npm run lint`, `npm run build`. 브로커 테스트를 건너뛰지 않는다.

## 규칙
- CLAUDE.md, .claude/rules/evidence.md 를 따른다. 기준은 최신 origin/develop 이다. !86, !87, !88 이 열려 있으니 그 파일과 겹치면 최소로 고치고 RESULT 에 겹침을 적는다.
- 커밋: `[infra-feature] 요약 (S15P31E111-183)`. Claude 서명 금지. 잘게 나눈다.
- **push, MR 생성, Jira 쓰기, Pi 접속, EC2 접속은 하지 않는다.** MR 초안은 RESULT 에 적는다. 리뷰어는 ljb8512, 라벨 infra·feature, 마일스톤 M3 예정. 화면 앱 부분은 ynmeea 도 확인이 필요하다고 적는다.
- 비밀번호·토큰을 파일과 명령줄에 쓰지 않는다.
- 티켓 기록 ~/1557591/job/projects/S15P31E111/tickets/S15P31E111-183.md (S15P31E111-145.md 양식) + README 목록. 결정 기록 decisions/ 에 한 장 이상. 면접 대비 예상 질문도 티켓에 적는다.
- 보고: 결론 → 근거(path:line, 명령, 측정값) → 지시와 다르게 한 것 → 확인하지 않은 것(특히 Pi 미측정). 범위가 커지면 잘라서 끝낼 수 있는 곳까지 하고 남은 것을 적는다.
