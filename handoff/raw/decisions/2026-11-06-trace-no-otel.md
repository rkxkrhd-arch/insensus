> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 전 구간 로깅의 틀 → 기존 EventLog 를 넓힌다. OpenTelemetry 를 안 들인다

| 스토리·커밋·MR | S15P31E111-183 · 4d1b381 (MR 전) |
| 누가 정했나 | 지시문(상해)이 제외를 정했다. 이유 정리는 Claude |

## 상황

발화 하나가 화면 → B → A → MQTT → 다른 단말 → 이어폰을 지난다. 층마다 로그가 달라 한 번에 못 본다. `contract/eventlog.py`(-55) 와 `tools/e2e_demo/report.py`(-141) 가 이미 있다. 그러나 진짜 B 경로가 안 쓴다.

## 고른 것

`EventLog` 줄 모양을 v2 로 넓힌다 (session · turn · at_ns). 진짜 B 경로와 화면 앱이 같은 줄을 쓴다. 모으기 도구는 표준 라이브러리로 만든다.

## 버린 것

| 안 | 버린 이유 |
|---|---|
| OpenTelemetry (SDK + Collector) | 단말 설치 목록은 해시 고정이고 4개뿐이다 (`backend/requirements.txt`). 수집기가 또 하나 돈다. 오프라인이라 내보낼 곳이 없고 파일로 받아야 하는데, 그러면 지금 표준 출력 → journald 와 같다. 트레이스 ID 를 싣는 일은 어차피 직접 해야 한다. MQTT 를 건너는 문맥 전파에는 메시지 칸이 더 필요하다. 계약 v1 을 바꾸게 된다 |
| 지표 시스템 (Prometheus) | Jira 스토리의 범위 밖이다. 끌어가는 서버가 오프라인에 없다 |
| `logging` 모듈로 JSON 쓰기 | -55 에서 이미 버렸다. 칸을 지키는 곳이 둘이 된다 |
| 새 줄 형식 | 있는 도구·시험·기록이 v1 을 읽는다. 넓히면 `report.py` 가 그대로 돈다 |

## 근거

- `backend/requirements.txt` 4개. 단말 파이의 메모리·CPU 는 모델이 다 쓴다.
- 비용 측정: RESULT.md "로그 비용".
- 키 네 값(세션·발언·단말·번호)은 수신 거르기 #3 의 중복 키와 같다 (`contract/eventlog.py` utt_key).

## 다시 볼 조건

단말 밖 서비스가 생겨 경로가 프로세스 셋을 넘을 때. 운용 이미지에서 원격 수집을 켤 때.
