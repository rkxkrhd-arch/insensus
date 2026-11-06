> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 단말 사이 구간의 시계 → 로그의 양방향 지연으로 시계 차를 추정한다. 못 재면 비운다

| 스토리·커밋·MR | S15P31E111-183 · 53a45f0 (MR 전) |
| 누가 정했나 | Claude |

## 상황

말 끝 → 첫 소리는 단말 둘에 걸친다. `mono_ns` 는 뺄 수 없다. `wall_ms` 는 NTP 로 맞췄을 때만 믿는다. 핫스팟에는 NTP 가 없을 수 있다 (`infra/version-pin.md:75`, 리스크 R-12). e2e_demo 는 전용 ping 토픽으로 쟀다 (`tools/e2e_demo/common.py`). 진짜 경로에는 그 토픽이 없다.

## 고른 것

이미 흐르는 `mqtt_pub → mqtt_recv` 와 `floor_pub → floor_recv` 로 NTP 와 같은 계산을 한다. 쪽마다 제일 짧은 값을 쓴다. 오차 상한(왕복/2)을 표에 같이 적는다. 돌아오는 방향이 없으면 `net`·`total` 을 비우고 경고한다. `total_raw` 는 벽시계 그대로 남긴다.

## 버린 것

| 안 | 버린 이유 |
|---|---|
| 벽시계만 쓴다 | 핫스팟에서 틀린 값을 조용히 낸다 |
| 진짜 경로에 ping 을 더한다 | 계약 v1 에 없는 토픽. 운용 이미지에 측정용 트래픽이 돈다 |
| 듣기만 한 단말은 다른 쌍의 값으로 짐작한다 | 시계 차는 단말마다 다르다. 짐작한 값이 측정값처럼 보인다 |
| 단말에 시계 동기(chrony)를 깐다 | 좋은 일이지만 이 스토리 밖이다. 오프라인 시계 기준은 미정이다 |

## 근거

`test_a_wrong_clock_changes_the_raw_total_but_not_the_corrected_one` (5초 어긋남), 실제 회차 로그에 어긋남을 넣어 본 값: RESULT.md "시계".

## 대가

잴 때 단말마다 한 번은 말해야 한다. 세션 동안 시계 차가 일정하다고 본다. 두 쪽 지연이 다른 만큼 틀린다. 브로커가 진행자 단말에 있어 쪽마다 지연이 다를 수 있다. Pi 에서 안 쟀다.

## 다시 볼 조건

오프라인 시계 기준(R-12)이 정해질 때. Pi 실측에서 왕복/2 가 구간 값만큼 클 때.
