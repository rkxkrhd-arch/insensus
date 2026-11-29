# backend/tools/e2e_demo: 기기 두 대 사이 STT → MQTT → MT → TTS 를 발언권 없이 돌려 구간별 지연을 잰다 (S15P31E111-141)
#
#   말하는 단말 (ssafy-01: 브로커 + STT)              듣는 단말 (ssafy-03: MT + TTS)
#   speaker.py  WAV → 20ms 블록 실시간 → STT          listener.py  받음 → MT(조각) → 구 → TTS → pw-cat(USB 사운드카드)
#               문장 확정 → e111/v1/utterance/<단말> ─────────────→ 받자마자 ack(recv), 소리를 다 내면 ack(done)
#               ←──────────────────────── e111/demo/e2e/ack/<단말> ──
#   두 쪽 다 계측 로그 JSON 줄(contract/eventlog.py)을 <out>/<단말>.jsonl 에 쓴다.
#   report.py 가 두 파일을 발화 키(utt)로 이어 구간 표를 만든다. compare.py 는 두 실측의 표를 나란히 놓는다 (-141 ↔ -157).
#
# 돌려 보기 (backend/ 에서. 노트북은 mock 엔진 + 로컬 mosquitto)
#   mosquitto -c <설정> &   # listener 18830 127.0.0.1, allow_anonymous true, max_keepalive 10
#   INTERP_PROFILE=mock python -m tools.e2e_demo.listener --name ssafy-03 --port 18830 --play off
#   INTERP_PROFILE=mock python -m tools.e2e_demo.speaker --name ssafy-01 --port 18830 --wav <WAV 나 폴더> --rounds 3
#   python -m tools.e2e_demo.report e2e-out/ssafy-01.jsonl e2e-out/ssafy-03.jsonl --out e2e-out/report
#   python -m tools.e2e_demo.compare <앞 report 폴더> e2e-out/report --names 앞 뒤
#
# 발언권 판정·수신 거르기(A)와 진짜 B 는 거치지 않는다. 메시지 모양과 보내기는 A 의 것을 그대로 쓴다
# (control/pub.py make_utterance, control/node.py send_utterance, receive_filter.check_utterance, mqtt_log).
# backend/ 와 ai/src(interp)를 함께 import 하는 곳은 이 도구 안의 speaker.py · listener.py 뿐이다.
# report.py · compare.py · audio_span.py 는 표준 라이브러리만 쓴다. CI(numpy 없음)에서도 시험이 돈다.
