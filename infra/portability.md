# 타 OS 이식성 표

| 항목 | 내용 |
|---|---|
| 작성 | 2026-11-06 김상해 (인프라) |
| 스토리 | S15P31E111-67 · N-08 · 멘토 10/20 "다른 OS에도 이식 가능한지" |
| 기준 OS | Raspberry Pi OS 64-bit trixie, Pi 5 ([version-pin.md](version-pin.md)) |
| 원본 | `bash infra/scripts/portability_test.sh`. x86_64 컨테이너, 2026-11-06 실측, 2026-11-10 develop(35a1393) 위에서 다시 잼 |

## 지금 상태

단말은 기준 OS만 쓴다. 명세가 "Raspberry Pi OS (64-bit) 전 단말 동일 이미지"로 정했다. 이 표는 다른 OS로 옮기면 어디까지 되는지를 적는다.

- 다른 OS에서 브로커·venv·백엔드까지 돌려 봤다. 모두 x86_64 컨테이너다.
- Python 3.13 이면 backend lock이 그대로 설치된다. Debian trixie 컨테이너는 사용자 유닛까지 됐다.
- Python 3.11·3.12 는 lock 설치가 실패한다. lock을 그 Python에서 다시 만들어야 한다.
- Python 3.11 에서는 마이크 블록이 받아 적기로 가지 않는다(4절). develop 에 -197 이 들어온 뒤 생겼고, 11/10 다시 재서 찾았다.
- 일반 Debian 저장소에는 lgpio가 없다. Pi 5의 버튼·LED는 lgpio로만 돈다.
- arm64 실기에서는 안 돌렸다. 통역 전체(모델·오디오·버튼·무선망·화면 앱)가 다른 OS에서 도는지는 미확인이다.

다음 할 일은 7절의 Pi 명령이다. 끝나는 조건은 arm64 실기 1회 결과가 1절 표에 들어가는 것이다.

표기: **됨** 돌려서 통과. **안 됨** 돌려서 실패. **미확인** 안 돌렸다.

## 1. OS 별 결론

| OS | 본 방법 | `--check` 판정 | 결론 |
|---|---|---|---|
| Pi OS trixie, Pi 5 (기준) | 단말 3대 기록 ([device-status.md](device-status.md)) | 미확인 (7절 A) | 기준 |
| Debian trixie, x86_64 | 컨테이너 실측 | 경고 (종료 2) | 제어부 됨. lgpio 없음 |
| Debian bookworm, x86_64 | 컨테이너 실측 | 경고 (종료 2) | lock 안 됨. lgpio 없음. 마이크 → 받아 적기 안 됨 |
| Ubuntu 24.04, x86_64 | 컨테이너 실측 | 경고 (종료 2) | lock 안 됨. 나머지 설치 됨 |
| Pi OS bookworm, arm64 | 저장소 목록·휠 대조만 | 미확인 | 미확인. Python 3.11 이라 lock 안 됨, 마이크 크기 재기 실패 |
| Ubuntu 24.04, arm64 | 저장소 목록·휠 대조만 | 미확인 | 미확인. Python 3.12 라 lock 안 됨 |
| 노트북 WSL2 Ubuntu 24.04, x86_64 | `--check` 실측 | 설치 안 함 (종료 1) | 단말이 아니다. 개발은 CLAUDE.md 4절 `.venv` |

## 2. 단계별 실측 (x86_64 컨테이너)

`setup_base.sh` 를 `E111_ALLOW_UNSUPPORTED=1`, backend lock 으로 돌렸다. 컨테이너 안에서 systemd 가 실제로 돈다.

| 단계 | Debian trixie | Debian bookworm | Ubuntu 24.04 |
|---|---|---|---|
| 깃발 없이 실행 | 멈춤 (x86 차단) | 멈춤 | 멈춤 |
| 1 apt 13개 | 11개 됨 | 11개 됨 | 13개 됨 |
| 2 mosquitto, MQTTv5 자가진단 | 됨 | 됨 | 됨 |
| 3 persistent journal | 됨 | 됨 | 됨 |
| 4 venv 생성 | 됨 | 됨 | 됨 |
| 4 backend lock 설치 | 됨 | 안 됨 | 안 됨 |
| 4 gemma lock 설치 | 안 됨 (x86) | 안 됨 | 안 됨 |
| 5 raspi-config 설정 | 건너뜀 | 건너뜀 | 건너뜀 |
| 5 Wi-Fi 절전 설정 | 파일만 씀 | 파일만 씀 | 파일만 씀 |
| 6 hostname | 미확인 | 미확인 | 미확인 |
| 같은 명령 2회 (멱등) | 같음 | 같음 | 같음 |
| 진행자 → 참여자 (브로커 꺼짐) | 됨 | 됨 | 됨 |
| 백엔드 `/healthz`, lock venv | 됨 | 안 됨 | 안 됨 |
| 백엔드 `/healthz`, 해시 없는 venv | 됨 | 됨 | 됨 |
| 백엔드 시험 (`pytest backend`) | 1628 통과 | 1606 통과, 22 실패 | 1628 통과 |
| 사용자 유닛 `e111-backend` | 됨 | 안 됨 (lock) | 안 됨 (lock) |
| 되돌리기 (6절) | 됨 | 됨 | 됨 |

시험 숫자는 11/10 develop(35a1393) 위의 값이다. 세 OS 모두 시험 3개를 건너뛴다. 컨테이너에 `ai/` 를 넣지 않아서(`backend/device/tests/test_play.py:47`), numpy 가 없어서다(`backend/device/tests/test_suggest_hold.py:746`, `:755`). 11/06 실측과 다른 칸은 시험 숫자뿐이다. 6 hostname 은 돌리지 않았다. 컨테이너의 `/etc/hosts` 는 바인드 마운트라 `sed -i` 가 단말과 다르게 움직인다.

## 3. arm64 미리 보기 (설치 안 함)

저장소 목록과 휠 해시만 봤다. 실제로 깔고 돌린 것이 아니다.

| 항목 | Pi OS trixie | Pi OS bookworm | Debian trixie | Debian bookworm | Ubuntu 24.04 |
|---|---|---|---|---|---|
| Python | 3.13 | 3.11 | 3.13 | 3.11 | 3.12 |
| `python3-lgpio` | 0.2.2 | 0.2.2 | 없음 | 없음 | 0.2.0.0 |
| `python3-rpi-lgpio` | 0.6 | 0.6 | 없음 | 없음 | 0.5 |
| `mosquitto` | 2.0.21 | 2.0.11 | 2.0.21 | 2.0.11 | 2.0.18 |
| `labwc` | 0.20.2 | 0.8.4 | 0.8.3 | 없음 | 0.7.1 |
| `chromium` | 있음 | 있음 | 있음 | 있음 | 없음 (snap) |
| `raspi-config` | 있음 | 있음 | 없음 | 없음 | 있음 |
| backend lock 휠 | 16개 받음 | 실패 | 16개 받음 | 실패 | 실패 |
| gemma lock 휠 | 41개 받음 | 실패 | 41개 받음 | 실패 | 실패 |

휠 대조는 Debian trixie·bookworm·Ubuntu 컨테이너의 Python·glibc 로 했다. Pi OS 칸은 같은 Python 인 Debian 칸의 결과다. Pi OS 저장소에는 `mosquitto` 가 없어 Debian 값을 적었다. 기준 OS 의 Python·`python3-lgpio`·`mosquitto`·`labwc` 값은 [version-pins.txt](version-pins.txt) 와 같다. `python3-rpi-lgpio` 는 그 표에 없어 저장소 값을 적었다.

## 4. 차이점과 이유

**Python 3.11·3.12 에서 backend lock 이 실패한다.** `aiohttp` 와 `aiosignal` 은 Python 3.13 미만에서 `typing_extensions` 를 더 요구한다. lock 은 Python 3.13 대상으로 만들었다(`backend/requirements.lock.txt:3`). 그래서 `--require-hashes` 가 거부한다.

```
ERROR: In --require-hashes mode, all requirements must have their versions pinned with ==. These do not:
    typing_extensions>=4.4 from ... (from aiohttp==3.14.5->-r .../requirements.lock.txt
```

옮기려면 그 Python 에서 `uv pip compile --generate-hashes` 로 lock 을 다시 만든다. 해시 없는 venv 로는 백엔드가 세 OS 모두 떴다. 코드가 아니라 lock 의 문제다.

**gemma lock 은 Python 3.13 aarch64 전용이다.** 1호기에서 받은 휠의 해시만 있다(`infra/gemma-translator/requirements.lock.txt:2`). 다른 Python 이나 x86_64 에서는 첫 C 확장 `cffi` 에서 해시 불일치로 멈춘다.

**일반 Debian 에는 lgpio 가 없다.** `python3-lgpio`, `python3-rpi-lgpio`, `raspi-config` 는 Pi OS 저장소에만 있다. Pi 5 는 lgpio 로만 돈다([version-pin.md](version-pin.md) 4절). 백엔드는 "핀을 하나도 못 열었다" 를 찍고 버튼 입력 없이 돈다.

**Ubuntu 24.04 apt 에는 `chromium` 이 없다.** `chromium-browser` 는 snap 전환 패키지다. `infra/scripts/kiosk.sh:38`·`:61` 은 `chromium` 을 바로 찾고 부른다. 화면 앱 키오스크는 미확인이다.

**Python 3.11 은 시험 22개가 실패한다. 17개는 단말 동작을 막는다.** `math.sumprod` 는 Python 3.12 부터 있다.
- 마이크 크기 재기가 `math.sumprod` 를 쓴다(`backend/device/mic_meter.py:109`, -197). `backend/device/device_b.py:1548` 가 이것을 받아 적기(`:1552`)보다 먼저 부른다. 그래서 블록마다 예외가 나고 받아 적기에 블록이 하나도 안 간다(`test_blocks_are_fed_to_the_transcriber`: `assert 0 == 5`). 17개.
- 노트북 도구 `backend/tools/e2e_demo/audio_span.py:25` 도 쓴다. 4개. 단말 동작과 상관없다.
- `.js` 형식이 `application/javascript` 로 나간다. 시험은 `text/javascript` 를 기대한다(`backend/tests/test_httpd.py:83`). 1개.

bookworm 으로 옮기려면 lock 과 함께 `mic_meter.py` 도 3.11 에서 돌게 바꿔야 한다. 기준 OS 는 Python 3.13 이라 이 표에서는 고치지 않는다.

**Wi-Fi 절전 설정은 파일만 확인했다.** 컨테이너에 NetworkManager 와 Wi-Fi 가 없다. NM 이 없는 OS 에서는 설정 파일만 남고 효과가 없다.

**Debian 일반 사용자 PATH 에 `/usr/sbin` 이 없다.** Ubuntu 에는 있다. `mosquitto` 를 PATH 로 찾는 시험은 Debian 에서 그냥 건너뛴다. `portability_test.sh` 는 시험을 돌릴 때 PATH 를 보탠다.

## 5. CI portability 잡이 증명하는 것

CI 잡은 설치를 하지 않는다. 녹색은 "읽기 전용 스크립트가 죽지 않았다" 는 뜻이다.

- 돌리는 것은 `pi_check.sh --pretty`, `version_check.sh --dump`, `python3 --version` 이다(`.gitlab-ci.yml:166-169`).
- 2026-11-06 잡 856900·856901 은 `mosquitto pkg=- svc=-`, `venv_mod no` 를 찍고 성공했다.
- `allow_failure: true` 이고, bookworm 잡은 없다.
- `.gitlab-ci.yml:175` 주석의 `docs/portability.md` 는 옛 경로다. 이 파일이 그 자리다.

OS 판정 시험(`infra/scripts/tests/test_setup_base_os.py`)은 `test-infra` 잡이 root 로 돌린다(`.gitlab-ci.yml:58-75`, -213). MR 에서는 `infra/scripts` 가 바뀔 때만 돈다. 시험은 가짜 `id` 로 일반 사용자를 흉내 낸다.

설치 검증은 `portability_test.sh` 가 한다. 이것은 아직 CI 에 없다. `--cap-add SYS_ADMIN` 컨테이너를 공유 러너가 허용하는지 미확인이다.

## 6. 미리보기와 되돌리기

미리보기는 쓰기·sudo·네트워크가 없다.

```bash
bash infra/scripts/setup_base.sh --check; echo "exit=$?"   # 0 기준 OS / 2 경고하고 진행 / 1 설치 안 함
```

기준 OS 에서는 패키지·lock 이 실패하면 멈춘다. 다른 OS 에서는 경고하고 다음 단계로 간다. 빠진 것은 요약의 「기준 OS 와 다른 것」에 적힌다. x86_64 는 `E111_ALLOW_UNSUPPORTED=1` 없이는 멈춘다. 이 깃발은 컨테이너 시험 전용이다. 노트북에서 켜면 노트북 설정이 바뀐다.

되돌리기는 시험용 카드·OS 에만 쓴다. 팀 단말은 되돌리지 않고 이미지를 다시 굽는다. 아래 명령은 세 컨테이너에서 확인했다. `<apt 설치 목록>` 에는 **첫 실행** 요약의 「apt 설치:」 줄을 넣는다. 원래 깔려 있던 패키지는 그 줄에 없다.

```bash
sudo systemctl disable --now mosquitto
sudo rm -f /etc/mosquitto/conf.d/e111.conf /etc/systemd/journald.conf.d/e111.conf /etc/NetworkManager/conf.d/e111-wifi-powersave.conf
sudo rm -rf /var/log/journal            # 쌓인 journal 도 지운다
sudo systemctl restart systemd-journald
rm -rf ~/e111/venv-backend              # 만든 venv 경로
sudo apt-get purge -y <apt 설치 목록>
sudo apt-get autoremove -y --purge
```

손으로 되돌리는 것: `raspi-config` 설정(국가·화면 꺼짐·squeekboard)과 `E111_HOSTNAME` 으로 바꾼 호스트 이름. 이 둘은 컨테이너에서 확인하지 않았다.

## 7. Pi 에서 확인할 명령

아직 안 했다. 노트북에서는 못 한다. 자기 단말에서, 사용자가 보는 터미널로 친다. `apt upgrade` 는 하지 않는다.

**A. 기준 단말이 기준 OS 로 판정되는지** (읽기 전용. `--check` 는 아무것도 안 바꾼다)

```bash
# 노트북에서. 배포·재시작 없이 스크립트 한 파일만 복사한다
scp infra/scripts/setup_base.sh ssafy-NN@<단말 주소>:~/setup_base_check.sh
ssh ssafy-NN@<단말 주소> 'bash ~/setup_base_check.sh --check; echo "exit=$?"; rm ~/setup_base_check.sh'
```

기대: `PiOS=yes`, `판정: 기준 OS`, `패키지 13개 모두 후보 있음`, `exit=0`. `PiOS=no` 이면 `/boot/firmware/issue.txt` 를 못 읽었거나 내용이 다른 것이다. 판정 코드를 고친다.

**B. 다른 OS 를 arm64 실기에서 1회** (예비 카드. 팀 단말 카드를 덮어쓰지 않는다)

예비 microSD 에 Ubuntu 24.04 arm64 나 Pi OS bookworm 을 굽고 Pi 5 에 꽂는다. 노트북에서 파일을 복사한다.

```bash
ssh <사용자>@<주소> 'mkdir -p ~/e111/backend'
scp infra/scripts/setup_base.sh <사용자>@<주소>:~/
scp backend/requirements.lock.txt <사용자>@<주소>:~/e111/backend/
```

단말에서 친다.

```bash
bash setup_base.sh --check; echo "exit=$?"     # 기대: 경고, exit=2
E111_ROLE=moderator E111_LOCK=~/e111/backend/requirements.lock.txt E111_VENV=~/e111/venv-backend bash setup_base.sh
E111_ROLE=moderator E111_LOCK=~/e111/backend/requirements.lock.txt E111_VENV=~/e111/venv-backend bash setup_base.sh   # 기대: 바뀐 것 없음
systemctl is-active mosquitto
python3 -c 'import lgpio; print(lgpio.__file__)'
```

결과를 1절과 3절에 적는다. 기대: 1~3단계와 mosquitto 는 됨, lock 은 `typing_extensions` 로 실패. Pi OS bookworm 이면 마이크 크기 재기도 실패한다(4절). 이 기대는 x86_64 와 저장소 목록에서 나온 것이다. 실기에서 달라지면 그 값을 적는다.

## 다시 재기

```bash
bash infra/scripts/portability_test.sh --out <폴더>      # 인터넷 필요. OS 하나에 약 4분
.venv/bin/python -m pytest infra/scripts/tests -q        # OS 판정 시험. 가짜 명령만 쓴다
```
