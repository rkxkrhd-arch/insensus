# sim/ — 시연·디버깅용 가상 단말 환경

멘토(10/20): "추가 기기를 구매 못하니 시연 때 보여줄 환경을 따로 구축하면 시연 현장·디버깅에 도움이 된다."

| 목적 | 어떻게 |
|---|---|
| 시연 규모 재현 | 실기기 1~3대 + 노트북 가상 참여자 N대 → 10명 규모. 진행자 화면에 진짜 참여자처럼 보인다 |
| 하드웨어 없이 개발 | 브로커 + 가상 단말로 발언권·브로드캐스트·끊김 감지를 Pi 없이 돌린다 |
| 오류 재현 | `faults.sh` 로 끊김·강제 종료·브로커 재시작·폭주를 명령 하나로 |
| 예비 수단 | 시연장에서 단말이 죽으면 가상 단말을 참여자로 투입 |

```
sim/
  docker-compose.yml   mosquitto(단말과 같은 e111.conf) + device(가상 단말, --scale N) + moderator(프로필, 실기기 진행자 없을 때)
  device/              임시 스텁(stub_device.py, 프로토콜 v1 토픽·스키마·keepalive 6s·Will 3s·No Local). 백엔드 mock 나오면 be/ 로 교체
  faults.sh            장애 주입: pause / unpause / kill / broker-restart / flap / storm
```

## 쓰는 법 (노트북, Docker Desktop)
```bash
bash infra/scripts/e111 sim-up 5          # 브로커 + 가상 참여자 5대
bash infra/scripts/e111 sim-mod           # 실기기 진행자가 없으면 가상 진행자 (요청 오면 바로 승인하는 스텁)
bash infra/scripts/e111 mqtt-tail         # 다른 창: 토픽 흐름 관제
bash infra/scripts/e111 sim-logs device   # 가상 단말 로그
docker attach e111sim-device-1            # 한 대에 들어가서:  request / say 안녕하세요 / release / quit   (나올 때 Ctrl-p Ctrl-q)
# 단말 번호: --scale 로 띄운 컨테이너는 hostname 이 컨테이너 ID 라 device_id 가 `sim-<16진수 6자>` 로 붙는다(예 sim-e9fd32).
# 정해진 번호가 필요하면 E111_DEVICE_ID 를 주고 한 대씩 띄운다:  E111_DEVICE_ID=sim-01 docker compose run -d device
E111_SAY_EVERY=15 bash infra/scripts/e111 sim-up 5   # 15초마다 알아서 발언권 요청 → 발화 → 반납
bash sim/faults.sh pause 2 20             # 2번 단말 20초 끊김 → Will 3초 뒤 offline, 복구 뒤 online
bash sim/faults.sh broker-restart         # 전 단말 재접속, retained 상태 사라짐(persistence false) 확인
bash infra/scripts/e111 sim-down
```

## 실기기와 섞기
- Pi 를 노트북 브로커에 붙이려면 Pi 의 공통 설정 `mqtt.host` 를 노트북 IP 로 (개발 중만)
- 반대로 노트북을 Pi 진행자 핫스팟에 붙이고 가상 단말이 Pi 브로커(10.42.0.1)를 쓰려면: `E111_MQTT_HOST=10.42.0.1` 로 device 만 띄우고 이 compose 의 mosquitto 는 내린다 ⚠️ (compose 분리 예정)

## 경계
- 스텁은 발언권 상태 머신을 **흉내**만 낸다(진행자 스텁: 요청 → 즉시 승인, 반납 → 다음 대기자). 실제 규칙은 floor-control.md(김상해)·백엔드 A
- 목 오디오 어댑터·목 GPIO·목 래퍼 코드는 이정범·권준선 몫. 인프라는 compose·장애 주입·관제·로그 수집
