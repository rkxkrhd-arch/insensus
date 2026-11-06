> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-03 핫스팟 오프라인 3대 무인 실행 → 새 스크립트 hotspot_offline.sh, PSK 는 저장 안 함 + 파이프, 복귀는 본 실행 + systemd 타이머 두 겹

| 스토리·커밋·MR | S15P31E111-155 · 브랜치 be-test/S15P31E111-155-offline-hotspot-3pi · 커밋 2d2fa6b(hotspot_test.sh PSK), aa02fe5(hotspot_offline.sh, tools/mqtt_rtt.py) · MR 아직 없음 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드, 조율 세션 지시 story-155.md). 상해 확인 전 |

## 상황
노트북은 E111-TEST 에 붙을 수 없다. 그래서 점심 동안 Pi 3대가 스스로 핫스팟으로 옮겨 가 시험하고 SSAFY_202 로 돌아와야 한다.
사람은 시작 전에 Pi 마다 명령 하나(sudo 포함)만 친다. 돌아오지 못하면 팀이 오후에 Pi 에 SSH 로 못 들어간다.
지시: PSK 는 프롬프트로만(파일·명령줄 금지), 로그는 ~/e111-hotspot/<일시>/, 복귀 실패에 대비한 강제 장치.
-17 의 hotspot_test.sh 는 머지됐지만 진짜로 돌린 적이 없다. 노트북에는 NetworkManager 가 없어 진짜 동작을 볼 수 없다.

## 고른 것
- 새 스크립트 infra/scripts/hotspot_offline.sh (host·join). 세 대가 같은 --at 시각표를 따른다. 진행자는 hotspot_test.sh start·monitor·stop 을 부른다.
- PSK: 프롬프트 두 번 → 본 실행에는 표준 입력으로 → NM 프로필은 psk-flags 2(저장 안 함), 켤 때 passwd-file <(printf …) 파이프. hotspot_test.sh start 도 같은 방식으로 고침.
- 복귀: 본 실행이 시작 때 wlan0 의 SSAFY_202 uuid 를 직접 켜고 게이트웨이 ping 으로 확인(5번). 따로 systemd-run 타이머(T+F+10)가 다시 확인 → 본 실행·시나리오 내림 → 다시 켬 → 무선 off/on → 재부팅(기본 켬, --no-reboot).

## 버린 것
- hotspot_test.sh client 를 고쳐 쓰기: 이미 붙어 있다고 보는 도구라 망 전환·끝 시각·복귀·시나리오를 다 더해야 한다. 손정민님 파일이 두 배가 된다.
- hotspot_test.sh run 에 --at·시나리오·복귀를 더하기: 같은 이유. 진행자·참여자가 같은 시각표를 쓰는 편이 한 파일에 있는 것이 낫다.
- PSK 를 NM 프로필에 저장(옛 방식): 진짜 Pi 에서 더 확실할 수 있지만 지시와 CLAUDE.md 5절에 어긋난다. ps 에도 잠깐 보인다.
- 복귀를 NM 자동 연결에만 맡기기: con down 뒤 SSAFY_202 가 자동으로 붙는지 확인한 적이 없다. SSAFY_202 AP 가 자주 끊긴다(10/30 journal 6~16회).
- 보증을 본 실행 안의 sleep 으로: 본 실행이 죽거나 멈추면 같이 안 돈다. systemd 타이머는 따로 돈다.
- 재부팅을 끄기: 돌아오지 못하면 어차피 사람이 가서 전원을 껐다 켠다. 핫스팟 프로필은 autoconnect no 라 재부팅하면 SSAFY_202 로 붙는다.

## 근거
- hotspot_test.sh(원본 fbfb8d9) :14 "SSID 에 붙은 뒤", :145 while :, :42·:45 wifi-sec.psk 인자, :109 con down 만, :136 trap INT TERM 만.
- 노트북 가짜 nmcli 로 세 대 동시: 정상, 도중 SIGTERM, 복귀 7번 실패(보증이 09:55:39 되돌림), 진행자 없음, 본 실행 멈춤(보증이 SIGKILL 뒤 09:59:07 복귀). ps 스냅숏 16만 줄에 PSK 0번.
- 결과: /tmp/claude-1000/-mnt-c-Users-SSAFY-orca-S15P31E111/1407f68b-9a37-4eec-9875-2e28ca059b10/scratchpad/s155/RESULT.md (임시)

## 다시 볼 조건
- 리허설이나 본 실행에서 passwd-file 파이프·psk-flags 2 가 NM 에서 안 되면 → PSK 저장 방식을 사람이 다시 정한다.
- 재부팅이 실제로 일어나면 → 그 원인(guard.log)을 보고 재부팅 단계를 계속 둘지 정한다.
- -62(무선망 프로필 정식 스크립트)가 생기면 → 망 전환은 그쪽으로 옮긴다.
