# utt_trace: 여러 단말의 계측 로그(contract/eventlog.py)를 모아 발화별 구간 표를 낸다 (S15P31E111-183)
#
# 돌려 보기 (backend/ 에서)
#   python -m tools.utt_trace.report <로그 파일 …> [--session s-…] [--out 폴더]
#   python -m tools.utt_trace.cost [--log <로그 파일 …>]   ← 로그 비용
#
# 표준 라이브러리만 쓴다. 브로커·인터넷 없이 파일만 읽는다. 받는 파일과 쓰는 법은 infra/monitoring/e2e-trace.md 다.
#
#   lines.py   파일 → 줄. 표준 출력을 그대로 받은 것 · journalctl · 운반기 파일을 다 읽는다
#   clock.py   양방향 지연으로 단말 사이 벽시계 차를 추정한다
#   rows.py    줄 → 발화 행 · 명령 행. 기대한 줄이 없으면 잃은 줄로 적는다
#   report.py  p50·p95 표와 파일 쓰기
#   cost.py    줄당 시간 · 발화당 줄 수 · 하루치 크기
