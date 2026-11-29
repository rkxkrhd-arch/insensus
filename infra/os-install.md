# Raspberry Pi 5 OS 설치 절차

| 항목 | 내용 |
|---|---|
| 작성 | 2026-10-15, 1호기(`ssafy-01`) 설치를 하며 기록. 화면 터치(§7)는 같은 날 2호기(`ssafy-02`)에서 확인 |
| 스토리 | S15P31E111-16 `[infra] Pi 5 OS 설치·버전 고정표 기록` |
| 결과 버전 | [version-pin.md](version-pin.md) |
| 보드·MAC 목록 | [devices.md](devices.md) |

> 이 문서만 보고 다른 팀원이 같은 상태의 단말을 만들 수 있게 쓴다. 비밀번호는 문서와 Git에 적지 않는다.

## 0. 준비물

| 준비물 | 비고 |
|---|---|
| Raspberry Pi 5 (8GB) | 보드에 라벨(1·2·3번)을 붙인다 |
| microSD 64GB | 교보재로 받은 카드에는 **예전 OS가 미리 들어 있다** → 새로 굽는다(아래 "왜") |
| microSD 리더기 | 노트북 USB에 꽂는다 |
| 27W 공식 USB-C PD 어댑터 | 5V 5A. 3A 어댑터면 USB 주변기기 전류가 600mA로 제한된다 |
| Windows 노트북 | Imager 실행, SSH 접속 |
| 인터넷 | 휴대폰 핫스팟 또는 **MAC 등록이 끝난** `SSAFY_202`. 처음 설치·업데이트 때만 필요하다 |

화면과 키보드는 없어도 된다. 3.5인치 화면을 달면 터치는 따로 켜야 한다(§7).

**왜 새로 굽나**: 받은 카드에는 `Raspberry Pi reference 2025-05-06`(Debian 12 Bookworm, Python 3.11)이 들어 있었다. gemma-translator가 고정한 `numpy==2.5.1`은 Python 3.12 이상이 필요해서 Bookworm에서는 설치되지 않는다. 그래서 Debian 13 Trixie 기반 최신 이미지(Python 3.13)를 굽는다. 확인 방법: 카드를 노트북에 꽂으면 보이는 `bootfs` 드라이브의 `issue.txt` 첫 줄.

## 1. Raspberry Pi Imager 설치 (노트북, 1회)

```powershell
winget install --id RaspberryPiFoundation.RaspberryPiImager --exact
```

- 10/15 설치 버전: **2.0.8** (배포자 Raspberry Pi Ltd, 설치 파일 해시 검증 통과)
- 실행 파일: `C:\Program Files\Raspberry Pi Ltd\Imager\rpi-imager.exe`. 실행할 때 관리자 확인 창에서 "예"

## 2. microSD에 OS 굽기

1. 카드를 리더기로 노트북에 꽂는다.
2. Imager에서 차례로 고른다.

   | 단계 | 고를 것 | 확인할 것 |
   |---|---|---|
   | 기기 | Raspberry Pi 5 | |
   | OS | **Raspberry Pi OS (64-bit)** (맨 위 추천) | 설명의 날짜가 [version-pin.md](version-pin.md)의 이미지 날짜(현재 `2026-10-06`)와 같은지. 다르면 굽지 말고 팀에 알린다 |
   | 저장장치 | `Mass Storage Device` 약 62GB | 1TB급 디스크나 `C:`가 보이면 멈춘다 |

3. 사용자 지정 값

   | 항목 | 값 | 주의 |
   |---|---|---|
   | 호스트 이름 | `ssafy-0N` (보드 라벨 번호) | 10/15 현행 규칙. 용어집의 단말 번호 형식(`tr-01`)과 맞출지는 미정 |
   | 사용자 이름 | `ssafy-0N` (호스트 이름과 같게) | 스크립트에 사용자 이름을 하드코딩하지 않는다(`$HOME`, systemd `%h` 사용) |
   | 비밀번호 | 호기마다 정한 값(이 문서와 Git에는 적지 않는다) | **키보드를 영문 상태로 두고 입력**한다. 한글 상태로 치면 점으로만 보여서 엉뚱한 값이 저장된다 |
   | 지역 | 수도 Seoul → 시간대 `Asia/Seoul`, 키보드 `kr` 또는 `us` | 영문·기호 위치는 같다 |
   | Wi-Fi | 설치용 핫스팟 또는 등록된 `SSAFY_202`, 국가 **`KR`** | 핫스팟 이름은 영문·숫자로. 아이폰은 "호환성 최대화" 켜기 |
   | 원격 접속 | SSH 켜기, 비밀번호 인증 | |
   | Raspberry Pi Connect | 끄기 | 인터넷 원격 서비스라 필요 없다 |

4. 쓰기 → "모든 데이터가 지워집니다" 확인 → 내려받기·쓰기·검증(10~20분)
5. 끝난 뒤 Windows가 **"디스크를 포맷하시겠습니까?"** 창을 띄우면 반드시 **취소**. 리눅스 파티션을 못 읽어서 뜨는 창이다.

### (선택) 굽고 나서 카드 확인

`bootfs` 드라이브에서 아래만 본다. 비밀번호 줄은 화면에 띄우지 않는다.

| 파일 | 볼 것 |
|---|---|
| `issue.txt` | `Raspberry Pi reference 2026-10-06` |
| `user-data` | `hostname:`, `users:` 아래 `name:`, `enable_ssh: true` |
| `network-config` | `access-points:` 아래 Wi-Fi 이름, `regulatory-domain: "KR"` |

## 3. 첫 부팅

1. 카드를 Pi 아래쪽 슬롯에 꽂는다(금속 단자가 보드 쪽).
2. 27W 어댑터를 꽂는다. 전원 버튼은 누르지 않아도 켜진다.
3. 2~3분 기다린다. 첫 부팅 때 카드 용량 확장과 설정 적용으로 한 번 재부팅할 수 있다.

**전원 끄기**: 전원 버튼을 짧게 **두 번** 누른다(데스크톱판은 한 번 누르면 종료 메뉴만 뜬다). 빨간 불만 남으면 전원선을 뽑는다. 1분이 지나도 안 꺼지면 5초 길게 눌러 강제 종료한다. 첫 부팅 3분 안에는 끄지 않는다.

## 4. 노트북에서 SSH 접속

노트북과 Pi가 **같은 Wi-Fi**에 있어야 한다.

1. Pi 주소 찾기: 휴대폰 핫스팟의 연결 기기 목록, 또는 노트북 PowerShell에서 22번 포트가 열린 주소를 찾는다. 아이폰 핫스팟은 `172.20.10.x`다.
   - 10/15에는 Windows에서 `ssafy-01.local` 같은 이름이 잡히지 않아 주소로 접속했다.
2. 접속
   ```powershell
   ssh ssafy-0N@<Pi 주소>
   ```
3. 비밀번호 없이 접속하도록 노트북 공개키를 등록한다(1회, 비밀번호 한 번 입력).
   ```powershell
   type $env:USERPROFILE\.ssh\<키 이름>.pub | ssh ssafy-0N@<Pi 주소> "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
   ```
   키가 없으면 `ssh-keygen -t ed25519`로 만든다.

⚠️ WSL2(Ubuntu)에서는 핫스팟 대역(`172.20.10.x`)으로 `No route to host`가 났다. Windows PowerShell의 `ssh`를 쓴다.

## 5. 업데이트와 기본 설정

Pi 터미널(SSH 또는 Pi 화면)에서 차례로 실행한다.

```bash
ping -c 3 deb.debian.org                    # ① 인터넷 확인
sudo apt update                             # ② 목록 받기
sudo apt full-upgrade                       # ③ "Need to get NN MB" 크기 확인 후 Y (핫스팟이면 휴대폰 데이터 사용)
sudo reboot                                 # ④ 재부팅
sudo raspi-config nonint do_blanking 1      # ⑤ 화면 자동 꺼짐(기본 10분) 끄기
raspi-config nonint get_wifi_country        # ⑥ KR 확인
sudo rpi-eeprom-update                      # ⑦ 부트로더 버전 확인만. 올릴지는 version-pin.md 결정에 따른다
```

마지막으로 상태를 확인한다. `vcgencmd get_throttled`가 `throttled=0x0`이면 저전압·스로틀링이 없다.

## 6. MAC 주소 확인과 SSAFY Wi-Fi 등록

`SSAFY_202`는 **MAC 주소를 사무국에 등록해야** 접속된다.

```bash
cat /sys/class/net/wlan0/address              # Wi-Fi MAC ← 등록할 값
cat /sys/class/net/eth0/address               # 유선 MAC
tr -d '\0' < /proc/device-tree/serial-number  # 보드 일련번호 (보드 구분용)
```

- `ifconfig`는 기본 설치되어 있지 않다. `ip link show wlan0`의 `link/ether` 값도 같다.
- MAC과 일련번호는 **보드** 값이고 호스트 이름은 **카드** 값이다. 카드 1장을 보드마다 옮겨 꽂아 확인할 수 있다.
- 결과는 [devices.md](devices.md)에 적는다.

등록 승인 뒤 Pi 터미널에서 연결한다. `SSAFY_202`는 WPA2-Personal(공용 비밀번호)이라 노트북에 쓰는 것과 같은 비밀번호를 직접 입력한다. MAC 등록만으로는 붙지 않고, 보드마다 이 연결을 한 번 해야 한다.

```bash
sudo nmcli device wifi connect SSAFY_202 --ask
hostname -I        # 이 주소(192.168.30.xxx)로 노트북에서 SSH 한다
```

**`SSAFY_202`에서 SSH (10/19, 3호기에서 확인)**

- 노트북도 `SSAFY_202`에 있으면 바로 붙는다. SSAFY 망은 기기끼리 통신을 막지 않는다(노트북 → `192.168.30.94:22` 열림, ARP의 MAC이 3번 보드와 일치).
- Windows PowerShell에서: `ssh -i $env:USERPROFILE\.ssh\id_ed25519_e111 ssafy-0N@<hostname -I 주소>`. 처음 붙는 주소면 `yes`를 한 번 친다.
- 이름(`ssafy-03.local`)으로는 찾아지지 않았다(SSAFY 망이 mDNS를 막는 것으로 보인다). 안 붙으면 Pi 화면에서 `hostname -I`를 다시 본다.
- 주소 임대는 24시간(`dhcp_lease_time = 86400`)이다. 켜 둔 동안에는 Pi가 알아서 연장해 같은 주소가 유지되고, 10/19에 세 대를 전원을 뽑았다 다시 꽂았을 때도 같은 주소로 돌아왔다(1번 `.58`, 2번 `.84`, 3번 `.94`). 하루 넘게 꺼 두면 다른 기기가 그 주소를 가져가 바뀔 수 있다.
- WSL에서도 `SSAFY_202`의 Pi에 바로 닿는다(핫스팟 `172.20.10.x`에서는 안 됐다). WSL에서 쓰려면 Windows의 `id_ed25519_e111`을 `~/.ssh/`에 복사하고 권한을 600으로 둔다.
- Pi에는 `PELIKAN`과 `SSAFY_202`가 둘 다 자동 연결(우선순위 같음)로 저장된다. **운용 이미지에서는 지우지 않고 자동 연결만 끈다**(D-73, N-01 완전 오프라인): `bash offline_lockdown.sh apply --profiles`. [offline-lockdown.md](offline-lockdown.md) §5

**Wi-Fi 절전 끄기 (10/19, 1·2호기 적용)**

증상: 켜져 있는 Pi에 노트북에서 `No route to host`가 난다. Pi 화면의 `hostname -I`는 주소를 그대로 보여 준다. 노트북 ARP 표에서는 그 주소가 `Unreachable`이다.

원인: SSAFY AP가 조용한 기기를 목록에서 지우는데, Pi는 이를 모른 채 "연결됨"으로 남는다. Pi가 무언가를 보내는 순간 AP가 끊고(`journalctl -u wpa_supplicant`의 `CTRL-EVENT-DISCONNECTED ... reason=6`), Pi가 곧바로 다시 붙는다. 세 대 모두 Wi-Fi 절전이 켜져 있었다(`/usr/sbin/iw dev wlan0 get power_save` → `on`).

```bash
sudo nmcli connection modify SSAFY_202 802-11-wireless.powersave 2   # 2 = 끔
sudo nmcli connection up SSAFY_202                                   # 몇 초 끊겼다 다시 붙는다
/usr/sbin/iw dev wlan0 get power_save                                # Power save: off
```

- 10/19: 1·2호기 적용, 3호기는 아직 기본값이다.
- ⚠️ **절전을 꺼도 쉬고 있으면 떨어진다.** 2호기는 절전을 끈 뒤 쉬고 있던 30분(10:34~11:05) 동안 6번 떨어졌다(`reason=5`: AP가 감당 못 함, `reason=6`: AP가 이미 지움). 노트북에서 15초마다 ping을 보낸 20분(11:07~11:27) 동안은 한 번도 떨어지지 않았다. 계속 쓰던 1호기도 10:34 이후 끊김이 없었다. 즉 **AP가 쉬고 있는 기기를 내보내는 것**이 원인이고, 절전은 주원인이 아니었다.
- 그래서 작업할 때는 노트북에서 `ssh -o ServerAliveInterval=15 ...`로 접속해 연결을 유지한다. 떨어지면 Pi 화면에서 `ping -c 3 192.168.30.1`로 깨운다. Pi가 스스로 주기적으로 신호를 보내게 할지는 [version-pin.md](version-pin.md) V-6에서 정한다.
- 이 동작은 SSAFY AP의 것이다. 시연용 우리 무선망에서는 따로 확인한다.
- Wi-Fi 절전은 지연(N-02)에도 불리하므로, 시연 이미지에서도 끈 상태로 둘지 함께 정한다.

## 7. 화면 터치 켜기 (Waveshare 3.5" HDMI LCD)

**왜 따로 켜나**: 이 화면은 영상과 터치가 다른 길로 들어온다.

| | 연결 | OS 기본 설정에서 |
|---|---|---|
| 영상 | HDMI 케이블 | 그냥 나온다 |
| 터치 | 화면 뒤 26핀 커넥터 → Pi GPIO 헤더 → SPI (ADS7846 계열 칩) | **꺼져 있다** |

그래서 화면은 나오는데 터치는 안 된다. `config.txt`에 한 줄을 넣고 재부팅하면 켜진다. 드라이버 파일(`ads7846.dtbo`)은 이미지에 기본으로 들어 있어서 인터넷 없이 된다. Waveshare 위키가 안내하는 `waveshare-ads7846`은 우리 이미지에 없으므로 기본 `ads7846`을 쓴다.

**먼저 확인**: 화면의 26핀 커넥터가 Pi GPIO 헤더의 1~26번 핀에 꽂혀 있어야 한다. HDMI 케이블만 연결하면 터치 신호가 아예 들어오지 않는다.

**Pi 터미널에서 실행한다.** Pi 화면의 터미널에서 직접 쳐도 되고, 노트북 PowerShell에서 SSH로 접속해 붙여 넣어도 된다(④가 긴 한 줄이라 SSH가 편하다). `sudo`가 비밀번호를 물으면 그 Pi의 사용자 비밀번호를 넣는다.

```bash
# ① 이미 넣었는지 확인 → 아무것도 안 나와야 다음으로 간다
grep ads7846 /boot/firmware/config.txt

# ② 파일의 마지막 구역이 [all]인지 확인 → [all]이 나와야 한다 (끝에 붙인 줄이 모든 보드에 적용된다)
grep '^\[' /boot/firmware/config.txt | tail -1

# ③ 백업
sudo cp /boot/firmware/config.txt /boot/firmware/config.txt.bak-touch

# ④ 터치 한 줄 추가 (끊지 말고 한 줄로)
echo 'dtoverlay=ads7846,cs=1,penirq=25,penirq_pull=2,speed=50000,swapxy=0,pmax=255,xohms=150,xmin=200,xmax=3900,ymin=200,ymax=3900' | sudo tee -a /boot/firmware/config.txt

# ⑤ 들어갔는지 확인 → 마지막 줄이 ④의 내용이어야 한다
tail -2 /boot/firmware/config.txt

# ⑥ 재부팅
sudo reboot
```

재부팅한 뒤 확인한다.

```bash
grep ADS7846 /proc/bus/input/devices    # N: Name="ADS7846 Touchscreen" 이 나오면 성공
```

그다음 화면을 **손톱이나 펜으로 꾹** 눌러 본다. 저항막 방식이라 스마트폰처럼 살짝 대면 반응하지 않는다. 네 귀퉁이를 눌러 커서가 누른 자리로 가는지 본다.

**되돌리기**: `sudo cp /boot/firmware/config.txt.bak-touch /boot/firmware/config.txt && sudo reboot`

**④의 값**

| 값 | 뜻 |
|---|---|
| `cs=1` | 터치 칩이 SPI0의 CE1(GPIO7, 26번 핀)에 있다 |
| `penirq=25`, `penirq_pull=2` | "눌렸다" 신호가 GPIO25(22번 핀)로 온다. 내부 풀업 |
| `speed=50000` | SPI 속도 50kHz (Waveshare 값) |
| `pmax=255`, `xohms=150` | 압력 상한, 패널 저항 (Waveshare 값) |
| `xmin`~`ymax` | 터치 좌표 범위 (Waveshare 기본값). 어긋나면 이 값을 고친다 |
| `swapxy=0` | 가로·세로 축을 바꾸지 않는다. 화면을 돌려 쓰면 바꾼다 |

출처: [Waveshare 3.5inch HDMI LCD 위키](https://www.waveshare.com/wiki/3.5inch_HDMI_LCD), 이미지의 `/boot/firmware/overlays/README` `ads7846` 항목

**결과 (10/15)**

- 2호기 `ssafy-02`: 재부팅 뒤 `ADS7846 Touchscreen`이 등록됐고(`spi0.1`, 커널 로그 `touchscreen, irq 184`), 화면을 눌러 터치가 되는 것을 확인했다. 커널 로그의 `supply vcc not found, using dummy regulator`는 흔한 경고라 무시한다.
- 1호기 `ssafy-01`, 3호기 `ssafy-03`: 같은 줄을 넣고 재부팅한 뒤 `ADS7846 Touchscreen` 등록과 화면 터치를 확인했다. 세 대 모두 `config.txt` 원본 백업이 있다(2호기 `config.txt.bak-20261015-touch`, 1·3호기 `config.txt.bak-touch`).
- 네 귀퉁이 정확도와 보정은 아직 보지 않았다.

**터치를 켜면 화면 아래에 키보드가 뜬다**: Raspberry Pi OS의 화면 키보드(`squeekboard`) 기본 설정이 "터치 장치가 있으면 켜기(Autodetect)"라서다. 터치를 켜기 전에는 터치 장치가 없어서 안 떴을 뿐이고, 터치 설정과는 별개의 OS 기능이다. 끄려면 Pi 터미널에서 아래를 실행한다(메뉴로는 `sudo raspi-config` → Display Options → On-screen Keyboard → Always Off). 화면에서 키보드가 바로 사라지지 않으면 재부팅한다.

```bash
raspi-config nonint get_squeekboard       # 0 = 항상 켬, 1 = 터치 있으면 켬(기본), 2 = 끔
sudo raspi-config nonint do_squeekboard S3 # S3 = Always Off
```

**함께 알게 된 것**

- **GPIO 점유**: 터치가 GPIO 7·8·9·10·11(SPI0)과 25를 쓴다(재부팅 뒤 `pinctrl get 7-11,25`로 확인). 화면 커넥터는 헤더의 1~26번 핀을 물리적으로 덮는다. 그래서 버튼·RGB LED는 27~40번 핀(GPIO 5·6·12·13·16·19·20·21·26, GND 30·34·39번 핀)에서 고른다. 27·28번 핀(GPIO 0·1)은 HAT 식별용이라 쓰지 않는다. 이 구간에는 3.3V 핀이 없으므로 버튼은 GND와 내부 풀업으로, RGB LED는 공통 음극(GND)형으로 하면 스태킹 헤더 없이 연결된다. ⚠️ 실물 배선 전에 커넥터가 26핀만 덮는지 눈으로 확인한다.
- **해상도**: HDMI가 **800x480**으로 잡힌다(`/sys/class/drm/card1-HDMI-A-2`). 패널은 480x320이라 줄여서 보여 준다. 화면 앱은 480x320 기준으로 만들고 있으니 프론트와 정한다. Waveshare는 480x320으로 고정하는 옛 HDMI 설정(`hdmi_cvt 480 320 ...`)을 안내하지만, 우리 이미지는 KMS(`vc4-kms-v3d`)라 그 설정이 먹는지는 확인하지 않았다.
- **sudo**: 1·2호기 모두 `sudo` 때 비밀번호를 묻는다(`sudo -n true` 실패). 그래서 노트북에서 원격으로 `config.txt`를 고칠 때도 비밀번호를 한 번 넣어야 한다.

## 8. 겪은 문제와 해결 (10/15)

| 증상 | 원인 | 해결 |
|---|---|---|
| 화면은 나오는데 터치가 안 됨 | 터치는 GPIO 헤더의 SPI로 들어오는데 OS 기본 설정에서 드라이버가 꺼져 있다 | §7 |
| 다시 구운 카드에 SSH로 접속하면 `REMOTE HOST IDENTIFICATION HAS CHANGED` | 같은 주소에 새로 구운 카드가 붙어 호스트 키가 바뀌었다. 우리 핫스팟 안에서는 정상이다 | 노트북 PowerShell에서 `ssh-keygen -R <Pi 주소>`로 예전 기록을 지우고 다시 접속 |
| 받은 카드를 노트북에 꽂자 `bootfs`가 바로 보임 | 카드에 예전 OS(2025-05-06 Bookworm)가 미리 들어 있었다 | Imager로 새로 굽기 |
| Pi가 `SSAFY_202`에 붙지 않음 | 등록된 MAC만 접속 가능 | 설치는 휴대폰 핫스팟으로, MAC은 사무국에 등록 신청 |
| SSH `Permission denied`인데 Pi 화면에서는 로그인됨 | SSH 사용자 이름을 다르게 입력했다(Imager에 넣은 이름 확인). 데스크톱판은 자동 로그인이라 화면 로그인은 비밀번호 확인이 안 된다 | Imager에 넣은 사용자 이름·비밀번호로 접속. 비밀번호는 영문 입력 상태에서 |
| 카드의 `network-config`·`user-data`를 고쳐 재부팅했는데 기대대로 안 됨 | 첫 부팅 설정(cloud-init)은 한 번만 적용되는 것이 기본이다 | 카드 파일을 고치기보다 **Imager로 다시 굽는 것이 확실**하다(15분) |
| 굽기 직후 "포맷하시겠습니까" 창 | Windows가 리눅스 파티션을 못 읽음 | 취소 |
| WSL에서 Pi로 `No route to host` | WSL2 네트워크가 핫스팟 대역으로 가지 못함 | Windows PowerShell `ssh` 사용 |

## 9. 다음 단계

- 2·3호기: 같은 절차로 굽기(호스트 이름만 `ssafy-02`, `ssafy-03`). 1호기에 프로그램 설치가 끝나면 카드 복제(골든 이미지)로 바꿀지 결정한다(N-05 전 단말 동일 이미지)
- 부트로더(EEPROM) 버전을 3대 같게 맞출지 결정 → [version-pin.md](version-pin.md) "결정 필요"
- 화면 터치(§7): 세 대 모두 적용 완료(10/15). 남은 것은 네 귀퉁이 정확도 확인·보정, 해상도(800x480 대 480x320)를 프론트와 결정, 화면 키보드를 끌지 결정. 리스크 R-14를 "터치 동작 확인"으로 갱신
- 저장장치 추가 구매분 도착 시 반영(R-16)
