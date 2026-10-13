# GPIO와 gpiozero — 버튼 하나, RGB LED 하나로 발언 상태 표현하기

> 작성일: 2026-10-12 · 대상 트랙: HW(배선), 백엔드(상태 머신·asyncio 연동)

## 1. GPIO 기초

- **GPIO**: 소프트웨어로 HIGH/LOW를 읽거나(input) 쓰는(output) 범용 핀. Pi는 40핀 헤더 — 공식 스펙 "Raspberry Pi standard 40-pin header" (https://www.raspberrypi.com/products/raspberry-pi-5/).
- **논리 전압 3.3V**. 5V 신호를 GPIO에 직접 넣으면 안 됩니다(보드 손상). 헤더의 5V 핀은 전원 공급용.
- 핀 번호 체계 두 가지: **BCM(GPIO 번호)** vs **물리 핀 번호(1~40)**. gpiozero는 기본이 BCM 번호(`Button(17)` = GPIO17). `"BOARD11"`처럼 물리 번호 문자열도 지원. 팀 배선도에는 **둘 다** 적으세요.
- 핀 하나가 공급할 수 있는 전류는 작습니다 → LED는 반드시 **직렬 저항**(색별로 계산, 보통 수백 Ω)을 달고, 큰 부하는 트랜지스터로 구동.

## 2. Pull-up / Pull-down

버튼이 안 눌렸을 때 핀이 아무 데도 연결되지 않으면 **floating**(노이즈로 HIGH/LOW가 랜덤). 저항으로 기본값을 잡아 줍니다.

| 방식 | 기본 상태 | 버튼 배선 | 눌렀을 때 |
|---|---|---|---|
| **Pull-up** (gpiozero 기본) | HIGH | GPIO ↔ 버튼 ↔ **GND** | LOW |
| Pull-down | LOW | GPIO ↔ 버튼 ↔ **3V3** | HIGH |

gpiozero `Button` 문서 (https://gpiozero.readthedocs.io/en/stable/api_input.html):
- `pull_up=True`(기본): 핀을 내부 pull-up, 버튼 반대편을 **GND**에 연결.
- `pull_up=False`: 내부 pull-down, 버튼 반대편을 **3V3**에.
- `pull_up=None`: 내부 저항 없음(floating) → 외부 저항을 달고 `active_state`를 지정해야 함.

→ **권장: 기본값(pull_up=True) + 버튼을 GPIO와 GND 사이에 연결.** 배선이 가장 단순합니다.

## 3. Debounce

기계식 버튼은 눌리는 순간 접점이 수 ms 동안 떨려 **한 번 누름이 여러 번의 엣지**로 들어옵니다. 우리 UX는 "한 번 더 누르면 취소"이므로 채터링이 곧 **요청→즉시 취소** 버그가 됩니다.

- gpiozero: `bounce_time`(초). 기본 `None` = 소프트웨어 디바운스 없음. 값을 주면 첫 변화 이후 그 시간 동안의 상태 변화를 무시.
- 시작값 제안: `bounce_time=0.05`(50ms). 너무 크면 빠른 연타를 놓침.
- 추가 방어: 상태 머신에서 **상태 전이 후 300ms 내 입력 무시**(최소 간격) — 소프트웨어 레벨 안전장치.
- 길게 누르기가 필요하면 `hold_time`(기본 1초), `when_held`, `hold_repeat`(기본 False) 사용.

## 4. Pi 5에서의 gpiozero: RP1과 lgpio

- Pi 5는 GPIO 헤더가 SoC가 아니라 **RP1**(Raspberry Pi가 만든 I/O 컨트롤러 칩)에 연결되어 있습니다. 그래서 `/dev/mem`으로 SoC 레지스터를 직접 만지던 **RPi.GPIO는 Pi 5에서 동작하지 않습니다**(2차 출처 설명: https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-5-gpio-rpigpio-not-working-alternatives).
- gpiozero 공식 문서 (https://gpiozero.readthedocs.io/en/latest/api_pins.html):
  - 기본 pin factory 시도 순서: **lgpio → rpigpio → pigpio → native**
  - "**Only lgpio works on the Pi 5.**" (나머지는 "not Pi 5")
  - `GPIOZERO_PIN_FACTORY` 환경변수로 강제 지정 가능 → systemd 유닛에 `Environment=GPIOZERO_PIN_FACTORY=lgpio`를 명시해 두면 디버깅이 쉬움.
- gpiozero 2.0부터 LGPIOFactory가 기본 (changelog: https://gpiozero.readthedocs.io/en/v2.0.1.post3/_sources/changelog.rst.txt)
- **venv 주의**: Pi OS에서 gpiozero·lgpio는 apt 패키지(`python3-gpiozero`, `python3-lgpio`)로 들어 있습니다. venv를 만들 때 `python3 -m venv --system-site-packages .venv`로 만들면 시스템 패키지를 그대로 쓸 수 있어 lgpio 빌드 문제를 피할 수 있습니다(pip로 lgpio를 설치하려면 C 라이브러리 필요 — 방법은 ❓ 환경별로 확인).
- gpiochip 번호: Pi 5 헤더가 `gpiochip4`인지 `gpiochip0`인지 커널 버전에 따라 다르다는 상반된 자료가 있음 → ❓ 확인불가. **실물에서 `gpiodetect`/`gpioinfo`로 확인**(gpiozero를 쓰면 보통 신경 쓸 필요 없음).
- 권한: GPIO 접근에는 사용자가 `gpio` 그룹에 속해야 하는 경우가 있음(Pi OS 기본 사용자는 포함) — `groups`로 확인.

## 5. gpiozero 출력 장치

공식 문서 (https://gpiozero.readthedocs.io/en/stable/api_output.html):

```python
LED.blink(on_time=1, off_time=1, n=None, background=True)
PWMLED.blink(on_time=1, off_time=1, fade_in_time=0, fade_out_time=0, n=None, background=True)
PWMLED.pulse(fade_in_time=1, fade_out_time=1, n=None, background=True)
RGBLED(red, green, blue, active_high=True, initial_value=(0,0,0), pwm=True, pin_factory=None)
RGBLED.blink(on_time=1, off_time=1, fade_in_time=0, fade_out_time=0,
             on_color=(1,1,1), off_color=(0,0,0), n=None, background=True)
RGBLED.pulse(fade_in_time=1, fade_out_time=1, on_color=(1,1,1), off_color=(0,0,0), n=None, background=True)
```

- `RGBLED.color = (r, g, b)` — 각 0.0~1.0 (pwm=True일 때 밝기 혼합 가능 → **주황색**을 만들 수 있음).
- **Common anode** RGB LED면 `active_high=False` (공식 문서 명시). LED 종류(common anode/cathode)를 먼저 확인!
- `background=True`(기본): blink가 별도 스레드에서 돌고 즉시 리턴. 다른 상태로 바꾸려면 `.off()`나 `.color=` 설정 시 기존 blink가 중단됨.
- PWM 구현: lgpio 팩토리에서의 PWM 방식(소프트웨어 타이밍 여부)과 깜빡임 품질은 ❓ 확인불가 — 실물로 확인. LED 상태 표시 용도로는 충분할 것으로 예상.

## 6. 우리 상태 → LED 매핑

### 상태 머신

```
          버튼 클릭                  모더레이터 승인(MQTT)
 [IDLE] ───────────▶ [REQUESTING] ───────────────────▶ [SPEAKING]
   ▲  LED off         주황 깜빡임        │              초록 고정, 마이크 ON
   │                                   │ 버튼 재클릭(취소)       │
   │◀──────────────────────────────────┘                         │ 종료(버튼/모더레이터/타임아웃)
   │◀────────────────────────────────────────────────────────────┘
                              [END] → 정리 후 IDLE
```

| 상태 | LED | 마이크 | 버튼 입력 시 |
|---|---|---|---|
| IDLE | off | OFF | → REQUESTING (발언 요청 publish) |
| REQUESTING | **주황 깜빡임** | OFF | → IDLE (요청 취소 publish) |
| SPEAKING | **초록 고정** | **ON** | → END (발언 종료) — 정책은 기획 확정 필요 |
| END | (짧게 off) | OFF | 무시 |

> "SPEAKING 중 버튼 = 종료"인지, 모더레이터만 종료할 수 있는지는 기획 확정 사항입니다(❓). 아래 코드는 버튼 종료를 허용하는 버전.

### 코드 스케치 (asyncio 백엔드 연동)

gpiozero 콜백(`when_pressed`)은 **gpiozero 내부 스레드**에서 호출됩니다. asyncio 이벤트 루프로 안전하게 넘기려면 `loop.call_soon_threadsafe`를 쓰세요.

```python
import asyncio
from enum import Enum, auto
from gpiozero import Button, RGBLED

class S(Enum):
    IDLE = auto(); REQUESTING = auto(); SPEAKING = auto(); END = auto()

ORANGE = (1.0, 0.35, 0.0)   # LED마다 색감 다름 → 실물 보고 조정
GREEN  = (0.0, 1.0, 0.0)

class Device:
    def __init__(self, loop: asyncio.AbstractEventLoop, mqtt):
        self.loop, self.mqtt, self.state = loop, mqtt, S.IDLE
        self.led = RGBLED(red=5, green=6, blue=13, active_high=True)  # 핀·극성은 배선에 맞게
        self.btn = Button(17, pull_up=True, bounce_time=0.05)
        self.btn.when_pressed = lambda: loop.call_soon_threadsafe(self.on_button)
        self._last = 0.0

    def set_state(self, s: S):
        self.state = s
        if s is S.IDLE:        self.led.off()
        elif s is S.REQUESTING: self.led.blink(on_time=0.4, off_time=0.4, on_color=ORANGE)
        elif s is S.SPEAKING:  self.led.color = GREEN      # blink 스레드 자동 중단
        elif s is S.END:       self.led.off()
        # TODO: WebSocket으로 UI에 상태 push, 마이크 on/off

    def on_button(self):               # 이벤트 루프 스레드에서 실행됨
        now = self.loop.time()
        if now - self._last < 0.3:     # 상태 머신 레벨 연타 방지
            return
        self._last = now
        if self.state is S.IDLE:
            self.set_state(S.REQUESTING); self.mqtt.publish_request()
        elif self.state is S.REQUESTING:
            self.set_state(S.IDLE); self.mqtt.publish_cancel()
        elif self.state is S.SPEAKING:
            self.set_state(S.END); self.mqtt.publish_end(); self.set_state(S.IDLE)

    def on_granted(self):              # MQTT에서 승인 수신 시 (루프 스레드에서 호출되도록)
        if self.state is S.REQUESTING:
            self.set_state(S.SPEAKING)
```

설계 포인트:
- **상태의 단일 진실 공급원(SSOT)은 백엔드**. UI(터치)와 물리 버튼 모두 같은 `on_button` 경로를 타게 하면 상태 불일치가 없습니다.
- 승인 메시지가 취소 직후에 도착하는 **경쟁 상태**: REQUESTING이 아닐 때 온 승인은 무시 + 모더레이터에게 취소를 다시 알림.
- 프로세스 종료 시 `led.close()`, `btn.close()` — systemd 재시작 시 핀이 점유된 채 남는 문제 예방.

## 7. 개발 PC에서 테스트 (Mock)

gpiozero는 **MockFactory**를 제공합니다(`GPIOZERO_PIN_FACTORY=mock`). 노트북에서 상태 머신 단위 테스트가 가능합니다.

```python
from gpiozero import Device as GZ
from gpiozero.pins.mock import MockFactory, MockPWMPin
GZ.pin_factory = MockFactory(pin_class=MockPWMPin)   # RGBLED(pwm=True) 테스트용
btn_pin = GZ.pin_factory.pin(17)
btn_pin.drive_low()   # 누름 (pull-up 기준)
btn_pin.drive_high()  # 뗌
```

## 실습 체크리스트 (Pi 실물, 1시간 이내)

- [ ] `pinout` 명령으로 헤더 핀 배치 확인, 사용할 GPIO 번호(BCM)와 물리 핀 번호를 표로 기록
- [ ] `python3 -c "from gpiozero import Device, LED; l=LED(5); print(Device.pin_factory)"`로 팩토리가 LGPIOFactory인지 확인
- [ ] 버튼을 GPIO17–GND에 연결, `bounce_time=None`과 `0.05`에서 `when_pressed` 카운트를 비교(채터링 관찰)
- [ ] RGB LED의 common anode/cathode 확인 후 `RGBLED`로 빨강·초록·파랑·주황 표시
- [ ] 6절 상태 머신을 asyncio 없이 단순 루프로 돌려 IDLE→REQUESTING→(취소)→IDLE 전이 확인
- [ ] `gpiodetect`로 RP1 gpiochip 번호 확인
- [ ] 노트북에서 MockFactory로 상태 머신 테스트 1개 작성
