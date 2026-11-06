> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 무선망 프로필 쓰는 법 → keyfile 직접 쓰기, PSK 는 프로필에 저장, STA 는 대역·채널을 안 잠금

| 스토리·커밋·MR | S15P31E111-62 · 브랜치 infra-feature/S15P31E111-62-wifi-profiles · 커밋 a8e955c · MR 아직 없음 |
| 누가 정했나 | Claude 추천안으로 진행 (속도 모드, DIRECTIVE.md). 상해 확인 전. 특히 "PSK 저장"은 뒤집을 수 있게 보고 첫머리에 적었다 |

## 상황
지시: PSK 를 파일·커밋·명령줄·로그에 쓰지 않는다. Jira 본문: 비밀번호는 `/etc/e111/secrets.env` 로 주입한다. 2회 실행이 같아야 한다.
-155(11/03)는 "PSK 는 프로필에 저장 안 함(psk-flags 2) + 켤 때 passwd-file 파이프"로 정했다. 그때는 사람이 프롬프트로 치는 무인 시험 도구였다.
F-14-R4 와 D-92 추천안 ①은 참여자가 사람 없이 부팅 때 붙고, 끊기면 계속 다시 붙기를 요구한다.

## 고른 것
1. `nmcli con add` 대신 NM keyfile 을 직접 쓰고 `nmcli connection load` 로 읽힌다. UUID 는 상수다.
2. PSK 는 `secrets.env` 에서 읽어 프로필 파일 둘(0600 root)에 넣는다. 저장소에는 빈 예시만 둔다.
3. STA 는 `ssid` 만 쓰고 대역·채널을 잠그지 않는다. AP 만 `common.json` 의 대역·채널을 쓴다.

## 버린 것
- `nmcli con add/modify ... wifi-sec.psk`: 값이 `ps` 인자에 보인다(CLAUDE.md §5). 다시 돌릴 때마다 NM 이 파일을 다시 써서 "2회 동일"을 증명하기 어렵다.
- `psk-flags 2` + `passwd-file`(-155 방식): NM 이 값을 안 갖고 있어 자동 접속·재접속이 안 된다. 자동 접속을 우리 서비스로 다시 만들어야 하고, 값을 주는 에이전트가 계속 떠 있어야 한다. F-14-R4 와 어긋난다.
- AP 만 `psk-flags 2`: 역할 유닛(-63)이 켤 때마다 secrets.env 를 읽어야 한다. 파일 하나를 줄이는 대신 sudo 없는 전환(D-72)이 어려워진다.
- STA 에 대역·채널 잠금: 현장에서 채널을 바꿀 때(srs.md:2288 "간섭") 모든 단말을 고쳐야 한다. 안 잠그면 진행자만 바꿔도 붙는다. 대가는 스캔 시간(안 잼)이다.

## 근거
- PSK 가 `ps` 에 안 보이는 구조: `sed` 는 파일을 읽고, 값은 셸 변수와 내장 `printf` 로만 다룬다. 시험이 가짜 명령 인자·환경변수·출력 모두에서 값 0번을 확인한다(test_wifi_profiles.py).
- 진짜 NM 1.52.1: 첫 apply 뒤 두 번째 apply 는 수정 시각·sha256 같음, NM 을 다시 시작해도 같음, `nmcli con modify` 로 고치면 다음 apply 가 되돌림, 까다로운 값(`a\b#;"'$x y=%`)을 그대로 읽음, NM 로그에 값 0줄. 원본 `../evidence/2026-11-06-s62/lab/4-real-nm-script-run.txt`.
- 저장 위치의 보호 수준은 secrets.env 와 같다. 둘 다 0600 root 이고 이미지 안에 있다(D-83, device-config.md:16).

## 다시 볼 조건
- 상해가 "프로필에도 저장하면 안 된다"고 하면 → 자동 접속을 포기하거나 비밀 에이전트 서비스를 만들어야 한다. 사람이 다시 정한다.
- Pi 에서 keyfile 이 `/etc/NetworkManager/system-connections/` 가 아닌 곳으로 옮겨지면(netplan, wifi-softap.md §3 ❓) → PSK 가 netplan yaml 로 복사되는지 본다.
- STA 재접속이 느리다고 재면(T-NET-14) → 대역 잠금을 다시 본다.
