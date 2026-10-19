# Linux 배포 — systemd 자동 시작, journald 로그, Chromium kiosk, 동일 이미지 복제

> 작성일: 2026-10-12 · 대상 트랙: 배포/DevOps 담당, 백엔드, 프론트엔드(kiosk 절)

## 0. 먼저 확인: 우리 OS 버전

- **현재 최신 Raspberry Pi OS는 Debian Trixie 기반**이고 Bookworm은 이전 버전입니다 — https://www.raspberrypi.com/documentation/computers/os.html
- 기획서에는 Bookworm으로 되어 있으나, 새로 이미지를 받으면 Trixie가 됩니다. **팀이 어느 쪽으로 고정할지 1주차에 결정**하고 이미지 파일·버전을 기록하세요. 아래 내용은 두 버전 공통으로 유효한 것 위주이며, 차이가 있는 곳은 표시합니다.
- 공통: Bookworm 이후 시스템 Python에 pip 설치 불가("externally managed") → venv 사용.

## 1. 부팅 후 무엇이 어떤 순서로 떠야 하나

```
전원 ON
 └ systemd
    ├ mosquitto.service (브로커 장치/모더레이터만)
    ├ chrony (시간 동기화, 선택)
    ├ 사용자 자동 로그인 → 데스크톱 세션(labwc, Wayland)
    │   ├ PipeWire / WirePlumber (사용자 서비스)
    │   ├ [우리] interp-backend.service  (systemd --user)  ← 오디오·GPIO·MQTT·HTTP/WS
    │   └ labwc autostart → kiosk.sh → Chromium --kiosk http://localhost:8000
    └ ...
```

**백엔드를 user service로 두는 이유**: PipeWire가 로그인 사용자 세션에서 돌기 때문에, 같은 사용자의 user service여야 오디오 `default` 장치를 문제없이 쓸 수 있습니다(`../audio-ai/digital-audio-basics.md` 5절). 시스템 서비스(root)로 돌리면 오디오 접근을 따로 해결해야 합니다.

## 2. systemd 유닛 기초

### 2.1 유닛 파일 예시 (user service)

`~/.config/systemd/user/interp-backend.service`

```ini
[Unit]
Description=Interpretation device backend
After=network-online.target pipewire.service
Wants=network-online.target

[Service]
Type=exec
WorkingDirectory=%h/interp
EnvironmentFile=/etc/interp/device.env
Environment=GPIOZERO_PIN_FACTORY=lgpio
Environment=PYTHONUNBUFFERED=1
ExecStart=%h/interp/.venv/bin/python -m backend
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now interp-backend
sudo loginctl enable-linger $USER     # 로그인 안 해도 user manager를 부팅 시 띄움
```

> user unit에서 `network-online.target` 의존이 시스템 쪽 타깃과 그대로 연결되지 않는 경우가 있습니다(❓ 동작 확인 필요). 어차피 3절 원칙대로 **네트워크가 없어도 죽지 않고 재연결하는 코드**가 정답입니다.

### 2.2 핵심 지시어

| 지시어 | 의미 (출처) |
|---|---|
| `After=` / `Wants=` | `After`는 **순서만**, `Wants`는 **같이 띄우기만**. 둘은 독립이라 보통 같이 씀 |
| `After=network-online.target` + `Wants=network-online.target` | 네트워크 연결 후 시작하는 공식 권장 형태 — https://systemd.io/NETWORK_ONLINE/ |
| `Type=exec` | 실행 파일이 실제로 실행된 뒤 "시작됨"으로 간주. 공식 man page가 장기 실행 서비스에 권장(실행 파일 누락 같은 오류를 잡아줌) — https://manpages.debian.org/trixie/systemd/systemd.service.5.en.html |
| `Restart=` | 기본 `no`. `on-failure`: 0이 아닌 종료코드·시그널·타임아웃·watchdog 시 재시작. `always`: 정상 종료여도 재시작 (같은 출처) |
| `RestartSec=` | 기본 100ms |
| 재시작 폭주 제한 | `StartLimitIntervalSec` 기본 10s, `StartLimitBurst` 기본 5 → 10초 안에 5번 넘게 시작하면 **포기** — https://manpages.debian.org/trixie/systemd/systemd-system.conf.5.en.html . `RestartSec=2` 정도로 두면 이 한도에 잘 안 걸림 |
| `TimeoutStopSec` | 기본 90s. 종료가 느리면 그만큼 재시작이 늦어짐 → SIGTERM 핸들러에서 빨리 정리 |
| `loginctl enable-linger` | "부팅 시 사용자 매니저를 띄우고 로그아웃 후에도 유지" — https://manpages.debian.org/trixie/systemd/loginctl.1.en.html |

network-online 주의 (systemd.io): 이 타깃은 "연결이 **한 번** 성립했다"는 뜻이지 계속 연결돼 있다는 보장이 아니며, 최대 90초까지 부팅을 지연시킬 수 있습니다. **오프라인 장비에서 네트워크 대기를 부팅 필수 조건으로 만들지 마세요.** MQTT 클라이언트는 자동 재연결로 처리.

### 2.3 모델 워커를 별도 유닛으로?
`speech-pipeline-latency.md` 4.3절처럼 모델별 프로세스를 둘 때, 백엔드가 `multiprocessing`으로 직접 띄우는 방식(단순)과 각 워커를 별도 유닛(`interp-mt.service`)으로 두는 방식(독립 재시작·로그 분리)이 있습니다. 6주 프로젝트에선 **백엔드가 자식 프로세스로 관리**하고, 워커가 죽으면 백엔드가 재시작하는 쪽이 디버깅이 쉽습니다.

## 3. journald 로그

```bash
journalctl --user -u interp-backend -f            # 실시간 (user service)
journalctl --user -u interp-backend -b            # 이번 부팅
journalctl -b -1 -k | tail -50                    # 직전 부팅의 커널 로그 (저전압 리부트 분석)
journalctl --user -u interp-backend -o json-pretty --since "10 min ago"
```

- `Storage=` 기본값 `auto`: **`/var/log/journal`이 있으면 디스크에 영구 저장, 없으면 메모리(휘발)** — https://manpages.debian.org/trixie/systemd/journald.conf.5.en.html . Pi OS에 이 디렉터리가 기본으로 있는지는 ❓ → `ls /var/log/journal`로 확인하고 없으면 생성.
  - 리부트 원인 분석에 **이전 부팅 로그가 필수**이므로 persistent로 설정.
- `SystemMaxUse` 기본: 파일시스템의 10%(최대 4G). SD카드 마모·용량을 생각해 `/etc/systemd/journald.conf.d/size.conf`에 `SystemMaxUse=200M` 같은 상한을 두는 것을 권장.
- 앱 로그는 stdout으로 한 줄 JSON을 찍으면 journald가 수집 → `utt_id`로 grep 가능.

## 4. Chromium kiosk 자동 시작

### 4.1 디스플레이 서버 현황 (확인 결과)
- "From Raspberry Pi OS Bookworm onwards, all Raspberry Pi models run **Wayland using labwc** by default." X11 전환은 `raspi-config` → `6 Advanced Options > A7 Wayland` → `W1 X11`(비권장) / `W2 Labwc`(권장) — https://www.raspberrypi.com/documentation/computers/configuration.html
- 초기 Bookworm은 Wayfire였고 2024년 10월경 labwc로 바뀌었기 때문에, 오래된 설치본은 Wayfire일 수 있음(포럼/뉴스 2차 출처: https://www.raspberrypi.com/news/a-new-release-of-raspberry-pi-os/). 인터넷의 kiosk 가이드 중 `wayfire.ini`나 `~/.config/lxsession/LXDE-pi/autostart`(X11 시절)를 쓰는 글은 **현재 기본 구성과 맞지 않음**.

### 4.2 공식 kiosk 튜토리얼 방식 (labwc)
https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/ 는 `~/.config/labwc/autostart`에 다음 형태를 사용:

```
chromium https://... --kiosk --noerrdialogs --disable-infobars --no-first-run --enable-features=OverlayScrollbar --start-maximized &
```

우리 버전 (백엔드가 뜰 때까지 기다린 뒤 실행):

`~/.config/labwc/autostart`
```sh
/home/<user>/interp/deploy/kiosk.sh &
```

`deploy/kiosk.sh`
```bash
#!/usr/bin/env bash
URL="http://localhost:8000"
until curl -sf "$URL/healthz" >/dev/null; do sleep 1; done
exec chromium "$URL" --kiosk --noerrdialogs --disable-infobars --no-first-run \
     --start-maximized --disable-pinch --overscroll-history-navigation=0
```

- 실행 파일 이름: 공식 튜토리얼은 `chromium`. 예전 Bookworm 이미지에서는 `chromium-browser`였던 적이 있음 → `which chromium chromium-browser`로 확인(❓ 버전별 차이).
- `--disable-pinch`, `--overscroll-history-navigation=0`은 터치 오작동(확대, 스와이프 뒤로가기) 방지용 Chromium 스위치 — 버전에 따라 동작 확인 필요 ❓.
- **자동 로그인** 필요: `raspi-config` → System Options → Boot / Auto Login → Desktop Autologin.
- **화면 꺼짐(블랭킹)**: 기본 10분(600초) 무입력 시 블랭킹 — https://www.raspberrypi.com/documentation/computers/configuration.html . 회의 중 꺼지면 안 되므로 raspi-config Display Options에서 비활성화.
- Chromium이 죽으면 다시 띄우도록 kiosk.sh를 `while true; do chromium ...; sleep 2; done`로 감싸는 것도 방법.
- 480×320 SPI 터치 디스플레이가 Wayland(labwc)에서 기본 지원되는지는 디스플레이 모델·드라이버에 따라 다름 → ❓ 확인불가, **1주차 최우선 확인 항목**. (안 되면 X11 전환 또는 HDMI/DSI 디스플레이 검토)

## 5. 동일 이미지 복제 전략

6대에 **같은 OS 이미지**를 쓰되 장치별 차이(ID, 역할, 언어)는 이미지 밖에 둡니다.

| 방식 | 방법 | 장점 | 단점 |
|---|---|---|---|
| A. 골든 이미지 | 1대를 완성 → SD를 `.img`로 떠서(`dd`/Win32DiskImager) Imager로 6장 굽기 | 가장 빠름, 완전 동일 | 이미지 수 GB, 수정할 때마다 다시 떠야 함 |
| B. rpi-clone | 실행 중인 Pi의 디스크를 다른 SD/USB로 복제, `-s host`로 hostname 변경 — https://github.com/geerlingguy/rpi-clone | 작업 Pi에서 바로 복제 | Pi 5/Trixie 지원 여부 README에 명시 없음 ❓ |
| C. **기본 이미지 + 설정 스크립트** (Ansible-lite) | Imager로 공식 OS 굽기(호스트명·사용자·Wi-Fi·SSH 미리 설정) → `git pull && ./deploy/setup.sh` | 재현 가능, 코드 리뷰 가능, 이미지 용량 문제 없음 | 첫 설치에 인터넷 필요(apt/pip) |

**권장: C로 시작 → 안정화되면 A로 골든 이미지 확정(데모용)**. 오프라인 현장에서는 A가 안전합니다.

- Raspberry Pi Imager 최신판(2.0)은 OS 커스터마이징을 **cloud-init** 파일(`user-data`, `meta-data`, `network-config`, 부트 파티션)로 생성하며, Trixie 기반 릴리스부터 기존 `firstrun.sh` 방식에서 전환이 시작됨 — https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/ (Bookworm 이미지에서는 firstrun.sh 방식일 수 있음 ❓)
- 복제 시 주의: 이미지를 그대로 복제하면 `/etc/machine-id`, SSH host key가 6대 모두 같아질 수 있음. 같은 LAN에서 SSH 경고, 일부 서비스의 ID 충돌 가능 → 골든 이미지를 뜨기 전에 정리하는 절차를 문서화(구체 절차 ❓, 팀에서 검증).

### setup.sh 원칙 (멱등성)
```bash
#!/usr/bin/env bash
set -euo pipefail
sudo apt-get install -y python3-venv python3-gpiozero python3-lgpio libportaudio2 mosquitto-clients chrony
[ -d .venv ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
mkdir -p ~/.config/systemd/user ~/.config/labwc
install -m644 deploy/interp-backend.service ~/.config/systemd/user/
grep -q kiosk.sh ~/.config/labwc/autostart 2>/dev/null || echo "$PWD/deploy/kiosk.sh &" >> ~/.config/labwc/autostart
systemctl --user daemon-reload && systemctl --user enable interp-backend
sudo loginctl enable-linger "$USER"
```
- 몇 번 실행해도 결과가 같아야 함(멱등). 모델 파일(GB 단위)은 git이 아니라 USB/공유 폴더에서 복사 + 체크섬 검증.

## 6. 장치별 설정 분리

이미지는 같고, 장치마다 다른 값은 **파일 하나**로 분리합니다.

`/etc/interp/device.env` (systemd `EnvironmentFile=`로 주입)
```
DEVICE_ID=dev-03
ROLE=participant          # participant | moderator
LANG_IN=ko
LANG_OUT=en
MQTT_HOST=192.168.50.1
```

- 대안: 부트 파티션(`/boot/firmware/`, FAT라 **PC에서 SD를 꽂아 바로 편집 가능**)에 `interp-device.env`를 두고 부팅 시 `/etc/interp/`로 복사. 현장에서 장치 역할을 바꾸기 쉬움.
- hostname도 `DEVICE_ID`와 맞추면(`dev-03.local`) SSH·로그 식별이 쉬움.
- 백엔드는 시작 시 설정을 검증하고, 누락 시 LED 빨강 + 로그 후 종료(→ systemd 재시작 루프에 빠지지 않도록 설정 오류는 종료코드를 구분하고 `RestartPreventExitStatus=` 사용 고려).
- **코드에 장치별 값을 하드코딩 금지.**

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `cat /etc/os-release`로 Bookworm/Trixie 확인, `echo $XDG_SESSION_TYPE`으로 wayland 여부 확인
- [ ] 2.1의 유닛을 `ExecStart=/usr/bin/python3 -m http.server 8000`으로 바꿔 user service 등록 → 리부트 후 자동 시작 확인
- [ ] 프로세스를 `kill -9`로 죽여 `Restart=on-failure`로 2초 후 살아나는지 `journalctl --user -u ... -f`로 확인
- [ ] `ls /var/log/journal` 확인 → 없으면 생성 후 리부트, `journalctl --list-boots`에 이전 부팅이 보이는지 확인
- [ ] `~/.config/labwc/autostart`에 kiosk.sh 등록 → 리부트 시 Chromium이 전체화면으로 뜨는지 확인
- [ ] raspi-config에서 Desktop Autologin, 화면 블랭킹 off 설정
- [ ] `/etc/interp/device.env`를 만들고 백엔드에서 `os.environ["DEVICE_ID"]`가 읽히는지 확인
