> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# S15P31E111-67 결과 (2026-11-06)

## 결론

`infra/portability.md` 표와 `setup_base.sh` OS 감지를 끝내고 커밋했다(6c96001, fb07a1f). push·MR·Jira 쓰기는 안 했다. 표는 x86_64 컨테이너 3종 실측이다. arm64 실기는 안 돌렸고, 그 칸은 미확인이다.

찾은 것 하나가 중요하다. **Python 3.11·3.12 에서는 backend lock 도 설치되지 않는다.** 그래서 Debian bookworm·Ubuntu 24.04 에서는 lock 대로 백엔드가 뜨지 않는다.

## AC 별 상태

| AC | 상태 | 남은 것 |
|---|---|---|
| `infra/portability.md` 표 (됨/안 됨/미확인 + 차이점) | 끝남 | 없음. arm64 칸은 미확인으로 적었다 |
| `setup_base.sh` OS 감지·미지원 경고 | 끝남 (시험 20 passed) | 기준 단말 `--check` 는 Pi 필요 (표 7절 A) |
| 타 OS 1종에서 실제 설치 1회 | **컨테이너만 끝남. 닫지 않았다** | arm64 실기는 Pi 필요 (표 7절 B). 컨테이너로 닫을지는 사용자가 정한다 |

Jira 제목의 "CI 설치 검증" 은 AC 에 없고 이번 범위도 아니다(`.gitlab-ci.yml` 읽기만). 안 했다.

## 근거

명령: `bash infra/scripts/portability_test.sh --out runs` . 출력: `runs/summary.txt`, `runs/<OS>/<단계>.log`.

| 단계 | Debian trixie (3.13.5) | Debian bookworm (3.11.2) | Ubuntu 24.04 (3.12.3) |
|---|---|---|---|
| 깃발 없이 실행 | rc=1 멈춤 | rc=1 멈춤 | rc=1 멈춤 |
| `--check` (깃발 있음) | rc=2 | rc=2 | rc=2 |
| 1회 설치 | rc=0, lgpio 2개 빠짐, lock 됨 | rc=0, lgpio 2개 빠짐, lock 실패 | rc=0, lock 실패 |
| 2회째 | 상태 같음, 바뀐 것 없음 | 같음 | 같음 |
| MQTTv5 자가진단 | 통과 | 통과 | 통과 |
| `/healthz`, lock venv | 됨 | 안 됨 | 안 됨 |
| `/healthz`, 해시 없는 venv | 됨 | 됨 | 됨 |
| `pytest backend` | 1133 passed, 1 skipped | 5 failed, 1128 passed, 1 skipped | 1133 passed, 1 skipped |
| 사용자 유닛 | active, `/healthz` 응답 | 안 됨 (lock) | 안 됨 (lock) |
| 참여자 전환 | 브로커 꺼짐 | 꺼짐 | 꺼짐 |
| 되돌리기 | rc=0 | rc=0 | rc=0 |

- lock 실패 원문: `ERROR: In --require-hashes mode, all requirements must have their versions pinned with ==. These do not: typing_extensions>=4.4 ... (from aiohttp==3.14.5` (`runs/noble/install-moderator.log`). lock 은 Python 3.13 대상이다(`backend/requirements.lock.txt:3`).
- arm64 휠 대조, 해시 검증, 설치 안 함: Python 3.13 은 backend 16개·gemma 41개를 받았다. 3.11·3.12 는 둘 다 실패(`runs/<OS>/locks-aarch64.log`).
- arm64 저장소 목록: `python3-lgpio` 는 일반 Debian 에 없고 Pi OS·Ubuntu 에 있다(`apt-metadata-arm64.txt`).
- bookworm 5 failed: `math.sumprod` 없음 4개(`backend/tools/e2e_demo/audio_span.py:25`), `.js` 형식 1개(`backend/tests/test_httpd.py:84`).
- 노트북 WSL `--check`: `판정: 설치 안 함`, `exit=1`, `/etc` 그대로(`laptop-wsl-check.txt`).
- 시험: 구현 전 17 failed → 구현 뒤 20 passed(`pytest-os-detect.txt`). `infra/scripts/tests` + `infra/monitoring` 42 passed. `bash -n` 전체 통과. shellcheck 0.10.0 은 일회용 컨테이너에서: note 1건(SC1091), develop 판에도 있는 종류.
- 격리: `--privileged` 없음. 컨테이너 `/proc/sys` 는 ro. 노트북 binfmt 목록은 실행 뒤에도 `WSLInterop python3.12 register status`. 이 스토리의 컨테이너·이미지 0개.

코드[^1][^2]

## 스토리 전제 중 사실과 다른 곳

- 배경의 "CI portability 잡 이미 녹색" 은 맞다. 다만 설치 검증이 아니다. 잡은 읽기 전용 스크립트만 돌린다(`.gitlab-ci.yml:119-123`). 잡 856900·856901 은 `mosquitto pkg=- svc=-`, `venv_mod no` 를 찍고 성공했다(`ci-portability-job-*.log`). bookworm 잡은 없다.
- 옛 `setup_base.sh` 의 경고는 "(계속)" 이었지만 일반 Debian 에서는 1단계에서 죽었다. 지금은 실제로 계속 간다.

## 같이 알릴 것

- 기준 OS 동작 변경: 멈추는 조건은 같다. 메시지만 달라졌다. 새 옵션 없이 부르는 `deploy.sh:88` 은 그대로 돈다. 실기로 확인하지는 않았다(7절 A).
- 내 첫 판단 두 개가 틀렸고, 실측으로 고쳤다. `pip download --no-deps` 대조는 backend lock 을 "됨" 으로 보였다. 첫 실측기의 `user-units` 전체 실패는 OS 가 아니라 이미지에 `libpam-systemd` 가 없어서였다.
- `infra/scripts/tests` 는 CI 에 안 잡힌다. `test-backend` 경로는 `.gitlab-ci.yml:41` 이다. `.gitlab-ci.yml:129` 주석의 `docs/portability.md` 도 옛 경로다. -181 이 이 파일을 고치고 있어 건드리지 않았다. -181 뒤에 고친다.
- `setup_base.sh` 가 까는 `python3-rpi-lgpio` 는 `infra/version-pins.txt` 에 없다. 안 고쳤다.
- `infra/README.md:3` 의 담당은 아직 손정민님이다. 지시문은 "끝낸 작업의 작성자는 그대로" 라서 안 고쳤다. 담당 줄을 바꿀지 사용자가 정한다.
- Jira 라벨은 `infra-test`, 브랜치·MR 은 `infra-docs` 다. Jira 는 안 건드렸다.
- `install_units.sh:58` 은 `USER` 가 없는 환경에서 `set -u` 로 죽는다. 로그인 셸에서는 생기지 않는다. 실측기에서 `USER` 를 준다. 안 고쳤다.
- 판정 표식 `/boot/firmware/issue.txt` 의 근거는 `infra/version-pin.md:19` 기록이다.
- 지운 것: 내가 받은 기반 이미지 3개(`debian:trixie-slim`, `debian:bookworm-slim`, `ubuntu:24.04`). 다른 세션 것으로 보이는 `debian:trixie`, `e111-s65-*` 는 그대로 뒀다. 워크트리 `.venv` 는 남겼다(gitignore).

## 확인하지 않은 것

- 기준 단말에서 `--check` 가 `기준 OS` 로 나오는지. 일반 사용자가 `issue.txt` 를 읽는지.
- arm64 실기 설치 전부. Pi OS bookworm, Ubuntu 24.04 arm64.
- `raspi-config` 단계, hostname 단계. Ubuntu `raspi-config` 에 `do_squeekboard` 가 있는지.
- GPIO·버튼·LED, 오디오, 무선망·핫스팟, 화면 앱 키오스크, 번역 모델(`install_model.sh`, `install_stt_models.sh`).
- 공유 러너가 `--cap-add SYS_ADMIN` 컨테이너를 허용하는지.
- 재부팅 뒤 동작. 컨테이너는 재부팅하지 않았다.
- `--privileged` 가 실제로 노트북 binfmt 를 바꾸는지. 의견으로 피했고 돌려 보지 않았다.

## Pi 에서 확인할 명령

`infra/portability.md` 7절에 복사해 쓸 수 있게 적었다. 사람이 자기 단말에서, 보이는 터미널로 친다.

```bash
# A. 기준 단말 판정 (노트북에서. 재시작 없음)
scp infra/scripts/setup_base.sh ssafy-NN@<단말 주소>:~/setup_base_check.sh
ssh ssafy-NN@<단말 주소> 'bash ~/setup_base_check.sh --check; echo "exit=$?"; rm ~/setup_base_check.sh'
# 기대: PiOS=yes, 판정: 기준 OS, 패키지 13개 모두 후보 있음, exit=0
```

## 기록

- 티켓: `~/1557591/job/projects/S15P31E111/tickets/S15P31E111-67.md` (README 목록 추가)
- 결정: `decisions/2026-11-06-setup-base-strict-only-on-base-os.md`, `decisions/2026-11-06-portability-container-no-privileged.md` (README 목록 추가)
- 시간: 표에 적지 않았다. 실측기 1회는 OS 하나에 212~247초.

## MR 초안 (관제 세션이 diff 를 읽은 뒤 올린다)

명령: `bash ~/.claude/skills/e111-workflow/scripts/open-mr.sh --reviewer ljb8512 --milestone M4 --title '타 OS 이식성 표와 setup_base.sh OS 감지'` . 초안 파일을 아래로 바꾼 뒤 `--apply`. 라벨은 브랜치에서 `infra`, `docs` 로 잡힌다. 예상 시간은 스크립트 기본 2h 다.

제목: `[infra-docs] 타 OS 이식성 표와 setup_base.sh OS 감지 (S15P31E111-67)`

```markdown
## 관련 이슈

- Jira: https://ssafy.atlassian.net/browse/S15P31E111-67
- 관련 요구사항: N-08

## 작업 내용

- infra/portability.md: OS 별 됨/안 됨/미확인 표, 차이점, 되돌리기, Pi 에서 확인할 명령
- setup_base.sh: OS 판정과 --check 미리보기. 기준 OS 만 실패에서 멈추고 다른 OS 는 경고하고 다음 단계로 간다
- portability_test.sh: Debian trixie·bookworm·Ubuntu 24.04 x86_64 컨테이너에서 setup_base.sh 를 실제로 돌린다

## 완료 조건 (AC)

- [x] infra/portability.md 매트릭스(됨/안 됨/미확인 + 차이점)
- [x] setup_base.sh OS 감지·미지원 경고
- [ ] 타 OS 1종에서 실제 설치 1회 — x86_64 컨테이너 3종은 됨. arm64 실기는 안 함 (portability.md 7절)

## 검증

- bash infra/scripts/portability_test.sh: 3종 모두 설치 rc=0, 2회째 상태 같음, MQTTv5 자가진단 통과, 되돌리기 rc=0
- pytest backend (컨테이너): trixie 1133 passed, bookworm 5 failed·1128 passed, Ubuntu 1133 passed
- .venv/bin/python -m pytest infra/scripts/tests infra/monitoring -q: 42 passed
- bash -n 전체 통과, shellcheck note 1건 (develop 과 같은 종류)
- Pi 실기 미실행. 기준 단말 --check 는 portability.md 7절 A

## 리뷰 포인트

- 기준 OS 경로가 전과 같은지: setup_base.sh 의 soft_fail 과 os_detect
- 기준 OS 판정 표식 /boot/firmware/issue.txt 를 일반 사용자가 읽는지 실기 미확인
- Python 3.11·3.12 에서 backend lock 이 실패한다. 기준 OS 는 3.13 이라 lock 은 안 고쳤다
- infra/scripts/tests 는 아직 CI 에 없다. .gitlab-ci.yml 은 -181 뒤에 고친다

## 체크리스트

- [x] 제목이 `[{분류}] {요약} (S15P31E111-N)` 형식이다
- [x] 라벨 2개(담당 1 + 분야 1), 마일스톤, 담당자(Assignee), 리뷰어(Reviewers)를 지정했다
- [ ] `/estimate`로 예상 시간을 적었고, 병합 전에 `/spend`로 실제 시간을 적는다
- [ ] 리뷰 승인 1명 (코드·문서 MR 모두)
```

MR 을 만든 뒤 Jira 를 사람이 `In Progress` 로 옮긴다.

[^1]: `infra/scripts/setup_base.sh:122` (fb07a1f). 기준 OS 만 멈춘다.
    ```bash
    soft_fail() { if [ "$OS_CLASS" = base ]; then die "$*"; fi; warn "$*"; SKIPPED+=("$*"); }
    ```
[^2]: `infra/scripts/setup_base.sh:90-92` (fb07a1f). x86_64 는 깃발 없이는 설치하지 않는다.
    ```bash
    if [ "$OS_ARCH" != aarch64 ]; then
      if [ -n "$E111_ALLOW_UNSUPPORTED" ]; then os_warn "aarch64 가 아니다: $OS_ARCH (E111_ALLOW_UNSUPPORTED, 컨테이너 시험 전용)"
      else os_block "aarch64(64bit OS)가 아니다: $OS_ARCH. 단말이 아니다. ..."; fi
    ```

DONE
