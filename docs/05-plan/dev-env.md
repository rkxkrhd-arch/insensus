# 개발 환경 설치: 사람이 할 일

- 대상: E111 팀원 전원
- 작성: 2026-10-26 김상해 (Jira S15P31E111-86)
- 기준: Windows 11 · WSL2 Ubuntu 24.04 · Claude Code 2.1.309 · Orca 1.4.240
- 같이 받는 파일: Claude 지시문 (저장소에서는 `docs/05-plan/dev-env-claude.md`)

## 0. 결론

- 직접 하는 일은 다섯 가지다. 비밀번호를 쳐야 하는 일만 사람이 한다.
- 나머지(git 설정, Python, 패키지, 시험, 트랙별 도구)는 Claude가 지시문대로 한다.
- 시간: 직접 30분(재부팅 1번) + Claude 20분.
- 끝나는 조건: Claude가 낸 "설치 보고"가 전부 통과. Orca에 `S15P31E111` 카드가 있다.

```
① WSL2 + Ubuntu      PowerShell(관리자) 한 줄 → 재부팅 → 사용자 만들기
② 도구 + 저장소       Ubuntu 창 세 줄 (Linux 비밀번호, GitLab 로그인)
③ Claude Code        Ubuntu 창 한 줄 → 로그인
④ Orca               설치 → 셸을 WSL로 → 저장소 등록
⑤ Claude에게 맡기기   Orca 터미널에서 claude → 지시문 붙여 넣기
```

## 1. WSL2 + Ubuntu 24.04 (10분 + 재부팅)

1. 시작 메뉴에서 PowerShell을 찾는다. 마우스 오른쪽 → 관리자 권한으로 실행.
2. 붙여 넣고 Enter.

```powershell
wsl --install -d Ubuntu-24.04
```

3. 재부팅한다.
4. Ubuntu 창이 뜨면 사용자 이름과 비밀번호를 만든다.
   - 이름은 영문 소문자다. 예: `gildong`
   - 비밀번호는 쳐도 화면에 안 보인다. 정상이다.
   - 이 비밀번호를 아래에서 "Linux 비밀번호"라고 부른다. 따로 적어 둔다.
5. 확인한다. PowerShell 일반 창에서 친다.

```powershell
wsl -l -v
```

- `VERSION` 칸이 `2`면 된다.
- 막히면
  - "가상화" 오류: BIOS에서 가상화(VT-x/SVM)를 켠다. 노트북 모델을 상해에게 알린다.
  - VERSION이 `1`: `wsl --set-version Ubuntu-24.04 2`

## 2. 기본 도구와 저장소 (5분)

시작 메뉴 → `Ubuntu 24.04` 창에서 한 줄씩 친다. 붙여 넣기는 마우스 오른쪽 클릭이다.

1. 기본 도구를 깐다. Linux 비밀번호를 묻는다.

```bash
sudo apt update && sudo apt install -y git curl jq python3 build-essential libportaudio2
```

2. GitLab 로그인을 기억하게 한다.

```bash
git config --global credential.helper store
```

   - 다음부터 GitLab 비밀번호를 안 묻는다. 대신 `~/.git-credentials`에 저장된다.
   - 노트북 잠금 비밀번호를 켜 둔다.

3. 저장소를 받는다. GitLab(lab.ssafy.com) 아이디와 비밀번호를 묻는다.

```bash
git clone -b develop https://lab.ssafy.com/s15-final/S15P31E111.git ~/orca/S15P31E111
```

- 확인: `ls ~/orca/S15P31E111` 에 `backend docs infra`가 보인다.
- 막히면: 비밀번호로 안 되면 GitLab → Preferences → Access Tokens에서 `read_repository`, `write_repository` 토큰을 만든다. 비밀번호 자리에 토큰을 넣는다.

## 3. Claude Code (5분)

1. 같은 Ubuntu 창에서 친다.

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

2. 창을 닫고 다시 연다.
3. 확인: `claude --version` → 숫자가 나온다. 예: `2.1.309 (Claude Code)`
4. `claude`를 친다. 브라우저가 열리면 로그인한다. 터미널로 돌아와 `/exit`.

- 계정은 Pro·Max·Team·Enterprise·Console 중 하나여야 한다. 무료 계정은 안 된다.
- 계정이 없으면 상해에게 알린다.

## 4. Orca (5분)

1. 설치 파일을 받아 실행한다: https://github.com/stablyai/orca/releases/latest 의 `orca-windows-setup.exe`
2. Settings → Terminal → 기본 셸을 `WSL`로 바꾼다.
3. Settings → Agents → Installed agents에 Claude Code가 보이는지 본다. 안 보이면 Orca를 껐다 켠다.
4. 프로젝트 목록 맨 아래 Add a new project를 누른다. 폴더는 아래 경로다.

```
\\wsl.localhost\Ubuntu-24.04\home\<Linux 사용자 이름>\orca\S15P31E111
```

5. 확인: 목록에 `S15P31E111` 카드가 생긴다. 이 카드는 develop 보기 전용이다.

## 5. 나머지는 Claude에게 (20분, 보고만 있으면 됨)

1. Orca에서 `S15P31E111` 카드를 연다. 터미널에서 `claude`를 친다.
2. "이 폴더를 믿느냐"고 물으면 Yes.
3. Claude 지시문 파일을 연다. 전부 복사(Ctrl+A, Ctrl+C)해서 Claude 입력창에 붙여 넣고 Enter.
4. Claude가 이름·이메일·트랙을 묻는다. 답한다.
5. Claude가 명령마다 허락을 묻는다. 무엇을 하는지 읽고 Yes.
6. 비밀번호가 필요한 명령은 Claude가 대신 못 친다. Claude가 한 줄을 주면 Ubuntu 창에서 직접 치고 "했어"라고 답한다.
7. 끝에 나오는 "설치 보고" 표를 팀 채널 스레드에 붙인다.

## 6. 매일 작업: 스토리 1개 = 워크트리 1개

- ⚠️ 이 흐름은 -86 MR이 develop에 들어간 뒤부터 된다.
- develop 카드에서는 고치지 않는다. 고치려 하면 Claude가 막힌다. 정상이다.
- 새 스토리는 develop 카드 터미널의 Claude에게 말로 시킨다.
  - 예: "스토리 -44 시작해 줘. be-feature, slug는 receive-filter"
  - Claude가 만들 브랜치와 워크트리를 보여 준다. 맞으면 "진행".
  - Orca에 새 워크트리 카드가 생기고, 그 안에서 Claude가 뜬다.
- 작업과 커밋은 새 워크트리 카드에서 한다.
- MR: "MR 열어 줘. 리뷰어는 ○○" → Jira를 In Progress로 직접 옮긴다.
- 머지 뒤: "정리해 줘" → Jira를 Done으로 직접 옮긴다 → Orca에서 그 카드를 지운다(Ctrl+Shift+Backspace).
- develop 카드를 최신으로: `git -C ~/orca/S15P31E111 pull --ff-only`

## 7. 막히면

- 내 파일 위치: 탐색기 주소창에 `\\wsl.localhost\Ubuntu-24.04\home\<사용자>`
- Claude가 "E111 워크트리 규칙 … 막았다": develop에서 고치려 한 것이다. 6절대로 워크트리를 만든다.
- "Orca CLI를 찾지 못했다": Orca 밖 Ubuntu 창에서 시킨 것이다. Orca 카드의 터미널에서 다시 시킨다.
- WSL에서 Pi로 `ssh`가 `No route to host`: PowerShell에서 같은 `ssh` 명령을 친다.
- 그 밖: 화면을 찍어 팀 채널 스레드에 올린다.

## 참고

- WSL 1이 아니라 2여야 한다. WSL 1에서는 Claude Code가 2.1.83부터 `Exec format error`로 안 뜬다(GitHub anthropics/claude-code #38644).
- 막는 장치는 셋이다.
  - `CLAUDE.md`: 규칙을 적어 둔다.
  - SessionStart 훅: 세션마다 지금 브랜치를 Claude에게 알린다.
  - PreToolUse 훅(`.claude/hooks/e111_guard.py`): develop·main에서 파일 수정과 커밋을 막는다.
- 셸 명령으로 직접 쓰는 것(`sed -i`, `>`)은 못 막는다.
- 여러 워크트리를 오가는 조율용 세션만 검사를 끈다: `E111_ALLOW_ANY_BRANCH=1 claude`
- 확인하지 않은 것
  - 새로 설치한 Orca가 워크트리를 어디에 만드는지. 상해 노트북은 `~/orca/workspaces/S15P31E111/`이다.
  - Add a new project 다음 화면의 모양.
  - WSL 안에 clone한 PC에서 `start-story.sh --orca`. 상해 노트북은 `C:\` 쪽 clone이라 그 경우만 시험했다.
