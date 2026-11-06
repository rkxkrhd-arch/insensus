> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 고치기 전 로그 현황 (origin/develop 6cc7930, 2026-11-06)

코드를 읽고 쓴 표다. 행 번호는 6cc7930 기준이다.

| 층 | 지금 남는 줄 | 키 | 어디에 저장 | 빠진 구간 |
|---|---|---|---|---|
| 화면 앱 | 없음. `console.*` 0개. `cmd_id` 는 붙여 보내기만 한다 (`frontend/src/net/screenSocket.ts:82-83`) | 없음 | 없음 | 명령 전송, 상태 수신, WS 연결·끊김 전부 |
| B 화면 서버 | 사람용: 붙음·끊김·모양 틀림 (`device/screen_ws.py:437,460,484`) | `화면N` | 표준 오류 → journald | 받은 명령 줄 없음. `cmd_id` 를 안 남긴다 (`:497`) |
| B 마이크·STT | 사람용: 마이크 열림·닫힘, 무음 (`device/device_b.py:498,532,756`) | 발언 번호만 | 표준 오류 → journald | 말 끝, STT 결과. `local_id` 를 만들고 줄에 안 쓴다 (`:749`) |
| AI 래퍼 | JSON `asr_segment` 등 (`ai/src/interp/asr/sensevoice.py:217`). `setup_logging` 을 `ai/tools/check_e2e.py:84` 만 부른다 | 없음 | 단말에서는 안 남는다 | VAD 구간 끝을 백엔드에 안 준다 (`Utterance` 는 text·lang 뿐, `ai/src/interp/common/types.py:18-22`) |
| A 발화 | JSON `mqtt_pub·recv·drop·unsent·link_*` (`control/mqtt_log.py`) | utt 네 값, local_id | `--log` 일 때 표준 출력 → journald | `mqtt_recv` 시각은 루프에서 꺼낸 시각이다 (`:15`). 안 보낸 Spoken 줄 없음 (`:16`) |
| A 발언권 | 사람용 `발언권: …` (`control/node.py:271-277,284,453`) | 세션·발언 번호가 글 안에 있다 | 표준 오류 → journald | floor_state 발행·수신의 JSON 줄 없음. 단말 간 시계를 잴 자료도 없다 |
| B 재생 | 사람용 한 줄: 첫 조각·소리 길이·끊김·**원문** (`device/device_b.py:682-689`) | sender·turn·index. 세션 없음 | 표준 오류 → journald | play_cmd ~ play_done JSON 전부. 첫 샘플 시각을 재고 줄에 안 쓴다 (`device/audio_out.py:443-449`) |
| e2e_demo | JSON (`tools/e2e_demo/`) | utt, local_id | `<out>/<단말>.jsonl` | 진짜 B 경로가 아니다. 합성 첫 조각을 첫 소리로 본다 (`listener.py:182-184`). 듣는 단말 하나만 남는다 (`report.py:120`) |
| 운반 | journald → jsonl → rsync → Alloy → Loki (`infra/monitoring/pi/e111-logship`) | host·kind·unit·level 라벨 | 단말 7일, Loki 14일 | 오프라인이면 안 돈다. 사람용 줄의 원문이 EC2 까지 간다 (`control/node.py:298`, `device/device_b.py:688`) |
| 대시보드 | 상태와 사람용 문구 정규식 (`e111-pi.json` 패널 5·6·7) | host | Grafana | 발화 추적 패널 없음 |
| 시계 | `mono_ns`(단말 안), `wall_ms`(단말 사이) (`contract/eventlog.py:70-71`) | - | 줄 안 | 오프라인 시계 기준은 미정 (`infra/version-pin.md:75`) |

## 읽다가 찾은 것

1. `report.py:120` 의 `first.setdefault((stage, key), line)` 은 발화 키마다 첫 줄만 남긴다. 듣는 단말이 둘이면 뒤 단말의 지연이 사라진다.
2. `Speaking` 은 소리를 쌓았다가 넣는다 (`device/play.py:127-129`). 그래서 합성 첫 조각과 첫 소리는 다른 시각이다.
3. `_play` 는 통에 다 넣으면 돌아온다 (`device/device_b.py:653`). 그 시각은 재생 끝이 아니다.
4. `begin()` 은 `playback` 을 새로 만든다 (`device/audio_out.py:533`). 앞 발화가 통에 남으면 그 소리가 새 발화의 `first_audio_at` 을 찍는다. 그래서 `first_audio_at` 을 그대로 쓰면 이어 말할 때 첫 소리가 틀린다.
5. `Play` 에는 세션 ID 가 없다 (`contract/events.py:231-232`). B 가 `SessionStarted` 로 받아 들고 있어야 키를 만든다.
