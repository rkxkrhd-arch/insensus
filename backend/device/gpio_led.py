# gpio_led.py: 패턴을 실제 RGB LED 핀에 건다 (S15P31E111-117)
#
# 돌려 보기 (핀이 없어도 된다 — mock 핀으로 돈다)
#   cd backend && ../.venv/bin/python -m device.gpio_led --mock
#   cd backend && ../.venv/bin/python -m device.gpio_led --moderator --mock   # 진행자 표
#   cd backend && ../.venv/bin/python -m device.gpio_led --seconds 3          # 실제 핀. 파이에서만
#
# ⚠️ `python backend/device/gpio_led.py` 로는 안 돈다. 이 파일은 contract.events 를
#    import 하는데, 파일을 바로 주면 sys.path 머리가 backend/device/ 라 contract 가 안 보인다
#    (gpio_in.py 도 S15P31E111-143 부터 같은 자리에 왔다 — device.log_gate 를 import 한다).
#    `cd backend && python -m ...` 는 저장소가 정한 실행 모양이다
#    (contract/events.py 머리 "패키지 배치와 실행" 절: `cd backend && python -m main`).
#
# 하는 일은 둘이고 가름이 gpio_in.py 와 같다. **둘이 파일로도 갈려 있다.**
#   led_pattern.pattern_for   상태를 (색, 점멸) 로 바꾼다. 순수 함수다 — 핀도 설정값도 안 본다
#   StatusLed                 그 패턴을 실제 핀에 건다. 이 파일이다
#
#   ⚠️ 왜 갈랐나. 표는 gpiozero 를 아예 안 쓰고 핀 쪽은 표의 규칙을 안 본다 — 서로 모르는
#      둘이었다. 부르는 코드가 붙기 전이라 다른 파일을 안 건드리고 뗄 수 있었다.
#
# 핀 번호 — 설정값이고, 여기 기본값은 **W-01 배선 청사진(2026-11-11 r3)의 번호**다 (S15P31E111-223)
#   바꾸려면 코드가 아니라 LedPins 로 넣는다.
#   표기: GPIO18 은 BCM 번호, 물리 12번 은 헤더에서 센 핀 자리다 (gpio_in.py 머리와 같다).
#
#     색        BCM       물리 핀
#     빨강      GPIO18    물리 12번
#     초록      GPIO23    물리 16번
#     파랑      GPIO24    물리 18번
#     공통(-)   —         물리 14번 (GND)
#
#   gpio_in.py 의 GpioPins 가 GPIO5·17·22·27 을 쓴다. 비워 두는 핀은 거기 머리 주석에 있다.
#   ⚠️ 앞판(S15P31E111-154)은 「화면 커넥터가 헤더 물리 1~26번 핀을 덮는다」는 전제로 GPIO12·19·13 을
#      골랐다. 화면을 점퍼선으로 이으면서 그 전제가 없어졌다.
#   GPIO18 은 하드웨어 PWM 이 되는 핀이고(GPIO12·13·18·19) GPIO23·24 는 아니다.
#   ⚠️ 지금은 하드웨어 PWM 을 안 쓴다. gpiozero 의 PWMLED 는 핀 공장이 주는 PWM 을 쓰고,
#      lgpio 공장은 소프트웨어 PWM 이다. 그래서 어느 핀이 하드웨어 PWM 인지는 **지금 효과가 없다.**
#   ⚠️ infra/device-config.md 의 "gpio" 칸은 BCM 번호로 led_r 22 · led_g 27 · led_b 23 이다. 청사진과
#      다르다(GPIO22·27 은 다이얼이 쓴다). 그 파일은 인프라가 고친다 — 여기서 맞추지 않는다
#      (gpio_in.py 가 button 17 을 두고 같은 말을 적어 두었다).
#
# 색값 · 점멸 주기 · 밝기 — 전부 설정값이다
#   요청 중은 **노랑 (1.0, 0.35, 0.0)** 이다 (S15P31E111-174, 2026-11-05 팀 결정 · 화면 쪽과 합의).
#   이 부품은 초록이 빨강보다 훨씬 밝아서, 초록 칸 0.35 가 눈에는 노랑으로 보인다.
#
#   ⚠️ **주황을 노리던 때의 기록이다** — 지금 값이 틀렸다는 말이 아니다.
#      설계 글이 「주황」이라 2026-11-01 에 단말에서 눈으로 (1.0, 0.02, 0.0) 까지 내렸다.
#      0.35 는 주황으로 안 보였기 때문이다 (S15P31E111-154). 그런데 0.02 면 초록이 한 주기에
#      0.2ms 만 켜져서, ASR·MT·TTS 가 CPU 를 물면 gpiozero 의 PWM 스레드가 밀려 그 0.2ms 가
#      통째로 날아갔다. 번역(Gemma, 한 번 2.8~3.5초)을 60초 돌리는 동안 **빨강으로 보였다**
#      (ssafy-03, 2026-11-01. 발열이 아니다 — 최고 58.7°C · get_throttled 내내 0x0).
#      빨강은 연결 끊김 색이라 사람이 단말을 잘못 읽는다. 그래서 주황을 버리고 0.35 로 되돌렸다.
#      0.35 면 초록이 3.5ms 켜진다 — 열일곱 배 여유다. 번역을 켰다 껐다 하며 세 바퀴 봤고
#      세 번 다 노랑으로 남았다 (2026-11-05, 사람 눈. 광센서로는 안 쟀다).
#   ℹ️ (1.0, 0.63, 0.0) 도 나란히 놓고 보고 0.35 를 골랐다 (2026-11-05). 버린 후보라 적어 둔다.
#
#   점멸 주기 0.4초/0.4초 와 밝기는 아직 저장소 F-08 절의 시작값이다 ⚠️ — 실물에서 안 쟀다.
#   값이 정해지면 LedTiming 에 넣는다 — 코드는 안 고친다.
#
# 스레드 계약 — 이 파일에 락이 없는 이유
#   open() · show() · show_local() · check() · close() 는 **한 스레드에서만** 부른다
#   (이벤트 루프).
#   ⚠️ **check() 도 이 목록에 있다.** 이름이 「보기만 한다」처럼 읽히는데 아니다 — 핀을 해제하고
#      (_release) 세는 칸을 올린다. watchdog 을 붙일 때 **watchdog 제 스레드에서 부르지 않는다.**
#      루프에 넘긴다 (gpio_in.py 가 부품을 다시 여는 자리에 같은 말을 적어 두었다).
#      진짜 B 는 그래서 1초 확인을 루프의 call_later 로 건다 (device_b.py 머리 "상태 LED", S15P31E111-174).
#      어기면 루프가 _apply 로 쓰는 중에 watchdog 이 그 장치를 닫는다.
#   audio_in.MicInput · gpio_in.GpioInput 과 같은 규칙이다. A 가 DeviceState 를 루프 스레드에서
#   건네므로(contract/events.py 의 스레드 절) 그대로 맞는다.
#   점멸은 gpiozero 가 제 스레드에서 돌린다. 그 스레드와 우리가 같이 만지는 값은 없다 —
#   패턴을 바꿀 때 gpiozero 가 먼저 그 스레드를 멈추고 join 한 뒤에 새 값을 쓴다
#   (output_devices.py 917행 value setter → 1102행 _stop_blink).
#
#   ⚠️ 그 join 이 루프를 얼마나 잡아 두는가. 점멸 스레드가 Event.wait(delay) 에 걸려 있다가
#      set 과 동시에 깨어나므로 on_time 만큼 기다리지 않는다 (threads.py 44행 stop →
#      stopping.set() 후 join). test_gpio_led.py 가 on_time 5초짜리 점멸을 바꿔 보고
#      그 시간을 잰다. ⚠️ 잰 곳은 노트북이고 파이가 아니다. 눌림부터 LED 까지 0.3초(D-58)는
#      실물에서 다시 잰다.

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, fields

from contract.events import DeviceState, DeviceStatus

from device.led_pattern import (
    KNOWN_STATUS,
    OFF,
    Color,
    Local,
    Pattern,
    Role,
    pattern_for,
    table,
)
from device.log_gate import LogGate

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LedPins:
    """BCM 번호와 배선 모양. W-01 배선 청사진(2026-11-11 r3)의 번호다 — 위 주석."""

    red: int = 18  # 물리 12번
    green: int = 23  # 물리 16번
    blue: int = 24  # 물리 18번

    # 공통 캐소드(공통 음극)다. 저항 셋이 GND 쪽이 아니라 **신호 쪽**에 붙는다.
    # 공통 애노드 부품으로 바뀌면 이 값만 False 로 둔다. 부품은 공통 캐소드로 이미 받아 두었다.
    active_high: bool = True

    def __post_init__(self) -> None:
        """LedTiming · LedColors 와 같은 규칙이다. 다만 **핀 번호는 안 건드린다.**

        gpiozero 는 `12` 도 `"12"` 도 `"GPIO12"` 도 `"BOARD32"` 도 받는다 — 글자라고 틀린
        것이 아니다. 틀린 번호와 이미 잡힌 번호는 open() 이 못 열고 로그로 남긴다.
        여기서 미리 거르면 **맞는 설정을 틀렸다고 막게 된다.**

        ⚠️ active_high 는 다르다. 설정에서 `"false"` 로 오면 **참으로 읽힌다** — 공통 애노드
        부품을 공통 캐소드로 몰아서 **모든 색이 뒤집히는데** 예외가 나지도, 적히지도, 세어지지도
        않는다. 위 주석이 「이 값만 False 로 둔다」고 적어 둔 그 길이 글자 하나로 막힌다.
        """
        value = self.active_high
        if isinstance(value, bool):
            return
        if value in (0, 1):
            # 설정 형식에 따라 0·1 로 올 수 있다. 뜻이 분명하니 바꿔 받기만 한다
            object.__setattr__(self, "active_high", bool(value))
            return
        # 뜻을 알 수 없다. 지금 부품이 공통 캐소드라 True 로 두고 **적는다**
        _log.error(
            "active_high 가 %r 이다 - 참/거짓이 아니다. True(공통 캐소드)로 둔다. "
            "글자는 \"false\" 도 참으로 읽혀서 모든 색이 뒤집힌다",
            value,
        )
        object.__setattr__(self, "active_high", True)


@dataclass(frozen=True)
class LedColors:
    """색값. 노랑은 실물에서 눈으로 맞춘 값이고, 나머지 셋은 저장소 F-08 절의 시작값이다.

    ⚠️ 노랑의 초록 칸을 0.02 근처로 내리면 **번역이 도는 동안 빨강으로 보인다** (주황을 노리던
    2026-11-01 판). 까닭과 재 본 것은 이 파일 머리의 「색값 · 점멸 주기 · 밝기」 절에 있다.
    """

    yellow: tuple[float, float, float] = (1.0, 0.35, 0.0)  # 요청 중. 초록 칸을 내리면 번역 중에 빨강으로 보인다
    green: tuple[float, float, float] = (0.0, 1.0, 0.0)
    red: tuple[float, float, float] = (1.0, 0.0, 0.0)
    blue: tuple[float, float, float] = (0.0, 0.0, 1.0)

    def __post_init__(self) -> None:
        """LedTiming 과 **같은 규칙**이다. 설정에서 오는 값이라 스스로 걸러 낸다.

        ⚠️ 예외를 일으키기만 하면 **LED 가 영영 깜깜해진다.** rgb() 에서 예외가 나면 _apply 가 핀을 해제하고,
        watchdog 이 다시 열어도 같은 값에서 또 난다. 빨강 칸이 틀어져 있으면 이 파일이
        「절대 가리면 안 된다」고 적어 둔 연결 끊김 빨강 점멸이 바로 그 경우에만 안 보인다.
        그래서 **기본값으로 돌리고 적는다.** rgb() 의 검사는 그 뒤에 남는 그물이다.
        """
        for f in fields(self):
            value = getattr(self, f.name)
            # ⚠️ **list 도 받는다.** 설정은 JSON·YAML 로 오고 거기서 [1.0, 0.5, 0.0] 은
            #    tuple 이 아니라 list 다. tuple 만 받으면 **맞는 설정을 틀렸다고 막고**
            #    기본값으로 되돌리면서 「세 칸짜리 수가 아니다」라고 거짓말까지 한다 —
            #    LedPins 가 핀 번호를 두고 안 하기로 한 바로 그것이다.
            ok = isinstance(value, (tuple, list)) and len(value) == 3 and all(
                isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c)
                for c in value
            )
            if ok and not isinstance(value, tuple):
                object.__setattr__(self, f.name, tuple(value))
                continue
            if not ok:
                _log.error(
                    "%s 색값이 %r 이다 - 세 칸짜리 수가 아니다. 기본값 %r 로 돌린다",
                    f.name,
                    value,
                    f.default,
                )
                object.__setattr__(self, f.name, f.default)

    def rgb(self, color: Color, brightness: float = 1.0) -> tuple[float, float, float]:
        """색 이름을 핀에 쓸 값으로. 밝기는 세 칸에 똑같이 곱한다.

        ⚠️ 밝기를 곱해도 **색이 그대로 어두워지지는 않는다** — 사람 눈과 LED 의 밝기는 선형이
        아니라서 비율이 틀어져 보일 수 있다. 짐작이고 실물에서 안 봤다. 노랑이 특히 위험하다
        (세 칸 중 둘이 0 이 아니라서). 부품이 오면 여기부터 본다.
        """
        if color is Color.OFF:
            return (0.0, 0.0, 0.0)
        base = getattr(self, color.value)
        if len(base) != 3:
            # ⚠️ **조용히 틀리는 쪽을 막는다.** RGBLED 의 value setter 는 zip 이라 칸이 모자라면
            #    남은 핀이 **앞 색 그대로** 남는다 — 파랑 다음 초록이 cyan 으로 보이는데
            #    pattern 은 "green 점등" 이라고 답하고 세는 칸도 안 는다. 색값은 설정에서
            #    온다 (D-57). 여기서 예외를 일으키면 _apply 의 except 가 받아 적고 센다.
            raise ValueError(f"{color.value} 색값이 세 칸이 아니다: {base!r}")
        return tuple(min(1.0, max(0.0, c * brightness)) for c in base)  # type: ignore[return-value]


# 점멸 주기의 바닥과 천장. 이 값들은 D-57 이 정해지면 설정으로 들어올 것이라
# **오타 하나가 그대로 단말에 간다.**
#
#   바닥   0 이나 음수면 gpiozero 의 `stopping.wait(delay)` 가 바로 돌아와
#         (output_devices.py:1141) 핀 셋을 CPU 가 허락하는 만큼 빨리 쓴다 — 파이 5
#         코어 하나를 100% 로 물고, 그 옆에서 ASR·MT·TTS 가 돈다
#   천장   무한대면 `Event.wait(inf)` 가 OverflowError 로 터져 **점멸 스레드가 그 자리에서
#         죽는다** — 켜져 있던 색이 그대로 굳는다. 예외가 나지 않을 만큼 큰 값이어도 사람 눈에는
#         점등과 구별이 안 되니, 점멸이라고 부를 수 있는 선에서 자른다
#
# ⚠️ **NaN 은 바닥도 천장도 못 거른다.** NaN 과의 크기 비교는 전부 거짓이라 `value < MIN` 도
#    `value > MAX` 도 False 다. 그래서 **크기를 보기 전에** math.isfinite 로 먼저 가른다.
#    설정 파일로 들어올 수 있는 값이다 — `json.loads('{"blink_on_s": NaN}')` 가 통과한다.
MIN_BLINK_S = 0.05
MAX_BLINK_S = 5.0
# 숫자가 아니거나 NaN·무한대일 때 돌아갈 자리. 어느 쪽으로 자를지 알 수 없어 바닥도 천장도
# 못 쓴다. 아래 dataclass 의 기본값과 같은 값을 쓴다 — 두 군데에 적지 않으려고 상수로 뺐다.
_FALLBACK_BLINK_S = 0.4
# 밝기가 쓸 수 없는 값일 때 돌아갈 자리. 아래 dataclass 의 기본값과 같다.
_FALLBACK_BRIGHTNESS = 1.0


@dataclass(frozen=True)
class LedTiming:
    """시간과 밝기. 전부 시작값이고 실물에서 잰 값이 아니다 ⚠️ (D-57).

    설정에서 들어오는 값이라 **스스로 걸러 낸다.** 예외는 안 낸다 — 설정이 이상하다고
    백엔드를 멈추면 F-08-R12 가 깨진다. 대신 고치고 적는다.

        작으면    바닥으로 올린다
        크면      천장으로 내린다
        NaN·무한대  어느 쪽인지 알 수 없어 기본값으로 돌린다
        밝기       **안 고친다.** 적기만 한다 — 0 도 「꺼 두고 싶다」일 수 있다
    """

    blink_on_s: float = _FALLBACK_BLINK_S
    blink_off_s: float = _FALLBACK_BLINK_S
    brightness: float = _FALLBACK_BRIGHTNESS

    def __post_init__(self) -> None:
        for name in ("blink_on_s", "blink_off_s"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                _log.error(
                    "점멸 주기 %s 가 %r 이다 - 숫자가 아니거나 NaN·무한대다. %s초로 돌린다. "
                    "NaN 은 크기 비교가 전부 거짓이라 바닥·천장 검사를 그냥 지나간다",
                    name,
                    value,
                    _FALLBACK_BLINK_S,
                )
                object.__setattr__(self, name, _FALLBACK_BLINK_S)
            elif value < MIN_BLINK_S:
                _log.error(
                    "점멸 주기 %s 가 %r 이다. %s초로 올린다 - 이대로 두면 점멸 스레드가 "
                    "쉬지 않고 돌아 코어 하나를 문다",
                    name,
                    value,
                    MIN_BLINK_S,
                )
                object.__setattr__(self, name, MIN_BLINK_S)
            elif value > MAX_BLINK_S:
                _log.error(
                    "점멸 주기 %s 가 %r 이다. %s초로 내린다 - 이대로 두면 점멸이 아니라 "
                    "점등으로 보인다",
                    name,
                    value,
                    MAX_BLINK_S,
                )
                object.__setattr__(self, name, MAX_BLINK_S)
        # 밝기는 **쓸 수 있는 수인지만** 본다. 0 은 고치지 않는다 — 「꺼 두고 싶다」일 수 있어
        # 내가 정할 자리가 아니다. 대신 조용히 두지도 않는다.
        b = self.brightness
        if not isinstance(b, (int, float)) or not math.isfinite(b):
            # ⚠️ 글자면 **점등을 거는 순간 예외가 난다.** 설정 파일에서 따옴표가 붙어 오는 흔한
            #    모양이다("0.5"). rgb() 의 `c * brightness` 가 TypeError 를 내고, _apply 가
            #    그걸 받아 핀을 해제한다 — watchdog 이 다시 열어도 같은 자리에서 또 나서
            #    **LED 가 영영 깜깜하다.** 추적은 처음 한 번만 남아서 조용하기까지 하다.
            #    NaN 은 예외가 안 나는 대신 모든 칸이 0 으로 나간다. 조용한 쪽이 더 나쁘다.
            _log.error(
                "밝기가 %r 이다 - 숫자가 아니거나 NaN·무한대다. %s 로 돌린다",
                b,
                _FALLBACK_BRIGHTNESS,
            )
            object.__setattr__(self, "brightness", _FALLBACK_BRIGHTNESS)
        elif b > 1.0:
            # ⚠️ 1 을 넘기면 **색이 밝아지는 것이 아니라 비율이 틀어진다.** rgb() 가 칸마다
            #    따로 1.0 에서 깎기 때문이다 — 이미 1.0 인 칸은 더 못 오르고 작은 칸만 오른다.
            #    지금 노랑 (1.0, 0.35, 0.0) 에 3 을 곱하면 (1.0, 1.0, 0.0) 으로 가운데 비율만
            #    세 배 가까이 되어 다른 색이 된다.
            #    핀 값은 안 넘치니 아무 데서도 예외가 안 난다.
            _log.error("밝기가 %r 이다. 1.0 으로 내린다 - 넘기면 색 비율이 틀어진다 (작은 칸만 오른다)", b)
            object.__setattr__(self, "brightness", 1.0)
        elif b <= 0:
            _log.warning(
                "밝기가 %r 이다. 모든 패턴이 소등으로 나가는데 pattern 은 색을 답한다 - "
                "LED 로는 아무것도 구별할 수 없다",
                b,
            )


# =====================================================================
# 핀
# =====================================================================


class StatusLed:
    """패턴을 RGB LED 에 건다.

    핀을 못 열어도 예외가 나지 않는다 (F-08-R12). 배선이 없거나 핀이 이미 잡혀 있으면 LED 없이 돈다.
    못 열었다는 것은 is_open 과 로그에 남는다 — 조용히 아무것도 안 하는 쪽으로 두지 않는다.

    핀을 못 연 동안에도 show() 는 패턴을 **기억한다.** 나중에 open() 이 되면 그때 건다.
    그래서 watchdog 이 1초마다 open() 을 다시 불러도 되고, 되살아난 LED 가 지금 상태를 보여 준다.
    """

    def __init__(
        self,
        *,
        role: Role = Role.PARTICIPANT,
        pins: LedPins = LedPins(),
        colors: LedColors = LedColors(),
        timing: LedTiming = LedTiming(),
        pin_factory=None,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        # ⚠️ 설정에서 글자로 올 수 있다. **여기서 한 번** 바꿔 받으면 그 뒤의 `is` 비교가
        #    전부 선다. pattern_for 에서만 바꾸면 show() 의 `self.role is Role.MODERATOR` 가
        #    또 조용히 빗나가서 「표에 없는 줄」을 안 센다.
        #
        # ⚠️ 모르는 값이어도 **여기서 예외가 나면 안 된다.** 설정의 role 이 오타면 그건 설정 오류고,
        #    설정 오류를 빨강 점등으로 보여 주려면 StatusLed 객체가 있어야 한다. 생성자가
        #    죽으면 show_local(CONFIG_ERROR) 를 부를 대상이 없다 — 알리려고 만든 표시가
        #    정작 그 경우에만 못 켜진다. 참여자로 두고 센다.
        #    설정 오류 패턴은 역할과 무관하므로 참여자로 두어도 보여 주는 데 지장이 없다.
        self.bad_role = ""
        try:
            self.role = Role(role)
        except ValueError:
            self.bad_role = str(role)
            self.role = Role.PARTICIPANT
            _log.error(
                "설정의 role 이 %r 이다. 아는 값이 아니라 참여자로 둔다 - "
                "부르는 쪽이 show_local(Local.CONFIG_ERROR) 로 알려야 한다",
                role,
            )
        self.pins = pins
        self.colors = colors
        self.timing = timing
        self._pin_factory = pin_factory
        self._led = None  # gpiozero.RGBLED. 못 열었으면 None
        self._state = DeviceState(status=DeviceStatus.SESSION_WAIT, has_requests=False, moderator=None)
        self._local = Local.NORMAL
        self._pattern = OFF  # 지금 보여 주는 것
        # 로그를 누르는 LogGate (device/log_gate.py). 「누계」와 「이번 장애에서 몇 번째냐」를
        # 한 칸으로 쓰지 않는 것이 이 LogGate 의 전부다.
        #
        # ⚠️ **구간은 핀 하나가 같이 든다.** 핀이 죽으면 열기·쓰기·끄기·닫기·점멸이 다
        #    예외가 나는데 그건 장애 **하나**다 — 「복구했나」를 자리마다 따로 세면 한 번 살아난
        #    것이 다섯 번으로 보인다.
        # 가름이 하나다 — **구간은 핀이 들고, 벌림은 줄마다 든다.**
        #   _pin_gate    이 핀이 지금 장애 구간인가 · 복구했나.  **줄을 정하지 않는다**
        #   아래 다섯     그 줄을 적을지만 정한다.  누계도 제 것이다
        # ⚠️ 그래서 **한 장애에 줄이 셋까지 난다** (쓰다·끄다·닫다). 그게 일부러다 —
        #    「핀을 해제하고 계속 간다」고 적어 놓고 **못 해제한 것**을 삼키지 않는다
        #    (S15P31E111-152). test_한_장애여도_줄마다_처음_한_번은_적힌다 가 그 셋을 박아 둔다.
        # ⚠️ 한 LogGate 가 둘을 다 하면 **먼저 난 실패가 다른 줄의 첫 번째를 삼킨다.** 열기가
        #    먼저 예외가 나면 그 뒤의 첫 점멸 죽음도, 첫 쓰기 실패도 통째로 조용했다.
        #    둘 다 「처음 한 번」이 제일 중요한 줄이다.
        # ⚠️ 추적(traceback)이 붙는 **넷**은 좁힌다 (log_gate.py 독스트링) — 열기·쓰기와
        #    끄기·닫기다. 기본값 LogGate 면 10·100 번째에 추적이 다시 붙는데, 1초 watchdog 이라
        #    금방 온다. **넷 다 꼬리(every=1000)를 남긴다.** steps=(1,) 로 10·100 번째
        #    추적만 떼고 1000 마다 한 줄은 남긴다.
        # ⚠️ **앞 판은 every=0 으로 끝까지 좁혔다가 되돌렸다.**
        #    「세는 칸이 밖에서 보이니 괜찮다」고 적었는데 **둘 다 안 선다** —
        #      _open_gate   open_failed 라는 칸이 **아예 없다**. 줄에 횟수도 안 붙는다
        #      _write_gate  write_failed 는 있지만 **읽는 곳이 없다.** 진짜 B 에 붙은 뒤에도
        #                   (S15P31E111-174) 그 수를 주기적으로 내보이는 자리는 없다
        # ⚠️ **구간이 안 닫히는 것도 둘 다 같다.** 쓰다 예외가 나면 _apply 가 _pin_gate.mark() 하고
        #    _release() 로 _led 를 비운다. 다음 tick 의 open() 이 성공해 _report_alive() 가
        #    돌아도, ok() 는 **10초를 이어서** 멀쩡해야 참이라 매 tick 의 mark() 에 밀린다.
        #    여는 것이 계속 예외를 내는 쪽은 _led 가 None 이라 _report_alive() 가 아예 안 돈다.
        #    그래서 every=0 이면 **첫 줄 하나 적고 하루 종일 조용하다** — 1초 watchdog 이
        #    86,400번 부르는데 핀이 죽어 있다는 것이 로그에서 통째로 사라진다.
        #    gpio_in 의 _part_gates 가 every=0 이어도 되는 것은 _missing_gate 가 요약 줄을
        #    1·10·100·1000 으로 계속 적어 주기 때문이다. 여기엔 그 요약 줄이 없다.
        #    _blink_gate 는 안 좁힌다. 그쪽은 _log.error 라 한 줄이고, 처음 한 번만 적으면
        #    점멸이 하루 종일 죽어 있어도 로그에서 사라진다.
        # ⚠️ **끄기·닫기에서 난 예외 둘도 제 LogGate 를 든다** (S15P31E111-152). 앞 판은 _pin_gate.failing
        #    (「이 핀이 지금 장애 구간인가」)을 보고 눌렀는데, _release() 를 부르기 **바로 앞에서
        #    늘 그 표시를 켠다** — _apply 의 except 도, check() 의 점멸 죽음도 mark() 하고
        #    해제하러 간다. 그래서 「어쩌다 눌린다」가 아니라 **항상 눌렸다**: 핀 공장은 살려 두고
        #    off()·close() 만 예외를 내게 한 작은 시험 코드에서 **0줄**이었다 (2026-11-02).
        #    결과가 나쁜 쪽은 **사실은 남고 이유가 사라지는** 것이다 — 그 뒤의 open() 실패는
        #    _open_gate 가 적어서 「못 연다」는 남는데, 닫다 터져 RGBLED 와 칸 사이 순환 참조가
        #    남은 것(아래 close() 자리 주석)은 한 줄도 안 남는다. 1초 watchdog 이 한 시간을
        #    돌아도 못 여는 그 상태다 (김상해님 측정, MR !54).
        #    ⚠️ **둘을 _line_gates 에 같이 넣는다.** close() 가 그 묶음만 닫는다 — 빠뜨리면
        #    일부러 닫기를 **두 번째** 부를 때부터 눌린다. 한 판에 한 번씩만 부르는 시험으로는
        #    안 갈려서 조용히 통과한다.
        self._pin_gate = LogGate(now=now)
        self._open_gate = LogGate(steps=(1,), every=1000)  # "LED 핀을 못 열었다" (추적)
        self._write_gate = LogGate(steps=(1,), every=1000)  # "LED 에 … 를 쓰다 예외가 났다" (추적)
        self._blink_gate = LogGate()  # "점멸이 멈춰 있다" (한 줄)
        self._off_gate = LogGate(steps=(1,), every=1000)  # "LED 를 끄다 예외가 났다" (추적)
        self._close_gate = LogGate(steps=(1,), every=1000)  # "LED 를 닫다 예외가 났다" (추적)
        self._line_gates = (
            self._open_gate,
            self._write_gate,
            self._blink_gate,
            self._off_gate,
            self._close_gate,
        )
        # 아래 넷은 핀 장애가 아니라 **계약이 어긋난 것**이라 구간을 닫아 줄 성공이 없다.
        # 그래서 구간이 열린 채로 1·10·100·1000 으로 벌어지고 누계만 는다.
        self._status_gate = LogGate()  # DeviceStatus 에 아예 없는 값이 왔다
        self._off_table_gate = LogGate()  # 진행자 표에 없는 줄이 왔다
        self._local_gate = LogGate()  # show_local 에 모르는 값이 왔다
        self._no_pattern_gate = LogGate()  # 표가 못 그렸다
        self.applied = 0  # 실제로 핀에 건 횟수
        self.repeats = 0  # 같은 패턴이 또 와서 안 건 횟수. 0 이 "안 왔다" 인지 구별하려고 센다
        # ⚠️ 「다시 열렸다」가 아니라 **「장애 구간이 닫혔다」**를 센다. 둘은 다르다 — 죽은 핀도
        #    RGBLED() 생성은 되어서 watchdog 이 돌면 매 tick 이 한 번씩 다시 열린다
        #    (log_gate.py 머리 주석). 그걸 세면 하루 86,400 이 찍힌다.
        self.revived = 0  # 장애 구간이 닫힌 횟수 (= 복구한 횟수)
        # ⚠️ 이 칸이 없으면 **못 세는 쪽으로 조용히 틀린다.** 쓰다 예외가 이어지면 추적은
        #    눌리고, 그 뒤로는 applied 가 **안 느는 것**만 남는다. 안 느는 것은 눈에 안 띈다 —
        #    느는 칸을 따로 둔다.


    @property
    def is_open(self) -> bool:
        return self._led is not None

    # 아래 여덟은 **LogGate 가 드는 누계**다. 눌리는 수(이번 구간에서 몇 번째냐)와 한 칸으로 쓰면
    # 어느 쪽으로 고쳐도 반대쪽이 깨진다 — 그래서 LogGate 가 둘을 따로 든다.
    @property
    def write_failed(self) -> int:
        """패턴을 핀에 쓰다 예외가 난 횟수 (색값이 틀렸거나 핀이 죽었다).

        ⚠️ 이 칸이 없으면 **못 세는 쪽으로 조용히 틀린다.** 쓰다 예외가 이어지면 추적은
        눌리고, 그 뒤로는 applied 가 **안 느는 것**만 남는다. 안 느는 것은 눈에 안 띈다.
        """
        return self._write_gate.total

    @property
    def blink_died(self) -> int:
        """점멸이어야 하는데 점멸 스레드가 죽어 있던 횟수 (핀이 죽었다)."""
        return self._blink_gate.total

    @property
    def off_failed(self) -> int:
        """핀을 해제하면서 off() 에서 예외가 난 횟수 (= LED 가 **앞 색으로 켜진 채** 남았다)."""
        return self._off_gate.total

    @property
    def close_failed(self) -> int:
        """핀을 해제하면서 close() 에서 예외가 난 횟수.

        ⚠️ **0 이 아니면 핀 예약이 안 풀렸을 수 있다.** RGBLED 와 칸 사이 순환 참조가 남아
        다음 open() 이 GPIOPinInUse 로 계속 막힌다 (_release() 의 close() 자리 주석).
        """
        return self._close_gate.total

    @property
    def off_table(self) -> int:
        """표에 없는 (역할, 상태) 가 온 횟수."""
        return self._off_table_gate.total

    @property
    def unknown_status(self) -> int:
        """**DeviceStatus 에 아예 없는 값**(설정·계약 밖에서 온 글자 등)이 온 횟수.

        ⚠️ 계약에 member 가 늘어난 경우는 **여기서 못 센다** — KNOWN_STATUS 가 같은 enum 에서
        나와서 같이 늘기 때문이다. 그쪽은 no_pattern 이 센다.
        """
        return self._status_gate.total

    @property
    def bad_local(self) -> int:
        """show_local 에 모르는 값이 온 횟수."""
        return self._local_gate.total

    @property
    def no_pattern(self) -> int:
        """표가 못 그려서 소등으로 떨어뜨린 횟수.

        ⚠️ unknown_status 가 **못 보는 자리**를 센다. 계약에 DeviceStatus 가 하나 늘면
        KNOWN_STATUS 도 같이 늘어서 「모르는 값」으로 안 걸리는데, 표의 match 는 안 늘어서
        _repick 이 소등으로 떨어뜨린다 — LED 가 깜깜해지는데 세는 칸이 전부 0 이었다.
        Local 이 늘었을 때도 같은 자리로 온다.
        """
        return self._no_pattern_gate.total

    @property
    def pattern(self) -> Pattern:
        """지금 보여 주는 패턴. 핀을 못 열었어도 "보여 줬어야 할 것" 을 돌려준다."""
        return self._pattern

    @property
    def state(self) -> DeviceState:
        return self._state

    @property
    def local(self) -> Local:
        return self._local

    def open(self) -> bool:
        """핀을 잡는다. 잡았으면 참. **못 잡아도 예외를 올리지 않는다** (F-08-R12).

        이미 잡고 있으면 아무것도 안 하고 참이다. 못 잡았으면 **다시 불러서 또 열어 볼 수 있다** —
        핀을 잠깐 다른 것이 쥐고 있던 경우에 되살아난다. gpio_in.GpioInput.open() 과 같은 길이다.

        ⚠️ open() 도 close() 와 같은 스레드에서만 부른다 (이벤트 루프). 다시 열어 보는 watchdog 이
        제 스레드에서 부르면, 루프가 close() 로 핀을 해제하는 사이 watchdog 이 새 장치를 그 자리에 넣어
        **닫힌 StatusLed 에 핀을 쥔 장치가 남는다** (gpio_in.py 가 같은 규칙으로 같은 자리를 막는다).

        로그는 **장애 구간 기준으로** 눌린다 (device/log_gate.py). 1초 watchdog 을 전제한 길이라
        부를 때마다 적으면 그 I/O 가 쌓인다.
        """
        if self._led is not None:
            self._report_alive()
            return True
        try:
            import gpiozero
        except ImportError:
            if self._open_gate.fail():
                _log.error("gpiozero 가 없다. 상태 표시 LED 없이 돈다")
            self._pin_gate.mark()
            return False

        p = self.pins
        try:
            led = gpiozero.RGBLED(
                red=p.red,
                green=p.green,
                blue=p.blue,
                active_high=p.active_high,
                # ⚠️ pwm=True 여야 색을 섞는다. 노랑이 PWM 없이는 안 나온다.
                #    mock 핀으로 시험할 때 MockFactory(pin_class=MockPWMPin) 이 필요한 것도 이것 때문이다
                #    — 기본 MockPin 은 PWM 을 못 해서 여기서 PinPWMUnsupported 로 떨어진다.
                pwm=True,
                initial_value=(0, 0, 0),  # 잡자마자 소등. 전원 켤 때 아무 색이나 뜨지 않게
                pin_factory=self._pin_factory,
            )
        except Exception:
            # ⚠️ Exception 으로 넓게 받는다. 배선이 없으면 OSError, 핀이 이미 잡혀 있으면
            # GPIOPinInUse, 핀 공장이 없으면 BadPinFactory, PWM 이 안 되는 mock 핀이면
            # PinPWMUnsupported 가 온다. 하는 일이 같고, 빠뜨린 다섯째 때문에 백엔드가 멈추는
            # 쪽이 더 나쁘다 (gpio_in.py 의 부품을 여는 자리와 같은 판단).
            #
            # 추적(traceback)은 LogGate 가 누른다. 다시 열어 보는 길이 열려 있어서 watchdog 이
            # 1초마다 부르면 그냥 두면 추적이 초당 하나씩 쌓인다.
            if self._open_gate.fail():
                _log.exception("LED 핀을 못 열었다. 상태 표시 없이 계속 간다 (핀 %s)", p)
            self._pin_gate.mark()
            return False

        self._led = led
        # ⚠️ 기억해 둔 _pattern 을 거는 것이 아니라 **지금 상태에서 다시 고른다.**
        #    close() 가 _pattern 을 소등으로 되돌리기 때문에, 그것을 그대로 걸면
        #    닫았다 다시 연 LED 가 깜깜하게 되살아난다. 연결 끊김일 때가 제일 나쁘다 —
        #    A 가 끊겨서 다음 DeviceState 가 안 오니 **스스로 고칠 기회가 없다.**
        self._repick(force=True)
        # ⚠️ 「다시 열었다」는 패턴이 정해진 **뒤에** 적는다. 앞에서 적으면 그 줄이 close() 가
        #    되돌려 놓은 소등을 찍어서, 정작 빨강 점멸로 되살아나는 경우에 **로그가 코드와
        #    반대말을 한다.**
        # ⚠️ 못 연 쪽은 여기서 안 적는다. 이 줄까지 와서 _led 가 비어 있는 길은 **위의
        #    _repick 이 쓰다가 난 예외**뿐이고, _apply 가 이미 LogGate 에 알리고 적었다.
        if self._led is not None:
            self._report_alive()
        # ⚠️ 위에서 쓰다 예외가 나면 _apply 가 핀을 해제하고 _led 를 비운다. 그때 참을 돌려주면
        #    다시 열어 보는 watchdog 이 「멀쩡하다」로 읽고 그 뒤로 영영 안 열어 본다.
        return self._led is not None

    def _report_alive(self) -> None:
        """핀이 한 번 멀쩡했다. **장애 구간이 닫히면** 복구를 적는다.

        ⚠️ **check() 와 open() 둘 다에서 부른다. 여러 번 불려도 된다.** 구간이 닫히는 기준이
        「몇 번 멀쩡했나」가 아니라 **「언제부터 이어서 멀쩡한가」**라서다 (device/log_gate.py).
        횟수로 세던 판은 부르는 자리 수에 답이 딸려 가서, 한 tick 에 둘이 부르면 기다리는
        시간이 반이 되고 한 군데도 안 부르면 영영 안 닫혔다.

        ⚠️ **한 번 열렸다고 적으면 안 된다.** check() 가 점멸 죽음에 장애를 세우면 다음
        open() 은 **성공한다** — RGBLED() 생성은 되고 blink() 도 스레드를 띄우고 바로
        돌아오기 때문이다. 그 스레드가 또 죽으면 같은 일이 반복된다. 1초 watchdog 이면
        장애-복구가 번갈아 돌면서 하루 86,400줄이고, 게다가 **거짓말이다**(LED 는 안 돈다).
        _apply 에서 눌러 둔 것이 check() 를 통해 되살아나는 자리다.

        그래서 구간은 **연속으로 멀쩡해야** 닫힌다 (device/log_gate.py 의 settle).
        """
        if self._pin_gate.ok():
            # 같은 핀의 같은 장애였다 — 줄 LogGate 도 같이 닫아 **다음 장애를 처음부터** 적게
            # 한다. 안 닫으면 두 번째 장애가 조용해진다 (이 스토리의 목적).
            for gate in self._line_gates:
                gate.clear()
            self.revived += 1
            _log.info("LED 핀을 다시 열었다 (%d번째). 지금 패턴: %s", self.revived, self._pattern)

    def check(self) -> bool:
        """지금도 멀쩡한지 본다. 멀쩡하면 참. 1초 watchdog 이 open() **앞에** 부른다.


        ⚠️ **점멸 중에 핀이 죽으면 _apply 의 try 로는 못 잡는다.**
        `blink(background=True)` 는 스레드를 띄우고 바로 돌아오고, 핀에 쓰는 일은 전부 그
        스레드 안에서 일어난다 (output_devices.py:1140 `l._write(v)`). 거기서 예외가 나면
        **그 스레드만 조용히 죽는다** — 예외는 threading.excepthook 으로 stderr 에만 가고
        우리 except 에는 안 온다. gpiozero 의 GPIOThread 도 안 잡아 둔다 (threads.py:44).

        그래서 그대로 두면 이렇게 된다 (2026-10-29 재현).

            점멸 스레드 죽음 · is_open True · 장애 구간 안 열림 · pattern "red 점멸"

        **가장 나쁜 칸이 이 파일이 가장 나쁘다고 적어 둔 칸이다** — 연결 끊김 빨강 점멸 중에
        핀이 죽으면, A 가 끊겨서 다음 DeviceState 가 안 오니 _apply 가 다시 불릴 일도 없다.
        LED 는 깜깜한 채로 남고 「끊겼다」와 「세션 대기」가 구별이 안 된다.

        ⚠️ **점등일 때도 볼 것이 있다.** 앞 판은 "쓰는 일이 _apply 안에서 끝나 try 가 이미
        잡는다" 로 건너뛰었는데, 그건 **쓰는 순간**만 덮는다. 잘 써진 **뒤에** 핀이 죽으면
        아무도 안 잡는다 — 같은 상태가 또 와도 _apply 가 「같은 패턴」으로 걸러서 다시 쓰지
        않는다. 그러면 check() 도 is_open 도 write_failed 도 전부 「멀쩡하다」라고 답하는데
        LED 는 깜깜하다. 발언 중 초록은 **마이크가 열려 있다**는 표시라 가장 나쁜 칸이다.
        그래서 점등이면 **같은 색을 한 번 다시 쓴다.** 같은 값이라 눈에 보이는 변화는 없고,
        죽어 있으면 그 쓰기가 터져 _apply 의 except 가 받는다.

        ⚠️ 그래서 check() 는 **보기만 하는 함수가 아니다.** 핀에 쓰고, 핀을 해제하고, 세는 칸을
        올린다. 머리 주석의 스레드 계약이 이 함수를 같이 묶는 이유다.
        """
        if self._led is None:
            return False
        if not self._pattern.blink:
            # 같은 색을 다시 쓴다. 예외가 나면 _apply 가 핀을 해제하고 write_failed 를 올린다.
            self._apply(self._pattern, force=True, count=False)
            if self._led is None:
                return False
            self._report_alive()
            return True
        thread = getattr(self._led, "_blink_thread", None)
        if thread is not None and thread.is_alive():
            self._report_alive()
            return True
        # 적을지는 **이 줄의 LogGate** 가 정한다. 그래야 먼저 난 다른 실패에 첫 번째가 안 먹힌다.
        if self._blink_gate.fail():
            _log.error(
                "점멸이 멈춰 있다 (%d번째): %s. 핀이 죽은 것으로 보고 해제한다. "
                "다음 open() 이 다시 잡아 본다",
                self.blink_died,
                self._pattern,
            )
        # ⚠️ **핀 구간을 연다.** 여기서 해제하는 핀은 **이미 죽은 핀**이라 _release() 안의 끄기·닫기도
        #    같이 예외를 내는데, 그 둘은 이제 **제 LogGate 가 들어서 여기서 누르지 않는다**
        #    (S15P31E111-152). 구간을 여는 것은 **복구를 세기 위해서다** — 열려 있어야 다음
        #    성공이 ok() 로 구간을 닫으면서 「되살아났다」를 적고 revived 가 는다.
        #    mark() 지 fail() 이 아닌 이유 — 적을지는 위에서 이미 정했다.
        self._pin_gate.mark()
        self._release()
        return False

    def show(self, state: DeviceState) -> None:
        """A 가 보낸 단말 상태를 그린다 (contract/events.py 의 DeviceState).

        같은 값이 다시 와도 결과가 같다 — 그리고 **점멸이 안 끊긴다.** 패턴이 그대로면 핀을
        아예 안 건드린다. 건드리면 gpiozero 가 점멸 스레드를 멈췄다 다시 켜서, 켜져 있던
        0.4초가 눈에 띄게 끊긴다. DeviceState 독스트링이 "같은 값이 다시 와도 결과가 같게
        받는다" 고 한 자리다.
        """
        # ⚠️ 모르는 상태는 **여기서** 센다. 표(pattern_for)에서 세면 설정 오류·설정 화면일 때
        #    표까지 가기 전에 돌아가 버려서 **0 으로 남는다** — 설정 오류는 흔한 운용 상태라
        #    (infra/device-config.md 4번) 계약이 늘어도 아무도 모른다. 그리고 표에서 세면
        #    show_local() 이 불릴 때마다 같은 상태를 다시 세서 수가 도착 횟수도 전이 횟수도
        #    아니게 된다.
        if state.status not in KNOWN_STATUS:
            if self._status_gate.fail():
                _log.error(
                    "표에 없는 상태가 왔다 (%d번째): %r. 소등으로 두고 계속 간다. "
                    "contract 의 DeviceStatus 가 늘었으면 이 파일의 표도 늘려야 한다",
                    self.unknown_status,
                    state.status,
                )
        if self.role is Role.MODERATOR and state.status == DeviceStatus.REQUESTING:
            # 표에 없는 줄이다 (_moderator 의 REQUESTING 주석). 그릴 수는 있지만 조용히 넘기지 않는다.
            # 매번 적으면 시끄럽고 처음 한 번만 적으면 계속 오는 것을 못 본다 — LogGate 가 벌려 준다.
            if self._off_table_gate.fail():
                _log.warning(
                    "진행자 단말에 '요청 중' 이 왔다 (%d번째). 진행자 표에 없는 줄이라 "
                    "참여자 표를 따라 고른다. 설정 화면·설정 오류면 그쪽이 이겨서 실제로 "
                    "보이는 것은 다르다. A 쪽이 진행자에게 이 상태를 보내는 것이 맞는지 본다",
                    self.off_table,
                )
        self._state = state
        self._repick()

    def show_local(self, local: Local) -> None:
        """설정 화면·설정 오류를 알린다. A 는 이것을 모른다 (contract/events.py 96행).

        A 가 보낸 상태는 그대로 기억한다. NORMAL 로 돌아오면 그 상태를 다시 그린다.

        ⚠️ **모르는 값이 와도 예외가 나지 않는다.** __init__ 은 오타 난 역할을 받아 넘기는데
        여기만 안 그러면, 부르는 쪽의 오타 하나가 이벤트 루프를 멈춰 오디오와 MQTT 까지
        죽인다. 지금 값을 그대로 두고 센다.
        """
        try:
            self._local = Local(local)
        except ValueError:
            if self._local_gate.fail():
                _log.error(
                    "show_local 에 모르는 값이 왔다 (%d번째): %r. 지금 값(%s)을 그대로 둔다",
                    self.bad_local,
                    local,
                    self._local.value,
                )
            return
        self._repick()

    def _repick(self, force: bool = False) -> None:
        try:
            pattern = pattern_for(
                self._state.status,
                role=self.role,
                has_requests=self._state.has_requests,
                local=self._local,
            )
        except AssertionError:
            # 표에 없는 상태다. 계약에 값이 늘었는데 이 층이 안 따라간 것이다.
            # ⚠️ **올려 보내지 않는다.** 이 예외는 A 의 이벤트 루프로 올라가 백엔드를 통째로
            #    멈춘다 — LED 가 색을 못 고른 것 때문에 오디오와 MQTT 까지 죽는다. 이 파일
            #    전체가 「핀이 말썽이어도 백엔드는 안 멈춘다」(F-08-R12) 위에 서 있는데
            #    여기만 예외로 두지 않는다.
            # 소등으로 둔다. 「보여 줄 것이 없다」가 아무 색이나 켜는 것보다 정직하다.
            # ⚠️ **여기서도 센다.** 앞 판은 「show() 가 도착할 때 센다」며 안 셌는데, show() 의
            #    unknown_status 는 **계약에 member 가 늘어난 경우를 못 본다** — KNOWN_STATUS 가
            #    같은 enum 에서 나와 같이 늘기 때문이다. 그래서 LED 가 깜깜해지는데 세는 칸이
            #    전부 0 이었다. 이 칸은 「도착 횟수」가 아니라 **「못 그린 횟수」**다 —
            #    show_local() 마다 다시 그리니 같은 상태가 여러 번 세어진다. 이름이 그 뜻이다.
            # ⚠️ 앞 판은 **처음 한 번만** 적었다. 그러면 계약이 어긋난 채로 계속 도는 것이
            #    로그에서 사라진다 — 다른 세 자리와 같이 1·10·100·1000 으로 벌린다.
            if self._no_pattern_gate.fail():
                _log.error(
                    "표가 못 그리는 조합이다 (%d번째, 상태 %r · local %r). 소등으로 둔다 - "
                    "contract 나 Local 이 늘었으면 led_pattern.py 의 표도 늘려야 한다",
                    self.no_pattern,
                    self._state.status,
                    self._local,
                )
            pattern = OFF
        self._apply(pattern, force=force)

    def _apply(self, pattern: Pattern, force: bool = False, count: bool = True) -> None:
        """패턴을 핀에 쓴다. 바뀐 것이 없으면 아무것도 안 한다.

        count=False 는 check() 가 **같은 값을 다시 써 보는** 자리다. applied 는 「상태가 바뀌어
        핀에 건 횟수」라서 1초마다 하나씩 올리면 진단에 못 쓴다. 난 예외는 그대로 센다.

        ⚠️ 점멸을 멈추는 것은 gpiozero 가 한다. value setter 와 blink() 둘 다 맨 앞에서
        _stop_blink() 를 부르고, 그것이 점멸 스레드를 멈춰 join 한 **뒤에** 새 값을 쓴다
        (output_devices.py 917 · 1053 · 1102행). 그래서 두 패턴이 겹쳐 돌 수 없다.
        우리가 따로 멈출 것이 없다 — 여기서 off() 를 먼저 부르면 패턴 사이에 쓸데없는
        깜빡임만 하나 더 생긴다.
        """
        if pattern == self._pattern and not force:
            self.repeats += 1
            return
        changed = pattern != self._pattern
        self._pattern = pattern
        if self._led is None:
            return  # 핀이 없다. 패턴은 기억해 두었으니 open() 되면 그때 걸린다
        t = self.timing
        try:
            # ⚠️ rgb() 도 try 안이다. Color 에 값을 더하고 LedColors 에 칸을 안 만들면
            #    getattr 이 AttributeError 를 내는데, 그게 show() 밖으로 나가면 **백엔드가
            #    멈춘다.** 아래 except 가 막는 것과 같은 종류인데 같은 함수 두 줄 위다.
            color_value = self.colors.rgb(pattern.color, t.brightness)
            if pattern.blink:
                self._led.blink(
                    on_time=t.blink_on_s,
                    off_time=t.blink_off_s,
                    on_color=color_value,
                    off_color=(0, 0, 0),
                    background=True,  # 돌려주고 점멸은 gpiozero 스레드가 잇는다
                )
            else:
                self._led.color = color_value
        except Exception:
            # ⚠️ 쓰다 터져도 백엔드는 안 멈춘다 (F-08-R12). 핀이 뽑히거나 공장이 죽은 경우다.
            # 장치를 해제하고 못 연 상태로 되돌린다 — 그래야 다음 open() 이 다시 잡아 본다.
            # 안 해제하면 그 장치가 핀을 쥔 채 남아서 다시 여는 길이 GPIOPinInUse 로 영영 막힌다.
            # 추적은 LogGate 가 누른다. 안 누르면 1초 watchdog 이 open() 을 다시 부르면서
            # 「다시 열었다」 INFO 와 이 추적이 **초당 한 쌍씩** 쌓인다 — 이 파일이 피하라고
            # 적어 둔 바로 그 모양이다. gpio_in.py 의 부품을 여는 자리와 같은 길이다.
            if self._write_gate.fail():
                _log.exception("LED 에 %s 를 쓰다 예외가 났다. 핀을 해제하고 상태 표시 없이 계속 간다", pattern)
            # ⚠️ **핀 구간을 연다.** 앞 판은 이 줄이 뒤따르는 둘(끄다·닫다)을 누르는 몫까지
            #    했는데, 그래서 **핀을 못 해제한 것이 한 줄도 안 남았다** (S15P31E111-152).
            #    누르는 몫은 줄마다 제 LogGate 가 가져갔다. 그래도 구간은 열어야 한다 —
            #    열려 있어야 다음 성공이 「되살아났다」를 적는다.
            #    mark() 지 fail() 이 아닌 이유 — 적을지는 위에서 이미 정했다. check() 와 같다.
            self._pin_gate.mark()
            self._release()
            return
        if count:
            self.applied += 1
        if changed:
            _log.debug("LED: %s", pattern)

    def _release(self) -> None:
        led, self._led = self._led, None
        if led is None:
            return
        # ⚠️ **끄는 것을 먼저 한다.** rgb() 에서 예외가 나면 핀에 **아무것도 안 쓰고** 여기로 온다 —
        #    앞 색이 켜진 채다. close() 는 점멸만 멈추고 값을 0 으로 쓰지 않아서
        #    (output_devices.py 882행) 그대로 두면 **백엔드는 깜깜하다고 믿는데 LED 는 앞
        #    색으로 켜져 있다.** mock 핀은 닫으면서 0 을 쓰지만 그건 핀 공장에 기댄 것이고
        #    실물 lgpio 가 같은지는 확인하지 않았다.
        # ⚠️ **try 를 따로 둔다.** 한 try 에 묶으면 끄다 예외가 났을 때 close() 를 건너뛴다 —
        #    못 끈 것보다 **핀을 안 해제하는 쪽이 나쁘다.** 다음 기동이 점유 오류로 죽는다.
        try:
            led.off()
        except Exception:
            # ⚠️ **이 줄의 LogGate 에게 묻는다. _pin_gate 를 보지 않는다** (S15P31E111-152).
            # 앞 판은 「이미 장애로 적은 뒤면 눌린다」였는데, 부르는 쪽이 _release() 바로 앞에서
            # 늘 구간을 열어서 그 조건이 **항상 거짓**이었다 — off() 가 터져 **LED 가 앞 색으로
            # 켜진 채 남은 것**이 로그에 한 줄도 안 남았다. 이어지는 것을 누르는 일은
            # _off_gate 가 한다 (처음 한 번 + 1000마다).
            if self._off_gate.fail():
                _log.exception("LED 를 끄다 예외가 났다. 그래도 핀은 해제한다")
        try:
            led.close()
        except Exception:
            # ⚠️ **칸을 하나씩 다시 닫는다.** RGBLED.close() 는 칸(PWMLED) 셋을 차례로 닫다가
            #    하나에서 예외가 나면 **나머지 칸을 안 닫고** `_leds = ()` 줄까지 못 간다 —
            #    그 줄이 루프 뒤에 있다 (output_devices.py 882행). 그런데 blink() 가 걸릴 때
            #    칸마다 `_controller = RGBLED` 를 심어 두어서(1137행) RGBLED ↔ 칸 **순환 참조**가
            #    남고, 위에서 _led 를 비워도 refcount 로는 안 풀린다. full GC 가 돌 때까지
            #    핀 예약이 살아 있어서 **다음 open() 이 계속 GPIOPinInUse 로 막힌다** —
            #    1초 watchdog 이면 한 시간을 돌아도 못 연다 (김상해님 측정, MR !54).
            #    RGBLED._stop_blink() 는 스레드만 멈추고 `_controller` 는 안 끊는다(1102행).
            #    칸의 close() 는 `_stop_blink()` 가 **맨 앞**이라 핀에 쓰다 예외가 나기 **전에**
            #    `_controller` 를 끊는다(402·539행). 그래서 칸마다 따로 부르면 순환이 풀린다.
            # ⚠️ `_leds` 는 gpiozero 의 속살이다. 그래도 쓰는 이유는 위 그대로 —
            #    바깥에서 칸에 닿는 길이 이것뿐이다. requirements.lock.txt 가 2.0.1.post3 으로
            #    묶여 있어서 올릴 때 이 줄을 같이 본다.
            for part in getattr(led, "_leds", ()):
                try:
                    part.close()
                except Exception:
                    pass  # 칸 하나가 더 터져도 나머지 칸의 순환은 끊어야 한다
            # 못 닫아도 계속 간다. 남으면 다음 기동이 점유 오류로 죽는다 — 그래서 적어는 둔다.
            # ⚠️ 핀 공장이 죽었는데 RGBLED() 생성은 되는 상태면 1초 watchdog 이
            # open() → _apply 터짐 → _release() → close() 도 터짐 으로 돈다. LogGate 가 없으면
            # 초당 하나씩 쌓인다 — 그래서 처음 한 번과 1000마다만 적는다. 위 off() 자리와
            # 같은 길이고, **_pin_gate 를 보지 않는 이유도 같다.**
            if self._close_gate.fail():
                _log.exception("LED 를 닫다 예외가 났다")

    def close(self) -> None:
        """끄고 핀을 해제한다 (F-08-R11). 다시 open() 하면 점유 오류 없이 다시 잡힌다.

        ⚠️ **끄는 것은 _release() 가 명시해서 한다.** gpiozero 의 RGBLED.close() 는 점멸만 멈추고
        값을 0 으로 쓰지 않는다 (output_devices.py 882행). 핀이 닫히면서 꺼지기는 하는데
        (MockPWMPin.close 가 frequency=None 으로 0 을 쓴다, pins/mock.py 269행) 그건 핀 공장이
        어떻게 닫느냐에 기댄 것이다. 실물 lgpio 가 같은지는 **확인하지 않았다** — 프로세스가
        죽을 때 핀 출력이 남는지는 부품이 오는 날 실측으로 본다.

        여러 번 불러도 된다. 두 번째부터는 아무것도 안 한다.

        ⚠️ **watchdog 을 붙였다면 close() 보다 먼저 멈춘다.** 닫은 뒤에도 check() 는 거짓을
        돌려준다(핀이 없으니 멀쩡할 리 없다). watchdog 이 살아 있으면 다음 tick 에 open() 을
        불러 **닫은 LED 가 다시 켜진다.** check() 가 「일부러 닫았다」와 「죽었다」를 가르지
        않는 것은 일부러다 — 가르려면 상태를 하나 더 들어야 하는데, 그러면 열지도 않은
        LED 가 「멀쩡하다」로 나온다. 멈추는 쪽이 부르는 자리의 일이다.
        """
        # ⚠️ **해제하기 전에 줄 LogGate 를 비운다.** 일부러 닫는 자리라, 여기서 끄기·닫기에서 나는 예외는
        #    「이미 적은 장애의 뒷정리」가 아니라 **소식**이다. 안 비우면 앞 구간의 횟수가
        #    남아 2번째로 세고 눌린다 — 다음 기동이 GPIOPinInUse 로 죽는데 로그가 조용하다.
        # ⚠️ **차례가 걸린 것은 _line_gates 쪽뿐이다.** _pin_gate 는 _release() 가 더는 읽지
        #    않아서(S15P31E111-152) 앞에서 닫든 뒤에서 닫든 같다. 여기서 닫는 뜻은 하나다 —
        #    「일부러 닫았으니 다음 장애를 처음부터 센다」. 옮겨도 _release() 의 억제와는
        #    상관없다.
        self._pin_gate.clear()
        for gate in self._line_gates:
            gate.clear()
        self._release()  # 끄는 것도 여기서 한다
        # ⚠️ **해제한 뒤에 한 번 더 비운다.** 위에서 비운 LogGate 에 방금
        #    _release() 의 끄기·닫기 실패가 run=1 로 들어앉는다. 여기서 안 비우면 그대로
        #    남아서 **다음 진짜 장애의 첫 추적이 2번째가 되어 눌린다** — 이 스토리가
        #    없애려던 모양이 한 칸 뒤로 옮겨 갈 뿐이다.
        #    저절로 풀리지도 않는다: _report_alive() 가 줄 LogGate 를 비우는 것은 _pin_gate.ok()
        #    가 참일 때뿐인데, 바로 위에서 _pin_gate 를 0 으로 돌려놔서 ok() 는 **열린 구간이
        #    없다**며 늘 거짓이다.
        for gate in self._line_gates:
            gate.clear()
        self._pattern = OFF

    def __enter__(self) -> StatusLed:
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# =====================================================================
# 눈으로 확인하기
# =====================================================================


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="상태 LED 를 눈으로 확인한다")
    parser.add_argument("--mock", action="store_true", help="mock 핀으로 돈다 (기기 없이)")
    parser.add_argument("--moderator", action="store_true", help="진행자 단말 표를 돈다")
    parser.add_argument("--seconds", type=float, default=2.0, help="한 줄을 보여 주는 시간")
    parser.add_argument(
        "--off",
        action="store_true",
        help="LED 를 끄고 바로 끝낸다 (systemd 의 ExecStopPost 에서 부르는 자리)",
    )
    args = parser.parse_args()

    factory = None
    if args.mock:
        from gpiozero.pins.mock import MockFactory, MockPWMPin

        # ⚠️ pin_class 를 꼭 준다. 기본 MockPin 은 PWM 을 못 해서 RGBLED 가 안 열린다.
        factory = MockFactory(pin_class=MockPWMPin)

    if args.off:
        # ⚠️ 프로세스가 kill -9 로 죽으면 핀 출력이 켜진 채 남는다. 정상 종료는 close() 가
        #    끄지만 그 길이 없는 경우가 있어서, 밖에서 한 번 더 끌 수 있게 둔다.
        #    단말 systemd unit 이 생기면 ExecStopPost 가 여기를 부른다 (인프라 -64).
        led = StatusLed(pin_factory=factory)
        opened = led.open()
        led.close()
        print(f"껐다 · 핀을 잡았나: {opened}")
        # ⚠️ 둘은 **다른 사실**이다. 끄다가 난 예외는 LED 가 앞 색으로 켜진 채라는 말이고,
        #    핀 예약과는 상관이 없다. 닫다가 난 예외가 예약 쪽이다. 묶어 찍으면 한쪽이 거짓이 된다.
        if led.off_failed:
            print(f"끄다 예외가 났다 {led.off_failed}번: LED 가 앞 색으로 켜진 채일 수 있다")
        if led.close_failed:
            print(f"닫다 예외가 났다 {led.close_failed}번: 핀 예약이 안 풀렸을 수 있다")
        if not opened:
            print("핀을 못 잡았다. 다른 프로세스가 쥐고 있거나 gpiozero 가 없다")
        return

    role = Role.MODERATOR if args.moderator else Role.PARTICIPANT
    led = StatusLed(role=role, pin_factory=factory)
    opened = led.open()
    print(f"핀 {led.pins} · 열림: {opened}")
    if not opened:
        print("핀을 못 열었다. 패턴만 적고 간다. 백엔드는 이대로도 돈다 (F-08-R12)")

    for name, state, local in table(role):
        led.show_local(local)
        led.show(state)
        pin_value = led._led.value if led.is_open else None
        print(f"  {name:<32} {str(led.pattern):<14} 핀 {pin_value}")
        time.sleep(args.seconds if opened else 0)

    # ⚠️ **닫은 뒤에 찍는다.** 해제하다가 나는 예외는 대개 이 close() 에서 난다 — 앞에서 찍으면
    #    끄기·닫기에서 난 예외가 늘 0 으로 나와서, 안 난 것인지 아직 안 해 본 것인지 모른다.
    led.close()
    print(
        f"건 횟수 {led.applied} · 같은 패턴이라 안 건 것 {led.repeats}"
        f" · 표에 없던 줄 {led.off_table} · 쓰다가 난 예외 {led.write_failed}"
        f" · 끄다가 난 예외 {led.off_failed} · 닫다가 난 예외 {led.close_failed}"
        f" · 못 그린 것 {led.no_pattern}"
    )
    print(f"닫힘: {not led.is_open} · 패턴 {led.pattern}")


if __name__ == "__main__":
    main()
