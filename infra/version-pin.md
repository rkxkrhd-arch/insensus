# 버전 고정표 v1

| 항목 | 내용 |
|---|---|
| 기준 | 2026-10-15, **1호기**(`ssafy-01`, 보드 일련번호 `afe38ad335706e9a`)에서 `apt full-upgrade` 직후 직접 읽은 값 |
| 스토리 | S15P31E111-16 · 마일스톤 M0 "버전 고정표 v1" |
| 설치 절차 | [os-install.md](os-install.md) |
| 갱신 | 2026-10-20: mosquitto·paho-mqtt·vim, mosquitto 설정 추가 (1·2호기에 10/19 설치한 것) |

> 멘토링 #1: 팀들이 가장 많이 막히는 곳이 이식이고, 버전이 조금만 달라도 동작하지 않는다. 그래서 모든 단말을 이 표와 같게 맞춘다. 값을 바꾸면 이 표를 먼저 고치고 날짜를 적는다.
>
> 측정값 표기: 아래 값은 모두 1호기에서 명령으로 읽은 실측값이다. 확인하지 못한 칸은 ❓로 둔다.

## 1. 굽기 도구와 이미지

| 항목 | 값 | 읽은 방법 |
|---|---|---|
| Raspberry Pi Imager | **2.0.8** (Windows, winget `RaspberryPiFoundation.RaspberryPiImager`) | winget |
| 이미지 | **Raspberry Pi OS (64-bit)**, `Raspberry Pi reference 2026-10-06`, pi-gen `b2cd98a9ee08a31ef7d0110ed09f2492bbd972ec`, **stage4**(데스크톱 + 권장 프로그램) | `/boot/firmware/issue.txt` |
| 이미지 파일명·SHA256 | ❓ Imager가 직접 내려받아 기록하지 못함 | 다음 굽기 때 공식 다운로드 페이지에서 확인해 채운다 |

## 2. OS와 펌웨어

| 항목 | 값 | 읽은 방법 |
|---|---|---|
| OS | **Debian GNU/Linux 13 (trixie)**, `debian_version` **13.7** | `/etc/os-release`, `/etc/debian_version` |
| 커널 | **`6.18.50+rpt-rpi-2712`** (`linux-image-rpi-2712` `1:6.18.50-1+rpt1`, 2026-09-11 빌드) | `uname -r`, `dpkg-query` |
| GPU 펌웨어 | `raspi-firmware` `1:1.20260915-1` / 실행 중 `66f33f7e` (2026-05-11) | `vcgencmd version` |
| 부트로더(EEPROM) | **현재 2026-05-11** (`1778498402`) / 최신(default 채널) 2026-09-25 (`1790351949`) → **업데이트 가능, 아직 안 올림** | `rpi-eeprom-update` |
| `rpi-eeprom` | `28.33-1` | `dpkg-query` |
| `raspberrypi-sys-mods` | `1:20260914` | `dpkg-query` |
| `cloud-init` | `25.2-1~bpo13+1+rpt20` | `dpkg-query` |

> 부트로더는 **카드가 아니라 보드(EEPROM)**에 저장된다. 같은 카드를 꽂아도 보드마다 버전이 다를 수 있으므로 보드별로 확인한다 → [devices.md](devices.md)

## 3. 언어 런타임

| 항목 | 값 | 비고 |
|---|---|---|
| Python | **3.13.5** (`venv` 모듈 있음) | gemma-translator 조건(Python ≥ 3.12, `numpy==2.5.1`) 충족 |
| 시스템 `python3-numpy` | `1:2.2.4+ds-1` | 시스템용. 우리 코드는 venv에서 따로 설치한다 |
| `paho-mqtt` (venv `~/e111/venv-backend`) | **2.1.0** (1·2호기, 10/19) | Python 3.13.5에서 MQTTv5 접속, QoS 1 발행·구독, Will(Will Delay 3초), Session Expiry가 동작했다(10/19 실측). paho 2.x 문서의 지원 범위는 Python 3.7~3.12지만 3.13에서 문제없었다. No Local은 아직 확인 전(S15P31E111-45). 설치: `python3 -m venv ~/e111/venv-backend` → `~/e111/venv-backend/bin/pip install paho-mqtt==2.1.0` |

## 4. 주요 패키지 (설치됨)

| 영역 | 패키지 | 버전 |
|---|---|---|
| 네트워크 | `network-manager` | `1.52.1-1+rpt4` |
| | `dnsmasq-base` (NM 핫스팟 공유 모드가 쓰는 것) | `2.91-1+deb13u2` |
| | `openssh-server` | `1:10.0p1-7+deb13u4` |
| | `avahi-daemon` | `0.8-16` |
| 데스크톱·화면 앱 | `labwc` (Wayland 컴포지터) | `0.20.2-1~bpo13+1` |
| | `lightdm` | `1.32.0-6+rpt2` |
| | `chromium` (실행 파일 이름 `chromium`) | `1:155.0.8059.39-1~deb13u1+rpt1` |
| | `rpi-chromium-mods` | `20260211` |
| 오디오 | `pipewire` | `1.4.2-1+rpt3` |
| | `wireplumber` | `0.5.8-2` |
| | `alsa-utils` | `1.2.14-1+rpt1` |
| GPIO | `python3-gpiozero` | `2.0.1-0+rpt1+trixie` |
| | `python3-lgpio` (Pi 5는 lgpio만 동작) | `0.2.2-1~rpt1+trixie` |
| 도구 | `git` / `curl` | `1:2.47.3-0+deb13u1` / `8.14.1-2+deb13u7` |
| MQTT (1·2호기, 10/19) | `mosquitto` / `mosquitto-clients` | `2.0.21-1` / `2.0.21-1` |
| | 함께 설치된 의존성 `libmosquitto1` / `libdlt2` / `libwebsockets19t64` | `2.0.21-1` / `2.18.10-10+b1` / `4.3.5-1+deb13u3` |
| 개발 도구 (**2호기만**, 10/19) | `vim` / `vim-runtime` | `2:9.1.1230-2` / `2:9.1.1230-2` |

⚠️ 3호기에는 mosquitto·vim·`~/e111/venv-backend`가 아직 없을 가능성이 높다(확인 전). 세 대를 같게 맞추는 작업을 10/20 요청했다. 맞춘 뒤 이 표의 "1·2호기", "2호기만" 표시를 지운다.

**아직 설치하지 않은 것** (설치하면 이 표에 버전을 적는다): `hostapd`, `dnsmasq`(별도 데몬), `chrony`, `libportaudio2`(sounddevice용), `wayfire`(쓰지 않음), `tcpdump`(T-OPS-02 측정용, [offline-lockdown.md](offline-lockdown.md) §4)

## 5. 설정

| 항목 | 값 | 비고 |
|---|---|---|
| 호스트 이름 / 사용자 | `ssafy-01` / `ssafy-01` | 보드마다 `ssafy-0N` (os-install.md) |
| 시간대 | `Asia/Seoul` | 인터넷이 있을 때 NTP 동기화됨. 운용 이미지는 `systemd-timesyncd` 를 끈다. 시계 영향은 [offline-lockdown.md](offline-lockdown.md) §6 (리스크 R-12) |
| Wi-Fi 국가 | `KR` (`iw reg get`: `country KR`) | |
| 화면 자동 꺼짐 | `do_blanking 1` 실행 (`get_blanking` = 1) | ⚠️ 10분 뒤 실제로 꺼지지 않는지 화면으로 확인 필요 |
| sudo | **비밀번호를 묻는다** | 10/15 저녁 1·2호기 모두 `sudo -n true`가 실패했다. 처음에 이 칸에 적은 "비밀번호 없이 실행됨(NOPASSWD)"은 틀렸다. 확인할 때 sudo 인증이 잠시 기억돼 있었던 것으로 보인다(⚠️ 추정). 원격 자동화(배포 스크립트)는 이것을 전제로 짠다 |
| 화면 터치 | `config.txt` 끝에 `dtoverlay=ads7846,cs=1,penirq=25,penirq_pull=2,speed=50000,swapxy=0,pmax=255,xohms=150,xmin=200,xmax=3900,ymin=200,ymax=3900` | 1·2·3호기 적용·동작 확인(10/15). 절차는 os-install.md §7 |
| 화면 키보드 (`squeekboard`) | 기본값 Autodetect(`get_squeekboard` = 1): 터치 장치가 있으면 화면 아래에 뜬다 | 화면 앱은 키오스크라 끌지(S3 Always Off) 결정 필요 |
| 화면 해상도 | HDMI `800x480`으로 잡힘(패널은 480x320) | 화면 앱 기준(480x320)과 맞출지 미정 |
| Wi-Fi 절전 (`SSAFY_202` 연결) | **1·2호기 끔**(`802-11-wireless.powersave 2`, 10/19) / 3호기 기본값(켜짐) | AP에서 떨어지는 문제 때문에 바꿨는데, 원인은 절전이 아니라 AP가 쉬는 기기를 내보내는 것이었다 → V-6 |
| mosquitto 설정 (1·2호기, 10/19) | `/etc/mosquitto/conf.d/e111.conf` 4줄: `listener 1883 0.0.0.0` / `allow_anonymous true` / `persistence false` / `max_keepalive 10` | 값의 이유는 backend `mqtt-protocol.md` §7. **`max_keepalive 10` 때문에** MQTT 3.1.1로 Keep Alive를 10초보다 길게 잡으면 `identifier rejected`로 접속이 거절된다(paho·`mosquitto_pub` 기본값이 3.1.1·60초). MQTTv5(`-V 5`)로 붙거나 Keep Alive를 10 이하로 잡는다. 진행자 역할일 때만 켜는 자동화는 아직 없다(ADR-0005, 인프라) |
| 패키지 상태 | `apt full-upgrade` 2026-10-15 16:26 완료, 업그레이드 대기 0개 | 10/19에는 1·3호기 모두 대기 48개(이후 새로 나온 패키지). 올리지 않았다 |
| 상태(대기) | `throttled=0x0`, 51°C(쿨러 없음), 루트 7.0G/57G 사용, 메모리 7.9GiB | |

## 6. 결정 필요

| # | 질문 | 선택지 | 추천 | 누가 |
|---|---|---|---|---|
| V-1 | 부트로더를 올리고 3대를 같은 버전으로 맞출까 | ① 최신(2026-09-25)으로 3대 모두 `sudo rpi-eeprom-update -a` ② 지금 그대로 두고 보드별 버전만 기록 | ① 같은 버전이어야 보드 차이를 의심하지 않아도 된다 | 인프라(손정민) |
| V-2 | 이후 업데이트를 어떻게 막을까 | ① 프로그램 설치까지 끝낸 1호기를 골든 이미지로 복제하고 이후 `apt upgrade` 금지 ② 날짜를 정해 다 같이 업데이트 | ① (N-05 전 단말 동일 이미지) | 인프라 |
| V-3 | 사용자 이름 규칙 | ① 보드마다 `ssafy-0N`(현행) ② 전 단말 공통 이름 | 골든 이미지로 복제하면 ②가 자연스럽다. V-2와 같이 정한다 | 팀 |
| V-4 | 단말 번호 형식 | 호스트 이름 `ssafy-0N` vs 용어집 예시 `tr-01` | 용어집과 하나로 맞춘다 | 팀 |
| V-5 | 이미지 파일 고정 | 공식 이미지 파일을 내려받아 SHA256을 기록하고 그 파일로만 굽기 | 기록 권장 | 인프라 |
| V-6 | `SSAFY_202`에서 Pi가 AP에서 떨어지는 문제(개발 중 SSH 끊김). 원인은 AP가 쉬고 있는 기기를 내보내는 것(10/19 확인, [os-install.md](os-install.md) §6) | ① Pi가 15초마다 게이트웨이로 ping을 보내는 systemd 타이머(세 대 같게) ② 노트북 SSH `ServerAliveInterval=15`만(접속해 있을 때만 유지) ③ 그대로 두고 떨어지면 화면에서 깨우기 | **10/19 결정: ①은 보류.** ②로 작업하고, 쉬던 Pi는 몇 분 기다리거나 ③. 끊기는 것은 SSAFY_202에서 쉬던 Pi에 새로 붙을 때뿐이고, ①은 골든 이미지에서 다시 빼야 하는 개발용 설정이다. 팀원들이 자주 막히면 ①을 다시 검토. 시연 망에서는 MQTT keepalive가 있는 상태로 쉬는 단말이 떨어지는지 따로 확인 | 인프라 |
| V-7 | 쿨러 | 능동 쿨러(Active Cooler) 구매·장착 / 없이 운용 | 장착. 쿨러 없이 번역 연속 계산 1분 안팎이면 80°C, 온도 상한이 걸렸다([gemma-translator-pi.md](gemma-translator-pi.md) §6) | 인프라 |

## 7. 앞으로 이 표에 더할 것

- ~~gemma-translator 의존성, 모델 파일 이름·크기·출처~~ → §8 (10/19, 1호기)
- gemma-translator 3호기 맞춤 결과, moonshine STT·TTS 모델(이름·크기·캐시 경로), apt로 더할 패키지(`libportaudio2`, `nodejs`)
- 화면 앱(React·Vite) 빌드 버전 (mosquitto 설정은 10/20 §5에 넣음)
- V-1 결정 결과 (10/19 확인: 부트로더는 세 대 모두 2026-05-11로 이미 같다. 올릴지만 정하면 된다)

## 8. gemma-translator (번역 실행 환경)

| 항목 | 내용 |
|---|---|
| 기준 | 2026-10-19, **1호기**에 설치하고 직접 읽은 값 |
| 2호기 | 같은 날 1호기 사본으로 설치. wheel·모델 SHA256, `pip freeze`, 설치된 패키지 파일 해시가 모두 1호기와 같다 |
| 3호기 | 다른 팀원이 따로 설치 중. 끝나면 [gemma-translator-pi.md](gemma-translator-pi.md) §4의 비교법으로 확인한다 |
| 스토리 | S15P31E111-21 |
| 설치 절차·측정 | [gemma-translator-pi.md](gemma-translator-pi.md) |

### 8.1 코드와 파이썬

| 항목 | 값 | 읽은 방법 |
|---|---|---|
| 업스트림 | `google-gemma/gemma-translator` **`47f9b3ba40ca3650fb80ee42264a76d6a2b5f8ba`** (2026-08-14, Apache-2.0) | `git rev-parse HEAD` |
| venv | Python **3.13.5**, pip **25.1.1**, `~/e111/gemma-translator/venv` | `venv/bin/python -V`, `pip --version` |
| 패키지 출처 | PyPI만(`PIP_CONFIG_FILE=/dev/null`로 piwheels 끔), 바이너리 wheel만. **41개 모두 PyPI 공개 SHA256과 일치** | PyPI JSON API와 대조 |
| 전체 목록·해시 | 41개 → [gemma-translator/requirements.lock.txt](gemma-translator/requirements.lock.txt) | `sha256sum`, `pip freeze` |

주요 패키지:

| 패키지 | 버전 | wheel | SHA256 |
|---|---|---|---|
| litert-lm | **0.13.1** | `litert_lm-0.13.1-py3-none-any.whl` | `2390a09693f3d728ecfad56119b326a9f9e302d2901392ff75b025040ca365b9` |
| litert-lm-api | **0.13.1** | `litert_lm_api-0.13.1-py3-none-manylinux_2_27_aarch64.whl` (42.5MB) | `4092c4f7ad75fb23d83bc5b00a9aa6896a19d75f148515efeef0d079ba22ef74` |
| litert-lm-builder | 0.13.0 | `litert_lm_builder-0.13.0-py3-none-any.whl` | `b3a46968a2bf49cd29059a30a76c0738ae0b90c39c7c1480db5060733321d757` |
| moonshine-voice | **0.0.65** | `moonshine_voice-0.0.65-py3-none-manylinux_2_31_aarch64.manylinux_2_39_aarch64.whl` (62.7MB) | `e7e9542b49bfc39850ccee15351f788be7fa0c7086385cf22f0c62f90f07ef06` |
| numpy | **2.5.1** | `numpy-2.5.1-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` | `1c6759f538fb912fc46de0a6b1758ccf7b57bc7c7ebebc23974fdac3de8db0cd` |
| huggingface_hub | 1.21.0 | `huggingface_hub-1.21.0-py3-none-any.whl` | `eadaa3678c512c82aea69e8675d90a184861e68de32f1105668628b4dce0e7cd` |
| hf-xet | 1.5.1 | `hf_xet-1.5.1-cp37-abi3-manylinux_2_28_aarch64.whl` | `a93df2039190502835b1db8cd7e178b0b7b889fe9ab51299d5ced26e0dd879a4` |

### 8.2 모델

| 항목 | 값 | 읽은 방법 |
|---|---|---|
| 출처 | Hugging Face `litert-community/gemma-4-E2B-it-litert-lm` (Apache-2.0) | HF API |
| 리비전 | **`b3ca0d2f076785a8f4b2219ddbd2bdb99954eae1`** (lastModified 2026-08-31) | HF API, `hf download --revision` |
| 파일 | `gemma-4-E2B-it.litertlm` (범용 CPU 빌드), **2,588,147,712바이트** | `ls -l` |
| SHA256 | **`181938105e0eefd105961417e8da75903eacda102c4fce9ce90f50b97139a63c`** (HF LFS 값과 같음) | `sha256sum` |
| 등록 이름·위치 | `gemma4-e2b` → `~/.litert-lm/models/gemma4-e2b/model.litertlm` | `litert-lm list` |
| XNNPACK 캐시 | `model.litertlm.xnnpack_cache_<시각>_<크기>`, 788,412,736바이트. 첫 로딩 때 모델 옆에 만들어진다(보드마다 새로 생김) | `ls -l` |
| 엔진 설정(로그) | CPU 4스레드, prefill 그래프 `prefill_128`·`prefill_1024`, KV 캐시 4096 | `mt-smoke.log` |

### 8.3 측정 기준값 (1호기, 쿨러 없음)

| 항목 | 값 |
|---|---|
| 첫 토큰 (입력 ≤ 128토큰) | 1.25~1.41초 |
| 첫 토큰 (입력 > 128토큰) | 10.1~11.0초 |
| prefill / decode | 95~105 tok/s / 5.8~6.0 tok/s |
| 최대 RSS | 1693MB |
| 모델 로딩 | 첫 실행 10.8초, 캐시 생긴 뒤 0.34초 |
