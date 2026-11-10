# 핫스팟 오프라인 실행 요약 (ssafy-01, host, 2026-11-10)

- 시간표: T=17:10:00, F=20분, SSID E111-TEST, 로그 /home/ssafy-01/e111-hotspot/20261110-170601-host
- 핫스팟 켬 17:10:04: E111-TEST, mosquitto active
- 시나리오 시작 17:14:04: bash /home/ssafy-01/e111/infra/scripts/selfnet.sh payload --for 20
- 시나리오 끝냄 17:31:08 (종료 코드 143, 143 = SIGTERM, 137 = SIGKILL) → payload.log
- monitor: 동시 접속 최대 1대, 끊김(직전 샘플의 MAC 이 사라진 횟수) 0회
- SSAFY_202 복귀 확인 17:33:20 (게이트웨이 192.168.30.1 ping 됨, 1번째 시도)
