# 라즈베리파이 원격 접속 (SSH)

| 항목 | 내용 |
|---|---|
| 작성 | 2026-10-19 |
| 대상 | E111 팀원 전원 |
| 함께 보는 문서 | 저장소 `infra/os-install.md` §6(SSAFY Wi-Fi), `infra/devices.md`(보드 대장) |

> 노트북에서 Pi 5 세 대에 SSH로 들어가는 방법이다. 비밀번호는 이 문서와 Git에 적지 않는다. 필요하면 상해에게 따로 묻는다.

## 1. 지금 주소 (2026-10-19)

| 호기 | 사용자 이름 | 주소 | 보드 라벨 |
|---|---|---|---|
| 1호기 | `ssafy-01` | `192.168.30.58` | 1번 |
| 2호기 | `ssafy-02` | `192.168.30.84` | 2번 |
| 3호기 | `ssafy-03` | `192.168.30.94` | 3번 |

- 세 대 모두 `SSAFY_202` Wi-Fi에 붙어 있다. **내 노트북도 `SSAFY_202`에 있어야** 접속된다.
- 주소는 바뀔 수 있다. 켜 둔 동안과 같은 날 껐다 켠 경우에는 그대로였다(10/19 확인). 하루 넘게 꺼 두면 바뀔 수 있다. 안 붙으면 Pi 화면 터미널에서 `hostname -I`로 확인하거나 상해에게 묻는다.
- 사용자 이름은 호기 번호와 같다(`ssafy-02` 보드에는 `ssafy-02`로 로그인).

## 2. 처음 접속 (비밀번호)

Windows는 **PowerShell**, Mac은 **터미널**에서 친다.

```powershell
ssh ssafy-02@192.168.30.84
```

1. 처음이면 `Are you sure you want to continue connecting (yes/no)?`가 나온다 → `yes`
2. 비밀번호를 묻는다 → 그 호기의 비밀번호(상해에게 따로 받는다). **키보드를 영문 상태로 두고** 친다. 입력해도 화면에 안 보이는 게 정상이다.
3. 프롬프트가 `ssafy-02@ssafy-02:~ $`로 바뀌면 접속된 것이다. 나갈 때는 `exit`

## 3. 비밀번호 없이 접속하기 (내 키 등록, 한 번만)

매번 비밀번호를 치기 귀찮으면 내 노트북의 공개키를 Pi에 등록한다. 공개키는 내보내도 되는 쪽이고, 개인키는 내 노트북에만 남는다. 등록해도 Pi 비밀번호는 바뀌지 않는다.

**① 키가 없으면 만든다** (이미 있으면 건너뛴다. `~/.ssh/id_ed25519.pub`이 있는지 보면 된다)

```powershell
ssh-keygen -t ed25519
```

묻는 것은 전부 엔터로 넘겨도 된다.

**② 세 대에 각각 등록한다** (호기마다 비밀번호를 한 번씩 묻는다)

Windows PowerShell:

```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh ssafy-01@192.168.30.58 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh ssafy-02@192.168.30.84 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh ssafy-03@192.168.30.94 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

Mac·Linux:

```bash
ssh-copy-id ssafy-01@192.168.30.58
ssh-copy-id ssafy-02@192.168.30.84
ssh-copy-id ssafy-03@192.168.30.94
```

이후 `ssh ssafy-02@192.168.30.84`가 비밀번호 없이 들어가지면 성공이다.

## 4. 짧은 이름으로 접속하기 (선택)

`~/.ssh/config` 파일(Windows는 `C:\Users\<내 이름>\.ssh\config`, 확장자 없음)에 아래를 넣으면 `ssh ssafy-02`만 쳐도 된다. 주소가 바뀌면 `HostName` 줄만 고친다.

```
Host ssafy-01
    HostName 192.168.30.58
    User ssafy-01
Host ssafy-02
    HostName 192.168.30.84
    User ssafy-02
Host ssafy-03
    HostName 192.168.30.94
    User ssafy-03
```

키를 기본 이름(`id_ed25519`)이 아닌 다른 이름으로 만들었다면 각 `Host` 아래에 `IdentityFile ~/.ssh/<키 이름>`을 더한다.

## 5. 공용 단말이라 지킬 것

| 하지 않는다 | 이유 |
|---|---|
| `sudo apt upgrade`, `sudo apt full-upgrade` | 세 대의 버전이 같아야 한다(버전 고정표 `infra/version-pin.md`). 패키지가 필요하면 먼저 알리고 세 대에 똑같이 깐다 |
| Wi-Fi 설정 바꾸기(`nmcli connection …`) | 연결이 끊기면 화면·키보드를 다시 달아야 되살릴 수 있다 |
| `/boot/firmware/config.txt` 고치기 | 화면 터치 설정이 들어 있다(`infra/os-install.md` §7) |
| 다른 사람이 쓰는 중에 재부팅·종료 | 먼저 `who`로 접속한 사람이 있는지 본다 |

- 끌 때는 `sudo shutdown -h now`를 치고, 초록 불이 꺼지고 빨간 불만 남으면 전원을 뽑는다. 쓰는 도중에 전원선부터 뽑으면 SD 카드가 망가질 수 있다.
- `sudo`는 비밀번호를 묻는다. 정상이다.

## 6. 안 될 때

| 화면에 나온 것 | 원인 | 해결 |
|---|---|---|
| `Connection timed out` 또는 `No route to host` | Pi가 꺼졌거나, 주소가 바뀌었거나, 내 노트북이 다른 Wi-Fi에 있다 | 노트북 Wi-Fi가 `SSAFY_202`인지 확인 → Pi 전원 확인 → Pi 화면에서 `hostname -I` |
| `Permission denied` | 사용자 이름이 호기와 다르거나 비밀번호가 틀렸다 | `ssafy-02@…`처럼 호기와 같은 이름인지 확인. 비밀번호는 영문 입력 상태로 |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | 카드를 새로 구웠거나 같은 주소에 다른 Pi가 붙었다. 우리 Wi-Fi 안에서는 보통 이것이다 | `ssh-keygen -R <주소>`로 예전 기록을 지우고 다시 접속 |
| WSL에서만 안 됨 | 휴대폰 핫스팟(`172.20.10.x`)에서는 WSL이 Pi에 닿지 않았다 | Windows PowerShell에서 접속. `SSAFY_202`에서는 WSL도 된다 |
