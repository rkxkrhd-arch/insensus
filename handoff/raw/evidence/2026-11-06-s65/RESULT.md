> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-65 결과

## 결론

노트북에서 끝낼 수 있는 부분은 끝냈다. AC 셋 중 AC1·AC3 은 코드와 문서가 있고, **AC2(외부 DNS·접속 0건)는 Pi 측정 전이라 안 끝났다.**

- 끄는 스크립트, 되돌리기, 0건 측정 도구, D-73 방침, 시계 영향 문서를 만들었다. 커밋 3개, 브랜치 `infra-feature/S15P31E111-65-offline-lockdown`, HEAD `a9bb845`. push 안 함.
- 진짜 systemd·NetworkManager·tcpdump·Chromium 컨테이너에서 외부 DNS 40건(끄기 전) → 0건(끈 뒤), Chromium 378건 → 0건을 봤다. Pi OS 가 아니다.
- 지시에 없던 큰 발견 둘: Chromium 은 플래그·정책으로 0건이 안 된다. 기본 경로가 없는 단말에서는 0건이 거짓으로 나온다.

## 사용자가 정할 것

1. **D-73.** SRS 에서 "열림"이다(`srs.md:4170`). 추천안(지우지 않고 `autoconnect no` + 우리 SSID 최상위)을 방침으로 적었다. 맞는지 확인이 필요하다.
2. **Chromium 정책 파일을 뺐다.** SRS §7.1(`srs.md:3814`)은 "플래그·정책으로 끈다"고 적었다. 재 보니 0건에 기여하지 않아 넣지 않았다.
3. **Pi 측정 시점과 쓸 단말.** 공용 Pi 의 Wi-Fi·시간 설정을 바꾼다(`infra/remote-access.md:90`). 팀에 먼저 알린다.

## 근거

### 만든 것

| 파일 | 하는 일 | 위치 |
|---|---|---|
| `infra/scripts/offline_lockdown.sh` | plan(기본)·apply·status·revert, `--profiles` | 유닛 표 `:29`, 끄기 `:105`, 로그 운반기 `:137`, 프로필 `:162`, 확인 `:210`, 되돌리기 `:250` |
| `infra/scripts/offline_capture.sh` | run·arm·disarm·filter | 필터 `:38`, dummy 경로 `:42`, 부팅 유닛 `:126`, 저널 커서 `:115` |
| `infra/scripts/offline_judge.py` | 통과 0·실패 1·판정 불가 2 | 판정 `:235`, 확인 신호 `:257`, 기본 경로 `:259` |
| `infra/scripts/kiosk.sh` | 화면 앱 주소 밖의 이름을 풀지 않는다 | `:58`, `:66` |
| `infra/offline-lockdown.md` | 절차·실측·D-73·시계 | Chromium `:44`, Pi 절차 `:70`, D-73 `:174`, 시계 `:191`, 확인한 것 `:215` |
| `infra/scripts/tests/` | 시험 121개, 가짜 명령 `fake_system.py` | |

수정: `infra/README.md`, `infra/scripts/README.md`, `infra/version-pin.md`(시계 칸, tcpdump), `infra/os-install.md`(D-73 으로 정정).

코드에서 핵심 두 곳[^1][^2].

### 시험

| 명령 | 결과 |
|---|---|
| `E111_TEST_MQTT_PORT=18965 .venv/bin/python -m pytest backend eval/asr/test_metrics.py infra/monitoring infra/scripts -q -rs` | **1282 passed, 건너뜀 0, 경고 4**, 4분 42초. 경고는 기존 `backend/device/tests/test_gpio_led.py` 만. 원본 `lab/pytest-full.txt`. 전용 브로커 |
| 돌연변이 19개 (`lab/script/mutate.py`) | 19/19 잡음. 처음 17/19 → 빈틈 하나는 시험을 더했고, 하나는 동작이 같은 변형이라 바꿨다. `lab/mutation.txt` |
| `shellcheck -S warning` (컨테이너) `bash -n` | 지적 0. `lab/shellcheck.txt` |
| `check.sh` | 통과 5, 실패 0 |
| -62 `test_wifi_profiles.py` 를 내 `conftest.py` 와 같이 | 111 passed |

### 진짜 환경 측정 (Debian trixie x86_64 컨테이너, `--network none`. Pi OS 가 아니다)

서비스. systemd 257·NM 1.52.1·tcpdump 4.99.5. 원본 `lab/sysd/`.

| 단계 | 결과 |
|---|---|
| 끄기 전 45초 (`2-baseline.txt`) | 실패. `network-test.debian.org` 22, `*.debian.pool.ntp.org` 18 |
| dummy 없이 30초 (`2b-no-probe.txt`) | **0 packets captured. 거짓 0건** |
| apply·status·apply (`3-lock.txt`) | 15개 바꿈, status 0, 두 번째 "바뀐 것 없음" |
| 시작 시도 (`3-lock.txt`) | timesyncd·apt-daily 거부, `set-ntp true` 거부, `ConnectivityCheckEnabled` false |
| 재부팅 뒤 (`4-after-reboot.txt`) | mask·프로필 값 유지 |
| 끈 뒤 부팅 캡처 60초 (`6-boot-result.txt`) | **통과. DNS 0, 외부 0, 저널 0, 확인 신호 2/2**. 캡처 Started → network-pre → NM Starting |
| 재부팅 없이 apply 직후 20초 (`9-run-after-apply.txt`) | 통과. 같은 부팅의 timesyncd 줄 24개는 커서로 뺐다 |
| revert (`8-revert-fixed.txt`) | 타이머 active, NTP yes, `signin.path` enabled, 프로필 전 값, logship 복귀 |

Chromium. 156.0.8078.79, headless, 빈 프로필, `rpi-chromium-mods` 20260211 설정. 조회 수에는 재시도가 들어 있다. 원본 `lab/chromium/`.

| 조건 | 시간 | 외부 DNS |
|---|---|---|
| develop kiosk.sh | 5분 | 378 |
| `--disable-background-networking` | 5분 | 350 |
| 플래그 9개 | 5분 | 322 |
| 정책 13개 | 5분 | 266 |
| 플래그 + 정책 | 3분 | 238 |
| 플래그 더 + 정책 / API 키도 뺌 | 3분 | 238 / 238 |
| 규칙만 | 3분 | **0** |
| 지금 kiosk.sh (`k-final.NOTE.txt` 참고) | 15분 | **0**, ss 표본 450, 2/2 |
| 대조군: 규칙 + 외부 URL·IP 페이지 | 90초 | 0. 로컬 fetch·웹소켓·localhost 는 서버에 닿음 |
| 대조군: 규칙 비움 + 같은 페이지 | 90초 | 249 + `8.8.8.8:80` 22. `cdn.example.com` 잡음 |

Pi 패키지 읽기(설치 안 함, `archive.raspberrypi.com`): `chromium` 156 래퍼 `:157-158` 이 `--enable-remote-extensions` 조건, `/etc/chromium/policies` 경로와 스위치 이름 있음. `rpi-chromium-mods` 20260211 이 `--enable-remote-extensions`. `wfplug-updater` 1.14 가 `pk_task_refresh_cache_async`. `rpi-connect` 2.14.0 유닛 4개. `network-manager` 1.52.1+rpt4 에 연결성 URI 없음. `bcm2712_defconfig` `CONFIG_DUMMY=m`.

### 시계 (`infra/offline-lockdown.md:191`)

- 제품 동작: 영향 없음. 벽시계는 `sent_at_ms` 값으로만 넣는다(`backend/control/floor.py:17`, `grep sent_at_ms`).
- 같은 단말 안: 영향 없음. `mono_ns`(`backend/contract/eventlog.py:70`).
- `e2e_demo/report.py` 의 `net_ntp`·`total_ntp`·`offset`(`:160,167,178`): 믿을 수 없다. `net_rtt`·`total_rtt`(`:161,177`)는 쓴다.
- -183 `utt_trace` 의 `total_raw`·`net_raw`: 믿을 수 없다. `net`·`total` 은 양방향 지연으로 시계 차를 추정하므로 쓴다(`clock.py`, -183 병합 전).
- 핫스팟에는 어차피 시간 서버가 없다. 달라지는 곳은 개발망이다. `apply` 한 단말은 SSAFY_202 에서도 시계를 안 맞춘다.
- 크기: NTP 켠 10/30 측정에서 시계 차 −9.4 ms, 망 12 ms(`tickets/S15P31E111-141.md:36`).
- -183 의 "세션 동안 시계 차 일정" 가정: 도중에 뛰는 일은 사라진다. 벌어지는 속도는 안 쟀다.

## AC 별

| AC | 상태 | 내용 |
|---|---|---|
| 끄는 항목 스크립트화(멱등) + 확인 절차 | **끝남(컨테이너), Pi 미확인** | `offline_lockdown.sh`. 멱등·되돌리기를 진짜 systemd 에서 확인. Pi OS 위에서는 안 돌렸다 |
| 외부 망 끊고 진행자 무선망만으로 시나리오 → 0건 (T-OPS-02) | **안 끝남. Pi 필요** | 도구와 절차만 있다. 아래 명령 |
| 개발망 프로필 처리 방침(D-73) 반영 | **끝남(문서·스크립트), T-NET-14 는 Pi 필요** | `--profiles`, `offline-lockdown.md:174`, `os-install.md` 정정. 사용자 확인 대기 |

### Pi 에서 확인할 명령

전체는 `infra/offline-lockdown.md:70`. 공용 Pi 라 먼저 알리고, 사람이 보는 터미널에서 친다.

```bash
# 노트북 (SSAFY_202)
bash infra/scripts/e111 deploy 1; bash infra/scripts/e111 deploy 2; bash infra/scripts/e111 deploy 3

# 단말마다
sudo apt-get install -y --no-install-recommends tcpdump; dpkg-query -W tcpdump
bash ~/e111/infra/scripts/offline_lockdown.sh apply
bash ~/e111/infra/scripts/offline_lockdown.sh status
sudo reboot

# 1단계. 진행자 무선망에 다 붙은 뒤 단말마다 (부팅 요청은 못 본다)
sudo nohup bash ~/e111/infra/scripts/offline_capture.sh run 30 > ~/capture.log 2>&1 &
systemctl --user stop e111-kiosk; rm -rf "/run/user/$(id -u)/e111-kiosk"; systemctl --user start e111-kiosk
# T-E2E-01 을 돌리고 30분 뒤
cat ~/e111-capture/*/verdict.md

# 2단계 정식. -62·-63 병합 뒤
bash ~/e111/infra/scripts/offline_lockdown.sh apply --profiles
sudo bash ~/e111/infra/scripts/offline_capture.sh arm 30
sudo reboot
# T-E2E-01 뒤 진행자 무선망으로 들어와
cat ~/e111-capture/*/verdict.md

# 시계·연결성·netplan·dummy
timedatectl; dpkg-query -W fake-hwclock; cat /sys/class/rtc/rtc0/since_epoch
/usr/sbin/NetworkManager --print-config | grep -A3 '^\[connectivity'
nmcli -f NAME,AUTOCONNECT,AUTOCONNECT-PRIORITY con show
modinfo dummy | head -1

# T-NET-14: SSAFY_202 가 잡히는 곳에서 진행자 무선망을 끄고 1분 뒤 켠다. 참여자가 우리 SSID 로만 돌아와야 한다

# 끝나면
bash ~/e111/infra/scripts/offline_lockdown.sh revert; sudo nmcli con up SSAFY_202
```

끝나는 조건: 3대 모두 `verdict.md` 가 `통과` 이고 확인 신호 2/2.

## 지시·문서와 다른 곳

- 끄는 항목을 5개에서 더했다. `e111-logship`(1분마다 EC2 로 rsync. 안 끄면 AC2 가 깨진다), `packagekit`(SRS §7.1 의 "업데이트 알림"), `wayvnc`(Jira 배경). 지시문 항목은 다 있다.
- `infra/os-install.md:142` 의 "지운다" 를 D-73 추천안으로 바꿨다. 범위 안이라고 봤다.
- Jira 라벨은 `infra-chore` 인데 브랜치는 사용자가 정한 `infra-feature` 다. 브랜치에 맞춰 커밋했다.
- 코드 주석·`infra/monitoring/README.md:267` 의 시계 설명은 그대로 뒀다. 범위 밖이다.

## 겹침과 넘길 것

- -62(`a8e955c`)와 충돌은 `infra/scripts/README.md` 하나다. 둘 다 끝에 절을 덧붙였다. 둘 다 남기면 된다. `git merge-tree` 로 확인.
- -62 의 `e111-sta` 는 기본 경로를 안 받는다. 캡처는 자동으로 dummy 를 쓴다. `wifi_profiles.sh check` 는 일부러 `1.1.1.1` 로 나가므로 캡처 중에 돌리지 않는다(문서에 적음). 우선순위 100 은 같은 값이다.
- `.gitlab-ci.yml:41` 의 pytest 경로에 `infra/scripts` 가 없다. -181 이 고치는 중이라 안 건드렸다. -181 뒤 한 단어 더한다. `bash -n` 은 `:17` 의 글로브로 새 스크립트도 돈다.
- `backend` 코드는 안 바꿨다.

## 확인하지 않은 것

- Pi OS arm64 위 전부. T-OPS-02 실측, T-NET-14. Chromium 조회 수는 x86·headless 값이고 Pi 는 wayland 다. 고정표의 155 는 저장소에 없어 156 으로 쟀다.
- 진짜 무선·핫스팟에서 캡처. 진짜 `rpi-connect`·`wayvnc` 바이너리(유닛 파일만 넣었다). PackageKit 실제 동작.
- Pi 의 `/etc/chromium.d` 실제 내용, 연결성 검사 설정 유무, tcpdump 유무, fake-hwclock·RTC 배터리 유무.
- netplan 이 만든 프로필에서 `autoconnect no` 가 재부팅 뒤 남는지.
- 전원 차단 뒤 시각, 시계 차가 벌어지는 속도.
- T-E2E-01 전체 경로. 화면 앱 실제 빌드로 잰 외부 참조(N-01-R3). 컨테이너 페이지는 내가 만든 표본이다.
- 시험은 노트북에서 약 3분 걸린다(`infra/scripts/tests`). 다른 세션과 함께 돈 값이다.

## 측정 중 내 실수

- `k-final` 캡처가 도는 중에 `offline_capture.sh` 를 제자리에서 고쳐 캡처가 두 번 시작됐다. 첫 15분을 측정값으로 쓴다. 두 번째는 끝나기 전에 지웠고 쓰지 않는다. `lab/chromium/k-final.NOTE.txt`.

## 정리한 것

컨테이너 `e111-s65-*`, 이미지 `e111-s65-lab`·`e111-s65-sysd`·`koalaman/shellcheck` 를 지웠다. `debian:trixie` 는 다른 세션(-67)도 쓸 수 있어 뒀다. 노트북 시스템 설정은 바꾸지 않았다. Pi·EC2 에 접속하지 않았다. Jira·GitLab 에 쓰지 않았다.

## MR 초안 (관제 세션이 diff 를 읽은 뒤 올린다)

제목: `[infra-feature] 외부 접속 차단: 끄기·되돌리기와 0건 측정 도구 (S15P31E111-65)`

리뷰어 `ljb8512` · 마일스톤 M4 · 라벨 ~infra ~feature · `open-mr.sh --reviewer ljb8512 --milestone M4 --estimate 2h`

```markdown
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-65
- 관련 요구사항: N-01-R1·R4, N-01-AC1, F-14-R12, D-73, T-OPS-02, T-NET-14

## 작업 내용

- `infra/scripts/offline_lockdown.sh` 추가. plan(기본)·apply·status·revert. 시간 동기, apt 타이머, 패널 업데이트 알림, Pi Connect, VNC, NM 연결성 검사, 로그 운반기를 끈다. mask 와 전 상태 기록으로 인터넷 없이 되돌린다.
- `--profiles` 는 D-73 이다. 우리 SSID 밖 Wi-Fi 의 자동 접속을 끄고 우리 STA 를 100 으로 둔다. 공용 Pi 의 SSH 를 끊지 않도록 따로 뒀다.
- `infra/scripts/offline_capture.sh`, `offline_judge.py` 추가. tcpdump·ss·journalctl 로 잡고 통과·실패·판정 불가로 가른다. `arm` 은 다음 부팅에 NetworkManager 보다 먼저 시작한다.
- `infra/scripts/kiosk.sh`: Chromium 이 화면 앱 주소 밖의 이름을 풀지 않는다(`--host-resolver-rules`). **화면 앱에 영향이 있는 변경이다.**
- `infra/offline-lockdown.md` 추가. 절차, Chromium 실측, D-73, 시계 영향. `os-install.md`·`version-pin.md`·README 를 맞췄다.

## 완료 조건 (AC)

- [x] 끄는 항목 스크립트화(멱등) + 확인 절차 (컨테이너 확인, Pi 미확인)
- [ ] 외부 망 끊고 진행자 무선망만으로 시나리오 → 외부 DNS·접속 0건(T-OPS-02). **Pi 측정 전. 도구와 절차만 있다**
- [x] 개발망 프로필(SSAFY_202 등) 처리 방침(D-73) 반영 (T-NET-14 는 Pi 필요)

## 검증

- `pytest backend eval/asr/test_metrics.py infra/monitoring infra/scripts -q`: 1282 passed, skip 0, warning 4(기존 test_gpio_led). 전용 mosquitto.
- 진짜 systemd 257·NetworkManager 1.52.1·tcpdump 컨테이너(Debian trixie x86_64, Pi OS 아님): 끄기 전 외부 DNS 40건, 끈 뒤 부팅 캡처 0건, revert 복귀.
- 같은 컨테이너에서 dummy 경로 없이 재면 0 packets. 그래서 도구가 dummy 기본 경로를 만든다.
- Chromium 156 headless: develop 378건, 플래그 9개 322건, 정책 266건, 둘 다 238건, 이름 풀이 규칙 0건(15분). fetch·웹소켓·localhost 는 서버에 닿았다.
- 돌연변이 19개 19개 fail. shellcheck 지적 0.

## 리뷰 포인트

- `kiosk.sh` 규칙이 화면 앱의 다른 주소 접근을 막지 않는지. `E111_KIOSK_URL` 의 주소는 자동으로 뺀다.
- 규칙이 화면 앱의 외부 참조(N-01-R3)를 캡처에서 가린다. 찾는 절차는 `offline-lockdown.md` §4 끝이다.
- `offline_judge.py` 저널 패턴이 넓거나 좁지 않은지.
- D-73 을 SRS 추천안으로 적었다. Chromium 정책 파일은 SRS 와 달리 넣지 않았다.
- `.gitlab-ci.yml` 은 -181 이 고치는 중이라 `infra/scripts` 시험을 CI 에 넣지 않았다.

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [ ] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)

/assign me
/label ~infra ~feature
/milestone %"M4 버튼·LED·무선망"
/estimate 2h
```

충돌: -62 가 먼저 병합되면 `infra/scripts/README.md` 끝을 둘 다 남겨 rebase 한다.

[^1]: `infra/scripts/kiosk.sh:57-59,66`
    ```bash
    APP_HOST="$(printf '%s' "$URL" | sed -E 's#^[a-z]+://(\[[^]]*\]|[^/:]*).*#\1#')"
    NO_OUTSIDE="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"
    case "$APP_HOST" in 127.0.0.1|localhost|"") ;; *) NO_OUTSIDE="$NO_OUTSIDE, EXCLUDE $APP_HOST" ;; esac
    --host-resolver-rules="$NO_OUTSIDE" \
    ```
[^2]: `infra/scripts/offline_judge.py:257-260`
    ```python
    if r.canary_sent < 1 or r.canary_seen < r.canary_sent:
        r.problems.append(f"확인 신호가 캡처에 다 안 보인다 ({r.canary_seen}/{r.canary_sent}). tcpdump 가 죽었거나 경로가 없다")
    if meta.get("route") not in ("default", "probe"):
        r.problems.append(f"기본 경로가 없다 (route={meta.get('route', '')!r}). 외부 시도가 패킷 없이 소켓에서 끝나 캡처에 안 보인다")
    ```

DONE
