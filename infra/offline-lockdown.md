# 외부 접속 차단 (완전 오프라인 이미지)

| 항목 | 내용 |
|---|---|
| 스토리 | S15P31E111-65 (WP-129) |
| 요구사항 | N-01-R1·R4, N-01-AC1, F-14-R12 (2026-10-27 전 SRS, `git show c3be2bb^:docs/01-requirements/srs.md`) |
| 시험 | T-OPS-02 "외부 DNS 조회·외부 접속 시도 0건" |
| 도구 | `scripts/offline_lockdown.sh` 끄기 · `scripts/offline_capture.sh` 잡기 · `scripts/offline_judge.py` 판정 |

**지금 어디.** 끄는 스크립트와 측정 도구가 있다. Debian trixie 컨테이너의 진짜 systemd·NetworkManager·Chromium 에서 끄기·되돌리기·0건 판정을 확인했다. **Pi 에서는 아직 돌리지 않았다.**

**다음 할 일.** §4 를 Pi 3대에서 돌린다.

**끝나는 조건.** 3대 모두 `verdict.md` 가 `통과` 이고 `확인 신호 2/2` 다. 그때 N-01-AC1 을 끝났다고 적는다.

## 1. 끄는 것

| 무엇 | 왜 나가나 | 끄는 법 | 근거 |
|---|---|---|---|
| 시간 동기 `systemd-timesyncd` | NTP 서버 조회 | mask | 컨테이너에서 `*.debian.pool.ntp.org` 조회 확인. 시계 영향은 §6 |
| apt 타이머 `apt-daily*` | 패키지 목록 조회 | mask | V-2 업데이트 동결과 같은 뜻 |
| 패널 업데이트 알림 `packagekit` | `wfplug-updater` 가 PackageKit 으로 목록을 받는다 | mask | `libupdater.so` 에 `pk_task_refresh_cache_async` (wfplug-updater 1.14) |
| Pi Connect `rpi-connect*` 4개 | 인터넷 원격 접속 | `systemctl --global` mask | rpi-connect 2.14.0 유닛 파일. 사용자 유닛이라 이미지에 사용자 이름을 넣지 않으려고 global 로 막는다 |
| 개발용 VNC `wayvnc*` | 원격 화면 서버. 외부 접속은 아니지만 스토리가 뺀다고 정했다 | mask | wayvnc 0.10.2 유닛 파일 |
| NM 연결성 검사 | 외부 주소로 인터넷 확인 | `/etc/NetworkManager/conf.d/e111-no-connectivity.conf` | 컨테이너에서 `network-test.debian.org` 조회 확인. 끈 뒤 `ConnectivityCheckEnabled` false |
| 로그 운반기 `e111-logship` | 1분마다 EC2 로 rsync | 타이머 disable + `logship.env` → `.off` | `monitoring/README.md` "끄는 법". 설정 파일이 없으면 cron 으로 켠 단말도 아무것도 하지 않는다 |
| Chromium 백그라운드 요청 | 구성요소·확장 업데이트, 로그인, 안전 브라우징 | `kiosk.sh` 플래그 (§3) | 컨테이너 실측 |

mask 를 고른 이유: 패키지를 지우면 되돌릴 때 인터넷이 필요하다. mask 는 아직 깔리지 않은 패키지도 나중에 못 켠다. 대가는 바이너리가 이미지에 남는 것이다.

## 2. 쓰는 법

단말에서 일반 사용자로. sudo 는 안에서 부른다.

```bash
bash ~/e111/infra/scripts/offline_lockdown.sh           # 미리보기. 아무것도 안 바꾼다
bash ~/e111/infra/scripts/offline_lockdown.sh apply     # 끈다. 두 번 돌려도 같다. SSAFY_202 는 그대로 둔다
bash ~/e111/infra/scripts/offline_lockdown.sh status    # 확인. 다 꺼져 있으면 종료 코드 0
bash ~/e111/infra/scripts/offline_lockdown.sh revert    # 되돌린다. 인터넷이 필요 없다
```

`status` 는 설정만 본다. 실제로 나가는지는 §4 로 잰다. 전 상태는 `/var/lib/e111/offline-lockdown.state` 에 적는다. 비밀번호·PSK 는 읽지 않는다.
`revert` 가 하나라도 못 되돌리면 종료 코드 1 이고 이 기록을 지우지 않는다. `[안 됨]` 줄을 고친 뒤 `revert` 를 다시 돌린다.

## 3. Chromium: 왜 `--host-resolver-rules` 인가

플래그와 정책으로는 0건이 안 됐다. 그래서 화면 앱 주소 밖의 이름을 풀지 않는다.

| 조건 | 외부 DNS 조회 | 남은 이름 |
|---|---|---|
| develop 의 kiosk.sh, 5분 | 378 | accounts.google.com, update.googleapis.com, optimizationguide-pa.googleapis.com, redirector.gvt1.com, safebrowsing.googleapis.com, clients2.google.com |
| + `--disable-background-networking`, 5분 | 350 | 위에서 safebrowsing 빠짐 |
| + 플래그 9개, 5분 | 322 | 위에서 redirector 도 빠짐 |
| 정책 파일만(13개 값), 5분 | 266 | accounts, update, clients2 |
| 플래그 9개 + 정책, 3분 | 238 | accounts, update, clients2 |
| 플래그 더 + 정책, 3분 | 238 | 같음 |
| 플래그 더 + 정책 + API 키 없음, 3분 | 238 | 같음 |
| **`--host-resolver-rules`, 3분** | **0** | 없음 |
| **지금 kiosk.sh, 15분** | **0** | 없음 |

조건: Debian trixie x86_64, Chromium 156.0.8078.79, `--headless=new`, `--network none`, 부팅마다 새 프로필과 같게 빈 프로필, `rpi-chromium-mods` 20260211 설정 파일을 넣음. 조회 수에는 답이 없어 생긴 재시도가 들어 있다. 측정 원본은 담당(김상해)이 보관한다.

Pi 판과 다른 점: Pi 는 arm64·wayland 이고 고정표는 155 다. Pi 저장소의 chromium 156 패키지에서 같은 경로(`/etc/chromium.d/extensions`, 실행 래퍼의 `--enable-remote-extensions` 조건)와 스위치 이름을 확인했다. 실제 조회 수는 Pi 에서 재지 않았다.

**왜 이 규칙이 필요한가.** 실행 래퍼는 `--enable-remote-extensions` 가 없을 때만 백그라운드 통신을 끈다. `/etc/chromium.d/extensions` 와 `rpi-chromium-mods` 가 그 플래그를 넣어서 기본으로 켜져 있다.

**대가.** 규칙을 켜면 화면 앱의 외부 참조(N-01-R3)도 캡처에 안 보인다. 대조군에서 `cdn.example.com`·`http://8.8.8.8` 을 넣은 페이지가 0건으로 나왔다. 그래서 외부 참조는 규칙을 비우고 찾는다(§4 끝).

**화면 앱은 그대로 된다.** 규칙을 켠 대조군에서 같은 주소 fetch, `ws://127.0.0.1:8000`, `http://localhost:8000` 요청이 모두 서버에 닿았다. `E111_KIOSK_URL` 을 다른 주소로 주면 그 주소는 자동으로 뺀다.

## 4. 0건 재기 (T-OPS-02)

### Pi 에서 할 일 (아직 안 했다)

**먼저.** 쓸 Pi 를 정하고 팀에 알린다. 공용 단말의 Wi-Fi·시간 설정을 바꾸기 때문이다(`remote-access.md`). 명령은 사람이 보는 터미널에서 친다. 끝나면 되돌린다.

**준비.** 단말마다, SSAFY_202 에 있을 때.

```bash
# 노트북
bash infra/scripts/e111 deploy 1
bash infra/scripts/e111 deploy 2
bash infra/scripts/e111 deploy 3

# 단말마다. tcpdump 는 인터넷이 될 때 깐다. 없으면 도구가 멈추고 알려 준다. 버전을 version-pin.md 에 적는다
sudo apt-get install -y --no-install-recommends tcpdump
dpkg-query -W tcpdump
bash ~/e111/infra/scripts/offline_lockdown.sh apply
bash ~/e111/infra/scripts/offline_lockdown.sh status
sudo reboot
```

**1단계: 지금 할 수 있는 측정.** 무선망은 11/05 처럼 손으로 켠다. 부팅 때 나가는 요청은 못 보지만 저널·타이머·화면 앱은 본다.

```bash
# 진행자 무선망에 다 붙은 뒤 단말마다. SSH 가 끊겨도 돌도록 nohup
sudo nohup bash ~/e111/infra/scripts/offline_capture.sh run 30 > ~/capture.log 2>&1 &
# 화면 앱 첫 요청까지 보려면 프로필을 비우고 다시 켠다
systemctl --user stop e111-kiosk; rm -rf "/run/user/$(id -u)/e111-kiosk"; systemctl --user start e111-kiosk
# T-E2E-01 시나리오를 돌린다. 30분 뒤
cat ~/e111-capture/*/verdict.md
```

**2단계: 정식 측정.** `wifi_profiles.sh`(-62)와 역할 유닛(-63)이 들어온 뒤. 부팅부터 잡는다.

```bash
bash ~/e111/infra/scripts/offline_lockdown.sh apply --profiles   # 다음 부팅부터 SSAFY_202 경유 SSH 가 끊긴다
sudo bash ~/e111/infra/scripts/offline_capture.sh arm 30         # 다음 부팅에 망보다 먼저 시작해 30분 잡고 스스로 지운다
sudo reboot
# 부팅 뒤 T-E2E-01. 30분 뒤 진행자 무선망으로 들어가서
cat ~/e111-capture/*/verdict.md
```

**끝나고 개발로 돌아갈 때.** `bash ~/e111/infra/scripts/offline_lockdown.sh revert`, 그리고 `sudo nmcli con up SSAFY_202`.

**같이 확인할 것.**

```bash
# 시계 (§6)
timedatectl; dpkg-query -W fake-hwclock; cat /sys/class/rtc/rtc0/since_epoch
# 전원을 1분 뽑았다 켠 뒤 시각이 어디로 가는지 다시 본다

# 연결성 검사 설정이 이 단말에 있었는지
/usr/sbin/NetworkManager --print-config | grep -A3 '^\[connectivity'

# netplan 이 만든 프로필에도 autoconnect no 가 재부팅 뒤 남는지 (infra-notes.md 의 netplan-wlan0-pelikan)
nmcli -f NAME,AUTOCONNECT,AUTOCONNECT-PRIORITY con show

# dummy 모듈. bcm2712_defconfig 는 CONFIG_DUMMY=m 이다
modinfo dummy | head -1
```

### 결과 읽기

| 판정 | 종료 코드 | 뜻 |
|---|---|---|
| 통과 | 0 | 외부 흔적이 0 이고 캡처를 믿을 수 있다 |
| 실패 | 1 | 외부 흔적이 있다. 어느 이름·주소·프로세스인지 표에 있다 |
| 판정 불가 | 2 | 0건이어도 믿을 수 없다. 이유가 표에 있다 |

### 0건이 거짓이 되는 길과 막은 법

| 거짓 0건 | 막은 법 |
|---|---|
| 기본 경로가 없으면 외부 시도가 소켓에서 끝난다. 패킷이 없다 | 기본 경로가 없으면 dummy 인터페이스로 잠깐 만든다. 패킷은 거기서 버려진다. 컨테이너에서 dummy 없이 0건, 있으면 NM·timesyncd 조회 40건 |
| tcpdump 가 죽었다 | 처음과 끝에 TEST-NET-1(192.0.2.1)로 확인 신호를 보낸다. 캡처에 둘 다 없으면 판정 불가 |
| tcpdump 가 패킷을 놓쳤다 | 끝 통계의 드롭이 0 이 아니면 판정 불가. 통계가 없어도 판정 불가 |
| 무선망 안 dnsmasq 에 외부 이름을 묻는다 | 포트 53 은 목적지와 상관없이 남기고 이름으로 판정한다 |
| `resolv.conf` 가 비어 lo 로 묻는다 | `-i any` 라 lo 도 잡는다 |
| 부팅 때 나간다 | `arm`: NetworkManager 보다 먼저 시작한다. 컨테이너 저널에서 순서 확인 |
| 시계가 틀려 `--since` 가 어긋난다 | `--since` 를 쓰지 않는다. 부팅 캡처는 `-b`, `run` 은 저널 커서 |

필터는 `bash offline_capture.sh filter` 로 본다.

### 잴 때 주의

- 캡처 중에 `wifi_profiles.sh check` 를 돌리지 않는다. 참여자에서 일부러 `1.1.1.1` 로 나가 본다(-62, 아직 병합 전).
- SSAFY_202 에서 예행하면 내 SSH 도 "외부" 다. `python3 offline_judge.py <폴더> --local-net 192.168.30.0/24` 로 본다. 결과에 정식 판정이 아니라고 찍힌다.
- 잠그기 전 줄이 같은 부팅 저널에 있으면 `arm` 판정이 실패한다. `apply` 뒤 재부팅하고 잰다.
- 판정 도구는 cron 로그의 `e111-logship` 도 의심 줄로 센다. cron 으로 켠 단말이면 `crontab -e` 에서 그 줄을 지운다.

### 화면 앱 외부 참조 찾기 (N-01-R3)

규칙을 비우고 한 번 더 잰다. Chromium 은 같은 스위치가 둘이면 뒤의 값을 쓴다.

```bash
echo 'E111_KIOSK_FLAGS=--host-resolver-rules=' >> ~/.config/e111/kiosk.env
systemctl --user restart e111-kiosk
sudo bash ~/e111/infra/scripts/offline_capture.sh run 5
# 끝나면 kiosk.env 에서 그 줄을 지운다
```

이때는 실패가 정상이다. 아래 이름 말고 다른 이름이나 주소가 보이면 화면 앱의 외부 참조다. 아래 이름은 컨테이너에서 본 Chromium 백그라운드 요청이다: `accounts.google.com`, `update.googleapis.com`, `optimizationguide-pa.googleapis.com`, `redirector.gvt1.com`, `clients2.google.com`. 대조군에서 `cdn.example.com` 과 `8.8.8.8:80` 이 그 옆에 잡혔다.

## 5. 개발망 프로필 (D-73)

**방침.** 지우지 않는다. 우리 SSID 가 아닌 Wi-Fi 프로필은 `autoconnect no` 로 둔다. 우리 STA 프로필은 `autoconnect-priority 100` 으로 맨 위에 둔다. 개발 때 손으로는 붙을 수 있다: `sudo nmcli con up SSAFY_202`. SRS 에서 D-73 은 "열림" 이고 이 안이 추천안이다. 이 문서는 추천안을 방침으로 적는다.

| 항목 | 내용 |
|---|---|
| 언제 | 골든 이미지 직전(`apply --profiles`). 평소 `apply` 는 안 건드린다. 건드리면 재부팅 뒤 팀이 SSH 로 못 들어온다 |
| 우리 프로필 | SSID 가 `common.json` 의 `network.ssid`(없으면 `E111`)와 같거나 이름이 `e111-` 로 시작하는 것 |
| 안 건드리는 것 | 유선 프로필. 운용 중 유선을 꽂지 않는 것은 절차다(ops-guide 2.1, T-NET-12) |
| 되돌리기 | `offline_lockdown.sh revert`. 전 값을 기록해 둔다 |
| 확인 | `status --profiles` 는 설정만 본다. 동작은 T-NET-14 로 잰다: SSAFY_202 가 잡히는 곳에서 진행자 무선망을 끄고 1분 뒤 켠다. 참여자가 다른 망에 붙지 않고 우리 SSID 로 돌아와야 한다. **Pi 필요, 안 했다** |

`os-install.md` 의 "`SSAFY_202` 접속 정보를 지운다" 는 이 방침으로 바꿨다. `wifi_profiles.sh`(-62, 병합 전)도 `autoconnect-priority=100` 이라 값이 같다.

**골든 이미지에 남기면 안 되는 것.** 이 스크립트는 지우지 않는다. 되돌릴 수 없어서 사람이 한다.
로그 운반기 키와 설정: `monitoring/README.md` "운용 이미지를 만들기 전 (전부 빼기)" 블록을 돌린다. `logship.env.off` 도 거기서 지운다.

### `--profiles` 뒤 SSH 가 끊기면

노트북을 진행자 무선망에 붙이고 그 단말에 SSH 로 들어가(진행자 `10.42.0.1`, 참여자는 진행자가 나눠 준 `10.42.0.x`) `bash ~/e111/infra/scripts/offline_lockdown.sh revert` 뒤 `sudo nmcli con up SSAFY_202`.

## 6. 시간 동기를 끄면 시계가 어떻게 되나

한 줄 결론: 제품 동작과 같은 단말 안 구간은 그대로다. 단말 사이를 벽시계로 그냥 뺀 값은 믿을 수 없다.

| 어디 | 영향 | 근거 |
|---|---|---|
| 발언권·수신 판정 | 없음. 벽시계는 메시지의 `sent_at_ms` 값으로만 넣고 비교하지 않는다 | `backend/control/floor.py:17`, `grep sent_at_ms`. SRS A-05 |
| 같은 단말 안 구간 | 없음. `mono_ns` 다 | `backend/contract/eventlog.py:70` |
| -141 `report.py` 의 `net_ntp`·`total_ntp`·`offset` | 믿을 수 없다. NTP 로 맞췄다고 보고 벽시계를 뺀다 | `backend/tools/e2e_demo/report.py:7,160,167,178` |
| -141 `report.py` 의 `net_rtt`·`total_rtt` | 그대로 쓴다. 보낸 쪽 시계 하나로 왕복을 잰다 | 같은 파일 `:161,177` |
| -183 `utt_trace` 의 `total_raw`·`net_raw` | 믿을 수 없다 | -183 `e2e-trace.md` "구간과 시계" (병합 전) |
| -183 `utt_trace` 의 `net`·`total` | 쓴다. 양방향 지연으로 시계 차를 로그에서 추정한다. 오차 상한은 왕복/2 다 | -183 `tools/utt_trace/clock.py` (병합 전) |
| 대시보드 | 단말 시계로 그린다. 시계가 틀리면 위치가 틀리고 7일 넘게 뒤면 Loki 가 거부한다. 운용 이미지에서는 운반기도 꺼지니 되돌린 뒤의 문제다 | `monitoring/README.md`, `monitoring/ec2/loki.yaml:34` |

**달라지는 것과 안 달라지는 것.** 핫스팟에는 어차피 시간 서버가 없다. 그 위에서는 끄기 전이나 뒤나 시계가 똑같이 흘러간다. 달라지는 곳은 개발망이다. `apply` 한 단말은 SSAFY_202 에 붙어도 시계를 맞추지 않는다. 그래서 `net_ntp` 를 믿는 측정은 `apply` 하지 않은 단말에서 한다.

**크기.** 10/30 SSAFY_202 에서 NTP 를 켠 채 ssafy-01 → ssafy-03 을 쟀다(-141). 시계 차는 −9.4 ms, 단말 사이 지연은 12 ms 였다. 이미 지연과 시계 차가 같은 크기다.

**-183 가정.** `clock.py` 는 세션 동안 시계 차가 일정하다고 본다. NTP 를 끄면 도중에 시계가 뛰는 일은 없어져 유리하다. 대신 수정 발진기 차이만큼 벌어진다. 얼마나 벌어지는지 재지 않았다. 재는 법: 같은 세션 로그를 앞 10분·뒤 10분으로 잘라 `python -m tools.utt_trace.report` 의 시계 차를 비교한다. 말한 단말이 양쪽에 다 있어야 한다.

**전원을 끄면.** Pi 5 RTC 는 배터리가 없으면 전원을 끈 동안 시각을 잃는다(의견, 공식 문서 기준이고 우리 단말의 배터리 유무는 확인하지 않았다). 시각이 어디로 돌아가는지 Pi 에서 재야 한다(§4 "같이 확인할 것"). 지금 코드에서 벽시계로 판단하는 곳은 찾지 못했다. 그래서 틀린 시각은 로그 읽기 문제이고 기능 문제가 아니다.

시계 기준을 정하는 D-25 는 "끝-끝은 방법 A 또는 D, 구간별 로그와 RTT/2 는 항상" 추천이다. 이 문서는 그것을 바꾸지 않는다. chrony(방법 C)는 넣지 않았다.

## 7. 확인한 것과 안 한 것

**노트북 컨테이너에서 확인** (진짜 systemd 257·NetworkManager 1.52.1·tcpdump 4.99.5·Chromium 156, Debian trixie x86_64, `--network none`, 무선 장치 없음)

| 확인 | 결과 |
|---|---|
| 끄기 전 캡처 45초 | 실패. `network-test.debian.org` 22회, `*.debian.pool.ntp.org` 18회 |
| 끈 뒤 부팅 캡처 60초 | 통과. DNS 0, 외부 0, 저널 의심 0, 확인 신호 2/2 |
| `apply` 두 번째 | "바뀐 것 없음" |
| 재부팅 뒤 | mask·`ConnectivityCheckEnabled false`·프로필 값 유지 |
| 시작 시도 | `systemctl start systemd-timesyncd`, `apt-daily.service` 거부. `timedatectl set-ntp true` 거부 |
| `revert` | 타이머 active, NTP yes, 프로필 전 값, `logship.env` 복귀 |
| 캡처 순서 | `Started e111-offline-capture` → `Reached network-pre` → `Starting NetworkManager` |

**시험.** `.venv/bin/python -m pytest infra/scripts/tests -q`. 가짜 명령으로 돈다. 노트북에서 3분쯤 걸린다. CI(`.gitlab-ci.yml`)에는 아직 없다.

**확인하지 않았다.** Pi OS arm64 위 전부. 진짜 무선·핫스팟. Wayland 키오스크. `rpi-connect`·`wayvnc` 바이너리(유닛 파일만 넣었다). netplan 프로필 지속. T-E2E-01 전체 경로. 전원 차단 뒤 시계. 시계 차가 벌어지는 속도.
