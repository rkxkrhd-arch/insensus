# Raspberry Pi 5 전원·발열 — 배터리 구동에서 추론 중 리부트를 막으려면

> 작성일: 2026-10-12 · 대상 트랙: HW(전원·배터리), 백엔드(모니터링), MT(부하 생성) · 기획서 사전검증 항목 담당자 필독

## 1. 왜 중요한가

기획서 사전검증 항목: **"추론 전류 스파이크 시 저전압 리부트"**. LLM decode는 4코어를 수 초간 풀로 사용하므로 순간 전류가 크게 뛰고, 배터리 + 부스트 컨버터 구성은 벽 어댑터보다 전압 강하(droop)에 약합니다. 데모 중 리부트 = 시연 실패이므로 **2주차 안에 검증**해야 합니다.

## 2. Pi 5 전원 요구사항 (공식)

출처: https://www.raspberrypi.com/documentation/computers/raspberry-pi.html , https://www.raspberrypi.com/products/raspberry-pi-5/

| 항목 | 내용 |
|---|---|
| 정격 | "5V/5A DC power via USB-C, with Power Delivery support" |
| 최소(부팅 가능) | 5V **3A**(15W) USB-C 전원 |
| 권장 | **USB-PD** 지원 5V **5A**(25W) 전원 |
| 5A 전원으로 인식 시 | USB 주변기기 전류 한도 **1.6A** |
| 그 외 전원(3A 등) | USB 주변기기 전류 한도 **600mA**로 제한 |
| 3A 전원에서 USB 부팅 | 기본 비활성 (`usb_max_current_enable=1`로 해제 가능) |
| 보드 자체 소비(bare-board) | 800mA (공식 표) |
| 팬 커넥터 | "USB 주변기기와 **같은 전류 한도**를 공유" |
| 저전압 감지 | 공급 전압이 **4.63V(±5%) 미만**으로 떨어지면 감지, 커널 로그 기록 |

### 3A(또는 PD 미지원) 전원이면 무슨 일이?

Pi 5는 USB-PD 협상으로 "이 전원이 5A를 줄 수 있는지" 확인합니다. **부스트 컨버터 모듈은 대개 PD 협상을 하지 않으므로**(모듈 사양 확인 필요 ❓) 실제로 5A를 줄 수 있어도 Pi는 3A 전원으로 간주할 수 있습니다. 그러면:
1. USB 주변기기 합계 600mA 제한 → **USB 마이크 + USB 오디오 + (USB 터치 컨트롤러) + 팬**이 같은 한도를 나눠 씀.
2. 데스크톱에 저전력 전원 경고가 뜰 수 있음.

우회 설정 (공식 문서):
- `PSU_MAX_CURRENT` (Pi 5 전용, 부트로더 EEPROM 설정): "USB-PD 협상을 건너뛰고 해당 전류 정격의 전원에 연결됐다고 가정". 보통 `3000` 또는 `5000`. 설정: `sudo rpi-eeprom-config --edit`
- `usb_max_current_enable=1` (`/boot/firmware/config.txt`): USB 전류 한도를 높게 설정. 현재 상태 확인: `vcgencmd get_config usb_max_current_enable`

> ⚠️ 이 설정들은 "전원이 정말로 5A를 줄 수 있다"는 **약속**입니다. 부스트 컨버터가 실제로 못 주면 전압이 무너져 리부트가 납니다. 그래서 3절의 측정이 필수입니다.

### 배터리 + 부스트 구성 체크포인트
- Li-ion 셀 전압은 방전에 따라 떨어지고, 부스트는 입력 전압이 낮을수록 더 큰 입력 전류를 끌어옴 → **배터리가 덜 찼을 때 스파이크에 가장 취약**. 테스트는 배터리 잔량 낮은 상태에서도 할 것.
- 케이블·커넥터 저항으로도 전압이 떨어짐(5A에서 0.05Ω만 돼도 0.25V 강하 = 계산값). 짧고 굵은 USB-C 케이블(5A 대응, e-marker) 사용.
- Pi 5 입력 전압 실측: `vcgencmd pmic_read_adc EXT5V_V` (Pi 5 PMIC ADC 읽기 — 커뮤니티에서 널리 쓰이나 이번 조사에서 공식 문서 확인 못 함 ❓). 동작하면 가장 직접적인 지표.

## 3. 저전압·스로틀 감지: `vcgencmd get_throttled`

공식 비트 정의 (https://www.raspberrypi.com/documentation/computers/os.html):

| Bit | Hex | 의미 |
|---|---|---|
| 0 | `0x1` | Undervoltage detected (**지금** 저전압) |
| 1 | `0x2` | Arm frequency capped |
| 2 | `0x4` | Currently throttled |
| 3 | `0x8` | Soft temperature limit active |
| 16 | `0x10000` | Undervoltage has occurred (부팅 후 **한 번이라도**) |
| 17 | `0x20000` | Arm frequency capping has occurred |
| 18 | `0x40000` | Throttling has occurred |
| 19 | `0x80000` | Soft temperature limit has occurred |

읽는 법:
- `throttled=0x0` → 깨끗함.
- `0x50000` → 비트 16 + 18: **과거에** 저전압이 있었고 그로 인해 스로틀링이 있었음(지금은 정상).
- 하위 4비트 = 현재 상태, 16~19비트 = 부팅 이후 이력. **이력 비트가 켜졌다면 이미 위험 신호**.

파이썬 해석기:

```python
import subprocess
BITS = {0:"UV_NOW",1:"CAP_NOW",2:"THR_NOW",3:"SOFT_NOW",
        16:"UV_EVER",17:"CAP_EVER",18:"THR_EVER",19:"SOFT_EVER"}
def throttled():
    out = subprocess.check_output(["vcgencmd","get_throttled"], text=True)  # "throttled=0x50000"
    v = int(out.strip().split("=")[1], 16)
    return v, [n for b, n in BITS.items() if v & (1 << b)]
```

> 저전압이 너무 급격하면 플래그가 기록되기도 전에 리셋될 수 있습니다. 그래서 로그를 **매초 디스크에 flush** 하고, 리부트 후 `journalctl -b -1`로 이전 부팅의 마지막 로그를 확인합니다(persistent journal 필요 → `linux-systemd-deploy.md`).

## 4. 발열과 스로틀링

공식 (https://www.raspberrypi.com/documentation/computers/raspberry-pi.html):
- **80°C ~ 85°C**: Arm 코어 점진적 스로틀링
- **85°C**: Arm 코어 + GPU 스로틀링 (모든 모델 hard limit)
- 공식 Pi 5 팬(Active Cooler / 케이스 팬) 곡선:

| 온도 | 팬 속도 |
|---|---|
| < 50°C | 꺼짐 |
| 50°C | 30% |
| 60°C | 50% |
| 67.5°C | 70% |
| 75°C | 100% |

(내려갈 때는 각 기준보다 5°C 낮아져야 감속 — 히스테리시스)

- Active Cooler: 4핀 팬 헤더로 5V 공급, PWM + 타코미터, 최대 8000 RPM ±15% — https://www.raspberrypi.com/products/active-cooler/ . 전력 소비는 공식 페이지에 미기재(❓).
- 팬 전류는 USB 한도와 공유(2절) → 600mA 모드에서 USB 장치가 많으면 여유가 줄어듦.
- 케이스 안에 넣으면 공기 흐름이 막혀 쿨러 효과가 줄어듦. **최종 케이스 상태로 테스트**.
- 확인 명령: `vcgencmd measure_temp`, `vcgencmd measure_clock arm`(스로틀 시 클럭 하락이 보임).

## 5. 사전검증 테스트 절차 (기획서 항목)

**목표**: 최종 배터리·부스트·케이블·쿨러·주변기기 구성에서, 최악 부하 30분 동안 **저전압 이력 비트(16) 0, 리부트 0, 85°C 미도달**.

### 5.1 준비
1. 최종 구성 그대로: 배터리 → 부스트 → USB-C → Pi 5, USB 마이크, USB 오디오, 터치 디스플레이, Active Cooler.
2. persistent journal 활성화(`sudo mkdir -p /var/log/journal && sudo systemctl restart systemd-journald`).
3. `sudo apt install stress-ng`
4. 테스트 전 리부트 → `vcgencmd get_throttled`가 `0x0`인지 확인(이력 초기화).

### 5.2 로거 (1초 간격, 매 줄 flush)

```bash
#!/usr/bin/env bash
# power_log.sh — 사용: ./power_log.sh > power_$(date +%H%M).csv
echo "ts,temp_c,arm_hz,throttled,ext5v"
while true; do
  t=$(vcgencmd measure_temp | grep -o '[0-9.]*')
  f=$(vcgencmd measure_clock arm | cut -d= -f2)
  th=$(vcgencmd get_throttled | cut -d= -f2)
  v=$(vcgencmd pmic_read_adc EXT5V_V 2>/dev/null | grep -o 'volt([0-9]*)=[0-9.]*V' | cut -d= -f2)  # ❓ 미지원 시 빈칸
  echo "$(date +%s.%N),$t,$f,$th,$v"
  sync   # 갑작스런 리셋 대비
  sleep 1
done
```

### 5.3 부하 시나리오 (각 단계 로그 유지)

| 단계 | 시간 | 부하 | 목적 |
|---|---|---|---|
| A | 5분 | 유휴(UI만 켬) | 기준선 |
| B | 10분 | `stress-ng --cpu 4 --timeout 600s` | 지속 CPU 최대 부하·발열 |
| C | 10분 | **실제 LLM 번역 루프**(문장 반복 번역) + ASR 녹음 + TTS 재생 | 실제 스파이크 패턴 |
| D | 5분 | C를 켜고 끄기를 10초 간격 반복 | **부하 급변(스파이크)** — 저전압이 가장 잘 나는 패턴 |
| E | — | 배터리 잔량 낮은 상태(예: 20%)에서 C·D 재실행 | 최악 조건 |

### 5.4 판정과 기록
- 합격: 모든 단계에서 throttled 비트 0/16 미발생, 리부트 없음, 최고 온도 < 80°C(여유 확보 목표).
- 리부트 발생 시: `journalctl -b -1 -k | tail -50`, `journalctl --list-boots`로 부팅 이력 확인.
- 결과는 CSV + 그래프(온도, 클럭, throttled)로 팀 문서에 첨부.
- 실패 시 대응 순서: 케이블 교체 → 부스트 모듈 용량 상향 → 배터리 병렬(용량·방전율↑) → LLM 스레드 축소(피크 전류↓) → 출력 측 대용량 캐패시터(HW 담당 검토 ❓).

## 6. 소프트웨어에서 할 일

- 백엔드가 10초마다 `get_throttled`를 읽어 **UI/로그에 표시**, 이력 비트가 켜지면 경고 LED 패턴 고려.
- 저전압 감지 시 LLM 스레드를 줄이거나 동시 요청을 막는 "절전 모드"는 6주 범위에서 선택사항.

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `vcgencmd get_throttled`, `vcgencmd measure_temp`, `vcgencmd measure_clock arm` 실행해 값 읽기
- [ ] `vcgencmd get_config usb_max_current_enable` 확인 → 지금 전원이 5A로 인식되는지 판단
- [ ] `vcgencmd pmic_read_adc EXT5V_V`가 동작하는지 확인(❓)
- [ ] `sudo rpi-eeprom-config`로 현재 EEPROM 설정 읽기(편집은 HW 담당과 합의 후)
- [ ] 5.2 로거를 켜고 `stress-ng --cpu 4 --timeout 300s` 실행, 온도·클럭·팬 소리 변화 관찰
- [ ] 쿨러를 뗀 상태(짧게, 주의)와 장착 상태의 5분 후 온도 비교
- [ ] 리부트 후 `journalctl -b -1 | tail`이 동작하는지(persistent journal) 확인
