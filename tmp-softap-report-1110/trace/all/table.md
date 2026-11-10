# 발화 추적

단말 2대 · 세션 10개 · 줄 995 · 발화 20 · 듣는 단말별 행 20 · 다 있는 행 19 · 잃은 줄이 있는 행 1 · 안 보낸 문장 0

못 읽은 줄 0 · 겹친 줄 2 · 계측 줄 아닌 줄 610

## 구간 (ms)

| 구간 | 시계 | 설명 | p50 | p95 | 최소 ~ 최대 | n |
|---|---|---|---:|---:|---:|---:|
| stt | 같은 단말 | 말 끝 → STT 결과 (VAD 무음 대기 포함) | 671 | 1464 | 164 ~ 1567 | 20 |
| pub | 같은 단말 | STT 결과 → MQTT 발행 | 3 | 10 | 1 ~ 6972 | 20 |
| net | 단말 사이 | 발행 → 받음 (시계 차 보정) | 6 | 12 | 4 ~ 22 | 20 |
| net_raw | 단말 사이 | 발행 → 받음 (벽시계 그대로) | 6 | 11 | 4 ~ 21 | 20 |
| to_b | 같은 단말 | 받음 → 재생 지시 | 0 | 0 | 0 ~ 0 | 20 |
| wait | 같은 단말 | 재생 지시 → 재생 스레드 시작 (앞 발화 대기) | 0 | 0 | 0 ~ 0 | 20 |
| mt_first | 같은 단말 | MT 시작 → 첫 조각 | 105 | 136 | 91 ~ 142 | 20 |
| mt_clause | 같은 단말 | MT 시작 → 첫 구를 TTS 에 | 311 | 436 | 191 ~ 458 | 20 |
| tts_first | 같은 단말 | 첫 구 → TTS 첫 조각 | 1285 | 1813 | 868 ~ 2112 | 20 |
| hold | 같은 단말 | TTS 첫 조각 → 장치로 첫 샘플 (쌓기 + 앞 발화의 남은 소리) | 9 | 1714 | 1 ~ 2688 | 20 |
| listen | 같은 단말 | 받음 → 장치로 첫 샘플 | 1639 | 3453 | 1092 ~ 4812 | 20 |
| audio | 같은 단말 | 첫 샘플 → 마지막 샘플 | 2160 | 10701 | 1060 ~ 10701 | 19 |
| caption | 같은 단말 | 재생 지시 → 화면이 자막 받음 | -441526 | 2 | -1200656 ~ 2 | 20 |
| to_tts | 섞임 | 말 끝 → TTS 첫 조각 (시계 차 보정) | 2302 | 4147 | 1442 ~ 9032 | 20 |
| total | 섞임 | 말 끝 → 장치로 첫 샘플 (시계 차 보정). 주 지표 | 2308 | 5500 | 1450 ~ 9048 | 20 |
| total_raw | 단말 사이 | 말 끝 → 장치로 첫 샘플 (벽시계 그대로) | 2308 | 5500 | 1450 ~ 9048 | 20 |

| 말 끝 → 첫 샘플 | p50 | p95 | 최소 ~ 최대 | n |
|---|---:|---:|---:|---:|
| 옮김 | 2308 | 5500 | 1450 ~ 9048 | 20 |
| 그대로 | - | - | - ~ - | 0 |

## 시계 차

추정값이다. `왕복/2` 가 오차 상한이다 (tools/utt_trace/clock.py).

| 단말 A | 단말 B | B − A (ms) | 왕복/2 (ms) | 표본 A→B | 표본 B→A |
|---|---|---:|---:|---:|---:|
| ssafy-01 | ssafy-02 | -0 | 4 | 80 | 15 |

## 잃은 줄

| 줄 | 잃은 수 |
|---|---:|
| play_done | 1 |

행은 아래 발화 표의 `잃은 줄` 칸에 있다.

## 명령 (ms)

| 구간 | 시계 | 설명 | p50 | p95 | 최소 ~ 최대 | n |
|---|---|---|---:|---:|---:|---:|
| ws_up | 같은 단말 | 화면 앱 보냄 → B 받음 | 0 | 1 | 0 ~ 14 | 69 |
| judge | 같은 단말 | B 받음 → floor_state 발행 | 0 | 1 | 0 ~ 11 | 36 |
| floor_net | 단말 사이 | floor_state 발행 → 대상 단말 받음 (시계 차 보정) | 10 | 22 | 8 ~ 22 | 11 |
| to_mic | 같은 단말 | 대상 단말 받음 → 마이크 열림 | 36 | 294 | 20 ~ 294 | 14 |
| cmd_total | 섞임 | 화면 앱 보냄 → 마이크 열림 | 1 | 277 | 0 ~ 295 | 35 |

| 단말 | cmd_id | 명령 | 대상 | 결과 | ws_up | judge | floor_net | to_mic | 합 | 잃은 줄 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| ssafy-01 | c-1 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-2 | floor.moderator_speak | ssafy-01 | 받음 | 1 | 1 | - | 276 | 277 | - |
| ssafy-01 | c-3 | floor.moderator_speak | - | 받음 | 1 | 0 | - | - | 1 | - |
| ssafy-01 | c-4 | floor.moderator_speak | ssafy-01 | 받음 | 0 | 0 | - | - | - | ssafy-01:mic_open |
| ssafy-01 | c-5 | floor.moderator_speak | ssafy-01 | 받음 | 0 | 0 | - | 41 | 42 | - |
| ssafy-01 | c-6 | floor.moderator_speak | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-7 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-8 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-02 | c-1 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-9 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 8 | 104 | 112 | - |
| ssafy-02 | c-2 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-3 | floor.request | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-10 | floor.grant | ssafy-02 | 받음 | 0 | 1 | 8 | 20 | 29 | - |
| ssafy-02 | c-4 | floor.release | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-5 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-6 | floor.cancel | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-7 | floor.request | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-8 | floor.cancel | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-9 | floor.request | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-11 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 10 | 34 | 45 | - |
| ssafy-02 | c-10 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-12 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-02 | c-11 | floor.moderator_speak | - | not_moderator | 1 | - | - | - | - | - |
| ssafy-01 | c-13 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-02 | c-12 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-14 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 10 | 20 | 30 | - |
| ssafy-02 | c-13 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-15 | session.end | - | 받음 | 1 | 0 | - | - | 2 | - |
| ssafy-01 | c-16 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-02 | c-14 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-17 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 10 | 43 | 54 | - |
| ssafy-02 | c-15 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-16 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-18 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 10 | 36 | 46 | - |
| ssafy-02 | c-17 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-19 | session.end | - | 받음 | 1 | 0 | - | - | 1 | - |
| ssafy-01 | c-20 | session.start | - | 받음 | 1 | 0 | - | - | 1 | - |
| ssafy-02 | c-18 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-21 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 10 | 36 | 46 | - |
| ssafy-02 | c-19 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-22 | session.start | - | 받음 | 14 | 11 | - | - | 25 | - |
| ssafy-01 | c-23 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-24 | session.start | - | 받음 | 1 | 0 | - | - | 1 | - |
| ssafy-02 | c-20 | floor.request | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-25 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 12 | 88 | 101 | - |
| ssafy-02 | c-21 | floor.release | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-22 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-26 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 12 | 24 | 36 | - |
| ssafy-02 | c-23 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-27 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-28 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-29 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-30 | session.start | - | 받음 | 1 | 0 | - | - | 1 | - |
| ssafy-02 | c-24 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-25 | floor.cancel | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-26 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-27 | floor.cancel | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-28 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-29 | floor.cancel | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-02 | c-30 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-31 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 14 | 41 | 55 | - |
| ssafy-02 | c-31 | floor.release | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-32 | floor.moderator_speak | ssafy-01 | 받음 | 1 | 0 | - | 294 | 295 | - |
| ssafy-01 | c-33 | floor.moderator_speak | - | 받음 | 0 | 0 | - | - | 1 | - |
| ssafy-01 | c-34 | session.end | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-01 | c-35 | session.start | - | 받음 | 0 | 0 | - | - | 0 | - |
| ssafy-02 | c-32 | floor.request | - | 받음 | 1 | - | - | - | - | ssafy-02:floor_pub |
| ssafy-01 | c-36 | floor.grant | ssafy-02 | 받음 | 0 | 0 | 22 | 36 | 58 | - |
| ssafy-02 | c-35 | floor.release | - | 받음 | 0 | - | - | - | - | ssafy-02:floor_pub |

## 발화별

| 발화 | 듣는 단말 | 상태 | stt | net | listen | total | total_raw | 끊김 | 잃은 줄 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| s-2d3ae853-1/1/ssafy-01/1 | ssafy-02 | ok | 397 | 10 | 1491 | 1899 | 1899 | 0 | - |
| s-2d3ae853-1/3/ssafy-01/1 | ssafy-02 | ok | 702 | 10 | 1270 | 1983 | 1982 | 0 | - |
| s-2d3ae853-1/3/ssafy-01/2 | ssafy-02 | ok | 164 | 8 | 1276 | 1450 | 1450 | 0 | - |
| s-2d3ae853-2/1/ssafy-02/1 | ssafy-01 | ok | 670 | 6 | 1092 | 1769 | 1769 | 0 | - |
| s-2d3ae853-2/2/ssafy-02/1 | ssafy-01 | ok | 745 | 6 | 1678 | 2439 | 2441 | 0 | - |
| s-2d3ae853-2/3/ssafy-02/1 | ssafy-01 | ok | 736 | 6 | 1852 | 2596 | 2596 | 0 | - |
| s-2d3ae853-3/1/ssafy-02/1 | ssafy-01 | ok | 301 | 4 | 1509 | 1817 | 1818 | 0 | - |
| s-2d3ae853-4/1/ssafy-02/1 | ssafy-01 | ok | 884 | 4 | 1942 | 2832 | 2831 | 0 | - |
| s-2d3ae853-4/2/ssafy-02/1 | ssafy-01 | ok | 299 | 4 | 1965 | 2271 | 2272 | 0 | - |
| s-2d3ae853-5/1/ssafy-02/1 | ssafy-01 | missing | 357 | 4 | 1943 | 2308 | 2308 | - | ssafy-01:play_done |
| s-a62f0469-2/1/ssafy-02/1 | ssafy-01 | ok | 406 | 6 | 1517 | 1932 | 1932 | 0 | - |
| s-a62f0469-2/2/ssafy-02/1 | ssafy-01 | ok | 1464 | 6 | 1874 | 3347 | 3347 | 0 | - |
| s-a62f0469-2/2/ssafy-02/2 | ssafy-01 | ok | 1567 | 4 | 2571 | 4148 | 4147 | 0 | - |
| s-a62f0469-2/2/ssafy-02/3 | ssafy-01 | ok | 679 | 4 | 4812 | 5500 | 5500 | 0 | - |
| s-a62f0469-4/1/ssafy-02/1 | ssafy-01 | ok | 780 | 4 | 1653 | 2439 | 2440 | 0 | - |
| s-a62f0469-4/1/ssafy-02/2 | ssafy-01 | ok | 671 | 6 | 1639 | 2320 | 2320 | 0 | - |
| s-a62f0469-4/2/ssafy-01/1 | ssafy-02 | ok | 699 | 12 | 1318 | 2030 | 2029 | 0 | - |
| s-a62f0469-4/2/ssafy-01/2 | ssafy-02 | ok | 611 | 22 | 1336 | 1970 | 1969 | 0 | - |
| s-a62f0469-5/1/ssafy-02/1 | ssafy-01 | ok | 726 | 4 | 1346 | 9048 | 9048 | 0 | - |
| s-a62f0469-5/1/ssafy-02/2 | ssafy-01 | ok | 612 | 6 | 3453 | 4077 | 4077 | 0 | - |
