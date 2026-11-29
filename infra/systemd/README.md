# systemd 유닛 · 부팅 순서 · 키오스크 (S15P31E111-64, WP-111 / WP-114)

전원만 켜면 사람 손 없이 백엔드와 화면 앱이 뜨고, 죽으면 다시 뜨게 한다. 관련 요구사항 §7.2, N-05-R3, F-11-R16, F-10-R11.

## 부팅 순서

```
전원 ─ systemd(시스템)
  ├─ NetworkManager ─ SSAFY_202 또는 핫스팟 프로필(-107)
  ├─ mosquitto.service            시스템 유닛. 진행자 단말만 enable (e111 role N moderator 가 켜고 끔). Restart=on-failure (Debian 기본)
  └─ lightdm ─ 자동 로그인 ssafy-0N ─ labwc(rpd-labwc) ─ wayland-0 소켓
        └─ user@1000 (사용자 매니저, default.target)
             ├─ e111-backend.service   ~/e111/venv-backend/bin/python -m main --gpio   (backend/, device.json 에서 번호·역할)
             │     브로커에 스스로 1·2·4·8초로 다시 붙는다(F-12-R9) → 순서 의존 없음. Restart=on-failure 6초
             └─ e111-kiosk.service     kiosk.sh: wayland-0 기다림(≤60초) → 터치 매핑 맞춤(touch_map.sh, -69) → /healthz 잠깐(≤20초) → chromium --kiosk
                   백엔드 응답 없으면 대기 화면(infra/kiosk/waiting.html)이 2초마다 폴링하다 화면 앱으로 넘어감. Restart=always 1초
```

- 전부 **사용자 유닛**이라 설치·재시작에 sudo 가 필요 없다(단말 sudo 는 비밀번호를 묻는다, version-pin.md). `deploy.sh` 가 재시작하는 유닛 이름은 `e111-backend.service`(DEPLOY_UNITS 로 바꿈).
- 사용자 이름을 적지 않는다: 유닛은 `%h`, 스크립트는 `$HOME`(os-install.md 규칙).
- 백엔드는 지금 HTTP 서버가 없다(10/30, backend/ 에 healthz 없음). `/etc/e111/common.json` 의 `backend.port`·`healthz`(기본 8000, /healthz, device-config.md §4)가 생기면 kiosk.sh 가 그대로 쓴다. 화면 앱 주소도 아직 없어서 `~/.config/e111/kiosk.env` 의 `E111_KIOSK_URL` 로 준다. 그때까지는 대기 화면이 뜬다.
- LLM 은 별도 유닛이 아니다. `ai/src/interp/mt/gemma.py` 가 `litert_lm.Engine` 을 백엔드 프로세스 안에서 연다(`litert-lm serve` 안 씀). 분리가 필요해지면 `litertlm-pi5-setup.md` §2.7 초안으로.

## 파일

| 파일 | 역할 |
|---|---|
| `infra/systemd/e111-backend.service` | 백엔드. `ExecStopPost` 가 `device/gpio_led.py --off` 로 LED 를 한 번 더 끈다(kill -9 대비). `EnvironmentFile=-~/.config/e111/backend.env` 의 `E111_BACKEND_ARGS` 로 인자 추가 |
| `infra/systemd/e111-kiosk.service` | 키오스크. `~/.config/e111/kiosk.off` 가 있으면 안 뜬다(개발 중 데스크톱 쓸 때). `kiosk.env` 로 URL·대기 초·플래그 |
| `infra/scripts/kiosk.sh` | 유닛의 ExecStart. 소켓·healthz 대기 뒤 `exec chromium --kiosk --ozone-platform=wayland …`, 프로필은 `$XDG_RUNTIME_DIR/e111-kiosk`(tmpfs, 부팅마다 새것) |
| `infra/scripts/touch_map.sh` | kiosk.sh 가 소켓을 찾은 뒤 부른다. `~/.config/labwc/rc.xml` 의 `<touch mapToOutput>` 을 connected 인 HDMI 포트로 맞추고 labwc 에 SIGHUP(-69). 손으로 `e111 touch N`. 자세히는 `infra/scripts/README.md` |
| `infra/kiosk/waiting.html` | 대기 화면(480×320). 단말 번호 + "화면 앱 준비 중", healthz 응답 오면 `location.replace(url)` |
| `infra/scripts/install_units.sh` | 설치(`~/.config/systemd/user/`, enable, 시작, linger) · `--status` · `--remove` · `--no-kiosk`. idempotent |
| `infra/scripts/deploy.sh --units`, `e111 units N […]` | 노트북에서 위 스크립트 실행 |

## 설치 (단말마다 한 번)

```bash
# 노트북에서
bash infra/scripts/e111 deploy 1 --units        # 코드 배포 + 유닛 설치·enable·시작
bash infra/scripts/e111 units 1 --status        # 확인
bash infra/scripts/e111 role 1 moderator        # device.json 이 없으면 먼저. 진행자는 mosquitto 도 켠다(sudo)
```
`device.json` 이 없으면 백엔드는 "단말 번호 없음"으로 끝나고 6초마다 다시 뜬다(설치 스크립트가 경고한다). 첫 부팅 oneshot(-68)이 생기면 그쪽이 만든다.

백엔드 venv 는 `~/e111/venv-backend`(backend/main.py 머리말과 같다). 10/30 1호기에는 paho 만 들어 있어서(10/22 만든 것) 한 번 채워야 한다. 설치 스크립트가 `import aiohttp, gpiozero, paho, sounddevice`(venv 안에서 오는가까지)와 핀 공장(`LGPIOFactory` 로 잡히는가, -233)을 확인하고 모자라면 아래 명령을 알려 준다. `--force-reinstall` 은 venv 가 apt 패키지를 보기 때문에 붙인다 — 없으면 apt 와 같은 판(colorzero 2.0)을 pip 가 해시 없이 넘긴다. `--ignore-installed` 는 venv 의 옛 판 위에 덮어 써서 dist-info 가 둘 남는다. `install_units.sh --check` 는 이 확인만 하고 모자라면 exit 1 로 끝난다(deploy.sh 검증이 부른다):
```bash
PIP_CONFIG_FILE=/dev/null ~/e111/venv-backend/bin/pip install --require-hashes --force-reinstall -r ~/e111/backend/requirements.lock.txt
```
(`libportaudio2` 는 apt, setup_base.sh 1/6. 핀 공장 lgpio 도 apt(`python3-lgpio`)다. PyPI 에 cp313 aarch64 휠이 없어 lock 에 못 넣으므로 venv 는 `python3 -m venv --system-site-packages ~/e111/venv-backend` 로 만든다(setup_base.sh 4/6 과 같다, -233). 이미 있는 venv 가 `include-system-site-packages = false` 면 설치 스크립트가 플래그 한 줄을 바꾸는 명령과 다시 만드는 명령을 같이 알려 준다. 공장을 못 잡으면 백엔드는 버튼·다이얼·LED 없이 돈다 — requirements.txt 주석.)

## 검증 절차 (AC)

| # | AC | 방법 | 기대 | 10/30 1호기 결과 |
|---|---|---|---|---|
| 1 | 유닛 세트 + deploy.sh 가 재시작하는 이름 확정 | `e111 units N --status`, `e111 deploy N` 출력 | 두 유닛 enabled, deploy 가 `재시작: e111-backend.service` | ✅ `e111 deploy 1 --units` 로 설치, 두 유닛 enabled·active, linger yes |
| 2 | 재부팅 뒤 사람 조작 없이 화면 앱 전체 화면 | `sudo reboot` → 화면 보기, `journalctl --user -b -u e111-kiosk` | Chromium 전체 화면(대기 화면 또는 앱). 로그에 `화면: …` 한 줄 | ⏳ 미실시 — 1호기 HDMI 연결 미확인(wlr-randr NOOP-1). 화면 붙인 뒤 |
| 2' | Chromium kill 후 재기동 | `pkill -x chromium` (⚠️ `pkill -f 'chromium.*--kiosk'` 는 ssh 로 보낸 셸 자신도 죽인다) | 1~2초 뒤 다시 뜸. `systemctl --user show e111-kiosk -p NRestarts` 증가 | ✅ 11:38:00 kill → 11:38:01 재시작(counter 2) → 11:38:21 화면. 20초는 healthz 대기(백엔드 HTTP 없음) |
| 3 | SIGTERM 시 빠른 종료 | `time systemctl --user stop e111-backend` | 1초 안팎(offline 발행 후 끝, D-17). 5초 넘으면 SIGKILL 이 들어간 것 → 로그 확인 | ✅ real 0.223s |
| 3' | Restart=on-failure | `systemctl --user kill -s KILL e111-backend` | 6초 뒤 active 로 돌아옴. `systemctl --user stop` 은 다시 안 뜸 | ✅ RestartSec=6(81aa5eb) 14:24:27.26 SIGKILL → 14:24:33.40 재시작(6.1초, counter 1) → 14:24:33.63 접속. 1호기 브로커 `device/+/presence` 구독에 **offline → online** 순서로 찍힘(Will 이 나감). RestartSec=3 이던 11:38 에는 3초 만에 떠서 이 확인이 없었다 |
| 4 | 화면 꺼짐·squeekboard 안 뜸 (T-UI-09) | `--status` 의 `화면 자동 꺼짐: 끔(1)`, `squeekboard: 끔(2)`, 프로세스 없음 + 10분 뒤 화면 켜져 있는지 눈으로 | setup_base.sh 5/6 이 맞춘 값 그대로 | ✅ 설정값·프로세스 없음 확인. 눈으로 보는 10분 확인은 화면 붙인 뒤 |

브로커 교체 실측(10/30): 손으로 띄운 mosquitto 를 내리고(11:24:36 백엔드 "연결 끊김") 서비스로 켜자(11:26:30) 백엔드가 11:26:35 스스로 다시 붙었다. 유닛에 브로커 순서를 안 건 설계대로다.

### 10/30 실측 (1호기, SSH 읽기만)
- 세션: LightDM 자동 로그인 `ssafy-01` → `rpd-labwc`, `labwc -m`. 사용자 매니저 환경에 `WAYLAND_DISPLAY=wayland-0`·`DISPLAY=:0` 이 들어 있고 `graphical-session.target` 은 inactive(labwc-pi 가 안 올림) → 유닛은 `default.target` 에 걸고 소켓을 기다리는 방식으로.
- `raspi-config nonint get_blanking`=1(끔), `get_squeekboard`=2(끔), squeekboard 프로세스 없음. `lwrespawn`·`wlr-randr`·`chromium 155`·`curl` 있음, `jq`·`tmux` 없음(그래서 kiosk.sh 는 python3 로 JSON 을 읽는다).
- `mosquitto.service` 는 Debian 유닛에 `Restart=on-failure` 가 이미 있다. 드롭인 안 만듦.
- 1호기에는 backend/ 와 device.json 이 아직 없고(10/22 배포본), wlr-randr 가 `NOOP-1` 만 보여 HDMI 연결 상태는 미확인. 2·3호기는 안 봤다.

## 미확인 · 다음
- [ ] 재부팅 시험(AC 2)과 10분 화면 확인(AC 4)은 1호기에 화면을 붙인 뒤. RestartSec=6 은 10/30 14:24 1호기에서 offline→online 확인. 나머지는 10/30 통과(위 표)
- [ ] 백엔드 HTTP 가 없는 동안은 Chromium 이 다시 뜰 때마다 healthz 를 20초 기다린다. 길면 `kiosk.env` 에 `E111_KIOSK_WAIT_S=5`
- [ ] `e111 ssh N '명령'` 은 tty 가 없어 sudo 가 안 된다 → sudo 는 `ssh -t user@host '…'` 로. (`e111 role` 은 -t 를 쓴다)
- [ ] 화면 앱 주소·백엔드 HTTP(healthz) — 이정범·화면 담당과. 정해지면 `common.json backend.*` 와 `kiosk.env` 에
- [ ] 진행자 브로커를 role 에 따라 자동으로 켜는 것(ADR-0005)은 sudo 가 필요해 이 티켓 밖. `e111 role` 이 그대로 담당
- [ ] 골든 이미지(-68)에서는 `kiosk.off`·`backend.env`·`kiosk.env` 가 없어야 한다. 체크리스트에 넣기

## 왜 RestartSec=6 인가 (!61 리뷰, 상해 실측)
백엔드가 죽고 Will Delay(`common.json link.will_delay_s`, 기본 5초, presence.py `WILL_DELAY`) 안에 다시 붙으면 브로커가 offline 을 보내지 않는다. 그러면 진행자는 발언자를 회수하지 않고, 새 프로세스는 같은 발언 차례에서 발화 번호를 1부터 세므로 받는 쪽이 앞 번호를 `버림: duplicate` 로 버린다(노트북 실측: kill -9 뒤 3.3초 재기동 → "셋·넷" 유실). 6초 이상이면 `presence offline` → `발언권 revoke disconnect` → 새 프로세스는 `대기` 로 시작해 유실이 없다. `will_delay_s` 를 바꾸면 RestartSec 도 그보다 길게 맞춘다.

Pi 에서 확인하는 법: 노트북에서 `e111 mqtt-tail 10.42.0.1`(또는 1호기 주소)을 띄워 두고 `systemctl --user kill -s KILL e111-backend` → `presence … offline` 이 찍힌 뒤 다시 `online` 이어야 한다.

## deploy.sh 와 unit (!61 리뷰)
unit 을 설치한 단말은 백엔드가 늘 active 라서, deploy.sh 는 "실행 중"이 아니라 **세션이 열려 있나**로 가른다: 브로커의 retained `e111/v1/floor/state` 에 `session_id` 가 있으면 중단(exit 3), 없거나 브로커가 없으면 진행한다. `--force` 는 세션 중에도 밀어 넣을 때만.
`e111 role N …` 은 device.json 을 바꾼 뒤 `systemctl --user try-restart e111-backend` 를 해서 새 역할을 바로 읽게 한다(백엔드는 시작할 때만 읽는다).

## 1호기 ExecStopPost·GPIO (10/30)
stop 때마다 `gpio_led.py --off` 가 돌아 `껐다 · 핀을 잡았나: False` 를 남긴다. `~/e111/venv-backend` 에 lgpio 가 없어서다(`from gpiozero.pins.lgpio import LGPIOFactory` → ModuleNotFoundError, venv 는 system-site-packages 아님). 버튼·다이얼도 "핀을 하나도 못 열었다" 로 돌고 있다. → **S15P31E111-233 에서 `--system-site-packages` 로 정했다** (lock 에 lgpio 를 넣는 길은 PyPI 에 cp313 aarch64 휠이 없어 막혀 있다). 설치 안내 명령에 플래그를 넣었고, `install_units.sh` 점검과 deploy.sh 검증이 `LGPIOFactory` 로 잡히는지 본다. 이미 있는 venv 는 스크립트가 안 바꾼다 — 단말마다 플래그를 바꾸거나 다시 만든다(위 「설치 (단말마다 한 번)」 절).
