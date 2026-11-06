> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 발언권 시나리오 판정 (S15P31E111-156)

폴더: /home/ssafy/1557591/job/projects/S15P31E111/evidence/2026-11-06-s156/run3-limit20-copy

- ssafy-01 (mod): 호스트 DESKTOP-UB20P0O · 코드 7f92510c0ec9 · 브로커 127.0.0.1:55843 · Keep Alive 7 · Will Delay 5 · T0 2026-11-06T10:54:49.049
- ssafy-02 (ko): 호스트 DESKTOP-UB20P0O · 코드 7f92510c0ec9 · 브로커 127.0.0.1:55843 · Keep Alive 7 · Will Delay 5 · T0 2026-11-06T10:54:49.050
- ssafy-03 (en): 호스트 DESKTOP-UB20P0O · 코드 7f92510c0ec9 · 브로커 127.0.0.1:55843 · Keep Alive 7 · Will Delay 5 · T0 2026-11-06T10:54:49.050

결과: PASS 94 · FAIL 0 · 관찰 4

| S | 확인 | 판정 | 근거 (단말 시각 T0기준초 줄) |
|---|---|---|---|
| S1 | ssafy-01 세션 시작 줄 = T0 | PASS | ssafy-01 10:54:49.049 T+0.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-145634df-1 (#4) |
| S1 | ssafy-02 세션 시작 줄 = T0 | PASS | ssafy-02 10:54:49.050 T+0.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-145634df-1 (#4) |
| S1 | ssafy-03 세션 시작 줄 = T0 | PASS | ssafy-03 10:54:49.050 T+0.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-145634df-1 (#4) |
| S1 | 세 단말의 세션 ID 가 같다 | PASS | ssafy-01 s-145634df-1 · ssafy-02 s-145634df-1 · ssafy-03 s-145634df-1 |
| S2 | 발언권 없이 친 말은 안 나감 | PASS | ssafy-02 10:54:51.050 T+2.00 못 보냄: 마이크 닫힘 |
| S2 | 버튼 → 바로 요청 중 | PASS | ssafy-02 10:54:52.050 T+3.00 나: 요청 중 |
| S2 | 진행자 대기열에 들어감 (floor.py:212-213) | PASS | ssafy-01 10:54:52.051 T+3.00 발언권: request ssafy-02 · 발언자 - · 발언 0 · 대기열 ssafy-02 · 세션 s-145634df-1 (#5) |
| S2 | /screen grant ssafy-02 승인 (node.py:366-367, floor.py:230-232) | PASS | ssafy-01 10:54:54.050 T+5.00 발언권: grant ssafy-02 · 발언자 ssafy-02 · 발언 1 · 대기열 - · 세션 s-145634df-1 (#6) |
| S2 | 승인 → 발언 중 (floor_link.py:274-275) | PASS | ssafy-02 10:54:54.050 T+5.00 나: 발언 중 |
| S3 | '출구는 어디에 있나요' 재생 횟수 (기대 ssafy-01 1, ssafy-02 0, ssafy-03 1) | PASS | ssafy-01 1 · ssafy-02 0 · ssafy-03 1 |
| S3 | '두 번째 문장입니다' 재생 횟수 (기대 ssafy-01 1, ssafy-02 0, ssafy-03 1) | PASS | ssafy-01 1 · ssafy-02 0 · ssafy-03 1 |
| S3 | '아직 발언권 없음' 재생 횟수 (기대 ssafy-01 0, ssafy-02 0, ssafy-03 0) | PASS | ssafy-01 0 · ssafy-02 0 · ssafy-03 0 |
| S3 | 계측 로그 mqtt_pub 2 = 받은 단말마다 같은 utt 의 mqtt_recv 1 | PASS | ssafy-02 mqtt_pub 2 · ssafy-01 mqtt_recv 2 · ssafy-03 mqtt_recv 2 |
| S4 | 버튼 반납 | PASS | ssafy-01 10:54:59.052 T+10.00 발언권: release ssafy-02 self · 발언자 - · 발언 1 · 대기열 - · 세션 s-145634df-1 (#7) |
| S4 | ssafy-03 승인 | PASS | ssafy-03 10:55:03.050 T+14.00 나: 발언 중 |
| S4 | 한 줄 말하고 멈춤 | PASS | ssafy-03 10:55:05.051 T+16.00 보냄 #1: quiet after this |
| S4 | 무음 반납을 보냄 | PASS | ssafy-03 10:55:25.081 T+36.03 보냄: floor_release timeout |
| S4 | 마지막 발화 → 무음 반납 (같은 로그 안, 기대 20.0초) | PASS | ssafy-03 20.030초 |
| S4 | 진행자가 무음 반납을 받음 | PASS | ssafy-01 10:55:25.082 T+36.03 발언권: release ssafy-03 timeout · 발언자 - · 발언 2 · 대기열 - · 세션 s-145634df-1 (#10) |
| S4 | 반납 뒤 친 말은 안 나감 | PASS | ssafy-03 10:55:28.050 T+39.00 못 보냄: 마이크 닫힘 |
| S4 | 'after release' 재생 횟수 (기대 ssafy-01 0, ssafy-02 0, ssafy-03 0) | PASS | ssafy-01 0 · ssafy-02 0 · ssafy-03 0 |
| S5 | 끼어들기 회수 | PASS | ssafy-01 10:55:36.050 T+47.00 발언권: revoke ssafy-02 barge_in · 발언자 ssafy-01 · 발언 4 · 대기열 - · 세션 s-145634df-1 (#13) |
| S5 | 회수된 단말이 대기 | PASS | ssafy-02 10:55:36.050 T+47.00 나: 대기 |
| S5 | 진행자가 발언 중 | PASS | ssafy-01 10:55:36.050 T+47.00 나: 발언 중 |
| S5 | ssafy-01 재생 멈춤 | PASS | ssafy-01 10:55:36.050 T+47.00 재생 멈춤: ssafy-02 |
| S5 | ssafy-03 재생 멈춤 | PASS | ssafy-03 10:55:36.050 T+47.00 재생 멈춤: ssafy-02 |
| S5 | 회수된 단말 자신은 재생 멈춤 없음 | PASS | ssafy-02 T+47~+49 에 없음 |
| S5 | 회수 뒤 친 말은 안 나감 (device_link.py:26) | PASS | ssafy-02 10:55:38.050 T+49.00 못 보냄: 마이크 닫힘 |
| S5 | '끼어들기 전 말' 재생 횟수 (기대 ssafy-01 1, ssafy-02 0, ssafy-03 1) | PASS | ssafy-01 1 · ssafy-02 0 · ssafy-03 1 |
| S5 | '끼어든 뒤 말' 재생 횟수 (기대 ssafy-01 0, ssafy-02 0, ssafy-03 0) | PASS | ssafy-01 0 · ssafy-02 0 · ssafy-03 0 |
| S5 | '진행자 공지입니다' 재생 횟수 (기대 ssafy-01 0, ssafy-02 1, ssafy-03 1) | PASS | ssafy-01 0 · ssafy-02 1 · ssafy-03 1 |
| S5 | /screen toggle = 진행자 버튼: 반납 (floor.py:238-239, 284-286) | PASS | ssafy-01 10:55:41.050 T+52.00 발언권: release ssafy-01 self · 발언자 - · 발언 4 · 대기열 - · 세션 s-145634df-1 (#14) |
| S6 | ssafy-02 발언 중 (대기열에서 승인) | PASS | ssafy-02 10:55:53.050 T+64.00 나: 발언 중 |
| S6 | SIGKILL 로 죽음 | PASS | ssafy-02 10:55:55.051 T+66.00 -9 |
| S6 | 진행자가 offline 을 받음 | PASS | ssafy-01 10:56:01.091 T+72.04 presence: ssafy-02 offline |
| S6 | 죽인 뒤 offline 까지 (T0 기준, 기대 Will Delay 5초 근처) | PASS | 약 6.0초 |
| S6 | ssafy-01 회수 알림 | PASS | ssafy-01 10:56:01.091 T+72.04 발언권: revoke ssafy-02 disconnect · 발언자 - · 발언 6 · 대기열 - · 세션 s-145634df-1 (#20) |
| S6 | ssafy-03 회수 알림 | PASS | ssafy-03 10:56:01.133 T+72.08 발언권: revoke ssafy-02 disconnect · 발언자 - · 발언 6 · 대기열 - · 세션 s-145634df-1 (#20) |
| S7 | '큐시험 하나' 재생 횟수 (기대 ssafy-01 1, ssafy-02 0, ssafy-03 0) | PASS | ssafy-01 1 · ssafy-02 0 · ssafy-03 0 |
| S7 | 다시 켬 → 구독 | PASS | ssafy-02 10:56:12.142 T+83.09 구독: e111/v1/utterance/+, e111/v1/device/+/presence, e111/v1/floor/state (QoS 1, e111/v1/utterance/+ 은 No Local |
| S7 | 남은 상태 뒤 resync 를 받음 | PASS | ssafy-02 10:56:12.185 T+83.13 발언권: resync · 발언자 - · 발언 7 · 대기열 - · 세션 s-145634df-1 (#24) |
| S7 | 진행자가 online 을 받음 | PASS | ssafy-01 10:56:12.142 T+83.09 presence: ssafy-02 online |
| S7 | 진행자가 resync 를 보냄 | PASS | ssafy-01 10:56:12.142 T+83.09 발언권: resync · 발언자 - · 발언 7 · 대기열 - · 세션 s-145634df-1 (#24) |
| S7 | 다시 켠 뒤 버린 발화 없음 (쌓인 발화가 안 옴) | PASS | ssafy-02 T+83~+96 에 없음 |
| S7 | 다시 요청·승인 | PASS | ssafy-02 10:56:18.050 T+89.00 나: 발언 중 |
| S7 | '다시 켠 뒤 말' 재생 횟수 (기대 ssafy-01 1, ssafy-02 0, ssafy-03 1) | PASS | ssafy-01 1 · ssafy-02 0 · ssafy-03 1 |
| S8 | ssafy-01 경고 | PASS | ssafy-01 10:57:25.147 T+156.10 경고: 진행자 둘 ssafy-01,ssafy-99 |
| S8 | ssafy-99 경고 (ssafy-03 Pi 에서 켬) | PASS | ssafy-03 10:57:25.149 T+156.10 경고: 진행자 둘 ssafy-01,ssafy-99 |
| S8 | 더 켠 진행자를 끄면 풀림 | PASS | ssafy-01 10:57:31.051 T+162.00 경고 풀림 |
| S9 | ssafy-02 요청이 대기열에 | PASS | ssafy-01 10:55:44.052 T+55.00 발언권: request ssafy-02 · 발언자 - · 발언 4 · 대기열 ssafy-03,ssafy-02 · 세션 s-145634df-1 (#16) |
| S9 | ssafy-03 요청이 대기열에 | PASS | ssafy-01 10:55:44.051 T+55.00 발언권: request ssafy-03 · 발언자 - · 발언 4 · 대기열 ssafy-03 · 세션 s-145634df-1 (#15) |
| S9 | 둘 다 대기열에 남고 자동 승인 없음 (floor.py:212) | PASS | ssafy-01 10:55:44.052 T+55.00 발언권: request ssafy-02 · 발언자 - · 발언 4 · 대기열 ssafy-03,ssafy-02 · 세션 s-145634df-1 (#16) |
| S9 | 도착 순서 (대기열 맨 앞이 먼저 온 쪽, floor.py:62·212) | PASS | 대기열 ssafy-03,ssafy-02 · 먼저 온 쪽 ssafy-03 (0ms 차) |
| S9 | ssafy-02 요청 중 | PASS | ssafy-02 10:55:44.050 T+55.00 나: 요청 중 |
| S9 | ssafy-02 상태 줄 (늦게 닿은 쪽은 요청 중 → 대기 → 요청 중 으로 깜빡인다) | 관찰 | 요청 중 → 대기 → 요청 중 |
| S9 | ssafy-02 는 두 요청 알림 뒤 요청 중 | PASS | ssafy-02 10:55:44.094 T+55.04 나: 요청 중 |
| S9 | ssafy-03 요청 중 | PASS | ssafy-03 10:55:44.050 T+55.00 나: 요청 중 |
| S9 | ssafy-03 상태 줄 (늦게 닿은 쪽은 요청 중 → 대기 → 요청 중 으로 깜빡인다) | 관찰 | 요청 중 |
| S9 | ssafy-03 는 두 요청 알림 뒤 요청 중 | PASS | ssafy-03 10:55:44.050 T+55.00 나: 요청 중 |
| S9 | ssafy-03 승인, ssafy-02 는 대기열에 남음 | PASS | ssafy-01 10:55:47.050 T+58.00 발언권: grant ssafy-03 · 발언자 ssafy-03 · 발언 5 · 대기열 ssafy-02 · 세션 s-145634df-1 (#17) |
| S9 | ssafy-02 는 승인될 때까지 요청 중 | PASS | ssafy-02 T+58~+64 에 없음 |
| S9 | '동시 요청 뒤 말' 재생 횟수 (기대 ssafy-01 1, ssafy-02 1, ssafy-03 0) | PASS | ssafy-01 1 · ssafy-02 1 · ssafy-03 0 |
| S10 | ssafy-02 발언 중일 때 진행자가 죽음 | PASS | ssafy-02 10:57:05.050 T+136.00 나: 발언 중 |
| S10 | ssafy-02 가 진행자 offline 을 받음 | PASS | ssafy-02 10:57:13.070 T+144.02 presence: ssafy-01 offline |
| S10 | ssafy-02: 진행자 죽은 뒤 offline 까지 (T0 기준, 기대 5초 근처) | PASS | 약 6.0초 |
| S10 | ssafy-02 연결 끊김 | PASS | ssafy-02 10:57:13.070 T+144.02 나: 연결 끊김 |
| S10 | ssafy-03 가 진행자 offline 을 받음 | PASS | ssafy-03 10:57:13.070 T+144.02 presence: ssafy-01 offline |
| S10 | ssafy-03: 진행자 죽은 뒤 offline 까지 (T0 기준, 기대 5초 근처) | PASS | 약 6.0초 |
| S10 | ssafy-03 연결 끊김 | PASS | ssafy-03 10:57:13.070 T+144.02 나: 연결 끊김 |
| S10 | 감지 전: 마이크 열림, 발화가 나감 | PASS | ssafy-02 10:57:09.050 T+140.00 보냄 #1: 진행자 끊긴 직후 말 |
| S10 | 감지 뒤: 마이크 닫힘 | PASS | ssafy-02 10:57:15.050 T+146.00 못 보냄: 마이크 닫힘 |
| S10 | '진행자 끊긴 직후 말' 재생 횟수 (기대 ssafy-02 0, ssafy-03 1) | PASS | ssafy-02 0 · ssafy-03 1 |
| S10 | '끊김 감지 뒤 말' 재생 횟수 (기대 ssafy-02 0, ssafy-03 0) | PASS | ssafy-02 0 · ssafy-03 0 |
| S10 | 끊긴 동안 버튼은 무시 (node.py:316-319) | PASS | ssafy-02 10:57:16.050 T+147.00 버튼 무시 (나: 연결 끊김) |
| S10 | ssafy-02 세션 대기로 돌아옴 | PASS | ssafy-02 10:57:18.132 T+149.08 나: 세션 대기 |
| S10 | ssafy-03 세션 대기로 돌아옴 | PASS | ssafy-03 10:57:18.132 T+149.08 나: 세션 대기 |
| S10 | ssafy-01 새 세션 | PASS | ssafy-01 10:57:22.050 T+153.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-44d9734d-1 (#4) |
| S10 | 새 세션 ID 가 처음 것과 다르다 | PASS | s-145634df-1 → s-44d9734d-1 |
| S10 | ssafy-02 새 세션 | PASS | ssafy-02 10:57:22.051 T+153.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-44d9734d-1 (#4) |
| S10 | ssafy-03 새 세션 | PASS | ssafy-03 10:57:22.051 T+153.00 발언권: session_start · 발언자 - · 발언 0 · 대기열 - · 세션 s-44d9734d-1 (#4) |
| S11 | 진행자가 offline 을 받음 (멈춘 동안) | PASS | ssafy-01 10:56:46.016 T+116.97 presence: ssafy-03 offline |
| S11 | 멈춘 뒤 offline 까지 시간 (T0 기준, 합격선 없음). 식 Keep Alive 7×1.5 + Will 5 = 15.5초 (presence.py:18), 문서 10.7~16.7초 (settings.py:20), 11/03 노트북 19~20초 | 관찰 | 약 16.0초 |
| S11 | 발언 중이던 단말 회수 | PASS | ssafy-01 10:56:46.016 T+116.97 발언권: revoke ssafy-03 disconnect · 발언자 - · 발언 9 · 대기열 - · 세션 s-145634df-1 (#30) |
| S11 | 다시 움직이면 스스로 다시 접속 (paho 재접속) | PASS | ssafy-03 10:57:02.052 T+133.00 접속: Success |
| S11 | 진행자가 online 을 받음 | PASS | ssafy-01 10:57:02.053 T+133.00 presence: ssafy-03 online |
| S11 | 다시 붙은 뒤 버린 줄 (같은 프로그램 재접속이라 쌓인 메시지가 올 수 있다) | 관찰 | 없음 |
| 공통 | ssafy-01 시각표 끝까지 | PASS | ssafy-01 10:57:39.049 T+170.00 시각표 끝 |
| 공통 | ssafy-01 Traceback 없음 | PASS | 없음 |
| 공통 | ssafy-01 계측 로그 JSON 줄이 모두 읽힘 | PASS | 못 읽은 줄 0 |
| 공통 | ssafy-02 시각표 끝까지 | PASS | ssafy-02 10:57:39.050 T+170.00 시각표 끝 |
| 공통 | ssafy-02 Traceback 없음 | PASS | 없음 |
| 공통 | ssafy-02 계측 로그 JSON 줄이 모두 읽힘 | PASS | 못 읽은 줄 0 |
| 공통 | ssafy-03 시각표 끝까지 | PASS | ssafy-03 10:57:39.050 T+170.00 시각표 끝 |
| 공통 | ssafy-03 Traceback 없음 | PASS | 없음 |
| 공통 | ssafy-03 계측 로그 JSON 줄이 모두 읽힘 | PASS | 못 읽은 줄 0 |
| 공통 | ssafy-01 화면 명령 거부 없음 | PASS | 없음 |
| 공통 | 세 단말의 코드 해시가 같다 | PASS | ssafy-01 7f92510c0ec9 · ssafy-02 7f92510c0ec9 · ssafy-03 7f92510c0ec9 |
| 공통 | 무음 한도: plan.SILENCE_LIMIT = 코드 값 (device_link.py:24) | PASS | plan 20.0 · 코드 20.0 |
