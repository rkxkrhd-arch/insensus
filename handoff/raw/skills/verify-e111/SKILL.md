---
name: verify-e111
description: E111(오프라인 한↔영 통역 단말) 백엔드 A를 노트북에서 진짜로 띄워 증명한다. 브로커 1개와 단말 3대(진행자 1, 참여자 2)를 띄우고, 표준 입력으로 버튼·발화를 넣어 발언권(요청·승인·끼어들기·무음 반납·강제 종료 회수·재접속)과 발화 전달(다른 단말에 정확히 한 번, 자기 단말 0번, 번역 표시)을 시각이 찍힌 로그로 남긴다. backend/control·contract 를 바꾼 뒤, MR 을 올리기 전, rebase 뒤, "실제로 돌려 봤나"를 증거로 답해야 할 때 쓴다. 개인 스킬이다. 팀 저장소에는 아무것도 쓰지 않는다.
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

# verify-e111

E111 단말 프로그램은 `backend/control/node.py` 하나다(`python -m control.node`). 사용자는 표준 입력으로 버튼(`/btn`)과 진행자 조작(`/start`, `/grant <단말>`, `/revoke <단말>`, `/end`), 그리고 발화(그냥 한 줄)를 넣는다. 재생된 발화는 표준 출력(`[보낸 단말] 원문`), 접속·발언권·버림·경고는 표준 오류로 나온다. `--log` 가 있는 판(!50 이후)을 `--log` 로 켜면 표준 출력에 `{` 로 시작하는 JSON 계측 줄도 섞인다. 단말끼리는 MQTT 브로커(mosquitto)로만 이야기한다.

판에 따라 있는 기능이 다르다. 가짜 B(`control/fake_b.py`)는 !47(-99) 이후 판에만 있고, 무음 반납·`재생 멈춤`·번역 표시가 그것에 달려 있다. `features/README.md` 의 표가 기능별로 어느 판인지 적는다.

조종은 `scripts/rig.py` 하나로 한다. 실행 하나 = 증거 폴더 하나(`RUN`).

```
R=~/.claude/skills/verify-e111/scripts/rig.py
```

## Launch

1. 시험할 체크아웃을 고른다. 보통 지금 작업 중인 워크트리다(예: `/home/ssafy/orca/workspaces/S15P31E111/S15P31E111-99-device-skeleton`). 그 안에 `.venv` 가 있어야 한다. 없으면 그 워크트리에서 `uv venv --python 3.13 && uv pip install -r backend/requirements-dev.txt`.
2. 띄운다. 마지막 줄이 `RUN` 경로다. 변수에 담아 둔다.

```
RUN=$($R up --repo <체크아웃> | tail -1)
```

- 기본 단말: `ssafy-01:moderator:ko`, `ssafy-02:participant:ko`, `ssafy-03:participant:en`. 바꾸려면 `--node 키:역할:언어` 를 여러 번 준다.
- 같은 단말 번호로 두 대를 띄우려면 `--node 키@단말번호:역할:언어` (예: `ssafy-02b@ssafy-02:participant:ko`). rig 안에서는 키(ssafy-02b)로 부르고, 단말은 ssafy-02 로 붙는다.
- 모든 단말에 인자를 더 넘기려면 `--node-args=--log` 처럼 `=` 로 붙인다(값이 `--` 로 시작해서 띄어 쓰면 거부된다). 그 인자를 모르는 판에서는 단말이 종료 코드 2 로 끝나고 `up` 이 실패한다.
- `up` 이 하는 일: 빈 포트를 골라 `RUN/broker.conf` 로 mosquitto 를 띄운다(127.0.0.1 만, persistence false, max_keepalive 10 = Pi 와 같은 값). 진행자를 먼저 띄워 `발언권: resync` 를 기다리고, 참여자를 띄운다. 모든 단말이 `구독:` 줄을 찍으면 준비 끝이다. 10초 안에 안 되면 실패로 끝난다. **실패하면 이미 띄운 것을 스스로 정리하고** 증거 폴더와 `summary.txt` 는 남긴다.
- 각 단말은 `XDG_CONFIG_HOME=RUN/xdg`, `PYTHONDONTWRITEBYTECODE=1` 로 돈다. 그래서 이 PC 의 단말 설정 파일을 읽지 않고, 체크아웃에 `__pycache__` 를 쓰지 않는다.

## Doctor

무엇이든 이상하면 먼저 돌린다. 읽기만 한다.

```
$R doctor --run $RUN
```

`ok` 줄이 브로커 1 + 단말 수만큼 나와야 한다. 코드 줄에 브랜치@커밋과 "가짜 B 있음/없음"이 찍힌다. **가짜 B 가 없으면(develop 판처럼 `control/fake_b.py` 가 없는 체크아웃) 무음 반납과 `재생 멈춤` 줄이 없다.** 그 두 기능은 그 체크아웃에서는 검증 대상이 아니다.

## Drive

```
$R send --run $RUN <단말> "<한 줄>"           표준 입력에 넣는다 (명령 또는 발화)
$R wait --run $RUN <단말> '<정규식>' [--timeout 초] [--since 시각]
                                              마지막 send/kill/start 뒤에 나온 줄에서 찾는다. 못 찾으면 종료 코드 1
                                              --since 2000 = 처음부터 (up 중에 이미 찍힌 줄을 찾을 때)
                                              "안 나와야 한다"는 확인은 짧은 --timeout 으로 종료 코드 1 을 본다
$R kill --run $RUN <단말> [--hard]             --hard = SIGKILL (Will 이 나간다). 없으면 SIGINT (정상 종료, offline 을 바로 보냄)
$R start --run $RUN <단말>                     다시 켠다 (재접속)
$R count --run $RUN "<원문>"                   단말마다 그 원문이 재생된 횟수와 번역 표시
```

- 줄을 보낼 때마다 `wait` 로 결과 줄을 확인하고 다음으로 간다. `sleep` 으로 때우지 않는다.
- 정규식은 시각과 `out|`/`err|` 표시를 뺀 본문에 건다. 예: `'^나: 발언 중'`, `'revoke ssafy-02 barge_in'`, `'^\[ssafy-02\] 원문'`.
- 기능별 순서는 `features/` 에 있다. 읽고 그대로 돈다.

## Evidence

증거 폴더: `~/1557591/job/projects/S15P31E111/evidence/verify-e111/<YYYYMMDD-HHMMSS>/` (`E111_EVIDENCE_ROOT` 로 바꿀 수 있다). 개인 저장소에 자동 저장되는 곳이다.

| 파일 | 내용 |
|---|---|
| `<단말>.log` | 줄마다 `ISO 시각 out\|`·`err\|`·`start\|`·`exit\|` 표시. 재생된 발화는 `out\|`, 상태는 `err\|` |
| `actions.log` | 조작한 순서 (`send`, `kill`, `start`, `up`, `down`) 와 시각 |
| `broker.log` | mosquitto 접속·끊김 |
| `summary.txt` | `down` 이 쓴다. 코드 브랜치@커밋, 단말별 줄 수, 마지막 줄 |

증명 기준:

- 사용자 길로만 돈다. 표준 입력으로 버튼과 발화를 넣는다. 내부 함수를 부르거나 MQTT 에 직접 발행하지 않는다.
- 행동과 결과를 같이 남긴다. `actions.log` 의 send 와, 다른 단말 로그의 결과 줄이 한 쌍이다.
- 부수 효과도 본다. 발화 전달은 "받은 쪽에 한 번"과 "자기 쪽에 0번"을 `count` 로 같이 확인한다.
- 시간을 말할 때는 같은 단말 로그 안의 두 줄 차이만 쓴다. 이 스킬은 한 PC 라 시계가 같지만, Pi 로 옮기면 단말 사이 시각을 빼지 않는다(A-05).
- 증거를 인용할 때 `RUN` 경로와 줄을 그대로 붙인다.

## Cleanup

```
$R down --run $RUN
```

- 단말에 SIGINT(정상 종료) → 2초 뒤에도 살아 있으면 SIGKILL → 브로커 SIGTERM. **`state.json` 에 적힌 pid 만 끈다.** 이름으로 죽이지 않는다.
- 종료 코드 0 과 "남은 프로세스: 없음"(표준 오류)이 나와야 한다.
- 증거 폴더는 지우지 않는다. 실패한 시도 뒤에도 `down` 을 반드시 돌린다.

## Helpers

- `scripts/rig.py` — 위 명령 전부. `$R --help` 로 요약을 본다. 표준 라이브러리만 쓴다. mosquitto 는 `/usr/sbin/mosquitto`(`E111_MOSQUITTO` 로 바꿈).
- 단말 하나는 `rig.py _node` 감싸개 프로세스가 띄운다. 감싸개는 `RUN/<단말>.in` 에 붙는 줄을 표준 입력으로 넣고, 출력에 시각을 붙여 `RUN/<단말>.log` 에 쓴다. 다시 켜면 지난 명령을 다시 넣지 않는다.

## 나란히 돌리기

실행마다 브로커가 새 빈 포트에 뜨고, 증거 폴더도 새로 생긴다. 그래서 다른 워크트리의 시험이나 다른 `RUN` 과 섞이지 않는다. 같은 `RUN` 을 두 에이전트가 동시에 조종하지 않는다.

## 이 스킬이 다루지 않는 것

- **Pi 실기.** Pi 에 쓰는 명령은 사람이 보는 Orca 창에서만 보낸다(팀 규칙). rig 는 한 PC 안에서 브로커와 단말을 모두 띄우므로 Pi 3대에는 그대로 못 쓴다. Pi 는 보이는 창 3개에 같은 명령(`/start`, `/btn`, `/grant …`, 발화, Ctrl+Z 뒤 `kill -9 %1`)을 보내는 방식으로 따로 한다(10/29 Pi 3대 시험: 개인 evidence/2026-10-29-pi3-a-integration/).
- **경합으로만 생기는 경로.** 늦게 온 발화 버림(!48 #5), 같은 프로그램의 자동 재접속 뒤 쌓인 메시지(`unknown_turn`), `mqtt_drop` 은 사용자 길로 만들 수 없다. 단위 시험 몫이다.
- **진짜 B**(마이크, ASR·MT·TTS, 스피커, 버튼 핀). 가짜 B 는 표준 입력을 `Spoken` 으로, `Play` 를 표준 출력으로 바꿀 뿐이다.
- **지연 숫자.** 브로커가 같은 PC 라 MQTT 지연은 실제보다 작다. 숫자를 보고하려면 Pi 에서 잰다.
