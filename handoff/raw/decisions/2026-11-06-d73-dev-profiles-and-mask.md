> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 D-73 개발망 프로필·끄는 방법 → 지우지 않고 autoconnect no + 우리 SSID 100, 서비스는 mask + 상태 기록, 프로필은 별도 옵션

| 스토리·커밋·MR | S15P31E111-65 · 브랜치 infra-feature/S15P31E111-65-offline-lockdown · MR 전 |
| 누가 정했나 | SRS 추천안을 따름. D-73 은 SRS 에서 열림이었다. 상해 확인 필요 |

## 상황
AC: 개발망 프로필 처리 방침(D-73) 반영. os-install.md 는 "지운다"고 적었고 SRS 추천은 autoconnect no 였다.
공용 Pi 는 SSAFY_202 로 SSH 한다. 자동 연결을 끄면 재부팅 뒤 팀이 못 들어온다.
바꾼 단말을 되돌릴 때 인터넷이 없을 수 있다.

## 고른 것
- 프로필: 우리 SSID(common.json network.ssid, 없으면 E111)나 이름이 e111- 로 시작하는 것만 남기고 Wi-Fi 는 autoconnect no. 우리 STA 는 autoconnect-priority 100.
- apply 는 프로필을 안 건드린다. apply --profiles 를 골든 이미지 직전에만.
- 서비스: mask(없는 유닛도). 전 상태를 /var/lib/e111/offline-lockdown.state 에 적고 revert 가 그대로 복원.
- 지우지 않는 것: logship 키·설정, 프로필. 되돌릴 수 없는 일은 사람이 한다(monitoring/README.md 블록).

## 버린 것
- 프로필 삭제: 개발 때 다시 붙으려면 PSK 를 다시 쳐야 한다. 한 번 지우면 되돌릴 수 없다.
- 우선순위만 올리기: 우리 무선망이 꺼진 순간 SSAFY_202 에 붙는다(F-14-R12, T-NET-14).
- 패키지 삭제(apt purge): 되돌릴 때 인터넷이 필요하다. 버전 고정표가 흔들린다.
- disable 만: 다른 패키지나 timedatectl set-ntp true 로 다시 켜진다. 컨테이너에서 mask 뒤 거부 확인.
- 기본값으로 되돌리기: 켜 있지 않던 것까지 켠다.

## 근거
SRS:4170(D-73), :2234(F-14-R12), :3794(6단계). 컨테이너 진짜 NM 1.52.1: 프로필 값·재부팅 뒤 유지·revert 복귀. -62 wifi_profiles.sh 의 STA 도 priority 100 이다.
revert 첫 판은 진짜 systemd 에서 apt-daily.timer 시작이 거부됐다. 깨울 서비스가 아직 mask 라서. 먼저 전부 unmask 하고 켜도록 고쳤다.

## 다시 볼 조건
netplan 이 만든 프로필에서 autoconnect no 가 재부팅 뒤 남지 않으면 → 프로필 파일을 직접 고치거나 지운다. T-NET-14 에서 다른 망에 붙으면 → 다시 정한다.
