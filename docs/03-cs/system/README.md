# System 트랙 학습 로드맵 (백엔드 / HW / 배포 / 프론트엔드)

> 작성일: 2026-10-12 · 대상 트랙: 백엔드, HW(전원·GPIO), 배포(DevOps), 프론트엔드

## 0. 이 폴더가 다루는 것

AI 모델 바깥의 "장치를 장치답게 만드는" 모든 것입니다.

```
[배터리 → 5V 5A 부스트 → Pi 5 (Active Cooler)]
   └ systemd ─ Python 백엔드 (asyncio)
               ├ HTTP + WebSocket ──▶ Chromium kiosk (React+Vite, 480×320 터치)
               ├ MQTT client ◀──▶ 브로커/모더레이터
               ├ gpiozero: 버튼 + RGB LED (상태 표시)
               └ ASR/MT/TTS 워커 프로세스 (→ ../audio-ai/)
```

## 1. 문서 목록

| 문서 | 핵심 질문 | 1순위 독자 | 소요 |
|---|---|---|---|
| [raspberry-pi5-power-thermal.md](./raspberry-pi5-power-thermal.md) | 배터리 구동 중 추론 스파이크로 리부트되지 않는가? 어떻게 검증하나? | HW, 전원 사전검증 담당 | 1.5h |
| [gpio-gpiozero.md](./gpio-gpiozero.md) | 버튼·LED를 Pi 5에서 어떻게 다루고, 상태 머신과 어떻게 연결하나? | HW, 백엔드 | 1h |
| [linux-systemd-deploy.md](./linux-systemd-deploy.md) | 전원만 켜면 모든 게 자동으로 뜨게 하려면? 6대를 어떻게 똑같이 만드나? | 배포, 백엔드 | 1.5h |
| [frontend-kiosk-ui.md](./frontend-kiosk-ui.md) | 480×320 터치 화면 UI를 오프라인으로 어떻게 서빙·동기화하나? | 프론트엔드 | 0.5h |

## 2. 트랙별 읽는 순서

- **백엔드**: gpio(6절 상태 머신) → systemd(1·2·6절) → `../audio-ai/speech-pipeline-latency.md`(4절 동시성) → frontend(4절 WebSocket)
- **HW**: power-thermal 전체 → gpio(1~5절)
- **배포**: systemd 전체 → power-thermal(3절 get_throttled, 로그) → frontend(3절 빌드 산출물)
- **프론트엔드**: frontend 전체 → systemd(4절 kiosk) → gpio(6절 상태 정의)

## 3. 1주차에 반드시 확정할 사실 (조사 결과 기반)

| # | 확인 사항 | 왜 중요한가 | 근거 |
|---|---|---|---|
| 1 | OS를 **Bookworm**으로 고정할지 **Trixie**(현재 최신)로 갈지 | kiosk·cloud-init·패키지 이름이 달라짐 | https://www.raspberrypi.com/documentation/computers/os.html |
| 2 | 부스트 컨버터가 **USB-PD 5A**로 인식되는지 | 아니면 USB 주변기기 600mA 제한(마이크+오디오+팬 공유) | https://www.raspberrypi.com/documentation/computers/raspberry-pi.html |
| 3 | 480×320 터치 디스플레이가 **Wayland(labwc)** 에서 동작하는지 | 기본 데스크톱은 labwc. 안 되면 X11 전환 필요 | https://www.raspberrypi.com/documentation/computers/configuration.html |
| 4 | 이어폰 출력 수단 (**USB 오디오** 등) | Pi 5엔 3.5mm 잭 없음 | https://www.raspberrypi.com/products/raspberry-pi-5/ |
| 5 | RGB LED가 common anode인지 cathode인지 | gpiozero `active_high` 설정 | https://gpiozero.readthedocs.io/en/stable/api_output.html |
| 6 | SPEAKING 중 버튼 = 종료 허용 여부 | 상태 머신 확정 | 기획 결정 ❓ |

## 4. 웹 백엔드 경험자를 위한 대응표

| 익숙한 것 | 여기서의 대응물 |
|---|---|
| Docker + docker-compose | systemd 유닛 + setup.sh (컨테이너 없이 OS에 직접) |
| 서버 로그 (Logback, CloudWatch) | journald (`journalctl`) |
| 환경별 `application-{profile}.yml` | `/etc/interp/device.env` (장치별 설정) |
| 헬스체크 / k8s liveness | `Restart=on-failure` + `/healthz` |
| 프론트 CDN 배포 | 백엔드가 `dist/`를 로컬 서빙 (오프라인) |
| 서버 리소스 모니터링 | `vcgencmd get_throttled`, `measure_temp`, `htop` |

## 5. 6주 타임라인 (제안)

| 주차 | System 트랙 목표 |
|---|---|
| 1 | 위 3절 사실 확정, 각 문서 실습 체크리스트 수행 |
| 2 | 전원 사전검증 테스트(power-thermal 5절) 1차, 버튼/LED 상태 머신 + WebSocket UI 연동 |
| 3 | systemd 자동 시작 + kiosk 완성, setup.sh로 2번째 장치 재현 |
| 4 | 6대 배포, device.env 분리, chrony 시간 동기화(측정용) |
| 5 | 배터리 구동 상태 장시간 테스트, 장애 복구(워커 죽이기) 테스트 |
| 6 | 골든 이미지 확정, 데모 리허설 |

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `cat /etc/os-release`, `echo $XDG_SESSION_TYPE`, `vcgencmd get_config usb_max_current_enable` 결과를 팀 채널에 공유 (3절 1·2·3번 확인)
- [ ] `vcgencmd get_throttled` 값 해석해 보기 (power-thermal 3절 표)
- [ ] `pinout`으로 핀 배치 확인, 버튼/LED에 쓸 핀 후보 선정
- [ ] `systemctl --user status`, `journalctl --user -b | tail` 실행해 user 세션 서비스 구조 둘러보기
