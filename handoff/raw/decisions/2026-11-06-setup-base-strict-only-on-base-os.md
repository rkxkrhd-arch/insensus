> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# 2026-11-06 setup_base.sh 실패 처리 → 기준 OS 만 멈추고 다른 OS 는 경고하고 다음 단계로

| 항목 | 값 |
|---|---|
| 스토리·커밋·MR | S15P31E111-67 · 6c96001 · MR 전 |
| 누가 정했나 | Claude 추천(속도 모드). 사용자·리뷰 확인 전 |

## 상황

옛 스크립트는 trixie 가 아니면 "(계속)" 이라고 경고했다(develop `setup_base.sh:59`). 실제로는 계속 못 갔다. `set -e` 라서 일반 Debian 은 저장소에 없는 `python3-lgpio` 에서 1단계에 멈췄다. 스토리는 "어디까지 되는지" 표를 요구한다. 첫 패키지 실패에서 멈추면 나머지 단계를 잴 수 없다.

## 고른 것

- 기준 OS(aarch64, Debian trixie, Pi OS 표식, Pi 5, Python 3.13): 패키지·lock 실패에서 멈춘다. 전과 같다.
- 다른 OS: 경고하고 다음 단계로 간다. 빠진 것을 요약 「기준 OS 와 다른 것」에 적는다.
- x86_64·apt 없음·systemd 없음: 설치하지 않는다. x86_64 만 `E111_ALLOW_UNSUPPORTED=1` 로 푼다(컨테이너 시험 전용).

## 버린 것

- 모든 OS 에서 멈춤: 표가 1단계에서 끝난다. 2~6단계를 모른다.
- 모든 OS 에서 경고: 기준 단말에서 lock 실패를 넘어간다. 단말이 버전 고정표와 달라진다(N-08-R1).
- 시험 전용 사본을 따로 둠: 실제 스크립트가 안 돈다. 표의 근거가 약해진다.

## 근거

- 컨테이너 실측: trixie·bookworm 은 13개 중 2개가 저장소에 없고, 나머지 단계는 돈다. `../evidence/2026-11-06-s67/runs/`
- 시험 `test_run_base_stops_*`, `test_run_other_os_*`: `infra/scripts/tests/test_setup_base_os.py`

## 다시 볼 조건

- 실기 Pi 에서 `--check` 가 `PiOS=no` 로 나오면 판정 표식을 바꾼다. 그러면 기준 단말이 엄격 경로를 벗어난다.
- 다른 OS 를 정식 지원하기로 하면 그 OS 를 기준 목록에 넣고 lock 을 따로 만든다.
