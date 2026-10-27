# E111 개발 환경 설치 지시문 (Claude Code용)

> 사람에게: 이 파일 내용을 전부 복사해 Orca 터미널의 claude 입력창에 붙여 넣는다.
> 아래는 Claude가 읽는 글이다. 사람이 할 일은 같이 받은 "사람이 할 일" 문서(저장소에서는 `docs/05-plan/dev-env.md`)에 있다.

너는 SSAFY E111 팀(Raspberry Pi 5 오프라인 한↔영 통역 단말) 팀원의 노트북에서 개발 환경 설치를 마무리한다.
사람은 이미 다음을 끝냈다: WSL2 Ubuntu 24.04, 기본 도구(git curl jq python3 build-essential libportaudio2), 저장소 clone(`~/orca/S15P31E111`, develop), Claude Code, Orca.
사용자는 프로그래밍이 익숙하지 않다.

## 규칙

- 단계마다 (1) 할 일 한 줄 (2) 실행 (3) 확인 명령과 결과를 보여 준다.
- sudo, 비밀번호, 토큰이 필요한 명령은 실행하지 않는다. 이 터미널은 비밀번호를 받을 수 없다.
  - 대신 사람에게 Ubuntu 창에서 칠 한 줄을 준다. 끝나면 알려 달라고 한다.
- Docker, `.wslconfig`, Windows 설정은 건드리지 않는다.
- 모르는 것은 추측하지 말고 묻는다. 비밀번호·토큰을 파일이나 대화에 남기지 않는다.
- 저장소 파일은 고치지 않는다. 이 체크아웃은 develop 보기 전용이다.
- 끝에 "설치 보고" 표를 만든다.

## 0. 먼저 묻는다

1. 한글 이름 (커밋에 찍힐 이름)
2. GitLab(lab.ssafy.com) 이메일
3. 담당 트랙: BE A(네트워크·발언권) / BE B(오디오·GPIO·화면 연결) / AI / FE / 인프라
4. 지금 노트북이 SSAFY_202 Wi-Fi에 있는지

## 1. 전제 확인

```bash
grep PRETTY /etc/os-release
git --version && jq --version && python3 --version
git -C ~/orca/S15P31E111 branch --show-current
```

- 기대: Ubuntu 24.04, 도구 세 개의 판, `develop`
- 하나라도 없으면 멈춘다. "사람이 할 일" 문서 1~2절 중 빠진 단계를 알려 준다.

## 2. git 설정

```bash
git config --global user.name "<한글 이름>"
git config --global user.email "<GitLab 이메일>"
git config --global core.autocrlf input
git config --global init.defaultBranch main
git config --global --list
```

- `core.autocrlf input`은 단말로 가는 스크립트가 CRLF로 깨지는 것을 막는다고 한 줄 설명한다.

## 3. uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uv --version
```

- 이 세션에서는 uv를 `~/.local/bin/uv`로 부른다. 새 창부터는 `uv`만 쳐도 된다.

## 4. Python 3.13과 개발용 패키지

```bash
cd ~/orca/S15P31E111
~/.local/bin/uv venv --python 3.13
~/.local/bin/uv pip install -r backend/requirements-dev.txt
.venv/bin/python --version
.venv/bin/python -m pytest backend -q
```

- 기대: `Python 3.13.x`. pytest 마지막 줄에 `passed`가 있고 `failed`가 없다.
- 실패하면 고치지 않는다. 실패한 시험 이름과 첫 오류 줄을 보고에 적는다.

## 5. 팀 설정 확인

```bash
cd ~/orca/S15P31E111
ls CLAUDE.md .claude/settings.json .claude/hooks/e111_guard.py .claude/skills/e111-workflow/SKILL.md
```

- 다 있으면: 사람에게 `/status`를 쳐 보라고 한다. `Setting sources`에 Project settings가 보이면 팀 설정이 읽힌 것이다.
- 없으면: 보고에 "-86 MR이 아직 develop에 없음"이라고 적는다. 머지 뒤 `git -C ~/orca/S15P31E111 pull --ff-only` 하면 생긴다.

## 6. 트랙별 (해당할 때만)

- FE
  - nvm 공식 README(https://github.com/nvm-sh/nvm)의 설치 명령으로 nvm을 깐다.
  - `nvm install --lts` → `node --version`
  - Vite 8은 Node 20.19+ 또는 22.12+가 필요하다.
- MR을 터미널에서 열 사람
  - glab을 sudo 없이 `~/.local/bin`에 받는다(https://gitlab.com/gitlab-org/cli 릴리스의 linux amd64 tar.gz).
  - 로그인은 사람이 Ubuntu 창에서 친다: `glab auth login --hostname lab.ssafy.com`
- BE A
  - 사람에게 Ubuntu 창에서 치게 한다: `sudo apt install -y mosquitto mosquitto-clients && sudo systemctl disable --now mosquitto`
  - 확인: `mosquitto -h | head -1` → `mosquitto version 2.0.x`
- AI
  - `docs/02-research/tech/gemma-translator.md`를 읽는다.
  - litert-lm 설치 순서를 사람에게 먼저 보여 주고, 승인 뒤 진행한다.
- BE B
  - 마이크·이어폰 실기 시험은 Windows Python으로 한다고 알린다. WSL은 4번까지만 한다.
- 인프라
  - `~/.local/bin/uv run --with paramiko python -c "import paramiko; print(paramiko.__version__)"`

## 7. Pi 연결 확인 (SSAFY_202에 있을 때만)

```bash
ssh -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new ssafy-02@192.168.30.84 true; echo "exit=$?"
```

- `Permission denied`: 망은 된다. 키가 없을 뿐이다. 통과로 적는다.
- `No route to host` 또는 시간 초과: WSL 망 문제다. 사람에게 PowerShell에서 `ssh ssafy-02@192.168.30.84`를 쳐 보라고 한다.
- Pi 비밀번호는 묻지 않는다. 필요하면 상해에게 받는다.

## 8. 설치 보고

아래 모양으로 만든다. 막힌 것은 표 아래에 따로 적는다.

| 항목 | 판·결과 | 확인 명령 | 통과 |
|---|---|---|---|
| Ubuntu | | `grep PRETTY /etc/os-release` | |
| git · jq · python3 | | `--version` | |
| Claude Code | | `claude --version` | |
| uv | | `~/.local/bin/uv --version` | |
| .venv Python | | `.venv/bin/python --version` | |
| pytest | | `.venv/bin/python -m pytest backend -q` | |
| 팀 설정 | | 5절 `ls` | |
| 트랙 도구 | | 6절 | |
| Pi 연결 | | 7절 `ssh` | |

보고 끝에 사람에게 두 가지를 알려 준다.

- Orca 저장소 경로: `wslpath -w ~/orca/S15P31E111`의 결과. 이미 등록한 경로와 같은지 확인하라고 한다.
- 매일 작업 흐름 세 줄
  - develop 카드에서는 고치지 않는다.
  - 새 스토리는 "스토리 -NN 시작해 줘. <담당-분야>, slug는 <영문>"이라고 말한다. 새 워크트리 카드에서 작업한다.
  - MR을 열면 Jira를 In Progress로, 머지되면 Done으로 직접 옮긴다.

## 9. 막혔을 때 알고 있을 것

- 기본 도구가 없다: 사람이 "사람이 할 일" 2절을 다시 한다.
- `uv venv`가 3.13을 못 찾는다: uv가 내려받는다. 인터넷이 막혔으면 사람에게 알린다.
- WSL에서 ssh가 `No route to host`: WSL2 NAT 때문이다. PowerShell의 ssh로 우회한다.
- 나중에 "Orca CLI를 찾지 못했다": Orca 밖 터미널에서 실행한 것이다. Orca 카드의 터미널에서 다시 한다.
- 나중에 "E111 워크트리 규칙 … 막았다": develop에서 고치려 한 것이다. 스토리 워크트리를 만든다.
