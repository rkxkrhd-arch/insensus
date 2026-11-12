# E111 인프라 노트 — 2026-10-19 (1차 점검)

> 노션 이관용. 측정값은 `docs/device-status.md`(자동 생성) 참고. 표시 규칙: **확정** / 추측 / 미확인

## 1. 점검 요약 (3대 공통)

| 항목 | 값 | 비고 |
|---|---|---|
| 보드 | Raspberry Pi 5 Model B Rev 1.1, 8GB | 3대 동일 |
| OS | Raspberry Pi OS (Debian 13 trixie) 64bit, kernel 6.18.50 | 3대 동일 → 이미지 복제 기준 OK |
| Python | 3.13.5 (venv 모듈 OK) | moonshine-voice PyPI 분류는 3.12까지. 3호기에서 3.13으로 동작 중이므로 실사용은 됨(추정) |
| 전원 | PD 5A 협상 (max_current=5000), EXT5V 5.03~5.09V | **throttled 0x0** — 유휴 기준. 추론 부하 테스트는 아직 안 함 |
| 온도 | 47~59°C | 3호기가 추론 중이라 높음 |
| 디스크 | 57GB 중 41~48GB 여유 | 모델 2.5GB + HF 캐시 2.5GB 필요 |
| 네트워크 | **NetworkManager 활성**, dhcpcd 비활성. wlan0만 사용, SSAFY_202 5GHz | SoftAP 설계에 직접 영향 (§3) |
| 데스크톱 | Wayland **labwc** (rpd-labwc) | gemma-translator의 LXDE autostart 방식은 그대로 못 씀 (§3) |
| mosquitto / hostapd / dnsmasq | 전부 미설치 | setup_base.sh 가 설치 |
| GPIO | python3-gpiozero 2.0.1, lgpio, rpi-lgpio 설치됨. 사용자 gpio·i2c·spi·audio 그룹 포함 | 배선·권한 준비 OK |
| 오디오 | 출력: HDMI 2개만. **입력 0** | 마이크·이어폰 아직 미연결. USB 오디오 장치 확인 필요 |
| 터치 | config.txt에 `ads7846` SPI 터치 오버레이, 홈에 `e111-touch-setup.sh` | 1·3호기. 2호기는 스크립트 없지만 config.txt 동일 |
| 디스플레이 | 2·3호기 HDMI-A-2 connected, 1호기 연결 안 됨 | 1호기 화면 미연결 상태(점검 시각 기준) |

### 단말별 차이
| | 1호기 | 2호기 | 3호기 |
|---|---|---|---|
| Node | 없음 | 없음 | v20.20.2 (NodeSource) |
| 홈 | `~/e111/{bench,gemma-translator,logs,offline}` | 깨끗 | `~/gemma-translator` (upstream main 47f9b3b) |
| 모델 | 미확인 (`~/e111/gemma-translator` 내부 확인 안 함) | 없음 | **gemma4-e2b import 완료** (`~/.litert-lm/models`, 2.4GB) |
| 실행 중 | 없음 | 없음 | `litert-lm serve` + `backend/server.py` + Chromium |
| 작업자 | 로컬+ssh 세션 여러 개(10:07/10:19/10:32) → 누군가 작업 중, **누구인지 미확인** | 없음 | 10:09 세션 1개, 미확인 |

> 1호기의 `bench`/`offline` 폴더는 LiteRT-LM 벤치마크·오프라인 동작 실험으로 **추측**. 팀에 확인 필요.

## 2. 결정 사항 (초안 — 팀 합의 전)

| # | 결정 | 근거 | 상태 |
|---|---|---|---|
| D1 | 프로젝트 루트 `~/e111`, venv `~/e111/venv`, 모델 ID `gemma4-e2b` | 1호기가 이미 `~/e111` 사용, gemma-translator 와 모델 ID 동일 유지 | 제안 |
| D2 | litert-lm **0.13.1** 고정 (gemma-translator 핀) | 3호기 검증 중인 버전. 최신 0.18.0 은 별도 검증 후 교체 | 제안 |
| D3 | venv는 `--system-site-packages` | apt의 gpiozero/lgpio(Pi 5 핀 팩토리) 재사용. PyPI 의 lgpio 휠에 cp313 aarch64 가 없어 lock 에 못 넣는다 | 정함 (S15P31E111-233, 백엔드 venv `~/e111/venv-backend` 포함) |
| D4 | mosquitto: 전 단말 설치, `0.0.0.0:1883`, 익명 허용, persistence off | 폐쇄망·인터넷 미노출. 진행자 단말 브로커만 쓰고 참여자는 role 전환 시 중지 예정 | 제안 |
| D5 | hostapd/dnsmasq 설치하되 **비활성** 상태 유지 | dnsmasq 가 53포트 선점하면 NM hotspot·시스템 DNS 와 충돌 | 제안 |
| D6 | Node 20 LTS, NodeSource | 3호기 선례, Vite 요구 ≥18 | 제안 |

## 3. 설계에 영향 주는 발견

1. **NetworkManager 활성** → 명세의 hostapd+dnsmasq 조합을 쓰려면 wlan0 을 NM unmanaged 로 빼야 함. 대안: `nmcli dev wifi hotspot` (NM 내장 dnsmasq 사용, 설정 한 줄, 역할 전환도 `nmcli con up/down` 으로 단순). 명세는 hostapd 명시이므로 **기업 멘토에게 nmcli 방식 허용 여부 확인** 권장. 미결.
2. **labwc(Wayland)** → 키오스크 자동 실행은 `~/.config/labwc/autostart` 또는 systemd user 서비스. gemma-translator `deploy-pi.sh` 의 `~/.config/lxsession/.../autostart` + `--ozone-platform=x11` 은 안 맞음 (3호기 Chromium 이 `--ozone-platform=wayland` 로 뜸).
3. **Wi-Fi 국가코드 미설정** (`iw reg get` 출력 없음) → hostapd 는 국가코드 없으면 5GHz 불가/경고. setup_base.sh 에서 KR 설정.
4. **오디오 입력 장치 0** → 핀마이크(3.5mm? USB?) 인터페이스 미확인. Pi 5 는 3.5mm 잭 없음 → USB 오디오 어댑터 필요(추측). HW 리스트 확인 필요.
5. **전원**: 유휴 시 throttled 0x0 이지만 추론 피크 전류 미측정. 3호기 추론 중 `VDD_CORE_A` 2.37A 관측(유휴 0.75A). 배터리+부스트 모듈로는 반드시 재측정.

## 4. 미확인 목록
- [ ] 1호기·3호기 작업자가 누구인지, 각자 뭘 하는지
- [ ] 1호기 `~/e111/gemma-translator` 에 모델 import 되었는지
- [ ] 핀마이크/이어폰 연결 방식(USB 사운드카드?) 및 장치명
- [ ] 480x320 디스플레이 모델명(HDMI + SPI 터치로 추정)
- [ ] Wi-Fi 국가코드 현재값, hostapd 5GHz 사용 가능 여부
- [ ] 추론 중 언더볼티지(배터리 전원 기준)
- [ ] moonshine-voice 의 Python 3.13 공식 지원 여부(PyPI 분류 3.8~3.12)
- [ ] GitLab 레포 현재 구조(브라우저 로그인 필요, 이번 세션에서 못 봄)
- [ ] 저장된 Wi-Fi 프로파일 `PELIKAN` / `netplan-wlan0-pelikan` 의 출처

## 5. 다음 순서
1. 팀 확인: §4 작업자/장비 항목 → 2호기(깨끗함)에 `setup_base.sh` 먼저 적용해 검증
2. `install_model.sh` 로 2호기 모델 설치 → `litert-lm serve` 응답 확인
3. mosquitto 2대 통신 (2호기 브로커 ↔ 3호기 클라이언트) → 토픽은 백엔드와 합의
4. systemd: litert-lm / backend / mosquitto / 키오스크(labwc autostart) 등록
5. SoftAP 전환 스크립트 (hostapd vs nmcli 결정 후)
6. 전원 테스트: 추론 중 `vcgencmd get_throttled` 반복 측정
7. 이미지 복제 절차 (rpi-imager + 첫 부팅 시 hostname/role 설정)
