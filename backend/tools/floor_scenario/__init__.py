# backend/tools/floor_scenario: 발언권 전체 시나리오 S1~S11 을 사람 손 없이 돌리고 판정한다 (S15P31E111-156)
#
#   plan.py    시각표. T0(세션 시작 알림) 기준 몇 초에 누가 무엇을 넣는지
#   feeder.py  단말 하나: python -m control.node --log 를 띄우고 시각표대로 가짜 B 표준 입력을 넣는다. Pi 마다 하나
#   judge.py   세 단말 로그를 모아 판정표(verdict.md)를 만든다
#   local.py   노트북: 브로커 + feeder 셋 + judge 를 한 번에
#
# 노트북:  cd backend && ../.venv/bin/python -m tools.floor_scenario.local
# Pi:      cd ~/e111/backend && ~/e111/venv-backend/bin/python -m tools.floor_scenario.feeder --who mod|ko|en --host <브로커> --out <폴더>
#          세 Pi 의 <폴더> 를 노트북 한 폴더에 모은 뒤  python -m tools.floor_scenario.judge <폴더>
#
# 실물 버튼·마이크·스피커는 쓰지 않는다. 가짜 B(control/fake_b.py)의 표준 입력이 버튼과 발화 대신이다.
# 단말 프로그램은 하위 프로세스로만 띄우고 표준 입력·출력으로만 만난다. 그래서 사용자 길(입력 → 상태 줄)만 본다.
# control/ 에서 import 하는 것은 설정 값(공통 설정 읽기, Keep Alive·Will Delay·무음 한도 기본값)뿐이다.
