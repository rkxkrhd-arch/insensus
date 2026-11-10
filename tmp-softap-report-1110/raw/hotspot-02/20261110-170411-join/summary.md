# 핫스팟 오프라인 실행 요약 (ssafy-02, join, 2026-11-10)

- 시간표: T=17:10:00, F=20분, SSID E111-TEST, 로그 /home/ssafy-02/e111-hotspot/20261110-170411-join
- SSAFY_202 기준값 건너뜀: 진행자 Pi 주소를 모른다(--home-broker)
- E111-TEST 에 붙음 17:11:10
- hotspot ping → 10.42.0.1: 0% packet loss, ms min/avg/max 1.399/8.680/20.387
- hotspot MQTT QoS 0 → 10.42.0.1: 보냄 200 받음 200 잃음 0 | ms min 0.94 p50 7.24 p95 10.57 max 24.82
- hotspot MQTT QoS 1 → 10.42.0.1: 보냄 200 받음 200 잃음 0 | ms min 1.01 p50 5.31 p95 17.52 max 21.03
- 시나리오 시작 17:14:05: bash /home/ssafy-02/e111/infra/scripts/selfnet.sh payload --for 20
- 시나리오 끝냄 17:31:10 (종료 코드 143, 143 = SIGTERM, 137 = SIGKILL) → payload.log
- E111-TEST 에서 떨어진 횟수 0, 다시 붙은 횟수 0 (link.csv)
- SSAFY_202 복귀 확인 17:32:11 (게이트웨이 192.168.30.1 ping 됨, 1번째 시도)
