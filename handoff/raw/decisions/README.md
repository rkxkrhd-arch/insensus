> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 결정 기록 (저장소 밖, 개인)

결정 하나 = 파일 하나. 이름은 `YYYY-MM-DD-짧은-이름.md`. 저장소에 올리지 않는다.
금요일 오전 "금주의 고민"은 이 폴더와 `../tickets/` 를 모아 만든다.

## 한 장의 틀

```
# YYYY-MM-DD 결정 제목 → 고른 것
| 스토리·커밋·MR | ... |
| 누가 정했나 | 상해 / 팀 / 멘토 / 리뷰(누구) |

## 상황      그때 무엇이 문제였나, 무엇을 몰랐나
## 고른 것
## 버린 것    안마다 버린 이유
## 근거      숫자·실측·코드 줄·문서 줄 (출처를 붙인다)
## 다시 볼 조건
```

## 목록

| 날짜 | 결정 → 고른 것 |
|---|---|
| 2026-10-28 | [D-04 회수·끊김 뒤 마이크 닫힘 허용 시간 → 1초 이내](2026-10-28-d04-mic-close-budget.md) |
| 2026-10-28 | [늦게 온 발화를 버리는 경우 → 진행자 끼어들기만](2026-10-28-late-utterance-barge-in-only.md) |
| 2026-10-28 | [발언권 이름 겹침 셋 → contract 것을 가져다 쓴다 (같은 MR 안에서)](2026-10-28-names-via-contract.md) |
| 2026-10-28 | [LangGraph·DSPy → 도입 안 함](2026-10-28-langgraph-dspy-no.md) |
| 2026-10-28 | [Pi 로그 운반기 켜는 법 → sudo 되면 타이머, 아니면 cron](2026-10-28-logship-cron-vs-timer.md) |
| 2026-10-28 | [개발용 Grafana 공개 → HTTPS + /grafana 하위 경로](2026-10-28-grafana-public-subpath.md) |
| 2026-10-29 | [노트북 검증 스킬 verify-e111 → 개인 스킬로 (팀 Jira·저장소 밖)](2026-10-29-verify-skill-personal.md) |
| 2026-10-29 | [B 객체 셋(start · handle · close)과 부르는 규칙을 device_link.py 머리 주석에서 contract/events.py "B 객체" 절로 옮긴다. 주석만 바꾸고 동작은 그대로다.](2026-10-29-b-객체-셋-start-handle-close-과-부르는-규칙을-devi.md) |
| 2026-10-29 | [늦은 발화는 끼어들기(barge_in)로 끝난 발언만 버린다. 본인 반납·시간 초과·진행자 회수·연결 끊김은 받는다.](2026-10-29-늦은-발화는-끼어들기-barge-in-로-끝난-발언만-버린다-본인-반납.md) |
| 2026-10-29 | [지금 발언 번호보다 큰 발언의 발화(승인 알림보다 먼저 옴)는 #4·#5 를 건너뛰고 Play 를 그대로 B 에 넘긴다. 먼저 왔다는 표시는 표준 오류에 남긴다.](2026-10-29-지금-발언-번호보다-큰-발언의-발화-승인-알림보다-먼저-옴-는-4-5-를.md) |
| 2026-10-29 | [지난 발언인데 발언자를 모르면 버린다(unknown_turn).](2026-10-29-지난-발언인데-발언자를-모르면-버린다-unknown-turn.md) |
| 2026-10-29 | [계측 로그는 표준 출력에 JSON 한 줄씩 쓴다. 단말에서는 systemd → journald → 로그 운반기(-115) → Loki.](2026-10-29-계측-로그는-표준-출력에-json-한-줄씩-쓴다-단말에서는-systemd.md) |
| 2026-10-29 | [줄 모양 · stage 이름(Stage) · 쓰는 함수(EventLog.event)는 contract/eventlog.py 에 둔다. A·B 가 같은 EventLog 하나에 쓴다.](2026-10-29-줄-모양-stage-이름-stage-쓰는-함수-eventlog-event.md) |
| 2026-10-29 | [A 의 세 줄은 control/mqtt_log.py 가 쓴다. 받은 utterance 하나에 줄 하나(mqtt_recv 또는 mqtt_drop)라서 받은 수 = recv + drop.](2026-10-29-a-의-세-줄은-control-mqtt-log-py-가-쓴다-받은-utt.md) |
| 2026-10-29 | [버림 이유는 receive_filter.Reason 값을 그대로 쓴다(schema · other_session · duplicate · self). JSON 이 아닌 것도 schema.](2026-10-29-버림-이유는-receive-filter-reason-값을-그대로-쓴다-s.md) |
| 2026-10-29 | [mqtt_pub 줄의 local_id 는 B 가 넘긴 Spoken.local_id 다. on_device 가 send_utterance 에 넘긴다. B 의 asr_done 줄과 이 값으로 잇는다.](2026-10-29-mqtt-pub-줄의-local-id-는-b-가-넘긴-spoken-loc.md) |
| 2026-10-29 | [node.py 는 --log 를 줄 때만 쓴다. 안 주면 표준 출력이 전과 같다. main.py --gpio 와 같이 줄 수 있다.](2026-10-29-node-py-는-log-를-줄-때만-쓴다-안-주면-표준-출력이-전과-같.md) |
| 2026-10-29 | [로그인 쿠키 Secure → 켠다 (GF_SECURITY_COOKIE_SECURE=true)](2026-10-29-grafana-cookie-secure.md) |
| 2026-10-29 | [apt nginx 기본 사이트 → 끈다 (sites-enabled/default 삭제)](2026-10-29-nginx-default-site-off.md) |
| 2026-10-29 | [거부 사유는 IF-W07 코드를 따르고 not_speaker(회수 대상이 지금 발언자 아님)·stale_turn(늦게 온 토글)을 더했다. 화면 조작이 대상과 발언 번호를 싣기 때문이다](2026-10-29-거부-사유는-if-w07-코드를-따르고-not-speaker-회수-대상이.md) |
| 2026-10-29 | [거부 사유를 정하는 곳은 refusal 하나다. step 의 거부 조건을 옮겨 왔고, 무작위 3000개 시험이 "사유가 있을 때만 알리지 않는다"를 본다](2026-10-29-거부-사유를-정하는-곳은-refusal-하나다-step-의-거부-조건을.md) |
| 2026-10-29 | [명령 결과는 거부 때만이 아니라 화면 조작마다 하나 보낸다. 화면 조작에 cmd_id 가 없어서, B 가 기다리는 cmd_id 를 지울 때를 알려야 한다. command 에 받은 사건 객체를 그대로 실어 B 가 is 로 맞춘다(화면 조작 다섯의 모양은 그대로)](2026-10-29-명령-결과는-거부-때만이-아니라-화면-조작마다-하나-보낸다-화면-조작에.md) |
| 2026-10-29 | [D-91 의 "끊긴 동안"은 LINK_DOWN 부터 LINK_UP 까지다. 켠 뒤 첫 접속 전은 넣지 않는다. 다시 붙으면 같은 epoch 의 snapshot 이 상태를 다시 알린다](2026-10-29-d-91-의-끊긴-동안-은-link-down-부터-link-up-까지다.md) |
| 2026-10-29 | [기기 간 데모 시계 확인 → ping·pong·recv ack QoS 0, 브로커 nodelay 는 안 바꿈](2026-10-29-e2e-ping-qos0-broker-nagle.md) |
| 2026-10-29 | [기기 간 데모의 말 끝 → STT 와 같은 Silero VAD](2026-10-29-e2e-speech-end-by-vad.md) |
| 2026-10-29 | [기기 간 데모 도구 Client ID → <단말>-e2e](2026-10-29-e2e-client-id-suffix.md) |
| 2026-10-29 | [ssafy-01 SenseVoice 모델 → HF 직접 받기 + sha256, ssafy-03 md5 는 나중](2026-10-29-e2e-model-copy-from-hf.md) |
| 2026-10-30 | [presence 정상 종료 경합 → DISCONNECT 뒤 쓰기만 닫고, 브로커가 닫을 때까지 받은 것을 버린다 (hang_up)](2026-10-30-presence-hang-up-drain.md) |
| 2026-11-03 | [-157 재측정 끝 소리·무인 대안 → pw-cat 끝 계산, USB 없으면 off, ssafy-01 없으면 한 대](2026-11-03-e2e-remeasure-end-of-sound-and-fallbacks.md) |
| 2026-11-03 | [Pi 3대 무인 발언권 시나리오의 시각 기준 → T0(세션 시작 알림), 진행자 조작은 /screen](2026-11-03-floor-scenario-t0-timetable.md) |
| 2026-11-03 | [핫스팟 오프라인 3대 무인 실행 → 새 hotspot_offline.sh, PSK 저장 안 함 + 파이프, 복귀 두 겹(본 실행 + systemd 타이머)](2026-11-03-hotspot-offline-unattended.md) |
| 2026-11-06 | [끊김으로 회수된 발언의 늦은 문장 → 버린다 (10/28·10/29 결정을 끊김에 한해 뒤집음)](2026-11-06-late-utterance-drop-disconnect.md) |
| 2026-11-06 | [무음 한도 → 20초 (잠정, Pi 값 없음)](2026-11-06-silence-limit-20s.md) |
| 2026-11-06 | [본인 반납 표시를 푸는 때 → 상태가 다음으로 넘어갈 때](2026-11-06-release-hold-until-moved.md) |
| 2026-11-06 | [발언권 판정 도구의 무음 한도 → 도구 안 상수 하나 + 코드 값과 비교하는 판정 한 줄](2026-11-06-floor-scenario-silence-constant.md) |
| 2026-11-06 | [S10 감지 뒤 mic 닫힘 판정 → 시각표에 발언자를 넣어 잰다](2026-11-06-floor-scenario-s10-speaker.md) |
| 2026-11-06 | [화면 앱 미리보기 위치·크기 → 도메인 뿌리, 800x480 을 480x320 프레임에 줄임](2026-11-06-fe-preview-root-and-size.md) |
| 2026-11-06 | [Will Delay 안에 연결만 끊겼다 돌아온 발언자 → 다시 켠 경우와 같이 내놓는다](2026-11-06-d89-link-return-gives-back.md) |
| 2026-11-06 | [전 구간 로깅의 틀 → 기존 EventLog 를 넓힌다, OpenTelemetry 안 들임](2026-11-06-trace-no-otel.md) |
| 2026-11-06 | [발화 원문을 로그에 남기는 범위 → 기본은 글자 수와 키만](2026-11-06-log-text-default-off.md) |
| 2026-11-06 | [첫 소리·재생 끝을 어떻게 재나 → 통의 바이트 위치](2026-11-06-first-sound-by-byte-position.md) |
| 2026-11-06 | [단말 사이 구간의 시계 → 양방향 지연으로 시계 차 추정](2026-11-06-clock-from-two-way-delay.md) |
| 2026-11-06 | [NM 공유 모드의 NAT·포워딩을 끄는 법 → 공유 모드를 두고 firewall-backend=none](2026-11-06-wifi-no-nat-firewall-backend-none.md) |
| 2026-11-06 | [무선망 프로필 쓰는 법 → keyfile 직접 쓰기, PSK 는 프로필에 저장, STA 는 대역·채널을 안 잠금](2026-11-06-wifi-profile-keyfile-psk.md) |
| 2026-11-06 | [키오스크 Chromium 외부 요청 끄기 → 플래그·정책 대신 이름 풀이를 막는다 (--host-resolver-rules)](2026-11-06-kiosk-host-resolver-rules.md) |
| 2026-11-06 | [외부 접속 0건 판정 → 증거가 모자라면 판정 불가, 경로가 없으면 dummy 기본 경로](2026-11-06-offline-judge-fail-closed.md) |
| 2026-11-06 | [D-73 개발망 프로필 → autoconnect no + 우리 SSID 100, 서비스는 mask + 상태 기록](2026-11-06-d73-dev-profiles-and-mask.md) |
| 2026-11-06 | [setup_base.sh 실패 처리 → 기준 OS 만 멈추고 다른 OS 는 경고하고 다음 단계로](2026-11-06-setup-base-strict-only-on-base-os.md) |
| 2026-11-06 | [이식성 실측 환경 → --privileged 없는 x86_64 systemd 컨테이너](2026-11-06-portability-container-no-privileged.md) |
