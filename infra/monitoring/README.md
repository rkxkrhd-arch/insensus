# infra/monitoring: 개발용 로그 모니터링 (Pi → EC2 Loki·Grafana)

개발·시험 때 단말 여러 대의 상태(온도·CPU·throttled)와 백엔드 로그를 EC2 Grafana 한 화면에서 본다.
**개발·시험 때만 켠다. 운용 이미지에는 깔지 않는다.** 제품은 오프라인이 요구사항이라서다. (S15P31E111-115)

지금까지는 단말마다 SSH로 붙어 `e111 logs N`으로 봤다. 이 폴더는 그것을 바꾸지 않고 옆에 더한다. `infra/scripts/`는 고치지 않았다.

```
단말 ssafy-NN (1분마다, 사용자 타이머 또는 cron)    EC2 (docker compose)
  journald: e111-*, mosquitto ─┐
  상태: /proc, vcgencmd, ip·iw ┴─▶ ~/e111-logship/out/<단말>-<날짜>.jsonl
                                      │ rsync --append-verify (EC2 에 닿을 때만. 끊기면 다음 분에)
                                      ▼
                                   /srv/e111-logs/<단말>/<단말>-<날짜>.jsonl
                                      │ Alloy 가 따라 읽는다
                                      ▼
                                   Loki (14일) ─▶ Grafana 127.0.0.1:3000/grafana/ ◀─ 노트북 ssh -L
                                                    ▲
                                                    └─ nginx https://k15e111.p.ssafy.io/grafana/ ◀─ 팀원 웹 브라우저 (-123)
```

| 파일 | 하는 일 |
|---|---|
| `pi/e111-logship` | 모으기(journald + 상태 한 줄 → 파일) · 올리기(rsync) · 정리. python3 표준 라이브러리만 쓴다 |
| `pi/e111-logship.service`, `.timer` | 사용자 유닛. 켜진 뒤 20·40·60초에 한 번씩, 그다음 1분마다. 설정 파일이 없으면 시작하지 않는다 |
| `pi/logship.env.example` | 단말 설정 `~/.config/e111/logship.env` 의 빈 예시 |
| `ec2/compose.yaml` | grafana 13.2.5 · loki 3.7.9 · alloy v1.20.1 (태그 고정) |
| `ec2/loki.yaml` · `ec2/alloy.alloy` | 파일 저장·14일 보존 / jsonl 을 읽어 Loki 로 (단말 이름이 `host` 라벨) |
| `ec2/grafana/` | 데이터 소스와 대시보드 `E111 단말 (개발용)` 자동 등록 |
| `ec2/nginx/e111-grafana.conf` | 공개 주소. EC2 nginx 가 `/grafana/` 는 Grafana 로, 그 밖의 주소는 화면 앱 미리보기로 넘긴다 (아래 "공개 주소", `infra/preview/README.md`) |
| `ec2.env.example` | 노트북 설정 `~/.config/e111/ec2.env` 의 빈 예시 |

## 설정 파일과 비밀

- 노트북: `~/.config/e111/ec2.env`. 단말: `~/.config/e111/logship.env`. 둘 다 저장소 밖에 두고 권한을 600으로 한다.
- 변수 이름은 같다: `EC2_HOST` `EC2_USER` `EC2_KEY`(키 파일 경로) `EC2_SSH_PORT` `EC2_LOG_DIR`(기본 `/srv/e111-logs`). 노트북에는 `GRAFANA_PORT`(기본 3000)와 `GRAFANA_ROOT_URL`(공개 주소)도 있다. `GRAFANA_ROOT_URL` 은 EC2 의 `~/e111-monitoring/.env` 에도 둔다 (아래 "공개 주소").
- 단말의 `EC2_LOG_DIR` 은 `.` 이다. 단말 키는 rrsync 로 `/srv/e111-logs` 에만 쓰게 묶이고, rrsync 는 그 폴더를 기준으로 경로를 읽는다 (아래 "단말마다").
- 단말 쪽 선택 값: `LOGSHIP_KEEP_DAYS`(다 올라간 파일을 남기는 날 수, 기본 7), `E111_NAME`(기본 hostname).
- 저장소에는 빈 예시(`*.example`)만 둔다. 키·비밀번호·EC2 접속 정보(IP·사용자)는 넣지 않는다. `infra/monitoring/.gitignore` 가 `*.env` 를 막는다.
  공개 도메인 `k15e111.p.ssafy.io` 는 nginx 설정과 이 README 에 들어간다 (-123).
- **비밀번호는 어떤 파일에도 넣지 않는다.** EC2 는 키로만 접속한다. Grafana 관리자 비밀번호는 아래 "EC2 처음 한 번"의 4번처럼 첫 로그인 때 화면에서 바꾼다.
  비밀번호 규칙이 켜져 있다 (`GF_AUTH_BASIC_PASSWORD_POLICY`): 12자 이상, 대문자·소문자·숫자·기호를 하나씩. 정하거나 바꿀 때만 검사한다.

## 켜는 법

### EC2 처음 한 번

1. 로그 폴더를 만든다. 단말이 `EC2_USER` 로 rsync 하므로 그 사용자가 쓸 수 있어야 한다.
   ```bash
   sudo mkdir -p /srv/e111-logs && sudo chown "$USER" /srv/e111-logs
   ```
2. 노트북에서 `infra/monitoring/ec2/` 를 EC2 로 복사한다.
   ```bash
   set -a; . ~/.config/e111/ec2.env; set +a
   scp -P "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" -r infra/monitoring/ec2 "$EC2_USER@$EC2_HOST:~/e111-monitoring"
   ```
3. EC2 에서 띄운다. EC2 의 docker 는 sudo 가 필요하다 (`ubuntu` 가 docker 그룹에 없다).
   `EC2_LOG_DIR`·`GRAFANA_PORT` 를 바꿨다면 `sudo GRAFANA_PORT=3001 docker compose up -d` 처럼 sudo 뒤에 준다. sudo 는 환경 변수를 넘기지 않는다.
   ```bash
   cd ~/e111-monitoring && sudo docker compose up -d
   ```
   Loki 확인: Loki 이미지에는 wget·curl 이 없다. curl 컨테이너를 같은 네트워크에 붙여 본다.
   단말이 올리기 시작하면 `"data":["host","job",…]` 가 나온다. 아직 아무것도 없으면 `{"status":"success"}` 만 나온다.
   ```bash
   sudo docker run --rm --network e111-logs_default curlimages/curl:8.11.1 -s http://loki:3100/loki/api/v1/labels
   ```
4. 노트북에서 터널을 열고 http://127.0.0.1:3000/grafana/ 에 들어간다 (-123 부터 `/grafana/` 하위 경로. `/` 로 들어가도 넘겨 준다). 처음에는 `admin` / `admin` 이다.
   Grafana 가 곧바로 새 비밀번호를 묻는다. **건너뛰지 말고 바꾼다.** 바꾼 비밀번호는 파일에 적지 않는다.
   ```bash
   ssh -p "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" -N -L "${GRAFANA_PORT:-3000}:127.0.0.1:${GRAFANA_PORT:-3000}" "$EC2_USER@$EC2_HOST"
   ```
   Grafana 컨테이너는 EC2 의 127.0.0.1 에만 열려 있다. Loki·Alloy 는 밖에 열지 않는다. 밖에서는 nginx 가 `/grafana/` 만 넘긴다 (아래 "공개 주소").

### 단말마다 (사람이 보는 터미널에서)

`e111 deploy N` 이 `infra/` 를 `~/e111/infra/` 로 보내므로 파일은 이미 단말에 있다.

```bash
# 1. EC2 에 올릴 키. 비밀번호 없는 키를 단말에만 둔다
ssh-keygen -t ed25519 -N "" -f ~/.ssh/e111_logship -C "e111-logship@$(hostname)"
cat ~/.ssh/e111_logship.pub        # 이 한 줄을 EC2 에 쓰기 전용으로 등록한다 (바로 아래)
```

EC2 에서 그 한 줄을 쓰기 전용으로 등록한다. 먼저 `authorized_keys` 를 백업한다.
이 키로는 셸 명령이 막히고(`rrsync error: SSH_ORIGINAL_COMMAND does not run rsync`) `/srv/e111-logs` 에 쓰기만 된다.

```bash
cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.bak.$(date +%Y%m%d-%H%M)
echo 'restrict,command="/usr/bin/rrsync -wo /srv/e111-logs" <단말 공개키 한 줄>' >> ~/.ssh/authorized_keys
```

다시 단말에서:

```bash
# 2. 설정 파일. 이 파일이 있는 동안만 동작한다
mkdir -p ~/.config/e111
cp ~/e111/infra/monitoring/pi/logship.env.example ~/.config/e111/logship.env
chmod 600 ~/.config/e111/logship.env
nano ~/.config/e111/logship.env    # EC2_HOST·EC2_USER·EC2_KEY=~/.ssh/e111_logship·EC2_LOG_DIR=. …

# 3. 손으로 한 번 돌려 본다. "N줄 남김" 이 나오고 EC2 의 /srv/e111-logs/<단말>/ 에 같은 파일이 생기면 된다
python3 ~/e111/infra/monitoring/pi/e111-logship
```

4번은 둘 중 하나만 켠다. **sudo 를 칠 수 있으면 systemd 타이머, 아니면 사용자 crontab. 둘을 같이 켜지 않는다.**

```bash
# 4a. 1분마다 돌게 한다: systemd 타이머 (sudo 필요)
mkdir -p ~/.config/systemd/user
cp ~/e111/infra/monitoring/pi/e111-logship.service ~/e111/infra/monitoring/pi/e111-logship.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now e111-logship.timer
sudo loginctl enable-linger "$USER"   # 부팅 때도 돌게 한다 (사용자 타이머라서 필요). 단말마다 한 번, 비밀번호는 사람이 친다

# 확인
systemctl --user list-timers e111-logship.timer
journalctl --user -u e111-logship -n 20
```

유닛 파일은 복사본이라 저장소에서 바뀌어도(-183 타이머 등) 저절로 따라가지 않는다. 위 `cp`·`daemon-reload` 를 다시 하고 `systemctl --user restart e111-logship.timer` 한다.

```bash
# 4b. 1분마다 돌게 한다: sudo 없이 사용자 crontab
crontab -e    # 편집기가 열리면 아래 한 줄을 붙이고 저장한다
```

```
* * * * * flock -n "$HOME/e111-logship/.lock" /usr/bin/python3 "$HOME/e111/infra/monitoring/pi/e111-logship" >/dev/null 2>&1  # e111-logship (-115)
```

```bash
# 확인: 줄이 있고, ~/e111-logship/out/ 파일 시각이 1분마다 바뀌면 된다
crontab -l | grep e111-logship
ls -l ~/e111-logship/out/
```

- `flock -n`: cron 은 앞 실행이 안 끝나도 다음 것을 띄운다. 겹치면 같은 줄이 두 번 붙을 수 있어서 잠금으로 막는다. systemd 타이머는 겹치지 않는다.
- crontab 은 로그인 없이 부팅 뒤에도 돈다. linger(sudo)가 필요 없다.
- 3번을 먼저 돌린다. `~/e111-logship/` 이 없으면 flock 이 잠금 파일을 못 만들어, 출력 없이 아무것도 하지 않는다.
- 시스템 저널(mosquitto 등)을 읽으려면 사용자가 `adm` 또는 `systemd-journal` 그룹이어야 한다. Pi OS 첫 사용자는 `adm` 이다. 아니면 사용자 유닛 줄만 모인다.
- 처음 켤 때는 지난 10분 치만 읽는다. 저널 전체(최대 200MB)를 올리지 않기 위해서다. 그다음부터는 지난 커서 뒤부터 읽는다.

## 끄는 법

| 하고 싶은 것 | 명령 (단말) |
|---|---|
| 잠깐 멈춤 | `mv ~/.config/e111/logship.env ~/.config/e111/logship.env.off`. 다음 분부터 아무것도 하지 않는다. 되돌리면 다시 돈다 |
| 타이머 끔 | `systemctl --user disable --now e111-logship.timer` |
| cron 끔 | `crontab -e` 에서 `# e111-logship (-115)` 줄을 지운다 |
| **운용 이미지를 만들기 전 (전부 빼기)** | 아래 블록 |

```bash
# 타이머로 켰으면
systemctl --user disable --now e111-logship.timer
rm -f ~/.config/systemd/user/e111-logship.service ~/.config/systemd/user/e111-logship.timer
systemctl --user daemon-reload
# cron 으로 켰으면: crontab -e 에서 "# e111-logship (-115)" 줄을 지운다
rm -f ~/.config/e111/logship.env ~/.config/e111/logship.env.off ~/.ssh/e111_logship ~/.ssh/e111_logship.pub
rm -rf ~/e111-logship
# EC2 의 authorized_keys 에서 이 단말 키 줄(e111-logship@ssafy-NN)도 지운다
```

`~/e111/infra/monitoring/` 파일은 남아 있어도 설정 파일과 유닛(또는 cron 줄)이 없으면 아무 일도 하지 않는다.

## 공개 주소: https://k15e111.p.ssafy.io/grafana/

팀원이 키와 터널 없이 웹 브라우저로 본다. (S15P31E111-123)
EC2 에 apt 로 깐 nginx 가 HTTPS 를 받고 `/grafana/` 를 `127.0.0.1:3000` 으로 넘긴다.
도메인 뿌리 `/` 는 화면 앱 미리보기다 (-181, `infra/preview/README.md`). 80 은 인증서 발급과 HTTPS 로 넘기기에만 쓴다.

```
웹 브라우저 ─ https://k15e111.p.ssafy.io/grafana/ ─▶ EC2 nginx :443 (Let's Encrypt, certbot 이 갱신)
                                                        │ /grafana/ 만 그대로 넘긴다. 웹소켓 /grafana/api/live/ 포함
                                                        ▼
                                                     Grafana 127.0.0.1:3000/grafana/ ─ 로그인
```

**-115 에서 바뀌는 점 (리뷰 포인트).** -115 는 "Grafana 는 127.0.0.1 에만 연다"였다.
컨테이너는 지금도 127.0.0.1:3000 에만 묶여 있다. 그러나 nginx 가 `/grafana/` 를 인터넷으로 넘기므로 로그인 화면은 누구나 연다.
막는 것은 Grafana 로그인뿐이다: 관리자 비밀번호, 비밀번호 규칙, 가입 끔(`GF_USERS_ALLOW_SIGN_UP=false`). Loki·Alloy 는 여전히 밖에 열지 않는다.

### 여는 순서 (사람이 보는 터미널에서)

1·2 를 끝낸 뒤에 3 부터 한다. ufw 가 꺼져 있으면 4 를 하는 순간 HTTP 로 밖에 열리므로, 3~7 은 이어서 한다.

1. 새 compose 를 올린다. 하위 경로와 비밀번호 규칙이 이 판부터 켜진다.
   ```bash
   # 노트북
   set -a; . ~/.config/e111/ec2.env; set +a
   scp -P "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" infra/monitoring/ec2/compose.yaml "$EC2_USER@$EC2_HOST:~/e111-monitoring/"
   scp -P "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" -r infra/monitoring/ec2/nginx "$EC2_USER@$EC2_HOST:~/e111-monitoring/"
   ```
   ```bash
   # EC2. compose 는 이 폴더의 .env 를 sudo 아래에서도 읽는다. sudo VAR=… 와 달리 다음 up 때도 남는다
   cd ~/e111-monitoring
   echo 'GRAFANA_ROOT_URL=https://k15e111.p.ssafy.io/grafana/' > .env
   sudo docker compose up -d
   ```
2. 관리자 비밀번호를 바꾼다. 터널로 http://127.0.0.1:3000/grafana/ 에 들어가 오른쪽 위 프로필 → 비밀번호 바꾸기.
   -115 때 이미 바꿨어도 규칙(12자 이상, 대문자·소문자·숫자·기호)에 맞지 않으면 다시 바꾼다. 규칙은 바꿀 때만 검사하고, 로그인 때는 검사하지 않는다.
   비밀번호는 화면에만 친다. 파일·명령줄·대화창에 적지 않는다.
3. nginx 와 certbot 을 깐다 (EC2).
   ```bash
   sudo apt update && sudo apt install -y nginx certbot python3-certbot-nginx
   ```
4. 설정을 넣고 켠다 (EC2). apt nginx 의 기본 사이트는 IP 로 들어온 요청에 nginx 환영 화면을 준다. 끈다.
   **저장소의 nginx 파일을 다시 복사하면 certbot 이 넣은 TLS 줄이 사라진다. 그때는 6번 `certbot --nginx` 를 다시 돌린다.**
   ```bash
   sudo cp ~/e111-monitoring/nginx/e111-grafana.conf /etc/nginx/sites-available/
   sudo ln -s /etc/nginx/sites-available/e111-grafana.conf /etc/nginx/sites-enabled/
   sudo rm -f /etc/nginx/sites-enabled/default
   sudo nginx -t && sudo systemctl reload nginx
   ```
5. 80·443 을 연다 (EC2). `ufw status` 가 inactive 면 규칙만 쌓이고 아무 일도 없다.
   EC2 보안 그룹은 확인하지 않았다. 7 에서 닿지 않으면 보안 그룹의 80·443 을 본다.
   ```bash
   sudo ufw status
   sudo ufw allow 80,443/tcp
   ```
6. 인증서를 받는다 (EC2). 처음에는 이메일과 약관 동의를 묻는다.
   certbot 이 EC2 의 사본(`/etc/nginx/sites-available/e111-grafana.conf`)에 `listen 443 ssl`·인증서 경로를 넣고, 80 은 HTTPS 로 넘기는 블록으로 바꾼다.
   갱신은 apt 의 certbot 이 깐 `certbot.timer` 가 한다.
   ```bash
   sudo certbot --nginx -d k15e111.p.ssafy.io --redirect
   systemctl list-timers certbot.timer
   sudo certbot renew --dry-run
   ```
7. 확인 (노트북).
   ```bash
   curl -sI http://k15e111.p.ssafy.io/grafana/ | head -3                         # 301, Location: https://k15e111.p.ssafy.io/grafana/
   curl -s -o /dev/null -w '%{http_code}\n' https://k15e111.p.ssafy.io/              # 200 (화면 앱 미리보기. 미리보기를 안 띄웠으면 502)
   curl -s -o /dev/null -w '%{http_code}\n' https://k15e111.p.ssafy.io/grafana/api/health   # 200
   ```
   웹 브라우저로 https://k15e111.p.ssafy.io/grafana/ 에 들어가 로그인한다. 대시보드를 연 채 개발자 도구 Network 의 WS 에 `/grafana/api/live/ws` 가 101 이면 실시간 갱신이 된다.

저장소의 `e111-grafana.conf` 에는 80 블록만 있다. EC2 에 다시 복사하면 certbot 이 넣은 TLS 줄이 사라진다.
복사한 뒤 6번의 `certbot --nginx` 를 다시 돌려 이미 있는 인증서를 다시 넣는다(reinstall).

### 닫는 법 (EC2)

| 하고 싶은 것 | 명령 |
|---|---|
| 공개만 닫기 (터널은 그대로) | `sudo rm /etc/nginx/sites-enabled/e111-grafana.conf && sudo systemctl reload nginx` |
| 다시 열기 | `sudo ln -s /etc/nginx/sites-available/e111-grafana.conf /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx` |
| 포트까지 닫기 | `sudo ufw delete allow 80,443/tcp`. 닫아 둔 동안에는 인증서 갱신(80 으로 확인)이 안 된다. 다시 열면 `sudo certbot renew --dry-run` 으로 본다 |
| 인증서까지 지우기 | `sudo certbot delete --cert-name k15e111.p.ssafy.io` 뒤 `/etc/nginx/sites-available/e111-grafana.conf` 도 지운다 |

## 운용 때 로깅

운용(현장) 단말은 인터넷과 EC2 에 닿지 않는다. 그래서 이 운반은 켜지 않는다. 운용 때는 지금 그대로다.

- journald 영구 저장, 상한 200MB (`infra/scripts/setup_base.sh` 3단계). 재부팅 원인은 `journalctl -b -1` 로 본다.
- 관리자가 노트북으로 붙어 `e111 logs N` 으로 본다.
- 로그를 밖으로 꺼내는 방법(운용 가이드 9장 "로그 내보내기")은 아직 정하지 않았다.

## 줄 형식과 대시보드

한 줄 = JSON 하나. 형식 v1 의 정본은 `pi/e111-logship` 머리 주석이다. 바꾸면 `ec2/alloy.alloy` 와 대시보드 JSON 도 같이 고친다.

- `kind=log`: journald 한 줄. Loki 에는 `msg` 만 남고 `host`·`unit`·`level` 은 라벨, `boot`(부팅 ID 앞 8자)는 구조화 메타데이터다.
- `kind=status`: 1분마다 상태 한 줄. `temp_c` `cpu_pct` `load1` `mem_avail_mb` `disk_free_mb` `arm_mhz` `uptime_s` `throttled` 와 throttled 비트(`uv_now` `thr_now` …). 못 읽은 칸은 빠진다.
  망 칸(-183): `wlan0_ip` `wlan0_mac` `wlan0_mode`(managed·AP) `wlan0_ssid` `wlan0_freq_mhz` `wlan0_signal_dbm`, `eth0_ip` `eth0_mac`, 기본 경로 `gateway` `gateway_dev`.
  `/sys/class/net`, `ip -j`, `/usr/sbin/iw` 에서 읽는다. 명령이 없거나 5초 안에 안 끝나면 그 칸만 빠진다.

대시보드 `E111 단말 (개발용)` 패널: 단말 주소 · Pi 온도 · CPU 부하(사용률 %) · throttled(지금 켜진 비트) · 남은 메모리 · 단말별 접속·끊김 · MQTT 사건 수 · E111 로그.

### 단말 주소 보는 법 (-183)

단말을 켜서 Wi-Fi 에 붙으면 1분쯤 안에 대시보드 맨 위 「단말 주소」 표에 그 단말 줄이 생긴다. 키보드·마우스를 꽂지 않고 여기서 IP 를 읽어 접속한다.

- 단말마다 가장 최근 상태 줄 하나다. 고른 시간 범위(기본 6시간) 안에 올린 단말만 나온다. 화면은 1분마다 새로 고친다.
- IP·MAC·SSID·신호·모드는 `wlan0`, 유선 IP 는 `eth0` 이다. 마지막 시각은 단말 시계다.
- 마지막 시각이 2분 넘게 멈춰 있으면 단말이 꺼졌거나 EC2 에 못 올리고 있다. 그때 IP 는 마지막으로 올린 값이다.
- 모드가 `managed` 인데 IP 가 비었으면 그 줄을 쓸 때 Wi-Fi 가 끊겨 있었다. `AP` 는 진행자 핫스팟이고(보통 `10.42.0.1`), 신호 칸은 비어 있다.
- 이름과 시각만 있고 나머지가 다 비었으면 망 칸을 싣기 전 운반기다. `e111 deploy N` 으로 새 `infra/` 를 보낸다.
- 켠 직후: 타이머는 부팅 뒤 20·40·60초에 한 번씩 돈다. cron(4b)으로 켰으면 첫 분 경계에 돈다.

**접속·끊김과 MQTT 사건 수는 지금 사람이 읽는 한 줄을 정규식으로 센다.** 백엔드 `backend/control/node.py` 가 표준 오류에 내는
`접속: …` · `끊김: …` · `접속 실패: …` · `보냄 #N: …` · `버림: …` 줄이다. 문구가 바뀌면 숫자가 0이 된다.
-55 에서 JSON 로그 형식이 정해지면 정규식 대신 필드로 센다. 그때 이 대시보드를 고친다.

시간은 단말 시계를 쓴다. 단말이 시간 동기화(NTP)를 못 하면 그래프 위치가 틀린다. Loki 는 7일보다 오래된 줄을 받지 않는다.

## 노트북에서 확인하기 (EC2 없이)

```bash
# 가짜 단말 2대의 지난 90분 치 (실제 운반과 같은 함수로 만든다)
python3 infra/monitoring/pi/e111-logship sample /tmp/e111-logs ssafy-91 ssafy-92
EC2_LOG_DIR=/tmp/e111-logs GRAFANA_PORT=3300 docker compose -f infra/monitoring/ec2/compose.yaml -p e111-logs-test up -d
# http://127.0.0.1:3300/grafana/ (admin/admin) → 대시보드 E111 단말 (개발용)

# nginx 설정 (-123): nginx 를 시험용 Grafana 컨테이너의 네트워크 안에 붙인다. 그 안에서는 conf 의 127.0.0.1:3000 이 시험용 Grafana 다
docker run -d --name e111-nginx-test --network container:e111-logs-test-grafana-1 \
  -v "$PWD/infra/monitoring/ec2/nginx/e111-grafana.conf:/etc/nginx/conf.d/default.conf:ro" nginx:1.28.0-alpine
docker run --rm --network container:e111-logs-test-grafana-1 curlimages/curl:8.11.1 -s -o /dev/null -w '%{http_code}\n' \
  --resolve k15e111.p.ssafy.io:80:127.0.0.1 http://k15e111.p.ssafy.io/grafana/api/health    # 200
docker rm -f e111-nginx-test

EC2_LOG_DIR=/tmp/e111-logs docker compose -f infra/monitoring/ec2/compose.yaml -p e111-logs-test down -v
```

시험: `.venv/bin/python -m pytest infra/monitoring -q` (journald·vcgencmd·EC2 없이 돈다).

## 이미지 버전

10/28 기준으로 나온 지 한 달 넘은 마이너 버전의 마지막 패치로 고정했다. Loki 는 3.7 의 마지막 패치다.
올릴 때는 `compose.yaml` 의 태그만 바꾸고, 위 "노트북에서 확인하기"로 대시보드가 뜨는지 본 뒤 EC2 에 올린다.
