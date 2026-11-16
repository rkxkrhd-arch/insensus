# 발화 하나 따라가기 (S15P31E111-183)

말 끝부터 다른 단말의 이어폰까지 한 발화가 지난 길을 같은 키로 잇는다. 단말 여러 대의 로그를 모아 구간 표를 낸다. 인터넷이 없어도 돈다.

```
화면 앱 ─ client_cmd ┐
B 화면 서버 ─ screen_cmd · screen_result
A ─ floor_pub ═ MQTT ═ 다른 단말 A ─ floor_recv ─ B ─ mic_open
                                                     │ 말한다
말하는 단말 B ─ speech_end ─ asr_done ─ A ─ mqtt_pub ═ MQTT ═╗
듣는 단말   A ─ mqtt_recv ─ B ─ play_cmd ─ mt_start ─ mt_first_fragment ─ tts_first_in ─ tts_first_audio ─ play_start ─ play_done
            화면 앱 ─ client_state(자막)
```

## 쓰는 법

1. 켠다. 단말마다 `~/.config/e111/backend.env` 에 `E111_BACKEND_ARGS="--log"` 를 넣고 백엔드를 다시 띄운다. 끄면 줄을 안 쓴다.
2. 잰다. 세션을 열고 말한다. **단말마다 한 번은 말한다.** 말을 안 한 단말은 시계 차를 못 잰다 (아래 "시계").
3. 모은다. 단말마다 파일 하나로 받는다. 노트북이 핫스팟에 붙어 있으면 된다.
   ```bash
   for n in 1 2 3; do infra/scripts/e111 ssh $n 'journalctl --user -u e111-backend -o cat --since "-1h"' > ssafy-0$n.log; done
   ```
4. 표를 낸다.
   ```bash
   cd backend && python -m tools.utt_trace.report ../ssafy-*.log --out ../trace-out
   ```

`tools/utt_trace` 는 표준 라이브러리만 쓴다. `journalctl -o cat`, 기본 출력, `-o json`, `--log` 표준 출력, 운반기 파일(`~/e111-logship/out/*.jsonl`)을 다 읽는다.

## 층별 현황

| 층 | 남는 줄 | 키 | 어디에 저장 | 아직 빠진 구간 |
|---|---|---|---|---|
| 화면 앱 | `client_cmd` · `client_state` · `client_ws` (`frontend/src/net/clientLog.ts`) | `cmd_id`, 자막 `seq` | `/ws` 로 보내 B 가 적는다 | 그림이 실제로 그려진 시각. 받은 시각까지만 안다 |
| B 화면 서버 | `screen_cmd` · `screen_result` · `screen_push` (`backend/device/screen_ws.py`) | `cmd_id`, `seq`, utt | 표준 출력 → journald | 없음 |
| B 마이크·STT | `mic_open` · `mic_close` · `speech_end` · `asr_done` (`backend/device/device_b.py`) | 세션·발언, `local_id` | 표준 출력 → journald | 사람이 말을 멈춘 순간. VAD 구간 끝으로 대신한다 |
| A 발화·발언권 | `mqtt_*` · `floor_pub` · `floor_recv` (`backend/control/mqtt_log.py`) | utt, `local_id`, (epoch, seq) | 표준 출력 → journald | 안 보낸 문장은 줄이 없다. 표에서 `안 보낸 문장` 으로 센다 |
| B 재생 | `play_cmd` · `mt_*` · `tts_*` · `play_start` · `play_done` · `dropped` (`backend/device/play_trace.py`). `mt_*` 는 재생 스레드, `tts_*` · `play_*` 는 이어폰 스레드가 쓴다 (-178) | utt | 표준 출력 → journald | 장치 버퍼 지연. 장치로 넘긴 순간까지만 안다. 번역 자막(`utterance.translated`)을 화면에 민 시각. `screen_push` 는 원문 줄만 적는다 |
| AI 래퍼 | `asr_segment` 등 (`ai/src/interp/common/logging.py`). -197 부터 `--mic` 단말의 사람용 줄로 남는다 (`backend/main.py` `FieldsFormatter`) | 없음. `local_id` 가 없어 계측 줄과 못 잇는다 | 표준 오류 → journald | 계측 줄(JSON)에는 `speech_end_s` 만 넘긴다 |
| 운반 | `e111-logship` → Alloy → Loki | host·kind·unit·level | 단말 7일, Loki 14일 | 오프라인이면 안 돈다. 파일을 직접 모은다 |
| 대시보드 | `e111-pi.json` 의 `발화 추적` 줄 | `| json` 으로 조회 때 펼침 | Grafana | 단말을 건너는 구간. 도구로만 낸다 |

## 공통 줄

한 줄 = JSON 하나. 정본은 `backend/contract/eventlog.py` 다. A 와 B 가 `EventLog` 하나에 쓴다 (`backend/main.py`).

```json
{"v":2,"device":"ssafy-03","stage":"play_start","mono_ns":36853982764712,"wall_ms":1793935148551,
 "session":"s-b2a1a780-1","turn":1,"utt":"s-b2a1a780-1/1/ssafy-02/1","local_id":null,"extra":{"from_cmd_ms":247.4}}
```

| 칸 | 뜻 |
|---|---|
| `session` · `turn` | 세션과 발언 번호. 발화 번호가 생기기 전의 줄도 이 둘로 묶인다 |
| `utt` | 발화 키 `세션/발언/보낸 단말/발화 번호`. A 가 보낼 때 정해진다 |
| `local_id` | B 가 문장에 붙인 이름. `speech_end` · `asr_done` 을 `mqtt_pub` 와 잇는다 |
| `mono_ns` | 단말 안 시각. 단말 사이에서 빼지 않는다 |
| `wall_ms` | 벽시계. 단말 사이에서 쓰되 "시계" 절대로 보정한다 |
| `extra` | 줄마다 다른 값 |

⚠️ `speech_end` · `play_start` · `play_done` · `client_*` 는 지나간 시각을 찍는다. 그래서 파일의 줄 순서와 시각 순서가 다를 수 있다.

## 구간과 시계

같은 단말 안은 `mono_ns` 로 뺀다. 단말 사이는 벽시계로 빼고 시계 차를 뺀다.

| 구간 | 시계 | 뜻 |
|---|---|---|
| `stt` | 같은 단말 | 말 끝 → STT 결과. VAD 의 무음 대기(0.5초)가 든다 |
| `pub` | 같은 단말 | STT 결과 → MQTT 발행 |
| `net` | 단말 사이, 보정 | 발행 → 받음 |
| `to_b` · `wait` | 같은 단말 | 받음 → 재생 지시 → 재생 스레드 시작 (앞 발화 대기) |
| `mt_first` · `mt_clause` | 같은 단말 | MT 시작 → 첫 조각 · 첫 구 |
| `tts_first` | 같은 단말 | 첫 구 → TTS 첫 조각 |
| `hold` | 같은 단말 | TTS 첫 조각 → 장치로 첫 샘플. 소리 쌓기(`device/play.py`) + 앞 발화의 남은 소리 |
| `listen` | 같은 단말 | 받음 → 장치로 첫 샘플 |
| `audio` | 같은 단말 | 첫 샘플 → 마지막 샘플 |
| `total` | 섞임, 보정 | **말 끝 → 장치로 첫 샘플** = stt + pub + net + listen. 주 지표 |
| `to_tts` | 섞임, 보정 | 말 끝 → TTS 첫 조각. 첫 샘플이 아니라 합성 첫 조각을 끝점으로 본 값이다 |
| `total_raw` | 단말 사이 | 벽시계를 그대로 뺀 값. 시계가 틀리면 틀린 만큼 틀린다 |

**시계.** 핫스팟에는 NTP 가 없을 수 있다 (`infra/version-pin.md`). 그래서 벽시계를 믿지 않고 로그로 시계 차를 추정한다. 단말 A → B 와 B → A 의 지연을 재면 `시계 차 ≈ (A→B − B→A) / 2` 다. NTP 와 같은 계산이다. 자료는 진짜 경로의 `mqtt_pub → mqtt_recv` 와 `floor_pub → floor_recv` 다. 쪽마다 제일 짧은 값을 쓴다.

- 오차 상한은 `왕복/2` 다. 표에 같이 적는다. 두 쪽 지연이 다른 만큼 틀린다.
- **돌아오는 방향이 없으면 못 잰다.** 듣기만 한 단말에서는 나가는 메시지가 없다. 그 행의 `net` · `total` 은 비고 표에 경고가 뜬다. 짐작으로 채우지 않는다. `total_raw` 는 남는다. 그래서 잴 때 단말마다 한 번은 말한다.
- 세션 동안 시계 차가 일정하다고 본다. 도중에 시계가 움직이면 틀린다.

**두 끝점이 아는 것.** 시작점은 VAD 구간 끝이고, 블록이 도착한 시각에 맞춘다. 사람이 말을 멈춘 순간보다 블록 하나(20 ms)와 입력 버퍼만큼 늦다. 끝점은 장치로 넘긴 순간이다. 귀에 닿는 순간보다 출력 버퍼만큼 이르다.

## 잃은 줄

그 행에서 기대한 줄이 없으면 `잃은 줄` 칸에 `단말:줄 이름` 으로 적고 그 줄에 걸린 구간을 비운다.

- 기대하지 않는 것은 안 적는다: 옮기지 않는 발화의 MT 줄, 수신 판정이 버린 발화(`mqtt_drop:사유`), B 가 버린 발화(`dropped:사유`)의 뒤 줄, 화면 앱을 안 띄운 단말의 `client_*`.
- B 가 버린 사유: `not_ready` (모델·이어폰이 안 열림) · `no_lang` · `no_mt` (번역기 없음) · `play_error` · `no_audio` (구가 없음) · `stale` (늦어서 소리만 건너뜀, -193) · `stopped` (끼어들기 · 진행자 회수 · 세션 종료, -178 · -242. 통을 비울 때 소리가 남아 있던 앞 발화도 이것으로 끝난다) · `ear_dead` (죽은 이어폰 출력을 닫으며 쌓인 소리를 버림, -204). `stale` 은 번역 줄이 남고 소리 줄만 없다. `ear_dead` 는 다음 재생을 꺼낼 때 죽음을 알아서, 그 앞 발화들의 `play_start`·`play_done` 대신 남는다.
- `--play` 없이 띄운 단말은 이어폰 스레드가 없다. 그 단말의 행은 `tts_*` · `play_*` 를 잃은 줄로 적는다. 소리를 재려면 `--play` 로 띄운다.
- 세션에 줄이 하나도 없는 단말은 듣는 단말로 안 친다.
- 끝낼 때 소리가 남아 있으면 `play_done` 이 없다. 통을 비우므로 그 소리는 안 나간다.

## 원문 범위

기본은 글자 수와 키만 남긴다. 켤 때만 원문을 남긴다. `--log-text` 다.

| 자리 | 기본 | `--log-text` |
|---|---|---|
| 계측 줄 `text` · `clause` (`EventLog`) | `chars` 만 | `chars` + 원문 |
| 진짜 B 판 사람용 줄 (`보냄` · `옮김` · `재생` · 버림) | 글자 수. ⚠️ 하나 예외: 번역기 없이 버리는 줄(`device_b.py` handle)은 원문이다 | 원문 |
| AI 래퍼 사람용 줄 `asr_segment` (`main.py` `FieldsFormatter`, -197) | `chars` 만 | 같다. 켜도 원문을 안 붙인다 |
| 화면 앱 `client.log` | 번호·단말만. 백엔드도 칸마다 정한 낱말·번호 꼴만 적고, 안 맞는 칸은 이름만 `cut` 에 남긴다 (`screen_ws.py` `CLIENT_FIELDS`) | 같다. 켜도 안 싣는다 |
| 가짜 B 판 사람용 줄 | 원문 | 원문. 키보드로 친 시험 문장이다 |
| `tools/e2e_demo` | 원문 | 원문. 대본 문장으로 돌리고 정답과 나란히 본다 |

왜: 운반기가 journald 를 EC2 까지 나른다. 회의 내용이 인터넷 서버에 남으면 안 된다. 원문은 받아 적기·번역 품질을 볼 때 그 회차만 켠다.

## 비용 재기

`--log` 를 꺼도 도는 일은 정수 덧셈 몇 개와 `if` 몇 개다. 꺼져 있으면 스레드가 안 늘고 재생 경로는 원래 함수 그대로 돈다.

켰을 때의 줄당 시간과 이어폰 `_pull` 한 번은 잴 단말에서, 발화당 줄 수·크기와 하루치는 "쓰는 법" 3 에서 모은 로그로 잰다 (`backend/` 에서).

```bash
python -m tools.utt_trace.cost --log ../ssafy-*.log --out cost.json
```

잰 값과 조건(단말, 커밋, 엔진, 부하)은 MR 본문에 적는다. 회차와 커밋마다 바뀌는 값이라 이 문서에 두지 않는다.

## 대시보드로 보기

`e111-pi.json` 의 `발화 추적` 줄이다. 라벨을 늘리지 않고 조회할 때 `| json` 으로 펼친다. 단말을 건너는 구간은 LogQL 로 못 잇는다. 그래서 같은 단말 구간만 있다.

노트북에서 진짜 회차의 로그로 보려면 파일을 운반기 모양으로 바꿔 넣는다 (`README.md` "노트북에서 확인하기" 의 compose 명령을 그대로 쓴다).

```bash
python3 - <<'EOF'
import datetime, json, pathlib, sys
for name in ("ssafy-01", "ssafy-02", "ssafy-03"):
    out = pathlib.Path(f"/tmp/e111-logs/{name}"); out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{name}-trace.jsonl", "w", encoding="utf-8") as f:
        for raw in open(f"{name}.log", encoding="utf-8"):
            if raw.startswith('{"v":'):
                ts = datetime.datetime.fromtimestamp(json.loads(raw)["wall_ms"] / 1000).astimezone().isoformat()
                f.write(json.dumps({"ts": ts, "host": name, "kind": "log", "unit": "e111-backend.service", "level": "info", "msg": raw.strip()}, ensure_ascii=False) + "\n")
EOF
```

## 줄을 더할 때

1. `Stage` 에 이름을 더한다 (`backend/contract/eventlog.py`). 시험이 표와 맞는지 본다.
2. 장치 콜백(소리 스레드)에서 바로 쓰지 않는다. 시각만 찍고 넘긴다 (`EarOutput.mark_first`, `DeviceB._heard_work`).
3. 값을 만드는 데 시간이 들면 `log.enabled` 로 먼저 거른다.
4. 그 줄을 구간에 쓰면 `tools/utt_trace/rows.py` 의 기대 목록에 넣는다. 안 넣으면 잃어도 표에 안 뜬다.
