# E111 infra — 단말 점검·베이스 셋업

```
infra/scripts/
  pi_check.sh         단말 1대 상태 점검(읽기 전용). 단말에서 bash pi_check.sh --pretty
  check_devices.py    PC에서 3대에 ssh → pi_check.sh 실행 → 마크다운 표
  hosts.example.json  접속 정보 양식 → hosts.json 으로 복사해 채움 (hosts.json 은 .gitignore)
  setup_base.sh       베이스 환경 셋업 (apt, mosquitto 설치만·진행자만 켬, persistent journal, venv+lock 해시 설치, 절전·화면·키보드 설정). idempotent. infra-spec 10/20 기준
  install_model.sh    Gemma 4 E2B .litertlm 다운로드 + import. idempotent
infra/
  device-status.md        3대 점검 결과 표 (자동 생성)
  infra-notes.md          결정 사항·발견·미확인 목록·다음 순서 (노션 이관용)
  litertlm-pi5-setup.md   gemma-translator 구조 + LiteRT-LM/Gemma 4 E2B 설치 절차
```

## 점검 실행 (Windows PC, Git Bash)
```bash
bash infra/scripts/e111 check
```

## 단말 셋업 (각 단말에서, 일반 사용자)
```bash
scp infra/scripts/setup_base.sh infra/scripts/install_model.sh ssafy-02@192.168.30.84:~/
ssh ssafy-02@192.168.30.84
bash ~/setup_base.sh            # E111_ROLE=participant 기본. 진행자면 E111_ROLE=moderator. lock은 ~/e111/gemma-translator/requirements.lock.txt
bash ~/install_model.sh         # 인터넷 필요, ~2.5GB
```

## 10/20 추가 (W2 산출물)
```
infra/scripts/power_test.sh + power_monitor.sh   N-07 전원·발열 시험 A~D (WP-100). bash power_test.sh --quick 로 예행
infra/scripts/version_check.sh                   버전 고정표 대조 (WP-104). --dump 로 현재 값 추출
infra/version-pins.txt                      대조용 고정값 (정본 infra/version-pin.md 와 동기화 필요)
infra/device-config.md                      단말 설정 파일 형식·경로 결정 (WP-106, JSON)
infra/jira-drafts.md                        지라 티켓 초안 7개 (팀 컨벤션)
```

## 10/20 추가 — 배포·개발 편의 (멘토 1-2 반영)
```
infra/scripts/e111            팀원 CLI: hosts / check / keys / ssh N / deploy N / logs N / role N moderator|participant / broker-up / power N
infra/scripts/deploy.sh       노트북 → 단말 배포 (tar over ssh, DEPLOYED 표식, 서비스 재시작, version_check·healthz 검증)
infra/scripts/mosquitto/e111.conf   단말·노트북 Docker 공용 브로커 설정
infra/ops-guide.md       운용 가이드 v0.1 (목차 13장 + 1장·11장·13장 초안)
```
처음 한 번: `bash infra/scripts/e111 keys` (비밀번호 1회씩) → 이후 `bash infra/scripts/e111 ssh 2` 등 비밀번호 없이.
PATH 에 넣으려면: `alias e111="bash $PWD/infra/scripts/e111"`

## 10/20 추가 — AI 평가 하네스·CI (멘토 2차 답변 반영)
```
eval/run_mt_eval.py     MT 평가 (텍스트, litert-lm serve API). 보고서 md/json + 추이 표. --dry-run 으로 모델 없이 검증
eval/data/mt_v0.jsonl   임시 20문장 (WP-40 나오면 교체)
eval/prompts/mt_v1.txt  프롬프트 템플릿
eval/reports/           버전별 보고서 (git 에 커밋)
.gitlab-ci.yml          lint / eval-dry / eval-mt-pi(Pi 러너, 수동·스케줄) / portability(debian·ubuntu 컨테이너)
```

## 10/29 추가 — 핫스팟 동시 접속 실측 (-17, WP-08, T-NET-11)
```
infra/scripts/hotspot_test.sh   진행자 Pi:  sudo bash hotspot_test.sh run 30   (권장: PSK 프롬프트 → start → monitor 30분 → stop 을 SSH 와 떼어 실행)
                                 참여 기기:  bash hotspot_test.sh client <이름>   (mosquitto-clients, 연결 1개 유지 + QoS 1). 휴대폰은 접속만
                                 결과 ~/e111-hotspot/<일시>/stations.csv + summary.md + run.log → infra/hotspot-test-results.md, risk-register R-07 갱신
```
절차 (진행자 Pi 가 SSAFY_202 에 wlan0 하나로 붙어 있고, 핫스팟이 같은 wlan0 을 AP 로 바꾸므로 **start 순간 SSAFY_202 경유 SSH 가 끊긴다**):
1. 준비: iw 는 `/usr/sbin/iw` 에 있다(세 대 모두, os-install.md:148). 일반 사용자 PATH 에 /usr/sbin 이 없어 `command -v iw` 가 비어 보일 뿐이고 스크립트가 PATH 를 보탠다. `ls -l /usr/sbin/iw` 가 없을 때만 `sudo apt install iw`. mosquitto 서비스가 꺼져 있는데 1883 을 손으로 띄운 mosquitto 가 잡고 있으면 start 가 멈추고 알려 준다 → 그 프로세스를 먼저 내린다.
2. `sudo bash infra/scripts/hotspot_test.sh run 30` → PSK 를 프롬프트에 입력(명령줄·history 에 안 남음). 스크립트가 setsid 로 떨어져 나가고 SSH 는 끊긴다. 30분 뒤 스스로 stop 해서 SSAFY_202 로 돌아온다.
3. 진행을 보려면 노트북을 E111-TEST 에 붙여 `ssh ssafy-01@10.42.0.1` → `tail -f ~/e111-hotspot/<일시>/run.log`. 중간에 끝내려면 같은 길로 `sudo kill <pid>` (run 이 찍어 준 pid, trap 이 stop 을 실행).
4. 참여 Pi·노트북에서 `bash hotspot_test.sh client <이름>`, 휴대폰은 SSID 접속만. 끊김 교차 확인은 `e111 mqtt-tail` 을 같이 띄운다.
5. 끝나면 summary.md 의 숫자를 옮긴다. broker_clients 는 `$SYS` 값이라 10초마다 갱신되고 모니터의 mosquitto_sub 자신이 +1 로 잡힐 수 있다. 끊김 횟수는 "직전 샘플에 있던 MAC 이 사라진 횟수"다(STA 수가 같아도 잡힘).
start / monitor / stop 을 따로 칠 수도 있다(tmux 가 Pi 에 없으므로 start 뒤에는 3번처럼 10.42.0.1 로 다시 들어와야 한다). 환경변수: HOTSPOT_SSID·HOTSPOT_BAND(bg|a)·HOTSPOT_CHANNEL·HOTSPOT_IFACE·HOTSPOT_INTERVAL(샘플 간격 초, 기본 10).

## 10/29 추가 — STT 모델·ASR 평가 세트 (권준선 전달자료 반영)
```
infra/scripts/install_stt_models.sh   SenseVoice int8·tokens·Silero VAD 다운로드+SHA256 검증 (--check 는 검증만). 저장 ~/e111/models/stt
eval/asr/                             한·영 50문장 녹음(spkA)+무음·잡음 5개, evaluate.py(엔진 asr_twopass, -94 뒤 ai/)·metrics.py·test_metrics.py
```

## 10/30 추가 — systemd 유닛·부팅 순서·키오스크 (-64, WP-111/114)
```
infra/systemd/e111-backend.service   사용자 유닛: backend/main.py --gpio, Restart=on-failure 6초(will_delay 5초보다 길게), ExecStopPost 로 LED 끔
infra/systemd/e111-kiosk.service     사용자 유닛: kiosk.sh → Chromium --kiosk (wayland). Restart=always. ~/.config/e111/kiosk.off 로 끔
infra/scripts/kiosk.sh               wayland 소켓·/healthz 대기 → chromium. URL 은 common.json backend.port 또는 kiosk.env E111_KIOSK_URL
infra/kiosk/waiting.html             백엔드가 아직 없을 때 대기 화면(480x320). healthz 응답 오면 화면 앱으로
infra/scripts/install_units.sh       설치·--status·--remove·--no-kiosk (sudo 없음). 노트북: e111 units N [...] / e111 deploy N --units
infra/systemd/README.md              부팅 순서 그림, AC 검증 절차, 10/30 1호기 실측
```

## 11/03 추가 — 핫스팟 오프라인 3대 무인 실행 (-155)
```
infra/scripts/hotspot_offline.sh   진행자:  sudo bash ~/e111/infra/scripts/hotspot_offline.sh host [--at 12:10] [--for 30] [-- 시나리오 명령 …]
                                    참여자:  sudo bash ~/e111/infra/scripts/hotspot_offline.sh join [--at 12:10] [--for 30] [-- 시나리오 명령 …]
                                    -215 부터 --at 은 고를 수 있다. 시각표 대신 상태 확인으로 넘어간다(아래 11/11 절)
backend/tools/mqtt_rtt.py          MQTT 왕복(단말 → 브로커 → 같은 단말, QoS 0·1). backend/ 에서 python -m tools.mqtt_rtt --host <브로커>
```
노트북은 E111-TEST 에 붙을 수 없어서, 세 Pi 가 같은 시각표대로 스스로 핫스팟으로 옮겨 가 시험하고 SSAFY_202 로 돌아온다.
- 사람은 시작 전에 Pi 마다 위 명령 하나만 친다. 시작 전 확인(시계·NTP, 돌아올 연결, 프로필)과 PSK 두 번 입력이 끝나면 본 실행이 SSH 와 떨어져 돈다.
- 진행자는 `hotspot_test.sh` 의 start·monitor·stop 을 시간표대로 부른다. `run` 은 바로 시작하고, 시나리오를 못 돌리고, SSAFY_202 를 직접 켜지 않아서 쓰지 않는다.
- 참여자는 `hotspot_test.sh client` 를 쓰지 않는다. client 는 이미 E111-TEST 에 붙어 있다고 보고, 끝나는 시각도 복귀도 없다.
- 복귀는 두 겹이다. 본 실행이 SSAFY_202 프로필(시작할 때 wlan0 에 켜져 있던 uuid)을 직접 켜고 게이트웨이 ping 으로 확인한다. 별도로 systemd 타이머(T+F+10분)가 아직 SSAFY_202 가 아니면 본 실행을 끝내고 다시 켠다. 그래도 안 되면 무선을 껐다 켜고, 마지막에 재부팅한다(`--no-reboot` 로 끔).
- PSK 는 프롬프트로만 받는다. NM 프로필은 `psk-flags 2`(저장 안 함)이고, 켤 때 `passwd-file <(printf …)` 로 넘긴다. `hotspot_test.sh start` 도 같은 방식으로 바꿨다.
- 로그는 `~/e111-hotspot/<일시>-<역할>/` 에 남는다. `summary.md` 에 기준값(SSAFY_202)과 핫스팟의 ping·MQTT 왕복이 나란히 찍힌다.

## 11/06 추가 — 무선망 프로필 (-62, WP-107)
```
infra/scripts/wifi_profiles.sh      sudo bash wifi_profiles.sh [plan] | apply | check | remove [--yes]
infra/scripts/secrets.env.example   /etc/e111/secrets.env 양식 (빈 값)
infra/scripts/tests/                가짜 nmcli 시험. .venv/bin/python -m pytest infra/scripts/tests -q
```
모든 단말에 `e111-ap`(autoconnect no)·`e111-sta`(autoconnect yes)와 NAT 를 끄는 NM 설정을 둔다. 스크립트는 프로필을 켜지 않는다. 켜는 일은 -63 몫이다.

- 값: SSID·대역·채널·게이트웨이는 `/etc/e111/common.json` 의 `network.*`, PSK 는 `/etc/e111/secrets.env` 에서만 읽는다. 없으면 멈춘다. 채널은 비DFS 만 받는다(2.4GHz 1~13, 5GHz 36~48·149~161).
- 멱등: 내용과 모드가 같으면 파일도 NM 도 건드리지 않는다. NM 은 첫 `apply` 때만 다시 시작한다. `firewall-backend` 는 `nmcli general reload` 로 안 바뀐다.
- 실패: NM 이 프로필을 안 읽거나 NM 재시작이 실패하면, 이번에 쓴 파일을 쓰기 전 내용으로 되돌리고 멈춘다. 처음 쓴 파일이면 지운다.
- 되돌리기: `remove` 는 지울 프로필·파일만 보이고 멈춘다. `remove --yes` 가 지운다. 프로필 둘과 NAT 설정만 지운다. NM 공유 모드의 NAT 가 기본값으로 돌아온다. `common.json`·`secrets.env`·`SSAFY_202` 는 그대로 둔다.
- 시험 전용 환경변수 `E111_WIFI_ROOT`·`E111_WIFI_FAKE_BIN` 은 단말에서 주지 않는다. `E111_WIFI_ROOT` 만 주면 NM·systemd 를 바꾸는 명령을 부르지 않고 로그만 남긴다.
- 개발 단말 주의: `e111-sta` 는 자동 접속 우선순위가 100 이다. `SSAFY_202` 에서 떨어졌을 때 E111 이 떠 있으면 E111 로 붙는다.

`hotspot_test.sh start`(11/05 실기기에서 동작)와 다른 점:

| | `hotspot_test.sh start` | `wifi_profiles.sh` |
|---|---|---|
| NAT·IP 포워딩 | NM 기본값: 켜짐 | `firewall-backend=none`: 꺼짐 (F-14-R7). DHCP 는 그대로 |
| 보안 | `key-mgmt` 만 지정 | `proto=rsn`, `pairwise`·`group=ccmp` 도 지정 (F-14-R3 WPA2 이상) |
| 프로필 쓰는 법 | `nmcli con add` | keyfile 을 쓰고 `nmcli connection load` |
| PSK | 프롬프트로 받음 | `secrets.env` 에서 읽어 프로필 파일(0600 root)에 넣음. 명령 인자에 안 나옴. STA 가 사람 없이 붙으려면 NM 이 값을 가져야 한다 |
| 참여자 프로필 | 없음 | `e111-sta`: 자동 접속, 기본 경로·DNS 안 받음, 대역·채널 안 잠금 |
| SSID·채널 | 환경변수, 기본 `E111-TEST`·6 | `common.json`. 기본값 없음 |
| 켜기·브로커 | 핫스팟과 mosquitto 를 켠다 | 켜지 않는다 (-63) |

실기기에서는 아직 돌리지 않았다. 11/05 와 다른 값 가운데 AP 가 뜨는 데 영향을 줄 수 있는 것은 `proto`·`pairwise`·`group` 세 줄이다. AP 가 안 뜨면 이 세 줄부터 빼고 시험한다.

단말에서 확인 (진행자 1 + 참여자 1, `SSAFY_202` 에 붙은 상태에서 시작):
```bash
# 1. 두 대 모두. 노트북에서 scp infra/scripts/wifi_profiles.sh ssafy-0N@<주소>:~/ 한 뒤 단말에서
sudo install -d -m 755 /etc/e111
[ -e /etc/e111/common.json ] || printf '%s\n' '{"schema":1,"network":{"ssid":"E111","band":"bg","channel":6,"gateway":"10.42.0.1","prefix":24}}' | sudo tee /etc/e111/common.json >/dev/null
sudo install -m 600 -o root -g root /dev/null /etc/e111/secrets.env
read -rsp 'PSK: ' p; printf 'E111_WIFI_PSK=%s\n' "$p" | sudo tee /etc/e111/secrets.env >/dev/null; unset p; echo   # 두 대 같은 값. 화면·history 에 안 남는다

# 2. 두 대 모두. 두 번째 apply 는 "바뀐 것 없음", diff 는 "같다" 여야 한다
sudo bash ~/wifi_profiles.sh plan
sudo bash ~/wifi_profiles.sh apply
S=/etc/NetworkManager/system-connections; N=/etc/NetworkManager/conf.d/e111-no-nat.conf
sudo stat -c '%n %a %Y' $S/e111-ap.nmconnection $S/e111-sta.nmconnection $N >/tmp/e111-1.txt
sudo bash ~/wifi_profiles.sh apply
sudo stat -c '%n %a %Y' $S/e111-ap.nmconnection $S/e111-sta.nmconnection $N | diff /tmp/e111-1.txt - && echo 같다
sudo bash ~/wifi_profiles.sh check
nmcli -f NAME,AUTOCONNECT,FILENAME connection show

# 3. 진행자. 망을 바꾸면 SSH 가 끊기므로 스스로 시험하고 돌아온다. 보증 타이머는 본 실행이 죽어도 6분 뒤 SSAFY_202 로 돌린다
sudo systemctl start mosquitto
sudo systemd-run --collect --unit=e111-wifi-back --on-active=6min nmcli connection up SSAFY_202
sudo systemd-run --collect --unit=e111-wifi-ap --setenv=H="$HOME" bash -c '
  nmcli --wait 30 connection up e111-ap
  sleep 180
  bash "$H/wifi_profiles.sh" check >"$H/e111-wifi-ap.txt" 2>&1
  /usr/sbin/iw dev wlan0 station dump | grep -E "^Station|signal:" >>"$H/e111-wifi-ap.txt"
  nmcli --wait 30 connection up SSAFY_202'

# 4. 참여자. 3번 직후 30초 안에. 진행자가 접속 목록을 보는 T+3분 뒤까지 머문다
sudo systemd-run --collect --unit=e111-wifi-back --on-active=5min nmcli connection up SSAFY_202
sudo systemd-run --collect --unit=e111-wifi-sta --setenv=H="$HOME" bash -c '
  sleep 30
  for i in 1 2 3; do nmcli --wait 40 connection up e111-sta && break; sleep 10; done
  sleep 20
  bash "$H/wifi_profiles.sh" check >"$H/e111-wifi-sta.txt" 2>&1
  nmcli -g IP4.ADDRESS device show wlan0 >>"$H/e111-wifi-sta.txt"
  sleep 120
  nmcli --wait 30 connection up SSAFY_202'

# 5. 몇 분 뒤 SSH 로 다시 들어와 두 대 모두. 파일 끝이 "실패 0" 이어야 한다. 진행자 파일에는 Station 줄이 있어야 한다
cat ~/e111-wifi-ap.txt ~/e111-wifi-sta.txt 2>/dev/null
sudo systemctl stop e111-wifi-back.timer
sudo systemctl stop mosquitto   # 진행자. 3번에서 켰을 때만
```

## 11/06 추가 — 타 OS 이식성 (-67, N-08)
```
infra/portability.md                 OS 별 됨/안 됨/미확인 표, 차이점, 되돌리기, Pi 에서 확인할 명령
infra/scripts/setup_base.sh --check  OS 판정과 apt 후보만 출력(쓰기·sudo 없음). 종료 코드 0 기준 OS / 2 경고하고 진행 / 1 설치 안 함
infra/scripts/portability_test.sh    setup_base.sh 를 Debian trixie·bookworm·Ubuntu 24.04 컨테이너에서 실제로 돌린다(노트북, x86_64). 표의 원본
infra/scripts/tests/test_setup_base_os.py  OS 판정 시험. 가짜 명령만 PATH 에 둔다: .venv/bin/python -m pytest infra/scripts/tests -q
```

## 11/11 추가 — 자체망 실시간 전환, sudo 비밀번호 없이 시작 (-215)
```
infra/scripts/selfnet.sh                    sudo /usr/local/lib/e111-selfnet/selfnet.sh on [--for 분] | … off   (설치 뒤, 비밀번호 없음)
infra/scripts/install_selfnet_sudo.sh       bash … plan | sudo bash … install | sudo bash … remove | bash … status
infra/scripts/tests/test_hotspot_offline.py 진행자·참여자가 가짜 무선(fake_air.py)을 같이 쓰는 시험: 바로 붙음, SSID 늦게 보임, 끝 끊김 10초 안
infra/scripts/tests/test_install_selfnet_sudo.py  drop-in 이 root 소유 복사본의 on·off 만 여는지, 사용자 홈·링크·그룹 쓰기 자리를 거절하는지
```
11/10 1회차는 시작까지 11분 48초, 끝 끊김 2분 13초였다. 고정 T+1·T+4 대기, 「T 가 3분 넘게 뒤」 규칙, 단말마다 sudo 비밀번호, 백엔드를 망보다 먼저 되돌린 순서 때문이다.
- `on` 은 바로 시작한다. `--at` 을 주면 그 시각까지 기다렸다 시작한다. 단계는 상태 확인으로 넘어간다.
  - 진행자: 핫스팟 켬 → AP activated · `10.42.0.1:1883` 에 TCP 로 붙어짐 → 백엔드 브로커 전환(재시작)
  - 참여자: E111-TEST 가 보일 때까지 스캔(시작 뒤 5분까지, 기다리는 동안 SSAFY_202) → 붙음 → `ping 10.42.0.1` · 1883 → 백엔드 브로커 전환
  - `--for F` 는 망이 선 뒤부터 센다. 참여자를 진행자보다 먼저 띄워도 끝이 맞는다.
- 끝(F분, `off`, 신호, 참여자는 E111-TEST 가 30초 넘게 사라짐도): 참여자는 SSAFY_202 에 붙고 게이트웨이 ping 을 확인한 뒤 백엔드를 되돌린다. 진행자는 붙은 참여자가 0대가 되거나 2분이 지나면 핫스팟을 끄고, SSAFY_202 를 확인한 뒤 백엔드를 되돌린다. 참여자 = `iw station dump` 의 기기 중 DHCP 이름이 `ssafy-*` 이거나 이름을 모르는 것. 관제 노트북·휴대폰은 기다리지 않는다.
- 각 단계 시각은 run.log·summary.md 에 「<무엇> HH:MM:SS」 줄로 남는다(핫스팟 켬, AP·브로커 확인, E111-TEST 보임·붙음, ping·1883 확인, 시나리오 시작, 끝냄, 참여자 0대, 핫스팟 끔, SSAFY_202 복귀 확인, 시나리오 끝냄).
- `off` 는 신호를 보내지 않고 로그 폴더에 `stop` 을 만든다. 본 실행이 1초마다 본다. bash 5.2 는 `$(...)` 를 펼치는 도중 온 신호의 trap 을 잃는다(!129. 노트북 bash 5.2.21 에서 신호 2,301번 중 6번).
- 복귀 보증 타이머는 그대로다. 시각만 시작 기준(시작+F+10분)으로 다시 셌다. 백엔드 복원 타이머는 그 2분 뒤.
- 로그는 root 소유 `/var/log/e111-hotspot/<일시>-<역할>/` 에 쓴다. 끝나면 사용자 권한으로 `~/e111-hotspot/` 에 복사한다. 진행 중에는 `bash selfnet.sh status` 가 그 자리를 알려 준다.
- sudo 비밀번호 없이: `sudo bash ~/e111/infra/scripts/install_selfnet_sudo.sh install` (비밀번호 한 번, 사람이 보는 창에서). `selfnet.sh`·`hotspot_offline.sh`·`hotspot_test.sh` 를 root 소유 `/usr/local/lib/e111-selfnet` 에 복사하고, `/etc/sudoers.d/e111-selfnet`(0440, `visudo -cf` 검사)에 그 복사본의 `on`·`on <인자>`·`off` 만 NOPASSWD 로 연다. 되돌리기: `sudo bash … remove`.
  - 사용자 홈의 스크립트를 NOPASSWD 로 열지 않는다. 그 사용자 권한으로 도는 아무 프로그램이나 파일을 고쳐 root 로 돌릴 수 있다(권한 상승). 설치 자리와 위 폴더가 root 소유가 아니거나, 그룹·남이 쓸 수 있거나, 링크거나, 사용자 홈 안이면 설치하지 않는다.
  - 같은 까닭으로 root 로 도는 본 실행은 사용자 경로에 쓰지 않는다(로그 자리를 옮긴 이유). 예전에는 `~/e111-hotspot` 을 `/etc` 로 가는 링크로 바꿔 두면 root 의 `chown` 이 `/etc` 를 사용자 것으로 바꿨다.
  - 배포(`e111 deploy`) 뒤에는 설치를 다시 한다. 설치본은 저장소 판을 따라오지 않는다. `selfnet.sh plan`·`status` 가 다르면 알린다.
  - 앞에 `bash` 를 붙이면(`sudo bash /usr/local/…/selfnet.sh`) 규칙과 맞지 않아 비밀번호를 묻는다. PSK 는 지금처럼 사람이 두 번 친다.

## 11/10 추가 — 자체망 전환 (-63)
```
infra/scripts/selfnet.sh             bash selfnet.sh plan | sudo bash selfnet.sh on [--at HH:MM] [--for 분] | sudo bash selfnet.sh off | bash selfnet.sh status | restore
infra/scripts/tests/test_selfnet.py  가짜 nmcli·systemctl·hotspot_offline.sh 시험. .venv/bin/python -m pytest infra/scripts/tests/test_selfnet.py -q
```
개발하는 동안은 SSAFY_202 에 두고, 시험 직전에 자체망으로 옮겼다가 끝나면 돌아온다.
- 망 전환·복귀 보증 타이머·PSK 는 `hotspot_offline.sh`(-155)가 한다. selfnet.sh 는 역할(device.json)로 `host`·`join` 을 고른다(-215 부터 시각을 안 주면 바로 시작, 위 11/11 절). 같은 폴더에 -155 판 `hotspot_offline.sh`·`hotspot_test.sh` 가 있어야 한다.
- 시나리오로 백엔드 브로커를 바꾼다: 망을 확인한 뒤(-215, 예전 T+4) `~/.config/e111/backend.env` 의 `--host` 를 10.42.0.1 로 바꾸고 백엔드를 다시 띄운다. 끝(F분 또는 `off`, 참여자는 SSAFY_202 확인 뒤)에 원래 파일로 되돌린다. `/etc/e111/common.json` 은 건드리지 않는다(명령 인자가 먼저라 `--host` 가 있는 단말에서는 소용없다).
- 끝내기: 망이 선 뒤 F분에 SSAFY_202 로 돌아온다. 일찍 끝내려면 `sudo … selfnet.sh off`(참여자 먼저). 도는 실행이 있으면 `on` 은 멈춘다.
- 시나리오가 SIGKILL 로 죽어 백업이 남아도 되돌린다: 시나리오가 시작할 때 사용자 유닛 `e111-selfnet-restore.service` 를 두고, 복귀 보증 2분 뒤 타이머와 다음 부팅(백엔드보다 먼저)에서 `restore --auto` 를 부른다. 전환 뒤 누가 backend.env 를 고쳤으면(sha256 다름) 덮지 않고 알린다. 손으로는 `bash selfnet.sh restore`.
- 시험 중에는 화면에서 역할·언어를 바꾸지 않는다. 시작·끝날 때 백엔드 재시작이 저장된 role·lang 을 적용해, 망과 백엔드 역할이 어긋난다.

## 11/06 추가 — 외부 접속 차단 (-65, WP-129, T-OPS-02)
```
infra/scripts/offline_lockdown.sh     시간 동기·apt 타이머·업데이트 알림·Pi Connect·VNC·연결성 검사·로그 운반기를 끈다. plan(기본)·apply·status·revert, --profiles 는 D-73. idempotent
infra/scripts/offline_capture.sh      tcpdump·ss·journalctl 로 외부 접속 시도를 잡는다. run N(지금부터) · arm N(다음 부팅, 망보다 먼저) · filter
infra/scripts/offline_judge.py        캡처 폴더 판정: 0 통과 · 1 실패 · 2 판정 불가(캡처를 믿을 수 없음). 표준 라이브러리만
infra/scripts/kiosk.sh                Chromium 이 화면 앱 주소 밖의 이름을 풀지 않게 했다(--host-resolver-rules)
infra/scripts/tests/                  가짜 명령(fake_system.py)으로 도는 시험. .venv/bin/python -m pytest infra/scripts/tests -q
infra/offline-lockdown.md             왜 끄는가, Chromium 실측, Pi 에서 재는 절차, D-73 방침, 시계 영향
```

## 11/09 추가 — 화면 터치를 꽂힌 HDMI 포트에 맞춤 (-69)
```
infra/scripts/touch_map.sh   labwc ~/.config/labwc/rc.xml 의 <touch … mapToOutput="HDMI-A-N"/> 를 connected 인 HDMI 포트로 바꾸고 labwc 에 SIGHUP. sudo 없음
                             kiosk.sh 가 wayland 소켓을 찾은 뒤 한 번 부른다(실패해도 키오스크는 뜬다). 손으로: e111 touch N|all [--check]
infra/scripts/tests/         가짜 /sys/class/drm·rc.xml 시험: .venv/bin/python -m pytest infra/scripts -q
```
- mapToOutput 이 화면이 꽂힌 포트와 다르면 터치가 안 먹는다(11/09 4대 중 2대). HDMI 하나만 connected 일 때만 바꾼다. 둘 다·없음·`<touch` 줄 없음이면 그대로 두고 한 줄 남긴다(줄을 새로 만들지 않는다). 처음 바꿀 때 `rc.xml.bak-touch` 백업.
- 되돌리기: `cp ~/.config/labwc/rc.xml.bak-touch ~/.config/labwc/rc.xml && labwc --reconfigure`(labwc 세션 안 터미널) 또는 재부팅.
- 켜진 뒤 케이블을 바꿔 꽂는 경우(핫플러그)는 자동으로 안 본다 → `e111 touch N`. 자동으로 하려면 root 가 필요하다(제안: udev 규칙 `SUBSYSTEM=="drm", ACTION=="change"` 에서 그 사용자의 `systemctl --user` 유닛으로 touch_map.sh 를 부름). 이번에는 만들지 않았다.
