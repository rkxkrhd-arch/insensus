> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 이식성 실측 환경 → --privileged 없는 x86_64 systemd 컨테이너

| 항목 | 값 |
|---|---|
| 스토리·커밋·MR | S15P31E111-67 · fb07a1f · MR 전 |
| 누가 정했나 | Claude 추천(지시문 범위 안). 사용자·리뷰 확인 전 |

## 상황

지시문: 컨테이너로 표를 채운다. Pi·EC2 접속 금지, 노트북 시스템 설정 변경 금지. `setup_base.sh` 는 `systemctl restart` 를 부르므로 systemd 가 없으면 3단계에서 죽는다.

## 고른 것

`--cgroupns=private --cap-add SYS_ADMIN`, seccomp·apparmor 해제, `/sys/fs/cgroup` 만 컨테이너 안에서 rw 로 다시 마운트. 진짜 systemd 위에서 mosquitto·journald·사용자 유닛을 돌린다. 컨테이너는 x86_64 다. arm64 는 저장소 목록과 휠 해시 대조로만 본다.

## 버린 것

- `--privileged`: 의견. `/proc/sys` 가 쓰기 가능해져 컨테이너 안 systemd 가 노트북 커널의 binfmt 를 건드릴 수 있다. 돌려 보지 않았다. 없이도 systemd 가 떠서 필요가 없었다.
- `tonistiigi/binfmt` 로 arm64 에뮬레이션: 노트북 커널에 binfmt 를 등록한다. 지시문 금지 항목이다.
- 가짜 `systemctl`: 브로커 기동·MQTTv5·사용자 유닛을 실제로 못 본다. 판정 규칙 시험에만 가짜 명령을 쓴다.
- 노트북 WSL 에서 직접 실행: 노트북의 `/etc` 와 패키지가 바뀐다.

## 근거

- 컨테이너 안 `/proc/sys` 는 `ro`, binfmt 쓰기 불가, 노트북 binfmt 목록은 실행 전후 같다(`WSLInterop python3.12 register status`).
- 첫 실행 때 이미지에 `libpam-systemd` 가 없어 사용자 유닛이 세 OS 모두 실패했다. 넣은 뒤 trixie 는 `active`.

## 다시 볼 조건

- arm64 실기 결과가 컨테이너 결과와 다르면 이 환경의 값을 믿는 범위를 줄인다.
- 공유 러너가 이 권한을 허용하면 CI 잡으로 옮긴다. 지금은 미확인이다.
