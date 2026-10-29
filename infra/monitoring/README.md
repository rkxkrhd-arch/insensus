# infra/monitoring: 개발용 로그 모니터링 (Pi → EC2 Loki·Grafana)

개발·시험 때 단말 여러 대의 상태(온도·CPU·throttled)와 백엔드 로그를 EC2 Grafana 한 화면에서 본다.
**개발·시험 때만 켠다. 운용 이미지에는 깔지 않는다.** 제품은 오프라인이 요구사항이라서다. (S15P31E111-115)

지금까지는 단말마다 SSH로 붙어 `e111 logs N`으로 봤다. 이 폴더는 그것을 바꾸지 않고 옆에 더한다. `infra/scripts/`는 고치지 않았다.

```
단말 ssafy-NN (1분마다, 사용자 타이머 또는 cron)    EC2 (docker compose)
  journald: e111-*, mosquitto ─┐
  상태: /proc, vcgencmd ───────┴─▶ ~/e111-logship/out/<단말>-<날짜>.jsonl
                                      │ rsync --append-verify (EC2 에 닿을 때만. 끊기면 다음 분에)
                                      ▼
                                   /srv/e111-logs/<단말>/<단말>-<날짜>.jsonl
                                      │ Alloy 가 따라 읽는다
                                      ▼
                                   Loki (14일) ─▶ Grafana 127.0.0.1:3000 ◀─ 노트북 ssh -L
```

| 파일 | 하는 일 |
|---|---|
| `pi/e111-logship` | 모으기(journald + 상태 한 줄 → 파일) · 올리기(rsync) · 정리. python3 표준 라이브러리만 쓴다 |
| `pi/e111-logship.service`, `.timer` | 사용자 유닛. 켜지고 1분 뒤부터 1분마다. 설정 파일이 없으면 시작하지 않는다 |
| `pi/logship.env.example` | 단말 설정 `~/.config/e111/logship.env` 의 빈 예시 |
| `ec2/compose.yaml` | grafana 13.2.5 · loki 3.7.9 · alloy v1.20.1 (태그 고정) |
| `ec2/loki.yaml` · `ec2/alloy.alloy` | 파일 저장·14일 보존 / jsonl 을 읽어 Loki 로 (단말 이름이 `host` 라벨) |
| `ec2/grafana/` | 데이터 소스와 대시보드 `E111 단말 (개발용)` 자동 등록 |
| `ec2.env.example` | 노트북 설정 `~/.config/e111/ec2.env` 의 빈 예시 |

## 설정 파일과 비밀

- 노트북: `~/.config/e111/ec2.env`. 단말: `~/.config/e111/logship.env`. 둘 다 저장소 밖에 두고 권한을 600으로 한다.
- 변수 이름은 같다: `EC2_HOST` `EC2_USER` `EC2_KEY`(키 파일 경로) `EC2_SSH_PORT` `EC2_LOG_DIR`(기본 `/srv/e111-logs`). 노트북에는 `GRAFANA_PORT`(기본 3000)도 있다.
- 단말의 `EC2_LOG_DIR` 은 `.` 이다. 단말 키는 rrsync 로 `/srv/e111-logs` 에만 쓰게 묶이고, rrsync 는 그 폴더를 기준으로 경로를 읽는다 (아래 "단말마다").
- 단말 쪽 선택 값: `LOGSHIP_KEEP_DAYS`(다 올라간 파일을 남기는 날 수, 기본 7), `E111_NAME`(기본 hostname).
- 저장소에는 빈 예시(`*.example`)만 둔다. 키·비밀번호·EC2 주소는 넣지 않는다. `infra/monitoring/.gitignore` 가 `*.env` 를 막는다.
- **비밀번호는 어떤 파일에도 넣지 않는다.** EC2 는 키로만 접속한다. Grafana 관리자 비밀번호는 아래 "EC2 처음 한 번"의 4번처럼 첫 로그인 때 화면에서 바꾼다.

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
4. 노트북에서 터널을 열고 http://127.0.0.1:3000 에 들어간다. 처음에는 `admin` / `admin` 이다.
   Grafana 가 곧바로 새 비밀번호를 묻는다. **건너뛰지 말고 바꾼다.** 바꾼 비밀번호는 파일에 적지 않는다.
   ```bash
   ssh -p "${EC2_SSH_PORT:-22}" -i "$EC2_KEY" -N -L "${GRAFANA_PORT:-3000}:127.0.0.1:${GRAFANA_PORT:-3000}" "$EC2_USER@$EC2_HOST"
   ```
   Grafana 는 EC2 의 127.0.0.1 에만 열려 있다. Loki·Alloy 는 밖에 열지 않는다. 밖에 열려면 보안 그룹과 비밀번호를 먼저 정한다.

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

## 운용 때 로깅

운용(현장) 단말은 인터넷과 EC2 에 닿지 않는다. 그래서 이 운반은 켜지 않는다. 운용 때는 지금 그대로다.

- journald 영구 저장, 상한 200MB (`infra/scripts/setup_base.sh` 3단계). 재부팅 원인은 `journalctl -b -1` 로 본다.
- 관리자가 노트북으로 붙어 `e111 logs N` 으로 본다.
- 로그를 밖으로 꺼내는 방법(운용 가이드 9장 "로그 내보내기")은 아직 정하지 않았다.

## 줄 형식과 대시보드

한 줄 = JSON 하나. 형식 v1 의 정본은 `pi/e111-logship` 머리 주석이다. 바꾸면 `ec2/alloy.alloy` 와 대시보드 JSON 도 같이 고친다.

- `kind=log`: journald 한 줄. Loki 에는 `msg` 만 남고 `host`·`unit`·`level` 은 라벨, `boot`(부팅 ID 앞 8자)는 구조화 메타데이터다.
- `kind=status`: 1분마다 상태 한 줄. `temp_c` `cpu_pct` `load1` `mem_avail_mb` `disk_free_mb` `arm_mhz` `uptime_s` `throttled` 와 throttled 비트(`uv_now` `thr_now` …). 못 읽은 칸은 빠진다.

대시보드 `E111 단말 (개발용)` 패널: Pi 온도 · CPU 부하(사용률 %) · throttled(지금 켜진 비트) · 남은 메모리 · 단말별 접속·끊김 · MQTT 사건 수 · E111 로그.

**접속·끊김과 MQTT 사건 수는 지금 사람이 읽는 한 줄을 정규식으로 센다.** 백엔드 `backend/control/node.py` 가 표준 오류에 내는
`접속: …` · `끊김: …` · `접속 실패: …` · `보냄 #N: …` · `버림: …` 줄이다. 문구가 바뀌면 숫자가 0이 된다.
-55 에서 JSON 로그 형식이 정해지면 정규식 대신 필드로 센다. 그때 이 대시보드를 고친다.

시간은 단말 시계를 쓴다. 단말이 시간 동기화(NTP)를 못 하면 그래프 위치가 틀린다. Loki 는 7일보다 오래된 줄을 받지 않는다.

## 노트북에서 확인하기 (EC2 없이)

```bash
# 가짜 단말 2대의 지난 90분 치 (실제 운반과 같은 함수로 만든다)
python3 infra/monitoring/pi/e111-logship sample /tmp/e111-logs ssafy-91 ssafy-92
EC2_LOG_DIR=/tmp/e111-logs GRAFANA_PORT=3300 docker compose -f infra/monitoring/ec2/compose.yaml -p e111-logs-test up -d
# http://127.0.0.1:3300 (admin/admin) → 대시보드 E111 단말 (개발용)
EC2_LOG_DIR=/tmp/e111-logs docker compose -f infra/monitoring/ec2/compose.yaml -p e111-logs-test down -v
```

시험: `.venv/bin/python -m pytest infra/monitoring -q` (journald·vcgencmd·EC2 없이 돈다).

## 이미지 버전

10/28 기준으로 나온 지 한 달 넘은 마이너 버전의 마지막 패치로 고정했다. Loki 는 3.7 의 마지막 패치다.
올릴 때는 `compose.yaml` 의 태그만 바꾸고, 위 "노트북에서 확인하기"로 대시보드가 뜨는지 본 뒤 EC2 에 올린다.
