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
- `kind=spec`: 고정 제원 한 줄 (-207). 부팅 뒤 첫 실행, 날짜가 바뀐 뒤 첫 실행, 새로 배포한 뒤(`~/e111/DEPLOYED` 의 git 이 바뀜) 첫 실행에 낸다. 읽다 실패하면 경고를 한 번 남기고 하루 뒤에 다시 한다 (`state/spec.fail`). 아래 표.
- `kind=threads`: 한 코어가 90% 를 넘은 실행에만 한 줄 (-220). 백엔드 스레드별 CPU 상위 5개 `top`("tid 이름 % 코어N; …"), `cpu_core_max_pct` `backend_pid` `backend_cpu_pct`(스레드 합, 100 = 한 코어) `span_s` `threads`(스레드 수).
  `/proc/<backend_pid>/task/*/stat` 의 utime+stime 을 1분마다 `state/threads.prev` 에 남겨 두고 차분을 낸다. 스레드 이름은 Python 3.13 에서 모두 `python` 이다 (OS 스레드 이름은 3.14 부터).
- `kind=ship`: 올리기(rsync)에 성공할 때마다 한 줄 (-220). `sent_bytes`(지난 성공 뒤 늘어난 바이트), `gap_s`(지난 성공 뒤 지난 초. `state/synced.json` 을 쓴 시각 기준). 이 줄은 다음 올리기 때 함께 올라간다.

상태 줄에 -207 에서 더한 칸. 값을 못 읽으면 그 칸이 빠진다 (null 을 쓰지 않는다).

| 칸 | 뜻 | 단위 | 출처 |
|---|---|---|---|
| `pmic_ext5v_v` | 5 V 입력 전압. 4.8 V 위에 있어야 하고 4.63 V 아래면 저전압 | V | `vcgencmd pmic_read_adc` `EXT5V_V` |
| `pmic_core_v` · `pmic_core_a` · `pmic_core_w` | SoC 코어 전압·전류·전력(곱) | V · A · W | 같은 출력 `VDD_CORE_V` · `VDD_CORE_A` |
| `pmic_total_w` | PMIC 레일마다 전압×전류의 합. **근사**: USB 장치·팬으로 가는 5 V 와 변환 손실이 빠져 단말 전체 전력보다 작다 | W | 같은 출력, `_V` 와 `_A` 가 둘 다 있는 12 레일 |
| `fan_rpm` | 팬 회전수. 50°C 아래면 0. 칸이 없으면 팬 장치가 없다 | rpm | `/sys/class/hwmon/hwmon*/fan1_input` (이름 `pwmfan` 먼저) |
| `cpu_core_max_pct` | 지난 실행 뒤(약 1분) 코어별 사용률 중 최대. 순간 최대가 아니라 가장 바쁜 코어의 1분 평균 | % | `/proc/stat` `cpuN` 차분, `state/cpu_cores.prev` |
| `swap_used_mb` | 쓰는 스왑 (단말은 zram) | MiB | `/proc/meminfo` `SwapTotal - SwapFree` |
| `disk_write_mb_min` | 지난 실행 뒤 저장 장치에 쓴 양. 통째 디스크만(파티션·zram·loop 제외). 이 운반기 쓰기도 들어간다 | MiB/분 | `/proc/diskstats` 쓴 섹터×512 차분, `state/disk.prev` |
| `usb_audio` | USB 사운드카드가 있으면 1, 없으면 0 | 0/1 | `/proc/asound/cards` 에 `USB-Audio` |
| `backend_state` | e111-backend 사용자 유닛 상태 (`active/running`, `activating/auto-restart` …) | 글 | `systemctl --user show -p ActiveState -p SubState` |
| `backend_restarts` | systemd 가 다시 띄운 수. 손으로 stop·start·restart 하면 0 부터. 대시보드에는 「자동 재시작」 열로만 나온다 | 회 | 같은 명령 `NRestarts` |
| `backend_up_s` | 이번에 뜬 뒤 지난 시간 (running 일 때만) | 초 | `ExecMainStartTimestampMonotonic` 과 단조 시계 |
| `backend_last_exit` · `backend_last_exit_ts` | 저널에서 본 마지막 종료 사유 (`SIGABRT`, `exit 1`)와 그 시각. 다음 종료 전까지 남는다 | 글 · 시각 | 관리자 줄 `Main process exited` 의 `EXIT_CODE`·`EXIT_STATUS`, `state/backend_exit.json` |
| `backend_pid` | 백엔드 주 프로세스 번호 (-220). 스레드 줄이 읽는다 | - | 같은 명령 `MainPID` (0 이면 뺀다) |
| `usb_disconnect` · `usb_hub_reset` | 지난 실행 뒤 커널 줄 수 (-220). 끊김 = `USB disconnect, device number`, 허브 리셋 = `disabled by hub (EMI?)` 와 붙어 있던 장치를 다시 초기화한 `reset … USB device number`. 처음 실행과 시스템 저널을 못 읽을 때(adm 그룹 아님)는 칸이 없다 | 회/분 | `journalctl _TRANSPORT=kernel --after-cursor`, `state/kernel.cursor` |

- 종료 사유를 `systemctl show` 의 `Result`·`ExecMainStatus` 로 읽지 않는 까닭: 유닛이 다시 뜨면 systemd 가 둘을 `success`·`0` 으로 지운다 (11/10 노트북 systemd 255 에서 확인). 백엔드는 6초 뒤 다시 뜨므로 1분 표본은 거의 늘 지워진 값을 본다.
- `systemctl --user` 는 cron 에서 `XDG_RUNTIME_DIR` 이 없어 실패한다. 운반기가 `/run/user/<uid>` 로 채워 부른다.

고정 제원 줄 칸: `boot`(부팅 ID 앞 8자, 로그 줄 `boot` 와 같다) `model` `revision`(보드 종류 코드) `ram_mb` `swap_total_mb` `os` `os_version` `image`(`/boot/firmware/issue.txt`) `kernel` `governor`
`firmware`·`bootloader`(`vcgencmd version`·`bootloader_version` 의 날짜와 해시 앞 8자) `eeprom_psu_max_current` `eeprom_boot_order` `eeprom_power_off_on_halt`(`vcgencmd bootloader_config`, 없으면 `unset`)
`psu_max_current_ma` `usb_max_current_enable` `usb_over_current_detected`(`/proc/device-tree/chosen/power/`, 부팅 때 펌웨어가 정한 값) `storage` `sound_usb` `hdmi`(연결된 출력과 해상도) `touch_output`(labwc `mapToOutput`)
`usb_devices`(루트 허브 빼고 `포트 VID:PID 이름 선언 전류`) `battery`(`no_sensor`: 잔량·셀 전압 센서가 없다. PMIC `BATT_V` 는 공식 문서에 설명이 없고 Pi 5 외부 전지 단자는 RTC 용이라 쓰지 않는다) `power_note`(설정 `E111_POWER_NOTE`)
`backend_git` `backend_deployed_at` `backend_dirty`(`~/e111/DEPLOYED`. 없으면 이 저장소의 `git rev-parse`) `python` `backend_python`(`~/e111/venv-backend/pyvenv.cfg`).
일련번호·MAC·배포한 노트북 이름(`DEPLOYED` 의 `from`)은 싣지 않는다.

대시보드 `E111 단말 (개발용)` 는 접을 수 있는 row 9개다. 위에서 아래로 (11/10 재배치, `tests/test_dashboard.py` 의 `LAYOUT` 이 정본):

| row | 패널 |
|---|---|
| 한눈에 | KPI 4개: 연결 단말(2 / 3) · 최저 입력 전압 · 최고 온도 · 백엔드 재시작 합. 그 아래 「단말 현황」 표 (단말마다 한 줄: 상태 · 마지막 수신 s · 온도 · 입력 전압 · 전력 · CPU 최대 · 남은 메모리 · 사운드카드 · 백엔드 · 자동 재시작(NRestarts) · IP · Wi-Fi) |
| 전원 | 입력 전압·저전압 · 코어·레일 합 전력 |
| 열·성능 | 온도·팬 · CPU%·코어 최대 · 클럭·스로틀 · 스레드 CPU 상위(표, -220) |
| 메모리·저장 | 남은 메모리 추이 · 스왑 사용 · SD 쓰기 · 디스크 여유 |
| 오디오·백엔드 | 사운드카드 연결 · USB 끊김·리셋 · 오디오 이상 · 백엔드 재시작 추이 · 오디오 장치(표) · 백엔드 상태(표) |
| 네트워크 | 단말 주소(표) · 마지막 전송(표) · Wi-Fi 신호 · 접속·끊김 · MQTT 사건 |
| 고정 제원 | 고정 제원표 (지난 7일 안 단말별 최신 spec) |
| 발화 추적 (기본 접힘) | 계측 줄 수 · 버림·안 보냄 · 말 끝→STT 결과 · 재생 지시→첫 샘플 · 한 발화의 줄(변수 `발화 키`) · 화면 명령. 백엔드를 `--log` 로 띄운 단말만 찬다 (-183, [e2e-trace.md](e2e-trace.md)) |
| 로그 (기본 접힘) | 백엔드 종료 기록 · E111 로그 |

- 디자인 규칙 (11/10 관제형 정리): **정상은 무채색, 이상만 주황·빨강.** 배경 칠하기 없음(stat 은 글자 색, 표 칸은 글자 색, 시계열 임계는 점선). 설명은 한 줄.
- 「단말 현황」의 상태: 마지막 수신 = 화면 시간 끝(`${__to}`) − 마지막 상태 줄 시각. 180초 넘으면 끊김(빨강). 다른 칸은 마지막으로 올린 값이라 끊긴 단말은 옛 값이 남는다.
- 「연결 단말」 KPI: 값 = 연결 수 × 100 + 전체 수를 매핑으로 「2 / 3」 글자로 보인다 (단말 12대까지). 하나라도 끊기면 빨강.
- 임계 색: 입력 전압 4.9 V 아래 빨강, 온도 70°C 주황·80°C 빨강, 저전압 비트 빨강, 사운드카드 없음 빨강, 백엔드 재시작 1 이상 주황. 사운드카드 연결 타임라인의 「연결」만 회색 칸.
- 단말 색 고정은 시계열에만: ssafy-01 초록 · 02 파랑 · 03 주황 · 04 보라. 한 패널에 두 값이면 둘째 값은 점선이다. 범례는 표(값 패널 last·min·max, 횟수 막대 합).

「오디오 이상」은 백엔드 device 로거 경고 `이어폰 출력 이상 N회` · `마이크 입력 이상 N회` · `켜 있는 동안 소리가 N번 끊겼다` 의 N 을 더한다. 출력·입력을 닫을 때 한 번 찍히는 줄이라 닫은 시각에 몰려 보이고, 문구가 바뀌면 0 이 된다 (`tests/test_dashboard.py` 가 문구를 본다).
「이어폰 출력 재시작」 막대는 `이어폰 출력이 죽었다` 줄 수다 (`backend/device/device_b.py`. 이 줄 뒤에 출력을 다시 연다). 11/10 자체망 1회차 ssafy-01 의 4번이 앞의 세 막대에는 안 잡혔다 (-220).

「백엔드 재시작 합」 KPI 와 「백엔드 재시작 추이」는 백엔드 유닛의 systemd `Started e111-backend.service …` 줄을 센다 (-220). 손 재시작·자동 재시작·부팅이 모두 이 줄 하나를 남긴다.
`NRestarts` 는 손으로 재시작하면 0 부터라 11/10 자체망 전환의 systemctl 재시작 4번을 0 으로 보였다. 자동 재시작에는 `Stopped` 줄이 없어서 그 줄로는 못 센다 (11/11 노트북 systemd 255 사용자 유닛으로 확인).
「추이」의 둘째 막대는 `Main process exited` 줄(비정상 종료) 수다.

「오디오 장치」 표는 S15P31E111-218 백엔드가 내는 INFO 한 줄을 그대로 보인다: `오디오 장치 빠짐 card=<번호> id=<ALSA id>`, `오디오 장치 돌아옴 card=<번호> id=<ALSA id> 빠져 있던 시간=<초>s`. 돌아온 카드 번호가 바뀌었는지 이 표로 본다.
**이 줄 모양은 -218 과 정한 약속이다. 바꾸려면 두 쪽을 같이 바꾼다** (`tests/test_dashboard.py` 의 `CARD_LINES`).

「마지막 전송」 표: 단말마다 마지막 `kind=ship` 줄 시각, 지난 초(180 넘으면 빨강), 보낸 크기, 범위 안 가장 긴 `gap_s`(180 넘으면 주황 = EC2 와 끊긴 구간이 있었다). 전송 줄은 다음 올리기에 실려 가므로 정상일 때도 지난 초가 60~130 이다.
「스레드 CPU 상위」 표: `kind=threads` 줄. 한 코어가 1분 평균 90% 를 넘은 분마다 한 줄이다.

**라벨을 늘리지 않았다.** 계측 줄은 로그 줄(msg)에 JSON 그대로 들어가고, 패널이 조회할 때 `| json` 으로 펼친다. 발화 키·세션·줄 이름을 라벨로 올리면 Loki 스트림이 그 수만큼 곱절이 된다. `tests/test_dashboard.py` 가 이 라벨 집합을 지킨다.
단말을 건너는 구간은 LogQL 로 못 잇는다. 그래서 대시보드에는 같은 단말 구간만 있다. 말 끝 → 첫 소리는 `tools/utt_trace` 로 낸다.

### 단말 주소 보는 법 (-183)

단말을 켜서 Wi-Fi 에 붙으면 1분쯤 안에 대시보드 「네트워크」 row 의 「단말 주소」 표에 그 단말 줄이 생긴다. 키보드·마우스를 꽂지 않고 여기서 IP 를 읽어 접속한다.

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

표본 대신 진짜 회차의 계측 로그를 넣어 패널을 보려면 `e2e-trace.md` "대시보드로 보기" 를 따른다.

EC2 에서 받은 지난 날 파일(시각이 3시간보다 오래된 줄)을 넣으면, 지난 구간 조회는 Loki 가 메모리에 든 덩어리를 안 보고 저장소만 본다(`query_ingesters_within` 기본 3시간).
그래서 일부 줄이 30분쯤(덩어리를 내려 쓸 때까지) 안 보인다. 바로 보려면 Loki 에 내려 쓰기를 시킨다 (11/11, 11/10 파일로 확인: 01 status 503 → 557줄).

```bash
docker exec e111-logs-test-grafana-1 wget -qO- --post-data='' http://loki:3100/flush
```

시험: `.venv/bin/python -m pytest infra/monitoring -q` (journald·vcgencmd·EC2 없이 돈다). `tests/test_dashboard.py` 는 쿼리가 읽는 칸이 운반기 줄에 있는지도 본다.

-207 에서 이 절차로 새 패널 쿼리를 Grafana `/api/ds/query` 로 하나씩 보내 값이 나오는 것과, 표 세 개(단말 주소·고정 제원표·백엔드 상태)가 화면에 채워지는 것을 봤다 (11/10, 표본 데이터).
-220 에서는 표본(단말 이름 ssafy-03·04)과 11/10 자체망 1회차 EC2 파일(ssafy-01·02)을 같이 넣어, 바뀐 패널 쿼리와 새 표 셋을 화면으로 봤다 (11/11).
같은 날 row 재배치 뒤에도 모든 쿼리를 다시 보내고 전체 화면을 찍었다. 단말 이름을 `ssafy-01 ssafy-02 ssafy-03` 으로 주면 단말 색 고정도 보인다.
새로 띄운 Grafana 의 첫 화면에 "Loki plugin failed" 가 한 번 떴고, 다시 열자 사라졌다.

## 이미지 버전

10/28 기준으로 나온 지 한 달 넘은 마이너 버전의 마지막 패치로 고정했다. Loki 는 3.7 의 마지막 패치다.
올릴 때는 `compose.yaml` 의 태그만 바꾸고, 위 "노트북에서 확인하기"로 대시보드가 뜨는지 본 뒤 EC2 에 올린다.
