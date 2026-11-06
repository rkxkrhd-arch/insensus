> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-183 결과

브랜치 `infra-feature/S15P31E111-183-e2e-logging`, HEAD `c315247`, 측정 커밋 `964ffea`, 기준 `origin/develop` `6cc7930`. 커밋 13개. push·MR·Jira 쓰기·Pi·EC2 접속 없음.

## 결론

발화 하나가 화면 앱 명령부터 다른 단말의 장치 출력까지 한 키로 이어진다. 도구가 말 끝 → 첫 샘플을 구간별로 낸다. AC 7개를 다 채웠다.

**수치는 mock 엔진과 노트북 값이다.** 경로와 도구가 도는 것을 증명할 뿐이고 제품 지연이 아니다. Pi 와 진짜 엔진은 안 쟀다.

```
화면 앱 ─client_cmd → B ─screen_cmd·screen_result → A ─floor_pub ═MQTT═ A ─floor_recv → B ─mic_open
말하는 단말 B ─speech_end·asr_done → A ─mqtt_pub ═MQTT═ 듣는 단말 A ─mqtt_recv → B ─play_cmd·mt_*·tts_*·play_start·play_done
```

## 근거

### 코드

| 무엇 | 자리 |
|---|---|
| 공통 줄 v2, 원문 막기, 쓰기 실패 삼키기 | `backend/contract/eventlog.py:75,109,146` |
| 말 끝을 이 단말 시계로 옮김 | `backend/device/device_b.py:833` |
| Play 를 받은 때의 세션으로 키를 만듦 | `backend/device/device_b.py:390` |
| 재생 줄, 꺼져 있으면 안 감쌈 | `backend/device/device_b.py:725`, `backend/device/play_trace.py` |
| 첫 소리·재생 끝 바이트 위치 표시 | `backend/device/audio_out.py:572,664,671` |
| 장치 스레드가 찍은 시각을 줄로 씀 | `backend/device/device_b.py:751` |
| VAD 구간 끝을 넘김 | `ai/src/interp/common/types.py:25`, `ai/src/interp/asr/sensevoice.py:207` |
| `client.log` 받기, 허용 칸 | `backend/device/screen_ws.py:164,548` |
| 화면 앱 묶어 보내기 | `frontend/src/net/clientLog.ts:74` |
| 발언권 줄, 진짜 B 판 원문 배선 | `backend/control/node.py:286,527`, `backend/control/mqtt_log.py` |
| 잃은 줄 판정 | `backend/tools/utt_trace/rows.py:88` |
| 시계 차 추정 | `backend/tools/utt_trace/clock.py:78` |
| 패널·라벨 시험 | `infra/monitoring/ec2/grafana/dashboards/e111-pi.json` 패널 8~14, `infra/monitoring/tests/test_dashboard.py` |
| 현황표·쓰는 법·비용 | `infra/monitoring/e2e-trace.md` |

고치기 전 현황표: `status-table-before.md`. 표가 코드 전에 쓰였다. 고친 뒤 현황표: `infra/monitoring/e2e-trace.md`.

`contract/events.py`, `alloy.alloy`, 의존성 파일, 화면 컴포넌트·CSS 는 안 바꿨다 (`git diff origin/develop --stat` 로 확인). 화면 앱은 `net/` 두 파일과 `package.json` 의 `test` 한 줄, `tests/` 만 바뀌었다.

### 본 회차 (mock)

조건: 노트북 WSL2, Python 3.13, 커밋 964ffea, mosquitto 2.0.18. 브로커 1 + `main.py --mic --mic-wav --play --play-wav --log` 3대 (`ssafy-01` 진행자 ko, `ssafy-02` ko, `ssafy-03` en) + 화면 WS 클라이언트 3개. 세 명이 4라운드 번갈아 말했다. mock 엔진에 MT 조각당 20 ms, TTS 구당 150 ms 를 넣었다. 다른 세션과 같이 돌았다 (load average 1.9 → 1.0).

참여자 요청은 드라이버가 MQTT 로 냈다. develop 의 `--mic` 판에는 요청 입구가 아직 없다 (!86).

원본: `runs-final/main/ssafy-0*.jsonl` · `.err`, 표: `runs-final/main/report/table.md`.

단말 3대 · 줄 1397 · 발화 36 · 듣는 단말별 행 72 · 다 있는 행 72 · 잃은 줄 0 · 못 읽은 줄 0 · 겹친 줄 0.

| 구간 (ms, mock) | 시계 | p50 | p95 | n |
|---|---|---:|---:|---:|
| `stt` 말 끝 → STT 결과 | 같은 단말 | 0.2 | 0.3 | 72 |
| `pub` STT 결과 → 발행 | 같은 단말 | 0.3 | 0.5 | 72 |
| `net` 발행 → 받음 | 단말 사이, 보정 | 1 | 1 | 72 |
| `mt_first` MT 시작 → 첫 조각 | 같은 단말 | 20.2 | 20.5 | 48 |
| `tts_first` 첫 구 → TTS 첫 조각 | 같은 단말 | 150.6 | 152.0 | 72 |
| `hold` TTS 첫 조각 → 장치로 첫 샘플 | 같은 단말 | 14.6 | 2054.9 | 72 |
| `listen` 받음 → 장치로 첫 샘플 | 같은 단말 | 243.0 | 2287.0 | 72 |
| `total` 말 끝 → 장치로 첫 샘플 | 섞임, 보정 | 244.5 | 2287.5 | 72 |

- 넣은 값을 되찾았다: 20 ms → 20.2, 150 ms → 150.6. 도구가 구간을 맞게 자른다는 뜻이다.
- `stt` 가 0 에 가까운 것은 mock 이라서다. 목 ASR 은 VAD 대기가 없다.
- 옮김 p50 292 · p95 2288 ms (n=48), 그대로 p50 163 · p95 169 ms (n=24).
- 끝점이 중요하다. 합성 첫 조각으로 재면 p95 314 ms, 장치로 첫 샘플로 재면 p95 2288 ms 다. 1초마다 문장이 나오는데 소리는 0.6~2.2초라 통이 밀린다. `first_audio_at` 이나 합성 시각으로 재면 이 지연이 안 보인다.

### 시계

- 같은 단말 구간은 `mono_ns` 로 뺀다. 단말 사이는 벽시계 지연에서 추정한 시계 차를 뺀다. 식은 `(A→B − B→A)/2`, 오차 상한은 왕복/2 다 (`clock.py`).
- 본 회차는 세 프로세스가 한 시계를 쓴다. 추정 시계 차 0 ms, 왕복/2 0 ms. 표본 49/12.
- 어긋남 복원: 로그의 `wall_ms` 에 ssafy-01 −300, ssafy-03 +5000 을 더했다. 추정값은 300, 5300, 5000 ms 다. 행별 `total` 최대 차이 0. `total_raw` p50 은 245 → −133, p95 는 2289 → 5614 로 틀어졌다. **로그 값에 더한 모의다. 단말 시계를 실제로 바꾸지 않았다.** 원본 `runs-final/analysis.json`.
- 듣기만 한 단말은 나가는 메시지가 없어 못 잰다. `net`·`total` 을 비우고 표에 경고한다. `test_clock_of_a_device_that_only_listened_is_unknown`. 잴 때 단말마다 한 번은 말한다.

### 진짜 화면 앱

`frontend/dist` 를 헤드리스 Chromium 480x320 으로 띄웠다. 승인과 대화 신청 버튼을 눌렀다. 원본 `runs-final/browser/`, 화면 `moderator-queue.png` 등.

- 발화 6 · 행 12 · 다 있는 행 12 · 페이지 오류 0 · 원문 0건.
- 클릭 `c-1 floor.grant` 는 `client_cmd → screen_cmd → screen_result → floor_pub → floor_recv → mic_open` 으로 이어졌다. 합 2 ms.
- 표의 `drv-*` 4건에 `client_cmd` 가 없다고 나온다. 맞는 표시다. 그 명령은 드라이버가 WS 로 보냈다. 화면에 세션 시작 버튼이 없다.

### 진짜 VAD

mock 은 말 끝을 흉내 낼 뿐이라 따로 봤다. 진짜 Silero VAD, 저장소 WAV 30개, sensevoice 와 같은 설정. 원본 `vad/vad_end.json`.

- 검출 지연이 30개 모두 500 ms 다. `front.start + len(samples)` 가 구간 끝이고 0.5초 무음 뒤에 확정된다는 해석과 맞는다.
- 에너지 기준 끝과의 차이: p50 +98 ms, 22/30 이 ±150 ms 안, 범위 −664 ~ +1218 ms. 8개가 밖이다. 어느 쪽이 참인지는 안 가렸다. 그래서 시작점은 "VAD 구간 끝" 이라는 정의로 적었다.

### 로그 비용

원본 `runs-final/cost.json`, `runs-final/analysis.json`. 조건은 본 회차와 같다.

| 항목 | 값 | 조건 |
|---|---|---|
| 줄당 시간, 꺼짐 | p50 0.6 µs | 20000회 |
| 줄당 시간, 켬 | p50 19.9 µs · p99 38.0 µs · 최대 310 µs | 20000회. 파이프 뒤 `cat` |
| `_pull` 표시 없음 / 있음 | p50 1.36 / 1.35 µs · p99 2.14 / 3.96 µs | 20000회. 예산 20 ms |
| 발화당 줄 수 | 38.8줄 (01: 16.9 · 02: 10.5 · 03: 11.4) | 3대, 듣는 단말 2대. 화면 줄 11.7줄 포함 |
| 발화당 크기 | 9.0 kB, 줄당 232 B | 사람용 줄은 따로 1.0 kB |
| 하루치 (한 단말) | 7.0 ~ 11.5 MB | 10초에 한 발화 × 8시간. 줄 크기만 |
| 200 MB 상한까지 | 17 ~ 29일 | 위. journald 메타·압축·사람용 줄 제외 |
| 켜고 끈 CPU | 끔 5.25~5.36초 → 켬 5.38~5.51초 | 66초 회차 각 3번, 3대 합. 차 평균 0.127초 = 단말당 코어의 0.064% |
| 끝내기 | 0.064 ~ 0.114초 | 켬·끔 같다. 시한 5초 |

### 개인정보

- 결정: 기본은 글자 수와 키만, `--log-text` 일 때만 원문. 기록 `../../decisions/2026-11-06-log-text-default-off.md`.
- 원문 문장 검색: 본 회차 `.jsonl`·`.err` 0건. `on-1` 0건. `log-text` 회차 66건 (`runs-final/analysis.json`).

### 잃은 줄과 시험

- 줄을 무작위로 지웠다 (씨앗 183). 1·5·30·100개 모두 누락 0, 오탐 0 (`runs-final/analysis.json`). 시험: `test_removing_one_listener_line_is_reported_as_missing` 은 경로의 줄마다 돈다.
- 망가뜨리기: 제품 코드 33곳. 첫 판 32곳을 잡았다 (`mutations-first.md`). 못 잡은 곳은 `node.run` 의 진짜 B 판 원문 배선이었다. `make_node` 시험을 더해 33곳을 잡았다 (`mutations.md`). 스크립트 `harness/mutations.py`.
- 명령과 결과 (`verify/`):

| 명령 | 결과 |
|---|---|
| `pytest backend infra/monitoring -q` 전용 브로커 | 1303 passed, skip 0 |
| 같은 시험, 시스템 브로커 1883 | 1303 passed |
| `pytest ai/tests -q` | 68 passed, 5 deselected |
| `npm test` | 14 pass |
| `npm run lint` | 경고 3. 전부 이 MR 파일 아님 (`ConnectingOverlay.tsx`, `sessionStore.tsx`) |
| `npm run build` | 통과 |
| `check.sh --title … --body mr-body.md` | 통과 19, 실패 0 |

⚠️ 시스템 브로커는 다른 세션과 같이 쓴다. `review-mr86` 이 같은 시험을 돌리는 동안 retained `floor_state` 가 섞여 브로커 시험이 흔들렸다 (8개 fail, 다음 판 2개 fail). 제 코드 탓이 아닌지 가리려고 `E111_TEST_MQTT_PORT` 로 전용 브로커에서 `test_node_broker.py` 를 5판 돌렸다. 13 passed × 5. 다른 세션이 끝난 뒤 시스템 브로커로도 통과했다.

### 대시보드

노트북 일회용 스택 (`-p e111-s183-test`, 끝나고 내렸다). 진짜 회차 로그를 운반기 모양으로 넣었다. EC2 는 안 건드렸다. 로그는 커밋 3b32d99 판 회차 `runs/main` 이다. 패널과 줄 모양은 그 뒤 안 바뀌었다.

- 라벨: host · job · kind · level · unit + Loki 가 붙인 service_name. 스트림 3개 (1473줄, 발화 36개).
- 패널 쿼리를 그대로 던졌다. 패널 9·11·12·13·14 에 값이 나왔다. 패널 10 은 비었다. 그 회차에 버린 발화가 0개라서 맞다. `dashboard/panel_queries.json`.
- 화면: `dashboard/dashboard-trace.png`. 이 시험판에만 익명 보기를 켰다. 저장소 compose 는 그대로다.

### 진짜 journald

WSL 의 systemd 사용자 유닛으로 줄을 냈다. 도구가 `-o cat`·`-o json`·기본 출력·운반기 변환을 다 읽었다 (`verify/journal-*`). 원문 없음.

## 겹침

| MR | 파일 | 결과 |
|---|---|---|
| !86 | `backend/control/node.py` | 글자 충돌 없음. 합친 트리 backend 1359 passed |
| !87 | `backend/control/node.py` | 글자 충돌 없음. 합친 트리 backend 1289 passed |
| !88 | 없음 (`backend/tools/floor_scenario` 와 폴더가 다르다) | 합친 트리 backend 1293 passed |

- `node.py` 변경: `parse_args` 한 줄, `Node.__init__` 한 칸, `publish_state`·`on_state` 한 줄씩, 보냄 줄, `make_node`, `run` 의 `log` 인자.
- ⚠️ **!86 과 !87 은 서로 충돌한다.** `backend/control/floor.py`. 제 브랜치와 무관하다. 먼저 머지하는 쪽 뒤에 다른 쪽이 rebase 해야 한다. `verify/pytest-merged-86-87.txt` 의 오류 15개는 그 충돌 표시 때문에 난 수집 오류다. 시험 결과가 아니다.

## 지시와 다르게 한 것

1. **칸 이름.** 지시는 `ts_mono`·`ts_wall` 이다. 기존 `mono_ns`·`wall_ms` 를 그대로 뒀다. 도구·시험·지난 기록이 이 이름을 읽는다. 단위가 이름에 있다.
2. **`ai/` 를 고쳤다.** 지시 목록에 없다. `Utterance` 에 선택 칸 `speech_end_s`, sensevoice 3줄, 목 몇 줄. VAD 구간 끝을 백엔드가 알 길이 이것뿐이다. AI 트랙 확인이 필요하다.
3. **`device/` 에 "필요한 줄" 보다 더 넣었다.** 사람용 줄의 원문을 뺐다 (지시 6번의 기본값을 참으로 만들려고). `EarOutput` 에 위치 표시를 더했다. 소리와 재생 순서는 그대로다 (`test_watching_does_not_change_the_sound`).
4. **`EventLog` 가 쓰기 실패를 삼킨다.** A 동작이 조금 바뀐다. 전에는 표준 출력이 닫히면 예외가 올라갔다. 줄을 Spoken 앞에 써서 안 막으면 문장을 잃는다.
5. **줄을 더 만들었다.** `floor_pub`·`floor_recv`·`mic_open`·`mic_close`·`screen_cmd`·`screen_result`·`screen_push`. 지시 목록에 없다. 화면 명령부터 잇고 시계 차를 재는 데 필요하다.
6. **Alloy 는 안 고쳤다.** 라벨을 안 늘리니 고칠 것이 없었다. 라벨 집합을 시험으로 묶었다.
7. **`tools/utt_trace/cost.py` 를 저장소에 넣었다.** Pi 에서 같은 값을 재려고.
8. **화면 앱 시험을 더했다.** `frontend/tests/`, `npm test`. 저장소에 러너가 없어 Node 내장 `node --test` 를 쓴다. 의존성 0. CI 에는 안 넣었다.
9. **`infra/systemd/e111-backend.service` 주석 한 줄**, `e111-logship sample` 에 계측 줄 표본.
10. **커밋 하나의 순서가 틀렸다.** `2d6a4b8` 는 전체 시험에서 fail 이 난 것을 보기 전에 같은 명령으로 커밋했다. fail 은 그 커밋 뒤 `aa00010` 에서 고쳤다. 브랜치 끝은 통과한다. 커밋별로 통과하지는 않는다.

## 사용자가 할 일

- `runs/` 는 옛 회차다 (커밋 3b32d99, 57MB, 이어폰 WAV 포함). 지우려던 명령을 안전 검사가 막아서 그대로 뒀다. 대시보드 확인의 원본이라 `runs/main` 은 남길 만하다. 나머지는 지워도 된다.
- MR 은 아래 초안으로 연다. Jira 는 이미 In Progress 다.
- `pytest` 를 다른 세션과 같이 돌릴 때는 `E111_TEST_MQTT_PORT` 로 전용 브로커를 쓴다. 안 그러면 브로커 시험이 흔들린다.

## 확인하지 않은 것

- **Pi 미측정. 전부다.** 줄당 시간, CPU, journald 실제 크기, 오디오 끊김에 미치는 영향, Wi-Fi 위의 `net`, 시계 차.
- **진짜 엔진 회차가 없다.** SenseVoice·MT·TTS 를 이 경로로 안 돌렸다. `SenseVoiceTranscriber` 의 `speech_end_s` 는 가짜 VAD 로 시험했고, 진짜 VAD 는 모델만 따로 돌렸다.
- **장치 경로.** `DeviceSource`·`DeviceSink` 를 안 돌렸다. `WavSource`·`WavSink` 뿐이다. 장치 입출력 버퍼 지연을 모른다. 끝점은 장치로 넘긴 순간이고 시작점은 블록이 도착한 순간이다.
- **어긋난 실제 시계.** 시계 차는 로그 값에 더한 모의로만 봤다. 비대칭 Wi-Fi 에서 오차를 안 쟀다. 세션 도중 시계가 움직이는 경우도 안 봤다.
- **VAD 끝과 에너지 끝이 다른 8개** 중 어느 쪽이 참인지.
- **`floor_net` 이 회차마다 다르다.** 본 회차 p50 32 ms, 브라우저 회차 표본 하나 0 ms. 발화 `net` 은 1 ms 다. 원인을 안 찾았다. 후보는 브로커 Nagle (`tools/e2e_demo/common.py:9-11`) 이다.
- **journald 가 막힐 때.** 표준 출력이 막히면 쓰는 스레드가 기다린다. A 는 원래 그렇다. B 의 받아 적는 쪽·재생 스레드도 이제 그렇다. 장치·소스 스레드는 안 막힌다. 안 쟀다.
- **브라우저에서 `client_ws close`.** 페이지를 다시 읽으면 닫힘 줄은 못 보내고 새 `open` 만 온다. 백엔드가 재시작할 때의 닫힘은 단위 시험과 Python 클라이언트로만 봤다.
- **줄 모양 v1 → v2 의 다른 소비자.** 저장소 안은 `report.py` 뿐이다. 팀원 개인 도구는 모른다.
- `infra/scripts/e111 ssh` 로 로그를 모으는 문서의 명령. Pi 접속 금지라 안 돌렸다.
- 팀원 리뷰. 이정범, 이승현, AI 트랙 모두 전이다.
- SRS N-02-R1 의 주 지표 끝점 문구. 문서가 저장소에 없다. 코드 주석만 봤다. `play_start` 를 주 지표로 쓰는 것이 맞는지 확인이 필요하다. 표에는 `to_tts`(합성 첫 조각 끝점)도 같이 낸다.

## 티켓·결정

- 티켓: `../../tickets/S15P31E111-183.md`. README 목록에 더했다. 면접 예상 질문 포함.
- 결정: `../../decisions/2026-11-06-trace-no-otel.md`, `2026-11-06-log-text-default-off.md`, `2026-11-06-first-sound-by-byte-position.md`, `2026-11-06-clock-from-two-way-delay.md`.
- 하네스: `harness/run_mock.py`, `browser_smoke.py`, `vad_end_check.py`, `dashboard_check.py`, `mutations.py`, `analyze.py`.

## MR 초안

- 제목: `[infra-feature] 발화 하나를 화면 앱부터 이어폰까지 같은 키로 따라가는 로그를 남긴다 (S15P31E111-183)`
- 대상: `develop`. 리뷰어 `ljb8512`. 라벨 `infra`, `feature`. 마일스톤 M3 예정.
- 화면 앱 부분은 `ynmeea` 확인이 필요하다. `Utterance` 칸은 AI 트랙 확인이 필요하다.
- 본문: `mr-body.md`. `check.sh` 통과. 명령: `bash .claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M3` 미리보기 뒤 본문을 이 파일로 바꾸고 `--apply`. 안 돌렸다.

DONE
