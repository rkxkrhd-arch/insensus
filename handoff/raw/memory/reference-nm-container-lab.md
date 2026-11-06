---
name: reference-nm-container-lab
description: Pi 없이 진짜 NetworkManager 공유 모드·NAT·DHCP·never-default 를 재는 법 — Debian trixie 컨테이너 + veth + netns (-62, 11/06)
metadata:
  type: reference
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

Pi 접속 없이 NM 동작을 잴 수 있다. Wi-Fi 장치만 없다(프로필을 켜 보지 못한다). 네트워크 층 판단은 veth + `type=ethernet` 프로필로 잰다.

- 띄우기: `docker run -d --cap-add NET_ADMIN --cap-add SYS_ADMIN --security-opt apparmor=unconfined --security-opt seccomp=unconfined --security-opt systempaths=unconfined debian:trixie sleep infinity`. `--privileged` 는 쓰지 않는다. /sys 가 읽기 전용이어야 NM 이 udev 없이 장치를 관리한다.
- 안에서: `rm /etc/dpkg/dpkg.cfg.d/docker`(맨페이지 살림), apt 로 network-manager dnsmasq-base nftables dbus, `dbus-daemon --system --fork`, `unmanaged-devices=interface-name:eth0`, `NetworkManager --no-daemon &`.
- trixie 의 NM 은 1.52.1-1, Pi 고정값은 1.52.1-1+rpt4. mosquitto 2.0.21-1 은 고정값과 같다.
- 스크립트·원본: `~/1557591/job/projects/S15P31E111/evidence/2026-11-06-s62/lab/` (nm_lab.sh, nm_lab2.sh, nm_lab3.sh, nm_real_run.sh).

관련: [[feedback-pi-visible-terminal]] [[reference-wsl-user-unit-check]]
