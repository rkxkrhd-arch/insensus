> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-62 무선망 프로필 스크립트 결과 (2026-11-06)

## 결론

스크립트와 시험을 끝냈다. 커밋 `a8e955c`, develop `6cc7930` 위 1개. push·MR·Jira 쓰기는 안 했다. Pi·EC2 는 접속하지 않았다.
AC 4개 중 2개는 노트북에서 끝났다. 2개(접속·브로커, 인터넷 경로)는 Pi 가 필요해서 안 끝났다. 명령은 아래에 있다.

11/05 방식을 그대로 쓰면 F-14-R7 을 어긴다. 기본 공유 모드에서 참여자가 윗망으로 실제로 나갔다(컨테이너, veth). `firewall-backend=none` 으로 막았다.

## 먼저 확인할 결정 두 개

1. PSK 를 NM 프로필 파일 둘(0600 root)에 넣는다. 지시문의 "PSK 를 파일에 쓰지 않는다"와 글자로 부딪힌다. 나는 이 줄을 "저장소·문서·로그 파일"로 읽었다. Jira 본문도 "secrets.env 로 주입"이다. 저장하지 않으면 STA 가 사람 없이 못 붙는다(F-14-R4). 뒤집으려면 자동 접속을 포기하거나 비밀 에이전트 서비스를 만들어야 한다.
2. `.gitlab-ci.yml` 을 안 고쳐서 CI 가 새 시험을 아직 안 돌린다. !89 병합 뒤 `.gitlab-ci.yml:41` 끝 경로에 `infra/scripts/tests` 를 더한다. 시험 시간이 노트북 약 64초, CI 와 같은 컨테이너(다른 세션 부하 중) 176초다.

기록: `decisions/2026-11-06-wifi-no-nat-firewall-backend-none.md`, `decisions/2026-11-06-wifi-profile-keyfile-psk.md`. 티켓: `tickets/S15P31E111-62.md`.

## 근거

바뀐 파일 (`git show --stat a8e955c`):

```
infra/device-config.md                    |   3 +-
infra/scripts/README.md                   |  72 +++
infra/scripts/secrets.env.example         |   3 +
infra/scripts/tests/test_wifi_profiles.py | 791 ++++++++++++++++++++++++++++++
infra/scripts/wifi_profiles.sh            | 362 ++++++++++++++
```

코드 (행 번호는 `a8e955c`):

- 값 출처, 기본값 없음: `infra/scripts/wifi_profiles.sh:44`. 비DFS 표: `:64`.
- PSK 를 실행하지 않고 인자에 안 보이게 읽는다: `:89`.
- AP keyfile: `:98`. STA keyfile: `:130`, `never-default` `:150`.
- 멱등: 내용·모드가 같으면 안 쓴다 `:159`, `:163`.
- NAT 끄기: `:36`. 재시작 `:239`. `load` `:246`. 남은 `ip_forward` 끄기 `:251`.
- 확인: `:295`, NAT·포워딩 `:275`, 브로커 `:287`, 바깥 `:325`. 되돌리기: `:335`.

시험 (원본 `lab/`):

```
.venv/bin/python -m pytest infra/scripts/tests -q
111 passed in 63.61s                        (lab/7-pytest-laptop.txt)

docker run python:3.13-slim (root, CI 와 같은 이미지)
109 passed, 1 skipped in 176.05s            (lab/5-ci-image-root.txt. env.log 시험을 더하기 전 110개. skip 은 root 검사)

bash -n, shellcheck 0.11.0 -x: 지적 없음
check.sh --title … --body MR-body.md: 통과 7 · 주의 1 · 실패 0   (check.txt. 주의는 저장소에 없는 컨벤션 문서)
```

재현 시험을 먼저 만들었다. 처음 109개 fail. 고치는 중에 재시도 구멍 2개를 시험이 잡았다. NM 재시작이나 `load` 가 실패한 뒤 다시 `apply` 하면 파일이 같다고 보고 건너뛰어, NAT 가 켜진 채 남을 수 있었다.

진짜 NM 측정. Debian trixie 컨테이너, `network-manager 1.52.1-1`. 윗망은 도커 브리지다. 참여자 netns 의 기본 경로를 10.42.0.1 로 일부러 줬다.

| 상황 | ip_forward | masquerade | 참여자 → 윗망 | 원본 |
|---|---|---|---|---|
| 기본 공유 모드 | 1 | 1줄 | 나감 | `lab/1a-shared-default.txt` |
| `firewall-backend=none` | 0 | 0줄 | 못 나감. 게이트웨이 ping 됨 | `lab/1b-shared-backend-none.txt` |
| 켜진 NM 에 reload 만 | 1 | 1줄 | 안 잼 | `lab/2-reload-forward-dhcp-neverdefault.txt` |
| NM 재시작 뒤 | 0 | 0줄 | 안 잼 | 같은 파일 |
| `remove` 뒤 | 1 | 1줄 | 나감 (되돌리기가 진짜 되돌린다) | `lab/3-e2e-script.txt` |

- 소스 대조: NM 1.52.1 `src/core/devices/nm-device.c:13499` `case NM_FIREWALL_BACKEND_NONE: /* do not modify network settings like ip forwarding */`. `src/nmcli/devices.c:4159` 자체 핫스팟이 `rsn`·`ccmp` 를 쓴다.
- 기본 모드를 내려도 `ip_forward=1` 이 남는다. `none` 은 남은 값을 안 끈다. 그래서 `apply` 가 끈다 (`lab/2-…`).
- DHCP: `none` 에서 임대 10.42.0.221, router 10.42.0.1, lease 3600 (`lab/2-…`). F-14-R7 은 이 router 를 허용한다.
- `never-default`+`ignore-auto-dns`: 기본 경로·DNS 없음. 빼면 `default via 10.42.0.1` (`lab/2-…`).
- 스크립트를 진짜 NM 으로 그대로 돌렸다(`lab/4-real-nm-script-run.txt`): 두 번째 `apply` "바뀐 것 없음", 수정 시각·sha256 같음. NM 재시작 뒤에도 같음. `nmcli con modify` 로 고치면 `check` 실패, 다음 `apply` 가 되돌림. 까다로운 PSK 를 그대로 읽음. NM 로그에 PSK 0줄.
- `check` 가 진짜 규칙을 잡는다: `[실패] nft 에 NAT 규칙이 있다 (masquerade)` (`lab/3-e2e-script.txt`).
- `mosquitto_pub -V 5 -k 10 -q 1 … -n`: mosquitto 2.0.21-1(고정값과 같음), `max_keepalive 10` 에서 브로커 있음 0, 없음 1, 구독자 수신 (`lab/6-mosquitto-args.txt`).
- `systemd-run --collect --on-active`·`--setenv`·여러 줄 `bash -c`: 노트북 사용자 유닛(systemd 255)에서 동작. 실패 뒤 같은 이름으로 다시 됨. 타이머 기본 정밀도는 1분이라 최대 1분 늦다 (`lab/8-systemd-run-options.txt`).

요구사항 원문 (`git show c3be2bb^:docs/01-requirements/srs.md`): F-14-R3 :2225, R4 :2226, R5 :2227, R6 :2228, R7 :2229, R11 :2233, F-14-AC4 :2300, N-01-R4 :2347, D-70 :4167, D-73 :4170, D-92 :4189, T-NET-12 :4315.

## AC 별 상태

| AC | 상태 | 근거 |
|---|---|---|
| AP 프로필(autoconnect no)·STA 프로필 스크립트, 2회 동일 | 끝남 (노트북·컨테이너) | 시험 + `lab/4` |
| SSID·PSK·대역·채널이 공통 설정/secrets 에서만 | 끝남 | 시험: 값이 없으면 멈춤, 코드에 값 없음 |
| 진행자 1 + 참여자 1 접속·브로커 연결 | **Pi 필요. 안 끝남** | 아래 명령 3~5 |
| 인터넷 경로 없음: NAT·기본 경로 | **Pi 필요. 안 끝남** | 컨테이너 측정만 있다. 아래 명령 3~5 |

## 11/05 hotspot_test.sh start 와 달라지는 점

| | `hotspot_test.sh start` | `wifi_profiles.sh` |
|---|---|---|
| NAT·IP 포워딩 | NM 기본값: 켜짐 | `firewall-backend=none`: 꺼짐 (F-14-R7). DHCP 는 그대로 |
| 보안 | `key-mgmt` 만 지정 | `proto=rsn`, `pairwise`·`group=ccmp` 도 지정 (F-14-R3 WPA2 이상) |
| 프로필 쓰는 법 | `nmcli con add` | keyfile 을 쓰고 `nmcli connection load` |
| PSK | 프롬프트로 받음 | `secrets.env` 에서 읽어 프로필 파일(0600 root)에 넣음. 명령 인자에 안 나옴. STA 가 사람 없이 붙으려면 NM 이 값을 가져야 한다 |
| 참여자 프로필 | 없음 | `e111-sta`: 자동 접속, 기본 경로·DNS 안 받음, 대역·채널 안 잠금 |
| SSID·채널 | 환경변수, 기본 `E111-TEST`·6 | `common.json`. 기본값 없음 |
| 켜기·브로커 | 핫스팟과 mosquitto 를 켠다 | 켜지 않는다 (-63) |

기준 코드: `infra/scripts/hotspot_test.sh:41-42` (develop). -155 브랜치 판은 `psk-flags 2` + `passwd-file` 이다(`2d2fa6b`). 공유 모드는 두 판 모두 같다.
`e111-no-nat.conf` 는 NM 전체에 걸린다. 적용한 단말에서는 `hotspot_test.sh` 의 핫스팟도 NAT 없이 뜬다.

## Pi 에서 확인할 명령

쓸 Pi 는 사용자가 고른다. `infra/remote-access.md:90` 이 공용 단말의 Wi-Fi 설정 변경을 금지하므로 먼저 알린다. 같은 내용이 `infra/scripts/README.md:87` 아래에 있다. 보증 타이머는 최대 1분 늦을 수 있다.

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

통과 기준:

- 2번: 두 번째 `apply` 가 "바뀐 것 없음", `diff` 가 "같다", `check` 가 실패 0, FILENAME 이 `/etc/NetworkManager/system-connections/` 아래.
- 5번: 진행자 파일에 `[통과] 브로커`, `[통과] 기본 경로 없음`, `[통과] ip_forward = 0`, `[통과] nft 에 NAT 규칙 없음`, Station 줄 1개. 참여자 파일에 `[통과] 브로커`, `[통과] 기본 경로 없음`, `[통과] 1.1.1.1 로 못 나간다`, `10.42.0.x` 주소.

## 되돌리는 방법

```bash
sudo bash ~/wifi_profiles.sh remove    # 프로필 둘과 e111-no-nat.conf 를 지우고 NM 을 다시 시작한다. 두 번 돌려도 된다
sudo rm /etc/e111/secrets.env          # 시험용 PSK 를 지울 때. common.json 도 시험 때 만들었으면 지운다
```

`remove` 는 `SSAFY_202` 를 건드리지 않는다. 이 망으로 들어온 SSH 는 끊긴다. 저장소는 `git revert a8e955c`.

## 다른 스토리에 넘길 것

- -63: 프로필 이름은 `e111-ap`·`e111-sta` 다. D-92 대로 STA 를 먼저 끄고 AP 를 켠다. mosquitto·F-14-R13(같은 SSID 검사)·R14(시간 기록)는 그쪽이다.
- -65: `SSAFY_202` 처리(D-73 의 `autoconnect no`)는 그쪽이다. 여기서는 `e111-sta` 우선순위 100 만 넣었다. `check` 는 참여자에서 `1.1.1.1` 로 ping 을 한 번 보낸다. 외부 접속 0건 측정과 같이 돌리면 잡힌다.
- 개발 단말: `apply` 한 Pi 가 `SSAFY_202` 에서 떨어졌을 때 E111 이 떠 있으면 E111 로 붙는다. 팀에 알린다.
- `infra/version-pin.md`: 새 패키지는 없다. Pi 에 적용한 뒤 설정 표에 `e111-no-nat.conf` 를 더한다. `infra/README.md`·`ops-guide.md`·`setup_base.sh` 는 다른 세션이 고치는 중이라 안 건드렸다.
- Jira 라벨은 `infra-chore`, 브랜치·MR 은 `infra-feature` 다. 지시대로 뒀다.

## 확인하지 않은 것

- wlan0 에서 AP·STA 를 켜 보지 않았다. 컨테이너는 veth 다. `proto=rsn`·`pairwise`·`group=ccmp` 가 Pi Wi-Fi 칩에서 뜨는지 모른다.
- Pi 의 NM 은 `1.52.1-1+rpt4` 다. 재 본 것은 `1.52.1-1` 이다. `+rpt` 패치 내용은 안 읽었다.
- netplan: Pi 에 `netplan-*` 프로필이 있었다(`infra/infra-notes.md:62`). keyfile 이 그대로 읽히는지, PSK 가 netplan 으로 복사되지 않는지 모른다. 위 명령 2번의 FILENAME 으로 본다.
- 첫 `apply` 의 NM 재시작 때 `SSAFY_202` SSH 가 유지되는지 모른다. 컨테이너에서는 켜져 있던 공유 프로필이 재시작 뒤 내려갔다(`lab/3`). Wi-Fi STA 연결은 못 봤다.
- Pi 의 지금 상태를 읽지 않았다: `common.json` 유무, `ip_forward` 값(11/05 뒤 재부팅 여부), `nft`·`iptables` 설치 여부.
- 11/05 에 어느 판의 `hotspot_test.sh` 를 돌렸는지 기록을 못 찾았다. `evidence/` 에 11/05 폴더가 없다. "동작했다"는 지시문 문장만 근거다.
- STA 부팅 자동 접속, 재접속 시간(T-NET-14), `autoconnect-priority` 의 실제 효과, 대역을 안 잠근 STA 의 스캔 시간은 안 쟀다.
- CI 러너의 실제 시험 시간은 안 쟀다.
- N-01-R4(:2347)는 "기본 게이트웨이 공유"를 금지한다고 적고, F-14-R7(:2229)은 DHCP 게이트웨이 알림을 허용한다. F-14-R7 쪽을 따랐다. 단말은 `never-default` 로 기본 경로가 없다. 휴대폰·노트북은 router 를 받는다. 어느 쪽이 정본인지는 사용자가 정한다.

## MR 초안

- 제목: `[infra-feature] 무선망 프로필 AP·STA 멱등 스크립트 wifi_profiles.sh (S15P31E111-62)`
- 대상: `develop`. 리뷰어 `ljb8512`. 마일스톤 M4 (id 831). 라벨 `infra` + `feature`. 본문 파일 `MR-body.md`.
- `/estimate 3h` 는 내가 정한 값이다. 바꿔도 된다.
- 올리기 전: 관제 세션이 `git diff origin/develop..a8e955c` 를 읽는다. `tickets/S15P31E111-62.md` 에 MR 번호를 적는다.

```markdown
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-62
- 관련 요구사항: F-14-R1~R7·R11, N-01-R4, D-16, D-70, D-83, T-NET-12, T-OPS-05 (일부)

## 작업 내용

- `infra/scripts/wifi_profiles.sh` 추가. `plan`(기본)·`apply`·`check`·`remove`. 모든 단말에 NM 프로필 `e111-ap`(autoconnect no)·`e111-sta`(autoconnect yes)를 둔다. 프로필을 켜지는 않는다. 켜는 일은 -63 이다.
- SSID·대역·채널·게이트웨이는 `/etc/e111/common.json` 의 `network.*`, PSK 는 `/etc/e111/secrets.env` 에서만 읽는다. 값이 없으면 멈춘다. 채널은 비DFS 만 받는다.
- `/etc/NetworkManager/conf.d/e111-no-nat.conf` 의 `firewall-backend=none` 으로 공유 모드의 NAT·IP 포워딩을 끈다. `e111-sta` 는 기본 경로·DNS 를 받지 않는다.
- `infra/scripts/secrets.env.example`(빈 값), `infra/scripts/tests/test_wifi_profiles.py`(가짜 nmcli), `infra/scripts/README.md`·`infra/device-config.md` 갱신.

## 완료 조건 (AC)

- [x] AP 프로필(autoconnect no)·STA 프로필 생성 스크립트, 2회 실행 동일
- [x] SSID·PSK·대역·채널이 공통 설정/secrets 에서만 옴
- [ ] 진행자 1 + 참여자 1 로 접속·브로커 연결 확인(T-OPS-05 일부) → 실기기 필요, 아직 안 함. 명령은 `infra/scripts/README.md` "단말에서 확인"
- [ ] 인터넷 경로 없음 확인: NAT·기본 경로 없음(F-14-R7, T-NET-12) → 실기기 필요, 아직 안 함. 컨테이너 측정만 있음

## 검증

- `.venv/bin/python -m pytest infra/scripts/tests -q` → 111 passed. `python:3.13-slim` root 로는 pass, root 검사 1개만 skip. `bash -n`·shellcheck 지적 없음.
- Debian trixie 컨테이너의 진짜 NM 1.52.1-1 로 스크립트를 그대로 돌렸다. systemctl 만 가짜다. Wi-Fi 장치는 없어서 프로필을 켜지는 못했다. 두 번째 `apply` 는 수정 시각·sha256 이 같다. NM 이 읽은 값이 기대와 같다. NM 로그에 PSK 0줄.
- 같은 NM 으로 공유 모드를 veth 에 올려 쟀다. 참여자의 기본 경로를 게이트웨이로 일부러 줬다.
  - 기본값: `ip_forward=1`, masquerade 1줄, 참여자가 윗망으로 나간다.
  - `firewall-backend=none`: `ip_forward=0`, masquerade 0줄, 못 나간다. 게이트웨이 ping 은 되고 DHCP 임대도 된다.
  - `nmcli general reload conf` 로는 안 바뀐다. NM 재시작이 필요하다. 기본 공유 모드를 내려도 `ip_forward=1` 이 남아서 `apply` 가 끈다.
- 위 측정은 veth 다. wlan0 과 Pi 의 NM(1.52.1-1+rpt4)에서는 아직 안 돌렸다.

## 리뷰 포인트

- PSK 를 NM 프로필 파일(0600 root)에 넣는다. `psk-flags 2` 로는 STA 자동 접속이 안 된다. 인자·로그에는 안 나온다.
- `hotspot_test.sh start`(11/05 실기기 동작)와 다른 점은 README 표에 있다. AP 쪽 `proto=rsn`, `pairwise`·`group=ccmp` 는 11/05 에 없던 값이다.
- `.gitlab-ci.yml` 은 !89 가 고치는 중이라 이 MR 에서 안 건드렸다. !89 병합 뒤 `test-backend` 경로에 `infra/scripts/tests` 를 더한다. 그전에는 CI 가 이 시험을 안 돌린다. `bash -n` lint 는 돈다.
- 첫 `apply` 는 NM 을 다시 시작한다. SSAFY_202 SSH 가 유지되는지는 실기기에서 봐야 한다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [x] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)

/assign me
/label ~infra ~feature
/milestone %"M4 버튼·LED·무선망"
/estimate 3h
```

DONE
