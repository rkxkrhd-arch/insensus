> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-183
- 관련 요구사항: N-02 (계측 로그), -166·-157 의 측정 기반

## 작업 내용

- 발화 하나를 화면 앱부터 이어폰까지 같은 키로 잇는다. `contract/eventlog.py` 줄을 v2 로 넓혔다 (`session`, `turn`, 지나간 시각). 새 프레임워크는 안 들였다.
- 진짜 B 경로 줄: `speech_end`, `asr_done`, `mic_open`, `mic_close`, `play_cmd`, `mt_*`, `tts_*`, `play_start`, `play_done`, `dropped`. `--log` 일 때만 쓴다. 꺼져 있으면 스레드가 안 늘고 재생 경로는 원래 함수 그대로다.
- `play_start`·`play_done` 은 통의 바이트 위치로 잰다. `Playback.first_audio_at` 은 앞 발화가 통에 남으면 틀린다 (`device/audio_out.py` 머리 주석).
- 화면 앱은 `client.log` 를 묶어 `/ws` 로 보내고 B 가 같은 줄로 적는다. 계약 v3 은 안 바꿨다. 화면 동작·레이아웃은 그대로다.
- `backend/tools/utt_trace`: 여러 단말 로그를 합쳐 발화별 구간 표와 p50·p95 를 낸다. 표준 라이브러리만 쓴다. 기대한 줄이 없으면 잃은 줄로 적는다. 시계 차는 양방향 지연으로 추정하고, 못 재면 비운다.
- 원문은 기본으로 안 남긴다. `--log-text` 일 때만 남긴다. 진짜 B 판의 사람용 줄도 글자 수만 쓴다.
- Grafana 에 발화 추적 패널을 더했다. Alloy 라벨은 그대로다. 저장소만 고쳤다.
- 문서: `infra/monitoring/e2e-trace.md`

## 완료 조건 (AC)

- [x] 층별 로그 현황과 빠진 구간을 표로 정리한다 (`infra/monitoring/e2e-trace.md`)
- [x] 발화 하나를 같은 키로 따라갈 수 있는 공통 형식을 정한다 (세션, 발언 번호, 단말, 발화 번호)
- [x] 진짜 B 경로에 말 끝, STT 결과, 재생 시작, 첫 소리, 재생 끝 줄을 남긴다
- [x] 화면 앱 명령과 상태 수신을 백엔드 로그로 남긴다. 없어도 동작한다
- [x] 단말 여러 대의 로그를 모아 구간 표를 내는 도구를 만든다. 인터넷 없이 돈다
- [x] 모니터링 대시보드에 발화 추적을 더한다
- [x] 로그 비용을 재고, 원문을 남기는 범위를 정한다

## 검증

- `.venv/bin/python -m pytest backend infra/monitoring -q`: 1303 passed, skip 0. 브로커 시험 포함.
- `frontend`: `npm test` 14 pass, `npm run lint` 경고 3 (이 MR 파일 아님), `npm run build` 통과.
- 노트북 mock 회차: 브로커 + `main.py --mic --play` 3대 + 화면 WS 클라이언트. 발화 36개, 듣는 단말별 72행, 잃은 줄 0. 넣은 지연을 되찾았다: MT 조각 20 ms → `mt_first` p50 20.2 ms, TTS 구 150 ms → `tts_first` p50 150.6 ms.
- 진짜 화면 앱 번들 + 헤드리스 Chromium: 승인·발언 버튼 클릭이 `client_cmd` → `screen_cmd` → `floor_pub` → `mic_open` 으로 이어졌다. 페이지 오류 0.
- 줄을 1·5·30·100개 지웠다: 표시 누락 0, 오탐 0. 로그에 시계 어긋남 5300 ms 를 더했다: 행별 `total` 차이 0.
- 로그 비용 (노트북): 켬 p50 19.9 µs/줄, 끔 p50 0.6 µs, 발화당 38.8줄 9.0 kB (3대 합), 한 단말 하루 7.0~11.5 MB.
- !86, !87, !88 과 하나씩 합친 트리에서 backend 시험 통과 (1359, 1289, 1293 passed).

⚠️ 값은 전부 mock 엔진과 노트북 값이다. Pi 와 진짜 엔진에서는 안 쟀다. 다음 Pi 세션에서 잰다.

## 리뷰 포인트

- `ljb8512` `device/` 변경. `EarOutput` 의 위치 표시, `device_b.py` 의 줄, 사람용 줄에서 원문을 뺀 것. 받아 적기를 볼 때는 `--log-text` 를 켜야 한다. 이 기본이 불편한지 봐 주세요.
- `ynmeea` `frontend/src/net/clientLog.ts`, `screenSocket.ts`. 화면 상태와 레이아웃은 안 건드렸다. 1초 묶음과 상태 중복 거르기 기준을 봐 주세요.
- AI 쪽: `Utterance` 에 선택 칸 `speech_end_s` 를 더했다 (`ai/src/interp/common/types.py`). 계약 v2 의 text·lang 은 그대로다.
- `EventLog` 가 쓰기 실패(`OSError`, `ValueError`)를 삼킨다. 이전에는 표준 출력이 닫히면 예외가 올라갔다. 로그 때문에 단말이 멈추지 않게 바꿨다.
- 줄 모양이 v1 → v2 다. `tools/e2e_demo/report.py` 는 둘 다 읽는다.
- `node.py` 가 !86, !87 과 겹친다. 글자 충돌은 없다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [ ] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
