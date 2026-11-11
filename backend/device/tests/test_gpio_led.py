# 상태 LED 어댑터 테스트 — 핀 쪽 (S15P31E111-117)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests -q
#
# 기기가 없는 곳에서 전부 돈다. 핀은 gpiozero 의 mock 핀이다.
# ⚠️ **MockPWMPin 이어야 한다.** RGBLED 는 색을 섞으려고 PWM 을 쓰는데 기본 MockPin 은 PWM 을
#    못 한다 (pins/mock.py 261행). 기본값으로 짜면 RGBLED 를 여는 데서 막힌다 —
#    그 막히는 것 자체를 test_pwm_안_되는_mock_핀이면_못_연다 가 지킨다.
#
# ⚠️ 핀 공장을 **판마다 새로 만든다.** close() 가 핀 상태를 지우지 않아서, 같은 공장을 계속 쓰면
#    앞 판의 끝 상태가 다음 판의 출발 상태가 된다 (gpio_in.py 의 MockDial 이 같은 것에 걸렸다).
#
# 표 자체(어느 상태가 무슨 색인가)는 여기서 안 본다. test_led_pattern.py 다.

import gc
import json
import logging
import math
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from gpiozero import RGBLED
from gpiozero.pins.mock import MockFactory, MockPWMPin

from contract.events import DeviceState, DeviceStatus
from device.gpio_led import (
    MAX_BLINK_S,
    MIN_BLINK_S,
    LedColors,
    LedPins,
    LedTiming,
    StatusLed,
)
from device.led_pattern import KNOWN_STATUS, OFF, Color, Local, Pattern, Role
from device.log_gate import DEFAULT_SETTLE_S

REPO_ROOT = Path(__file__).resolve().parents[3]

# 다이얼·버튼·LED 가 집으면 안 되는 BCM 번호
#   GPIO7·8·9·10·11  화면 터치 SPI · GPIO25 터치 IRQ (단말 config.txt 의 ads7846 cs=1,penirq=25)
#   GPIO2·3·6·16     UPS HAT(Geekworm X1200)
#   GPIO0·1          HAT 식별용 (infra/os-install.md 235행)
RESERVED_PINS = frozenset({0, 1, 2, 3, 6, 7, 8, 9, 10, 11, 16, 25})
# 40핀 헤더에 나와 있는 BCM 번호는 GPIO0~27 이다. 그중 남이 안 쓰는 것만 고를 수 있다
FREE_PINS = frozenset(range(28)) - RESERVED_PINS


class FakeClock:
    """가짜 시계. 판마다 새로 만든다 — 진짜 시계를 보면 시험이 느려지거나 흔들린다."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def tick(self, dt: float = 1.0) -> None:
        self.t += dt


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def factory():
    from gpiozero.pins.mock import MockFactory, MockPWMPin

    f = MockFactory(pin_class=MockPWMPin)
    yield f
    f.close()


def state_of(s: DeviceStatus, q: bool = False) -> DeviceState:
    return DeviceState(status=s, has_requests=q, moderator=None)


def pin_values(factory, pins: LedPins) -> tuple[float, float, float]:
    """핀 셋에 실제로 쓰인 값. RGBLED.value 말고 핀을 직접 본다 — 같은 것을 두 길로 본다."""
    return tuple(round(factory.pin(n).state, 4) for n in (pins.red, pins.green, pins.blue))


class BrokenFactory(MockFactory):
    """핀을 달라고 하면 예외를 일으키는 pin_factory. 「단말이 아닌 데서 백엔드를 띄웠다」를 **명시로** 만든다.

    ⚠️ 앞 판은 `pin_factory=None` 으로 두고 「노트북에는 핀 공장이 없으니 못 열린다」에
    기댔다. 그건 코드가 아니라 **환경**에 기댄 것이다 — 파이에서 `pytest backend` 를
    돌리면 네 시험이 빨개지고, 빨개지기 전에 **진짜 GPIO18·23·24 를 잡아 쓴다.**
    `GPIOZERO_PIN_FACTORY=mock` 이 켜져 있으면 반대로 조용히 통과하면서 아무것도 안 지킨다.
    """

    def pin(self, *args, **kwargs):
        raise RuntimeError("핀 공장이 핀을 못 준다")


def wait_pins(factory, pins: LedPins, want, timeout: float = 2.0):
    """핀 셋이 want 가 될 때까지 짧게 기다린다. 안 되면 마지막으로 읽은 값을 돌려준다.

    ⚠️ `blink()` 는 스레드를 띄우고 **바로 돌아온다.** 그 스레드가 첫 값을 쓰기 전에 읽으면
    아직 (0, 0, 0) 이라 「RGBLED 가 안 열렸다」와 구별이 안 된다 — 가짜 실패다.
    코어 하나에 묶어(`taskset -c 0`) 돌리면 300판 중 1판에서 난다 — 드물어서 더 나쁘다.
    """
    end = time.monotonic() + timeout
    while True:
        got = pin_values(factory, pins)
        if got == want or time.monotonic() > end:
            return got
        time.sleep(0.005)


def blink_thread(led: StatusLed):
    """gpiozero 가 점멸을 어느 스레드로 돌리는지 들여다본다. 안 돌면 None.

    ⚠️ `_blink_thread` 는 gpiozero 의 속살이다 (output_devices.py 872행). 그래도 보는 이유:
    완료 조건이 "두 패턴이 겹쳐 돌지 않는다" 인데 **겹쳤는지는 스레드를 봐야만 보인다.**
    핀 값만 보면 겹친 둘이 번갈아 써도 그럴듯한 값이 나와서 구별이 안 된다 —
    못 세는 쪽으로 조용히 틀리는 모양이다.
    """
    return led._led._blink_thread


def test_핀을_잡고_패턴을_건다(factory):
    with StatusLed(pin_factory=factory) as led:
        assert led.is_open
        assert pin_values(factory, led.pins) == (0.0, 0.0, 0.0)  # initial_value. 잡자마자 소등이다
        led.show(state_of(DeviceStatus.SPEAKING))
        assert led.pattern == Pattern(Color.GREEN, blink=False)
        assert pin_values(factory, led.pins) == (0.0, 1.0, 0.0)


def test_잡는_동안_아무_색도_안_켜진다(factory):
    """⚠️ **위 시험의 `(0, 0, 0)` 으로는 못 지킨다.** `initial_value` 를 `(1, 1, 1)` 로 바꿔도
    `open()` 안의 `_repick(force=True)` 가 돌아오기 **전에** 소등을 다시 써서, 위 줄에
    올 때는 이미 0 이다 — `backend/device` 가 통째로 통과한다 (김상해님 지적, MR !54).

    **쓰인 값의 기록을 본다.** `(1, 1, 1)` 로 바꾼 사본에서는 빨강 핀에 `[False, 1.0, 0.0]`
    이 남는다 = 핀을 잡는 순간 **흰색이 한 번 켜졌다 꺼진다.** 실물에서는 번쩍임이다.
    """
    with StatusLed(pin_factory=factory) as led:
        for n in (led.pins.red, led.pins.green, led.pins.blue):
            lit = [s.state for s in factory.pin(n).states if s.state]
            assert lit == [], f"핀 {n} 에 잡는 동안 {lit} 가 켜졌다"


def test_yellow_is_a_mix_of_three_channels(factory):
    """PWM 이 없으면 못 내는 색이다. **핀에 쓰인 값**으로 pwm=True 가 살아 있는지 본다.

    ⚠️ 앞 판은 LedColors().yellow 라는 상수만 보고 핀을 안 봤다. 그래서 RGBLED 가 아예
    안 열려도 통과했다 — pwm=True 를 False 로 바꿔 보면 다른 시험 셋은 빨개지는데
    **정작 그 회귀를 지키라고 지은 이 시험만 안 빨개졌다.**

    점멸 주기를 길게 잡는 이유: 점멸 스레드가 켠 값을 쓴 직후에 읽어야 한다. 기본 0.4초면
    읽는 사이에 꺼진 값으로 바뀔 수 있다.
    """
    slow = LedTiming(blink_on_s=5.0, blink_off_s=5.0)
    with StatusLed(pin_factory=factory, timing=slow) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        assert led.is_open, "핀이 안 열렸는데 아래 값을 믿으면 안 된다"
        written = wait_pins(factory, led.pins, LedColors().yellow)
        assert written == LedColors().yellow == (1.0, 0.35, 0.0)
        assert 0.0 < written[1] < 1.0, f"가운데 칸이 {written[1]} — PWM 없이도 낼 수 있는 값이다"


def test_기본값이_배선_청사진_번호다():
    """핀 번호를 설정으로 넘기지 않고 **기본값 그대로** 돌린다 (S15P31E111-154 부터).
    기본값은 W-01 배선 청사진(2026-11-11 r3)의 번호다 (S15P31E111-223).

    ⚠️ 이 시험이 없으면 둘 다 조용히 틀린다. 핀 번호는 틀려도 open() 이 True 를 답하고
    (gpio_in.py 머리), 노랑은 틀려도 색이 나오기는 한다.
    """
    from device.gpio_in import GpioPins

    led, gpio = LedPins(), GpioPins()
    assert (led.red, led.green, led.blue) == (18, 23, 24)
    # dial_a 가 모듈의 S2(GPIO27), dial_b 가 S1(GPIO17) 이다 — 맞바꿔 받는다 (gpio_in.py 머리)
    assert (gpio.button, gpio.dial_a, gpio.dial_b, gpio.dial_switch) == (5, 27, 17, 22)
    # 요청 중은 노랑이다 (S15P31E111-174). 주황 (1.0, 0.02, 0.0) 은 번역 중에 빨강으로 보여 버렸다
    assert LedColors().yellow == (1.0, 0.35, 0.0)

    # 일곱 핀이 서로 안 겹친다
    used = [led.red, led.green, led.blue, gpio.button, gpio.dial_a, gpio.dial_b, gpio.dial_switch]
    assert len(set(used)) == len(used), f"두 부품이 같은 핀을 집는다: {sorted(used)}"

    # 헤더에 있는 핀이고, 남이 쓰는 핀이 아니다 — 집으면 터치나 UPS 가 깨진다
    assert set(used) <= FREE_PINS, f"고를 수 없는 핀이다: {sorted(set(used) - FREE_PINS)}"


def test_점멸이면_점멸_스레드가_돈다(factory):
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.SPEAKING))
        assert blink_thread(led) is None  # 점등은 스레드를 안 쓴다
        led.show(state_of(DeviceStatus.REQUESTING))
        t = blink_thread(led)
        assert t is not None and t.is_alive()


def test_점멸_중에_상태가_바뀌면_앞_점멸이_멈춘다(factory):
    """완료 조건: 진행 중인 점멸을 멈추고 새 패턴으로 간다. 두 패턴이 겹쳐 돌지 않는다."""
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.REQUESTING))  # 노랑 점멸
        first = blink_thread(led)
        assert first is not None

        led.show(state_of(DeviceStatus.DISCONNECTED))  # 빨강 점멸로 바꾼다
        second = blink_thread(led)
        assert second is not None and second is not first
        assert not first.is_alive(), "앞 점멸이 아직 돈다 — 두 패턴이 겹쳐 돌고 있다"

        led.show(state_of(DeviceStatus.SPEAKING))  # 점등으로 바꾼다
        assert blink_thread(led) is None
        assert not second.is_alive()
        assert pin_values(factory, led.pins) == (0.0, 1.0, 0.0)  # 점멸이 남긴 값이 아니라 새 색이다


def test_점멸_교체가_주기만큼_안_기다린다(factory):
    """멈추라는 말을 하고 **기다린다**. 그 기다림이 주기만큼이면 상태 반응이 그만큼 늦는다.

    점멸 스레드가 Event.wait(delay) 에 걸려 있다가 set 과 동시에 깨어나므로 켜져 있는 시간을
    다 기다리지 않는다 (threads.py 44행). 5초짜리 주기로 그것을 본다 — 재는 창의 다섯 배다.

    ⚠️ 잰 곳은 **노트북**이고 파이가 아니다. 눌림부터 LED 까지 0.3초(D-58)는 실물에서 다시 잰다.
    """
    slow = LedTiming(blink_on_s=5.0, blink_off_s=5.0)
    with StatusLed(pin_factory=factory, timing=slow) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        assert blink_thread(led) is not None
        started = time.monotonic()
        led.show(state_of(DeviceStatus.SPEAKING))
        elapsed = time.monotonic() - started
    assert elapsed < 1.0, f"점멸을 멈추는 데 {elapsed:.3f}초 걸렸다 — 주기를 다 기다린 것이다"


def test_같은_상태가_또_오면_점멸을_안_끊는다(factory):
    """DeviceState 독스트링: 같은 값이 다시 와도 결과가 같게 받는다.

    "결과가 같다" 를 "다시 건다" 로 읽으면 안 된다. 다시 걸면 점멸 스레드가 새로 서면서
    켜져 있던 0.4초가 눈에 띄게 끊긴다.
    """
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        t = blink_thread(led)
        applied_before = led.applied
        led.show(state_of(DeviceStatus.REQUESTING))  # 같은 값이 또 왔다
        assert blink_thread(led) is t, "같은 상태인데 점멸을 다시 걸었다"
        assert led.applied == applied_before
        assert led.repeats == 1  # 0 이 "안 왔다" 인지 "안 걸었다" 인지 구별하려고 센다


def test_local_이_normal_로_돌아오면_상태를_다시_그린다(factory):
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        led.show_local(Local.CONFIG_ERROR)
        assert led.pattern == Pattern(Color.RED, blink=False)
        assert led.state.status is DeviceStatus.REQUESTING  # A 가 보낸 것은 그대로 쥐고 있다
        led.show_local(Local.NORMAL)
        assert led.pattern == Pattern(Color.YELLOW, blink=True)
        assert wait_pins(factory, led.pins, LedColors().yellow) == LedColors().yellow


def test_설정_오류_중에_온_상태는_쌓였다가_나중에_그려진다(factory):
    with StatusLed(pin_factory=factory) as led:
        led.show_local(Local.CONFIG_ERROR)
        led.show(state_of(DeviceStatus.IDLE))
        assert led.pattern == Pattern(Color.RED, blink=False)  # 아직 설정 오류다
        led.show_local(Local.NORMAL)
        assert led.pattern == OFF  # 그 사이 들어온 상태가 지금 보인다


def test_색값과_주기와_밝기가_설정값이다(factory):
    """완료 조건: 값이 정해지면(D-57) 코드가 아니라 설정을 고친다."""
    my_colors = LedColors(yellow=(0.9, 0.2, 0.05), green=(0.1, 0.8, 0.0))
    my_timing = LedTiming(blink_on_s=0.11, blink_off_s=0.07, brightness=1.0)
    with StatusLed(pin_factory=factory, colors=my_colors, timing=my_timing) as led:
        led.show(state_of(DeviceStatus.SPEAKING))
        assert pin_values(factory, led.pins) == (0.1, 0.8, 0.0)
        led.show(state_of(DeviceStatus.REQUESTING))
        assert led.pattern == Pattern(Color.YELLOW, blink=True)  # 표는 색값과 무관하다


def test_점멸_주기가_설정값이다(factory, monkeypatch):
    """⚠️ **위 시험은 주기를 넣기만 하고 안 본다.** assert 가 색과 패턴만 봐서,
    `blink(on_time=0.4)` 로 숫자를 박아도 on/off 를 서로 바꿔 넣어도 `backend/device` 가
    통째로 통과한다 (김상해님 지적, MR !54).

    **핀 값으로는 못 본다.** 주기는 gpiozero 스레드가 기다리는 시간이라 핀에 안 쓰인다 —
    재려면 시계를 봐야 하고 그러면 시험이 느려지고 흔들린다. 그래서 **건넨 값**을 본다.
    """
    seen = {}
    orig = RGBLED.blink

    def spy(self, *a, **kw):
        seen.update(kw)
        return orig(self, *a, **kw)

    monkeypatch.setattr(RGBLED, "blink", spy)
    timing = LedTiming(blink_on_s=0.11, blink_off_s=0.07, brightness=1.0)
    with StatusLed(pin_factory=factory, timing=timing) as led:
        led.show(state_of(DeviceStatus.REQUESTING))  # 노랑 점멸
    assert (seen["on_time"], seen["off_time"]) == (0.11, 0.07)


def test_밝기가_세_칸에_곱해진다():
    colors = LedColors(yellow=(1.0, 0.4, 0.0))
    assert colors.rgb(Color.YELLOW, 1.0) == (1.0, 0.4, 0.0)
    assert colors.rgb(Color.YELLOW, 0.5) == (0.5, 0.2, 0.0)
    assert colors.rgb(Color.OFF, 1.0) == (0.0, 0.0, 0.0)


def test_밝기가_1_을_넘어도_핀_값을_안_넘긴다():
    """RGBLED 는 0~1 밖의 값에 OutputDeviceBadValue 를 낸다. rgb() 가 그 앞에서 자른다.

    LedTiming 이 1.0 으로 내리므로 보통은 여기까지 안 오는데, rgb() 를 직접 부르는 길도
    있어서 두 겹으로 둔다.
    """
    assert LedColors(green=(0.0, 1.0, 0.0)).rgb(Color.GREEN, 2.0) == (0.0, 1.0, 0.0)


def test_색값_칸이_둘이면_앞_색이_남는_대신_예외가_난다(factory, caplog):
    """⚠️ RGBLED 의 value setter 는 zip 이다. 칸이 모자라면 **남은 핀이 앞 색 그대로** 남는다.

    고치기 전에는 파랑 다음 초록이 cyan 으로 나갔다 (핀 0, 1.0, 1.0). 그런데 pattern 은
    "green 점등" 이라고 답하고, applied 는 늘고, 아무 데서도 예외가 안 났다 — 조용히 다른 색이었다.
    """
    with caplog.at_level(logging.ERROR):
        short = LedColors(green=(0.0, 1.0))
    assert short.green == LedColors().green, "안 되돌렸다"
    assert any("세 칸짜리 수가 아니다" in r.getMessage() for r in caplog.records)

    led = StatusLed(pin_factory=factory, role=Role.MODERATOR, colors=short)
    led.open()
    led.show(state_of(DeviceStatus.IDLE, True))  # 파랑 점등
    led.show(state_of(DeviceStatus.SPEAKING))  # 초록이어야 한다
    assert led.is_open and led.write_failed == 0, "되돌렸는데도 예외가 났다"
    assert pin_values(factory, led.pins) == (0.0, 1.0, 0.0), "cyan 으로 나갔다"
    led.close()


def test_색값_검사는_되돌리기_뒤에_남는_그물이다():
    """__post_init__ 을 안 거친 값이 와도 **조용히 다른 색**으로는 안 나간다."""
    short = LedColors.__new__(LedColors)  # __post_init__ 을 건너뛴다
    object.__setattr__(short, "green", (0.0, 1.0))
    with pytest.raises(ValueError, match="세 칸이 아니다"):
        short.rgb(Color.GREEN)


def test_쓰다_난_예외를_센다(factory, caplog):
    """⚠️ 추적은 구간에 한 번만 남는다(suppress 된다). 그 뒤로는 **applied 가 안 느는 것**만
    남는데, 안 느는 것은 눈에 안 띈다 — 느는 칸을 따로 둔다 (CLAUDE.md 9절).

    ⚠️ **열두 번 돌린다.** 여섯 번이면 기본값 LogGate(1·10·100)에서도 한 줄이라
    「구간에 한 번」인지 아닌지가 **안 갈린다.** 열까지 가야 갈린다.
    """

    class BoomColors(LedColors):
        def rgb(self, color, brightness=1.0):
            raise AttributeError("LedColors 에 그 칸이 없다")

    led = StatusLed(pin_factory=factory, colors=BoomColors())
    with caplog.at_level(logging.ERROR):
        # watchdog 이 1초마다 하는 일이다 — 다시 열고 지금 상태를 다시 건다.
        # ⚠️ 같은 패턴이 또 오면 _apply 가 핀을 안 건드리니 둘을 번갈아 준다.
        for i in range(12):
            led.open()
            led.show(state_of(DeviceStatus.DISCONNECTED if i % 2 else DeviceStatus.SPEAKING))
    assert led.write_failed == 12, f"열두 번 예외가 났는데 {led.write_failed} 로 센다"
    assert led.applied == 0, "쓰다 예외가 났는데 걸었다고 센다"
    closed = [r for r in caplog.records if "쓰다 예외가 났다" in r.getMessage()]
    assert len(closed) == 1, f"suppress 하는 자리가 깨졌다 — 추적이 {len(closed)}개다"
    led.close()


def test_쓰다_나는_예외가_이어져도_꼬리가_남는다(factory, caplog):
    """⚠️ `_write_gate` 도 every=0 으로 **끝까지** 좁히면 안 된다.

    쓰다 예외가 나면 `_apply` 가 `_pin_gate.mark()` 하고 `_release()` 로 `_led` 를 비운다.
    다음 tick 의 `open()` 이 성공해 `_report_alive()` 가 돌아도, `ok()` 는 **10초를
    이어서** 멀쩡해야 참이라 매 tick 의 `mark()` 에 계속 밀린다 — 구간이 영영 안 닫힌다.
    every=0 이면 **첫 줄 하나 적고 하루 종일 조용하다.**

    ⚠️ 「세는 칸이 보이니 괜찮다」가 안 선다. `write_failed` 는 있지만 **읽는 곳이 없다** —
    StatusLed 가 아직 main 에 안 붙었다 (2026-11-02 기준).

    ⚠️ **1001번 돌린다.** 바로 위 열두 번짜리 시험은 every=0 과 every=1000 을
    **못 가른다** — 둘 다 한 줄이다.
    """

    class BoomColors(LedColors):
        def rgb(self, color, brightness=1.0):
            raise AttributeError("LedColors 에 그 칸이 없다")

    led = StatusLed(pin_factory=factory, colors=BoomColors())
    with caplog.at_level(logging.ERROR):
        # ⚠️ 같은 패턴이 또 오면 _apply 가 핀을 안 건드리니 둘을 번갈아 준다.
        for i in range(1001):
            led.open()
            led.show(state_of(DeviceStatus.DISCONNECTED if i % 2 else DeviceStatus.SPEAKING))
    assert led.write_failed == 1001, f"1001번 예외가 났는데 {led.write_failed} 로 센다"
    closed = [r for r in caplog.records if "쓰다 예외가 났다" in r.getMessage()]
    assert len(closed) == 2, (
        f"1001번 예외가 났는데 추적이 {len(closed)}개다 — 1번째와 1000번째가 나와야 한다"
    )
    led.close()


def test_밝기가_핀까지_간다(factory):
    dim = LedTiming(brightness=0.25)
    with StatusLed(pin_factory=factory, timing=dim) as led:
        led.show(state_of(DeviceStatus.SPEAKING))
        assert pin_values(factory, led.pins) == (0.0, 0.25, 0.0)


def test_led_핀_기본값이_입력_핀과_안_겹친다():
    """같은 단말에서 gpio_in.py 와 함께 돈다. 기본값끼리 겹치면 둘 중 하나가 안 열린다.

    ⚠️ 둘 다 잠정이다 (D-56). 배정이 정해지면 이 시험이 아니라 두 기본값을 같이 고친다.
    """
    from device.gpio_in import GpioPins

    in_pins = GpioPins()
    out_pins = LedPins()
    in_set = {in_pins.button, in_pins.dial_a, in_pins.dial_b, in_pins.dial_switch}
    out_set = {out_pins.red, out_pins.green, out_pins.blue}
    assert not (in_set & out_set), f"겹친다: {in_set & out_set}"
    assert (in_set | out_set) <= FREE_PINS, f"고를 수 없는 핀이다: {sorted((in_set | out_set) - FREE_PINS)}"


def test_active_high_가_참거짓이_아니면_되돌리고_적는다(caplog):
    """⚠️ 설정에서 `"false"` 로 오면 **참으로 읽힌다.** 모든 색이 뒤집히는데 조용하다.

    공통 애노드 부품으로 바뀌면 이 칸만 False 로 두게 되어 있는데(LedPins 주석),
    그 길이 글자 하나로 막힌다. LedTiming · LedColors 와 같은 규칙으로 되돌리고 적는다.
    """
    assert bool("false") is True, "이 시험의 전제가 깨졌다"
    for bad in ("false", "no", None, 2):
        with caplog.at_level(logging.ERROR):
            caplog.clear()
            pins = LedPins(active_high=bad)
        assert pins.active_high is True, f"{bad!r} 를 안 되돌렸다"
        assert any("active_high" in r.getMessage() for r in caplog.records), bad


def test_뜻이_분명한_것은_바꿔_받기만_한다(caplog):
    """0·1 은 설정 형식에 따라 올 수 있고 뜻이 분명하다. 적을 일이 아니다."""
    with caplog.at_level(logging.ERROR):
        assert LedPins(active_high=0).active_high is False
        assert LedPins(active_high=1).active_high is True
    assert not [r for r in caplog.records if "active_high" in r.getMessage()], "뜻이 분명한데 적었다"
    assert LedPins(active_high=False).active_high is False
    assert LedPins().active_high is True


def test_핀_번호는_안_건드린다():
    """⚠️ gpiozero 는 12 · "12" · "GPIO12" · "BOARD32" 를 다 받는다. 글자라고 틀린 것이 아니다.

    여기서 미리 거르면 **맞는 설정을 틀렸다고 막는다.** 틀린 번호와 이미 잡힌 번호는
    open() 이 못 열고 로그로 남긴다 — 아래 두 시험이 그 자리다.
    """
    assert LedPins(red="GPIO12").red == "GPIO12"
    assert LedPins(red=99).red == 99


def test_핀이_이미_잡혀_있으면_예외가_안_난다(factory, caplog):
    import gpiozero

    blocker = gpiozero.LED(LedPins().red, pin_factory=factory)
    try:
        with caplog.at_level(logging.ERROR):
            led = StatusLed(pin_factory=factory)
            assert led.open() is False
        assert not led.is_open
        assert caplog.records, "못 열었는데 아무 말도 안 했다"
        led.show(state_of(DeviceStatus.SPEAKING))  # 예외가 안 난다
        led.close()
    finally:
        blocker.close()


def test_pwm_안_되는_mock_핀이면_못_연다():
    """기본 MockPin 으로 짜면 색을 섞는 데서 막힌다 — 완료 조건이 가리키는 함정이다."""
    from gpiozero.pins.mock import MockFactory

    f = MockFactory()  # pin_class 를 안 줬다 = PWM 이 안 되는 핀
    try:
        led = StatusLed(pin_factory=f)
        assert led.open() is False
        assert not led.is_open
    finally:
        f.close()


def test_핀_공장이_예외를_내면_못_연다():
    """단말이 아닌 데서 백엔드를 띄우는 경우다. LED 없이 계속 간다."""
    led = StatusLed(pin_factory=BrokenFactory())
    assert led.open() is False
    assert not led.is_open
    led.close()


def test_핀이_없어도_패턴을_기억한다():
    led = StatusLed(pin_factory=BrokenFactory())
    led.open()
    led.show(state_of(DeviceStatus.REQUESTING))
    assert led.pattern == Pattern(Color.YELLOW, blink=True)
    led.close()


def test_나중에_열리면_기억한_패턴을_건다(factory):
    """다시 열어 보는 watchdog 이 전제다. 되살아난 LED 가 **지금** 상태를 보여 줘야 한다."""
    led = StatusLed(pin_factory=BrokenFactory())
    assert led.open() is False
    led.show(state_of(DeviceStatus.SPEAKING))  # 핀이 없는 동안 상태가 바뀌었다
    led._pin_factory = factory  # 핀이 돌아왔다
    assert led.open() is True
    assert pin_values(factory, led.pins) == (0.0, 1.0, 0.0), "열리고 나서 소등으로 앉아 있다"
    led.close()


def test_못_연_로그는_한_구간에_한_번만_적는다(factory, caplog):
    """1초 watchdog 이 전제다. 부를 때마다 적으면 하루 8만 줄이고 그 I/O 가 다른 것을 늦춘다.

    ⚠️ **열두 번 돌린다.** 다섯 번만 돌리면 이름이 말하는 「한 번만」을 안 지킨다 —
    기본값 LogGate 는 1·10·100 에서 적으므로 다섯 번으로는 **어느 쪽 동작도 안 갈린다.**
    추적(traceback)이 붙는 자리라 구간에 한 번이어야 한다 (log_gate.py 독스트링).
    """
    led = StatusLed(pin_factory=BrokenFactory())
    with caplog.at_level(logging.DEBUG):
        for _ in range(12):
            led.open()
    assert len(caplog.records) == 1, f"열두 번 불렀는데 {len(caplog.records)}줄 적었다"
    led.close()


def test_핀을_아예_못_잡는_동안_꼬리가_남는다(factory, caplog):
    """⚠️ `_open_gate` 를 every=0 으로 **끝까지** 좁히면 안 된다.

    여는 것이 계속 예외를 내면 `_led` 가 None 이라 `_report_alive()` 가 아예 안 돌고,
    구간을 닫아 줄 것이 없다. every=0 이면 **부팅 때 한 줄 적고 하루 종일 조용하다** —
    1초 watchdog 이 86,400번 부르는데 핀을 못 잡고 있다는 것이 로그에서 사라진다.
    `_write_gate` 와 달리 세는 칸(open_failed)도 없어서 **안 느는 것조차 안 보인다.**

    ⚠️ **1001번 돌린다.** 1000번째가 와야 every 가 보인다. 그 전까지는 every=0 과
    **어느 쪽 동작도 안 갈린다** — 열두 번짜리 위 시험은 이 자리를 못 잡는다.
    """
    led = StatusLed(pin_factory=BrokenFactory())
    with caplog.at_level(logging.DEBUG):
        for _ in range(1001):
            led.open()
    assert len(caplog.records) == 2, (
        f"1001번 불렀는데 {len(caplog.records)}줄 적었다 — 1번째와 1000번째가 나와야 한다"
    )
    led.close()


def test_한_번_열렸다고_복구로_읽지_않는다(factory, caplog):
    """⚠️ 핀이 죽어도 RGBLED() 생성은 되고 blink() 는 스레드를 띄우고 바로 돌아온다.

    한 tick 의 성공으로 구간을 닫으면 장애-복구가 번갈아 돌면서 **tick 마다 두 줄**이
    적힌다 — MR !54 리뷰의 「복구할 때 카운터를 0 으로 돌리면」이 가는 길이다.
    """
    led = StatusLed(pin_factory=BrokenFactory())
    led.open()
    led._pin_factory = factory
    with caplog.at_level(logging.INFO):
        assert led.open() is True
    assert [r for r in caplog.records if "다시 열었다" in r.getMessage()] == []
    assert led.revived == 0, "한 번 열린 것을 복구로 셌다"
    led.close()


def test_한동안_멀쩡하면_복구를_적는다(factory, clock, caplog):
    """구간은 **한동안 이어서** 멀쩡해야 닫힌다. 기본은 10초다.

    ⚠️ 그 10초는 짐작이다 — 요구사항에도 실측에도 근거가 없다 (log_gate.py 머리 주석).
    """
    led = StatusLed(pin_factory=BrokenFactory(), now=clock)
    led.open()
    led._pin_factory = factory
    assert led.open() is True  # 여기서 연속 성공 한 번
    with caplog.at_level(logging.INFO):
        clock.tick(DEFAULT_SETTLE_S)  # 한동안 멀쩡했다
        led.check()
    lines = [r for r in caplog.records if "다시 열었다" in r.getMessage()]
    assert len(lines) == 1, f"복구가 {len(lines)}번 적혔다"
    assert led.revived == 1
    led.close()


def test_쓰다_예외가_나면_핀을_해제한다(factory, caplog):
    """핀이 뽑히거나 공장이 죽은 경우다. 장치를 쥔 채 두면 다음 open() 이 영영 막힌다."""
    led = StatusLed(pin_factory=factory)
    assert led.open() is True

    class BoomLed:
        value = (0.0, 0.0, 0.0)

        def __setattr__(self, name, value):
            raise OSError("핀이 사라졌다")

        def blink(self, **kw):
            raise OSError("핀이 사라졌다")

        def off(self):
            raise OSError("핀이 사라졌다")

        def close(self):
            pass

    led._led = BoomLed()
    with caplog.at_level(logging.ERROR):
        led.show(state_of(DeviceStatus.SPEAKING))  # 예외가 안 난다
    assert not led.is_open, "예외가 난 장치를 쥐고 있다 — 다음 open() 이 점유 오류로 막힌다"
    assert caplog.records
    led._pin_factory = factory
    led.close()


def test_close_가_끄고_핀을_해제한다(factory):
    led = StatusLed(pin_factory=factory)
    led.open()
    led.show(state_of(DeviceStatus.SPEAKING))
    assert pin_values(factory, led.pins) == (0.0, 1.0, 0.0)
    led.close()
    assert not led.is_open
    assert led.pattern == OFF
    assert pin_values(factory, led.pins) == (0.0, 0.0, 0.0), "닫았는데 핀에 색이 남아 있다"


def test_점멸_중에_닫아도_스레드가_안_남는다(factory):
    led = StatusLed(pin_factory=factory)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))
    t = blink_thread(led)
    assert t is not None
    led.close()
    assert not t.is_alive(), "닫았는데 점멸 스레드가 돈다"
    assert pin_values(factory, led.pins) == (0.0, 0.0, 0.0)


def test_닫았다_다시_열면_지금_상태를_보여_준다(factory):
    """⚠️ close() 는 패턴을 소등으로 되돌린다. open() 이 그 패턴을 그대로 걸면 깜깜하게 되살아난다.

    **연결 끊김일 때가 제일 나쁘다** — A 가 끊겨서 다음 DeviceState 가 안 오니 스스로 고칠
    기회가 없다. 보여야 할 단 하나의 상태가 안 보인 채로 남는다.
    """
    led = StatusLed(pin_factory=factory)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))
    assert led.pattern == Pattern(Color.RED, blink=True)

    led.close()
    assert led.open() is True
    assert led.pattern == Pattern(Color.RED, blink=True), "되살아난 LED 가 소등으로 앉아 있다"
    assert blink_thread(led) is not None, "점멸이 다시 안 걸렸다"
    led.close()


def test_여는_중에_쓰다_예외가_나면_참을_안_돌려준다(factory, caplog):
    """핀을 해제했는데 참을 돌려주면, 다시 열어 보는 watchdog 이 「멀쩡하다」로 읽고 영영 안 열어 본다.

    ⚠️ 속을 직접 건드리는 시험이다. _apply 에서 예외가 나 핀을 해제하는 상황을 밖에서 만들 길이 마땅치
    않아서, 그 자리만 바꿔 끼웠다.
    """
    led = StatusLed(pin_factory=factory)

    def releases_and_fails(pattern, force=False):
        led._release()
        led._pin_gate.mark()

    led._apply = releases_and_fails
    with caplog.at_level(logging.ERROR):
        opened = led.open()
    assert opened is False, "핀을 해제했는데 open() 이 참을 돌려줬다"
    assert not led.is_open


def test_표에_없는_상태가_와도_예외가_안_난다(factory, caplog):
    """계약에 상태가 늘고 이 층이 안 따라갔을 때. **백엔드를 멈추면 안 된다** (F-08-R12).

    LED 가 색을 못 고른 것 때문에 오디오와 MQTT 까지 죽는 것이 이 파일의 전제와 어긋난다.
    """
    sixth = DeviceState(status="sixth", has_requests=False, moderator=None)  # type: ignore[arg-type]
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.SPEAKING))
        assert led.pattern == Pattern(Color.GREEN, blink=False)
        with caplog.at_level(logging.ERROR):
            led.show(sixth)  # 예외가 안 난다
        assert led.pattern == OFF, "모르는 상태에 아무 색이나 켰다"
        assert led.unknown_status == 1
        assert any("표에 없는 상태" in r.message for r in caplog.records)


def test_아는_상태만_오면_모르는_상태_수가_0_이다(factory):
    """위 시험의 1 이 진짜인지 보려면 「안 왔을 때 0」이 같이 있어야 한다."""
    with StatusLed(pin_factory=factory) as led:
        for s in DeviceStatus:
            led.show(state_of(s))
        assert led.unknown_status == 0


def test_설정이_json_이면_색값이_list_로_온다():
    """⚠️ JSON·YAML 은 [1.0, 0.5, 0.0] 을 **list** 로 준다. tuple 만 받으면 맞는 설정을 막는다.

    D-57 이 닫히는 날 실측한 색이 설정으로 들어온다. 그때 전부 기본값으로 되돌아가면서
    「세 칸짜리 수가 아니다」라고 **거짓말까지** 적게 된다 — LedPins 가 핀 번호를 두고
    안 하기로 한 바로 그것이다.
    """
    c = LedColors(**json.loads('{"yellow": [1.0, 0.5, 0.0], "green": [0.0, 0.8, 0.0]}'))
    assert c.yellow == (1.0, 0.5, 0.0), "설정값을 버리고 기본값으로 돌아갔다"
    assert c.green == (0.0, 0.8, 0.0)
    assert isinstance(c.yellow, tuple), "핀에 쓰기 전에 tuple 로 바꿔 둔다"


def test_색값_칸에_참거짓이_오면_되돌린다(caplog):
    """참/거짓은 색의 세기가 아니다. JSON 의 true 가 1.0 으로 조용히 읽히면 안 된다."""
    with caplog.at_level(logging.ERROR):
        c = LedColors(red=[True, False, 0.0])
    assert c.red == LedColors().red, "참/거짓을 색으로 받았다"
    assert any("세 칸짜리 수가 아니다" in r.getMessage() for r in caplog.records)


def test_표가_못_그리면_센다(factory, caplog, monkeypatch):
    """⚠️ unknown_status 는 **계약에 member 가 늘어난 경우를 못 본다.**

    KNOWN_STATUS 가 `frozenset(DeviceStatus)` 라 계약이 늘면 **같이 는다.** 그러면 표의
    match 만 안 늘어서 _repick 이 소등으로 떨어뜨리는데, 고치기 전에는 세는 칸이 전부
    0 이었다 — LED 는 깜깜한데 아무 데도 안 걸린다. Local 이 늘었을 때도 같은 자리다.
    """
    import device.gpio_led as G

    assert all(st in KNOWN_STATUS for st in DeviceStatus), "이 시험의 전제가 깨졌다"

    def no_row(*a, **kw):
        raise AssertionError("DeviceStatus 에 없던 값이다")

    led = StatusLed(pin_factory=factory)
    led.open()
    monkeypatch.setattr(G, "pattern_for", no_row)
    with caplog.at_level(logging.ERROR):
        led.show(state_of(DeviceStatus.SPEAKING))
    assert led.pattern == OFF, "못 그렸는데 아무 색이나 켰다"
    assert led.no_pattern == 1, "못 그린 것을 안 셌다"
    assert led.unknown_status == 0, "「모르는 값」으로 셌다 — 그건 다른 일이다"
    assert any("표가 못 그리는 조합" in r.getMessage() for r in caplog.records)
    led.close()


def test_못_그린_것이_없으면_0_이다(factory):
    """위 시험의 1 이 진짜인지 보려면 「멀쩡할 때 0」이 같이 있어야 한다."""
    with StatusLed(pin_factory=factory) as led:
        for st in DeviceStatus:
            led.show(state_of(st))
        for lo in Local:
            led.show_local(lo)
        assert led.no_pattern == 0


def test_색값_칸이_없어도_백엔드가_안_멈춘다(factory, caplog):
    """Color 에 값을 더하고 LedColors 에 칸을 안 만든 경우. 표에 없는 상태와 같은 자리다."""

    class BoomColors(LedColors):
        def rgb(self, color, brightness=1.0):
            if color is Color.OFF:
                return (0.0, 0.0, 0.0)  # 여는 자리는 통과시켜야 아래를 볼 수 있다
            raise AttributeError("LedColors 에 그 칸이 없다")

    led = StatusLed(pin_factory=factory, role=Role.MODERATOR, colors=BoomColors())
    led.open()
    led._led.color = LedColors().blue  # 앞 색이 켜져 있다
    with caplog.at_level(logging.ERROR):
        led.show(state_of(DeviceStatus.SPEAKING))  # 예외가 안 난다
    assert not led.is_open, "쓰다 예외가 났는데 핀을 쥐고 있다"
    # ⚠️ rgb() 에서 예외가 나면 핀에 **아무것도 안 쓰고** 해제하는 길로 간다. 그냥 해제하면 앞 색이
    #    켜진 채 남아서 **백엔드는 깜깜하다고 믿는데 LED 는 파랑**이 된다.
    assert pin_values(factory, led.pins) == (0.0, 0.0, 0.0), "핀을 해제하면서 안 껐다"
    led.close()


def test_되살아났다는_줄이_되살아난_패턴을_찍는다(factory, clock, caplog):
    """close() 는 _pattern 만 소등으로 되돌리고 _state 는 그대로 둔다.

    그래서 되살아날 때 로그를 먼저 적으면 **코드와 반대말**을 한다 — 빨강 점멸로 켜지면서
    「지금 패턴: 소등」이라고 찍는다.
    """
    led = StatusLed(pin_factory=factory, now=clock)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))
    led.close()

    led._pin_factory = BrokenFactory()
    assert led.open() is False  # 못 연 상태로 만든다
    led._pin_factory = factory
    with caplog.at_level(logging.INFO):
        assert led.open() is True
        clock.tick(DEFAULT_SETTLE_S)  # 한동안 멀쩡해야 구간이 닫힌다
        led.check()
    msgs = [r.getMessage() for r in caplog.records if "다시 열었다" in r.getMessage()]
    assert msgs, "되살아났다는 줄이 없다"
    assert "red 점멸" in msgs[-1], f"되살아난 패턴을 틀리게 찍었다: {msgs[-1]}"
    led.close()


def test_글자로_받은_진행자도_표에_없는_줄을_센다(factory, caplog):
    """⚠️ pattern_for 만 고치면 반쪽이다.

    `show()` 의 `self.role is Role.MODERATOR` 가 글자로 받은 역할에 **또 조용히 빗나가서**
    세는 칸이 0 으로 남는다. 경계에서 한 번 바꿔 받아야 그 뒤가 전부 선다.
    파이에서 `led.role` 이 글자 그대로 찍히는 것을 보고 잡았다 (2026-10-29).
    """
    with caplog.at_level(logging.WARNING):
        with StatusLed(role="moderator", pin_factory=factory) as led:
            assert led.role is Role.MODERATOR, f"글자가 그대로 남았다: {led.role!r}"
            led.show(state_of(DeviceStatus.REQUESTING))
            assert led.pattern == Pattern(Color.YELLOW, blink=True)
            assert led.off_table == 1, "표에 없는 줄을 안 셌다"
    assert any("표에 없는 줄" in r.message for r in caplog.records)


def test_글자로_받은_설정오류도_읽는다(factory):
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.IDLE))
        led.show_local("config_error")
        assert led.local is Local.CONFIG_ERROR
        assert led.pattern == Pattern(Color.RED, blink=False)


def test_점멸_중에_핀이_죽으면_check_가_잡는다(caplog):
    """⚠️ `blink()` 는 **딴 스레드**가 핀에 쓴다. 거기서 예외가 나면 _apply 의 try 에 안 걸린다.

    고치기 전에는 이랬다 (2026-10-29 재현).
        점멸 스레드 죽음 · is_open **True** · 장애 구간 **안 열림** · pattern "red 점멸"
    watchdog 이 is_open 만 보고 「멀쩡하다」로 읽어 **영영 다시 안 연다.**
    연결 끊김 중이면 A 가 끊겨서 다음 상태도 안 오니 스스로 고칠 기회도 없다.
    """

    class DeadPin(MockPWMPin):
        armed = False

        def _set_state(self, value):
            if DeadPin.armed:
                raise OSError("핀이 사라졌다")
            super()._set_state(value)

    f = MockFactory(pin_class=DeadPin)
    try:
        led = StatusLed(pin_factory=f)
        led.open()
        led.show(state_of(DeviceStatus.DISCONNECTED))  # 빨강 점멸
        assert led.check() is True, "멀쩡한데 죽었다고 한다"

        DeadPin.armed = True  # 여기서 핀이 죽는다
        thread = blink_thread(led)
        thread.join(timeout=5.0)
        assert not thread.is_alive(), "점멸 스레드가 안 죽었다 — 이 시험의 전제가 깨졌다"

        with caplog.at_level(logging.ERROR):
            assert led.check() is False, "핀이 죽었는데 멀쩡하다고 한다"
        # ⚠️ 「다음 open() 이 막힌다」를 이 줄은 **글로만 말한다.** 정말 열리는지는 아래
        #    test_점멸_중_죽은_핀이_살아나면_다음_open_이_잡는다 가 지킨다.
        assert not led.is_open, "핀을 안 해제했다"
        assert led.blink_died == 1
        assert any("점멸이 멈춰 있다" in r.getMessage() for r in caplog.records)
    finally:
        DeadPin.armed = False
        f.close()


def test_점멸_중_죽은_핀이_살아나면_다음_open_이_잡는다(monkeypatch, caplog):
    """⚠️ **핀을 해제하는 것만으로는 안 열린다.** 점멸 중에 죽으면 닫는 데서도 같이 예외가 나는데,
    RGBLED.close() 는 칸 하나에서 예외가 나면 나머지 칸을 안 닫고 `_leds` 도 안 비운다. blink 가
    칸마다 심어 둔 `_controller` 로 순환 참조가 남아서, _led 를 버려도 **full GC 전까지
    핀 예약이 살아 있다.** 1초 watchdog 이면 3600 tick 을 돌아도 못 연다
    (김상해님 측정, MR !54). 점등 중에 죽은 경우는 멀쩡히 tick 1 에 열린다 —
    **점멸일 때만 나는 결함이라** 위 시험들이 다 통과하면서 비어 있었다.

    ⚠️ 이 시험은 **GC 를 손으로 잡는다.** 안 잡으면 어쩌다 도는 full GC 가 순환을 풀어
    고치기 전 코드도 통과한다 — 못 세는 쪽으로 조용히 틀리는 모양이다.

    ⚠️ 두 hook 을 끄는 이유: pytest 가 스레드 예외와 `__del__` 예외를 **붙잡아 둔다.**
    그 traceback 이 RGBLED 를 참조해서 고친 코드에서도 안 열린다. 실제 백엔드의 기본
    hook 은 찍고 버리니 상관없다 — **시험 장치가 만드는 가짜 실패**다.

    ⚠️ **세 번째 자리가 로그 붙잡기다** (S15P31E111-152). 끄기·닫기에서 난 예외를 이제 적게
    되면서 pytest 가 그 기록을 끝까지 들고 있고, 기록 안의 traceback 이 **같은 길로
    RGBLED 를 쥔다** — _release() 의 frame 을 거쳐서다. caplog.clear() 로는 안 풀린다
    (pytest 가 보고용으로 한 벌 더 든다). 그래서 **이 시험에서는 그 줄을 아예 안 만든다.**
    pytest 밖에서 같은 차례를 돌리면 young GC 에 멀쩡히 열린다 (2026-11-02 확인) —
    실제 백엔드의 handler 는 찍고 버린다.
    """

    class DyingPin(MockPWMPin):
        dead = False

        def _set_state(self, value):
            if DyingPin.dead:
                raise OSError("핀이 사라졌다")
            super()._set_state(value)

        def _set_frequency(self, value):
            # ⚠️ 여기서도 예외가 나야 close() 에서 예외가 난다. PWMOutputDevice.close() 가 핀을 해제하는 길이
            #    `pin.frequency = None` 이다 (output_devices.py 402행 아래).
            if DyingPin.dead:
                raise OSError("핀이 사라졌다")
            super()._set_frequency(value)

    monkeypatch.setattr(threading, "excepthook", lambda args: None)
    monkeypatch.setattr(sys, "unraisablehook", lambda args: None)
    caplog.set_level(logging.CRITICAL, logger="device.gpio_led")  # 기록을 아예 안 만든다 (위 ⚠️)
    f = MockFactory(pin_class=DyingPin)
    led = StatusLed(pin_factory=f)
    gc.disable()  # full GC 가 언제 도는지에 기대지 않는다
    try:
        led.open()
        led.show(state_of(DeviceStatus.DISCONNECTED))  # 빨강 점멸
        gc.collect()  # 오래 돈 백엔드처럼 장치를 오래된 세대로 보낸다
        DyingPin.dead = True
        led._led._blink_thread.join(timeout=5.0)
        assert led.check() is False, "핀이 죽었는데 멀쩡하다고 한다"

        DyingPin.dead = False  # 핀이 살아났다
        gc.collect(1)  # 자주 도는 young GC 만. full GC 에 기대면 안 된다
        assert led.open(), "핀이 살아났는데 못 연다 — 예약이 안 풀렸다"
    finally:
        DyingPin.dead = False
        gc.enable()
        led.close()
        f.close()


def test_점멸이_죽어_핀을_해제할_때도_닫다_난_예외를_적는다(factory, caplog):
    """check() 가 해제하는 핀은 **이미 죽은 핀**이라 끄는 데서도 닫는 데서도 같이 예외가 난다.

    ⚠️ **앞 판은 여기서 한 줄도 안 나오는 것을 지켰다** (assert not traces). 핀 장애는 하나고
    「점멸이 멈춰 있다」가 이미 말했으니 뒤따르는 둘은 누른다는 판단이었다. **뒤집었다.**
    못 해제한 핀은 **다음 기동을 점유 오류로 죽이는 사실**이라, 「해제한다」고 적어 놓고 실제로는
    못 해제한 것이 로그에서 통째로 사라지면 안 된다. 그 뒤의 open() 실패는 _open_gate 가
    적어 주니 **못 연다는 사실은 남고 이유만 없어진다.**

    누르는 몫은 이제 _pin_gate 가 아니라 **그 줄 제 LogGate**(_off_gate · _close_gate)가 든다 —
    처음 한 번은 남고 이어지는 것은 눌린다.

    ⚠️ **mock 핀으로는 이 모양이 안 나온다.** MockPWMPin 은 쓰다 예외를 내게 만들어도 닫을 때는
    예외가 안 나서, 처음 짠 시험은 순서를 되돌려도 안 빨개졌다. 닫는 데서도 예외가 나는 핀이라야 한다 —
    test_장애가_이어져도_추적은_처음_한_번만 의 BoomBoth 와 같은 자리다.
    """

    class DeadBlink:
        """점멸 스레드가 안 돌고, 닫는 데서도 예외가 나는 핀. 핀이 뽑힌 뒤의 모양이다."""

        _blink_thread = None

        def close(self):
            raise OSError("닫지도 못한다")

    led = StatusLed(pin_factory=factory)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))  # 빨강 점멸 — check() 가 스레드를 보는 패턴
    led._led.close()  # 진짜 핀은 제대로 해제하고
    led._led = DeadBlink()

    traces = lambda: [r for r in caplog.records if "닫다 예외가 났다" in r.getMessage()]
    with caplog.at_level(logging.ERROR):
        assert led.check() is False, "점멸이 안 도는데 멀쩡하다고 한다"
        assert len(traces()) == 1, f"핀을 못 해제한 것이 {len(traces())}줄이다 — 처음 한 번은 적는다"
        # ⚠️ 1초 watchdog 이 계속 부르는 자리다. 이어지면 눌려야 한다.
        led._led = DeadBlink()
        assert led.check() is False
        assert len(traces()) == 1, f"이어지는데도 적어서 {len(traces())}줄이 됐다"
    assert any("점멸이 멈춰 있다" in r.getMessage() for r in caplog.records), (
        "억제가 너무 세서 알려야 할 것까지 삼켰다"
    )


def test_점등_중에_핀이_죽어도_check_가_잡는다(caplog):
    """⚠️ 쓰는 **순간**이 아니라 쓴 **뒤에** 죽는 경우. _apply 의 try 는 이것을 못 덮는다.

    같은 상태가 또 와도 _apply 가 「같은 패턴」으로 걸러서 다시 안 쓴다. 그래서 고치기
    전에는 check() · is_open · write_failed 가 전부 「멀쩡하다」라고 답하는데 LED 는 깜깜했다 —
    못 세는 쪽으로 조용히 틀리는 모양이다. 발언 중 초록은 **마이크가 열려 있다**는 표시라
    이 파일이 「가리면 안 된다」고 적어 둔 칸이다.
    """

    class DeadPin(MockPWMPin):
        armed = False

        def _set_state(self, value):
            if DeadPin.armed:
                raise OSError("핀이 사라졌다")
            super()._set_state(value)

    f = MockFactory(pin_class=DeadPin)
    try:
        led = StatusLed(pin_factory=f)
        led.open()
        led.show(state_of(DeviceStatus.SPEAKING))  # 초록 점등
        assert led.check() is True, "멀쩡한데 죽었다고 한다"

        DeadPin.armed = True  # 여기서 핀이 죽는다
        led.show(state_of(DeviceStatus.SPEAKING))  # 같은 상태라 다시 안 쓴다
        assert led.repeats == 1 and led.write_failed == 0, "이 시험의 전제가 깨졌다"

        with caplog.at_level(logging.ERROR):
            assert led.check() is False, "점등 중에 죽은 핀을 못 잡는다"
        assert not led.is_open, "핀을 안 해제했다"
        assert led.write_failed == 1
        assert led.applied == 2, "다시 써 본 것까지 「건 횟수」로 셌다 — 1초마다 하나씩 는다"
    finally:
        DeadPin.armed = False
        f.close()


def test_점멸이_멀쩡하면_check_가_참이다(factory):
    """위 시험의 1 이 진짜인지 보려면 「안 죽었을 때 0」이 같이 있어야 한다."""
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        assert led.check() is True
        led.show(state_of(DeviceStatus.SPEAKING))  # 점등 — 볼 것이 없다
        assert led.check() is True
        assert led.blink_died == 0


class BoomBoth:
    """핀이 사라진 장치. 쓰기도 끄기도 닫기도 전부 예외가 난다."""

    def __setattr__(self, name, value):
        raise OSError("핀이 사라졌다")

    def blink(self, **kw):
        raise OSError("핀이 사라졌다")

    def off(self):
        raise OSError("핀이 사라졌다")

    def close(self):
        raise OSError("닫지도 못한다")


def test_한_장애여도_줄마다_처음_한_번은_적힌다(factory, caplog):
    """⚠️ 핀이 죽으면 **쓰기·끄기·닫기에서 다 예외가 난다.** 세 줄이 다 나온다.

    ⚠️ **앞 판은 「장애 하나에 추적 하나」를 지켰다** — 쓰다가 난 예외를 적은 뒤 _pin_gate 를
    세우고 해제하러 가서, 끄기·닫기에서 난 예외 둘이 _release() 에서 눌렸다. **뒤집었다.**
    「핀을 해제하고 상태 표시 없이 계속 간다」고 적어 놓고 **실제로는 못 해제한 것**이 사라졌다.
    닫다 예외가 나면 RGBLED 와 칸 사이 순환 참조가 남아 핀 예약이 안 풀린다 —
    1초 watchdog 이 한 시간을 돌아도 못 연다 (김상해님 측정, MR !54).

    세 줄이 **쌓이지는 않는 것**은 줄마다 제 LogGate 가 든다.
    test_장애가_이어져도_추적은_처음_한_번만 이 그쪽을 지킨다.
    """
    led = StatusLed(pin_factory=factory)
    led.open()
    with caplog.at_level(logging.ERROR):
        led._led = BoomBoth()
        led.show(state_of(DeviceStatus.SPEAKING))
    traces = [r.getMessage() for r in caplog.records if r.exc_info]
    assert traces == [
        "LED 에 green 점등 를 쓰다 예외가 났다. 핀을 해제하고 상태 표시 없이 계속 간다",
        "LED 를 끄다 예외가 났다. 그래도 핀은 해제한다",
        "LED 를 닫다 예외가 났다",
    ], traces


def test_장애가_이어져도_추적은_처음_한_번만(factory, caplog):
    """핀 공장이 죽었는데 RGBLED() 생성은 되는 상태. 1초 watchdog 이 돌면 초당 하나씩 쌓인다."""
    led = StatusLed(pin_factory=factory)
    led.open()
    traces = lambda: len([r for r in caplog.records if r.exc_info])
    with caplog.at_level(logging.ERROR):
        led._led = BoomBoth()
        led.show(state_of(DeviceStatus.SPEAKING))
        first = traces()
        for st in (DeviceStatus.REQUESTING, DeviceStatus.DISCONNECTED):
            led._led = BoomBoth()  # 매번 장치가 다시 붙은 셈
            led.show(state_of(st))
    assert first == 3, f"첫 장애에 쓰다·끄다·닫다 세 줄이 나와야 하는데 {first}개다"
    assert traces() == first, f"두 번째부터도 적었다 — 1초 watchdog 이면 초당 {first}개다"


def test_뒷정리가_이어져도_꼬리가_남는다(factory, caplog):
    """⚠️ 끄다·닫다 LogGate 도 every=0 으로 **끝까지** 좁히면 안 된다 — _write_gate 와 같은 자리다.

    핀 공장이 죽었는데 RGBLED() 생성은 되는 상태면 1초 watchdog 이
    open() → 쓰다 예외 → 해제 → 끄다·닫다 예외 로 돈다. every=0 이면 **첫 줄 하나 적고
    하루 종일 조용하다** — 핀을 못 해제하고 있다는 것이 로그에서 통째로 사라진다.

    ⚠️ **1001번 돌린다.** 열두 번짜리로는 every=0 과 every=1000 이 **안 갈린다** — 둘 다 한 줄이다.
    """
    led = StatusLed(pin_factory=factory)
    led.open()
    with caplog.at_level(logging.ERROR):
        # ⚠️ 같은 패턴이 또 오면 _apply 가 핀을 안 건드리니 둘을 번갈아 준다.
        for i in range(1001):
            led._led = BoomBoth()  # 매번 장치가 다시 붙은 셈
            led.show(state_of(DeviceStatus.DISCONNECTED if i % 2 else DeviceStatus.SPEAKING))
    assert led.off_failed == 1001, f"1001번 예외가 났는데 끄다가 난 예외를 {led.off_failed} 로 센다"
    assert led.close_failed == 1001, f"1001번 예외가 났는데 닫다가 난 예외를 {led.close_failed} 로 센다"
    for word in ("끄다 예외가 났다", "닫다 예외가 났다"):
        got = [r for r in caplog.records if word in r.getMessage()]
        assert len(got) == 2, f"「{word}」가 {len(got)}줄이다 — 1번째와 1000번째가 나와야 한다"


def test_일부러_닫다_나는_예외는_적는다(factory, caplog):
    """⚠️ 멀쩡한 줄 알고 닫았는데 예외가 나면 그건 **소식**이다. close() 가 핀을 해제하기 전에 LogGate 를
    비우니 여기서 나는 예외는 **처음 한 번**으로 적힌다."""
    led = StatusLed(pin_factory=factory)
    led.open()
    led._led.close()
    led._led = BoomBoth()
    with caplog.at_level(logging.ERROR):
        led.close()
    msgs = [r.getMessage() for r in caplog.records if r.exc_info]
    assert msgs == ["LED 를 끄다 예외가 났다. 그래도 핀은 해제한다", "LED 를 닫다 예외가 났다"], msgs


def test_open_만_부르는_쪽에서도_구간이_닫힌다(factory, clock, caplog):
    """⚠️ 지금 저장소에 **check() 를 부르는 곳이 하나도 없다.** open() 만 부르는 watchdog 이
    유일한 길인데, 거기서 구간이 안 닫히면 이 스토리의 목적(두 번째 장애도 적힌다)이
    **아예 안 선다.**
    """
    led = StatusLed(pin_factory=BrokenFactory(), now=clock)
    led.open()  # 장애 — 구간이 열린다
    led._pin_factory = factory
    with caplog.at_level(logging.INFO):
        assert led.open() is True  # open() 만 부르는 watchdog
        clock.tick(DEFAULT_SETTLE_S)
        assert led.open() is True
    assert led.revived == 1, "open() 만 부르면 복구가 영영 안 적힌다"
    assert led._pin_gate.failing is False, "구간이 굳었다"
    assert len([r for r in caplog.records if "다시 열었다" in r.getMessage()]) == 1
    led.close()


def test_여러_군데서_알려도_구간이_빨리_안_닫힌다(factory, clock):
    """⚠️ **횟수를 버리고 시계로 온 이유다.**

    watchdog 한 tick 은 check() 그다음 open() 인데, 횟수로 세던 판은 **둘 다** 알려서
    기다리는 시간이 반이 됐다. 시계로 재면 몇 번 부르든
    답이 같다 — 그래서 check() 도 open() 도 마음 놓고 알린다.
    """
    led = StatusLed(pin_factory=factory, now=clock)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))
    led._pin_gate.fail()  # 장애가 하나 났다 치고 구간을 연다

    # ⚠️ 재기 시작하는 것은 **처음 멀쩡하다고 본 때**다. 장애와 그 사이는 모르는 구간이라
    #    거기서부터 세지 않는다.
    for _ in range(int(DEFAULT_SETTLE_S)):  # tick 마다 둘씩 알린다
        clock.tick(1)
        led.check()
        led.open()
    assert led._pin_gate.failing is True, "시각이 아니라 횟수로 셌다 — 절반 만에 닫혔다"

    clock.tick(1)
    led.check()
    assert led._pin_gate.failing is False, "한동안 멀쩡했는데 안 닫혔다"
    led.close()


def test_일부러_닫을_때는_장애_구간_안이어도_적는다(factory, caplog):
    """⚠️ 일부러 닫는 자리에서 나는 예외는 **눌리지 않는다.**

    open() 만 부르는 쪽(지금 check() 를 부르는 곳이 없어 그게 유일한 길이다)에서는 구간이
    안 닫힌다 — 그건 설계대로다. 하지만 그 상태로 close() 의 끄기·닫기 실패까지 눌리면
    **다음 기동이 GPIOPinInUse 로 죽는데 로그가 조용하다.** 그래서 close() 는 핀을 해제하기
    **전에** 구간을 닫는다.
    """
    led = StatusLed(pin_factory=BrokenFactory())
    led.open()  # 장애 — 구간이 열린다
    led._pin_factory = factory
    assert led.open() is True  # 다시 열렸다 (연속 성공 한 번)
    assert led._pin_gate.failing is True, "한 번의 성공으로 구간이 닫혔다"

    led._led.close()
    led._led = BoomBoth()
    caplog.clear()
    with caplog.at_level(logging.ERROR):
        led.close()
    msgs = [r.getMessage() for r in caplog.records if r.exc_info]
    assert msgs == ["LED 를 끄다 예외가 났다. 그래도 핀은 해제한다", "LED 를 닫다 예외가 났다"], msgs


def test_일부러_닫기를_두_번_해도_두_번_다_적힌다(factory, caplog):
    """⚠️ **조합이라야 갈린다.** 「일부러 닫는다」를 한 판에 한 번씩만 부르면, 새 LogGate 둘을
    _line_gates 에 안 넣어도 초록이다. **두 번째 close() 에서** 갈린다.

    close() 는 핀을 해제하기 전에 _pin_gate 와 _line_gates 를 다 닫는다. _off_gate · _close_gate 가
    그 묶음에 없으면 첫 close() 가 올린 run 이 그대로 남아 **두 번째부터 눌린다** —
    다음 기동이 점유 오류로 죽는데 로그는 조용한, 이 스토리가 없애려는 바로 그 모양이다.
    """
    led = StatusLed(pin_factory=factory)
    msgs = lambda: [r.getMessage() for r in caplog.records if r.exc_info]
    with caplog.at_level(logging.ERROR):
        for _ in range(2):
            led.open()
            led._led.close()  # 진짜 핀은 제대로 해제하고
            led._led = BoomBoth()
            led.close()
    assert msgs() == ["LED 를 끄다 예외가 났다. 그래도 핀은 해제한다", "LED 를 닫다 예외가 났다"] * 2, msgs()


def test_복구한_뒤의_장애는_해제하다_난_예외도_다시_적는다(factory, clock, caplog):
    """⚠️ **「구간 동안 조용하다」와 「영영 조용하다」는 다르다** (CLAUDE.md 9절).

    장애 구간이 열려 있는 동안 끄기·닫기에서 난 예외가 눌리는 것은 설계대로다. 그런데 그
    눌림이 **구간이 닫힌 뒤에도** 이어지면 두 번째 장애부터는 핀을 못 해제한 것이 영영
    안 보인다. 구간을 닫는 것은 _report_alive() 의 ok() 이고, 그때 줄 LogGate 들도 같이
    비워야 이 시험이 선다 (gpio_led.py 의 _line_gates 비우는 자리).
    """
    led = StatusLed(pin_factory=factory, now=clock)
    led.open()
    led.show(state_of(DeviceStatus.SPEAKING))
    with caplog.at_level(logging.ERROR):
        led._led = BoomBoth()  # ① 장애 — 쓰다 예외가 나고 해제하다 또 난다
        led.show(state_of(DeviceStatus.DISCONNECTED))
        # ② 한동안 **이어서** 멀쩡하다 (watchdog 이 도는 모양)
        for _ in range(int(DEFAULT_SETTLE_S) + 2):
            clock.tick(1)
            led.check()
            led.open()
        assert led.revived == 1, "구간이 안 닫혔다 — 이 시험이 보려는 자리가 아니다"
        caplog.clear()
        led.show(state_of(DeviceStatus.SPEAKING))  # 멀쩡한 장치로 점등
        led._led = BoomBoth()  # ③ 또 같은 장애
        led.show(state_of(DeviceStatus.DISCONNECTED))
    msgs = [r.getMessage() for r in caplog.records if r.exc_info]
    assert msgs == [
        "LED 에 red 점멸 를 쓰다 예외가 났다. 핀을 해제하고 상태 표시 없이 계속 간다",
        "LED 를 끄다 예외가 났다. 그래도 핀은 해제한다",
        "LED 를 닫다 예외가 났다",
    ], msgs


def test_일부러_닫다_예외가_난_뒤에도_다음_장애의_첫_줄이_적힌다(factory, caplog):
    """⚠️ **LogGate 를 비우는 차례에서 갈린다.**

    close() 는 핀을 해제하기 **전에** LogGate 를 비운다. 그래서 일부러 닫다가 난 예외는 비운 **뒤에**
    run=1 로 들어앉고, 그대로 두면 **다음 진짜 장애의 첫 추적이 2번째가 되어 눌린다** —
    「핀을 해제하고 계속 간다」가 거짓인데 로그는 조용한, 이 스토리가 없애려던 바로 그 모양이
    한 칸 뒤로 옮겨 갈 뿐이다.

    ⚠️ 저절로 풀리지 않는다. _report_alive() 가 줄 LogGate 들을 비우는 것은 _pin_gate.ok() 가
    참일 때뿐인데, close() 가 _pin_gate 를 0 으로 돌려놔서 ok() 는 **열린 구간이 없다**며
    늘 거짓이다.
    """
    led = StatusLed(pin_factory=factory)
    led.open()
    led._led.close()  # 진짜 핀은 제대로 해제하고
    led._led = BoomBoth()
    with caplog.at_level(logging.ERROR):
        led.close()  # ① 일부러 닫는다 — 끄다·닫다 예외가 난다
        caplog.clear()
        led.open()  # ② 핀이 돌아왔다
        led._led = BoomBoth()  # ③ **진짜 장애** — 쓰다 예외가 나고 해제하다 또 난다
        led.show(state_of(DeviceStatus.SPEAKING))
    msgs = [r.getMessage() for r in caplog.records if r.exc_info]
    assert msgs == [
        "LED 에 green 점등 를 쓰다 예외가 났다. 핀을 해제하고 상태 표시 없이 계속 간다",
        "LED 를 끄다 예외가 났다. 그래도 핀은 해제한다",
        "LED 를 닫다 예외가 났다",
    ], msgs


def test_다른_실패가_먼저여도_첫_열기_실패는_적힌다(factory, caplog):
    """세 줄 중 마지막 자리다 — 쓰기·점멸과 **같은 모양**이고 차례만 거꾸로다.

    쓰다가 난 예외가 먼저 핀 구간을 열어 두면, 그 뒤 **처음** 못 연 것이 2번째로 세어져
    눌린다. 그러면 「핀을 아예 못 잡는다」가 로그에서 사라진다.
    """
    led = StatusLed(pin_factory=factory)
    led.open()
    led._led = BoomBoth()
    with caplog.at_level(logging.ERROR):
        led.show(state_of(DeviceStatus.SPEAKING))  # 쓰다 예외가 난다 — 구간이 열린다
    assert led.write_failed == 1 and led.is_open is False

    led._pin_factory = BrokenFactory()
    caplog.clear()
    with caplog.at_level(logging.ERROR):
        assert led.open() is False  # **처음** 못 열었다
    cant = [r.getMessage() for r in caplog.records if "못 열었다" in r.getMessage()]
    assert len(cant) == 1, f"첫 열기 실패가 {len(cant)}줄이다 — 쓰기 실패가 먹었다"
    led.close()


def test_다른_실패가_먼저여도_첫_쓰기_실패는_적힌다(factory, caplog):
    """점멸 죽음과 **같은 모양**이다.

    먼저 난 열기 실패가 핀 구간을 열어 두면, 그 뒤 **처음** 쓰다가 난 예외가 2번째로 세어져
    눌린다. 그러면 남는 것은 applied 가 안 느는 것뿐인데 그건 눈에 안 띈다 (CLAUDE.md 9절).
    """

    class BoomColors(LedColors):
        def rgb(self, color, brightness=1.0):
            raise AttributeError("LedColors 에 그 칸이 없다")

    led = StatusLed(pin_factory=BrokenFactory(), colors=BoomColors())
    assert led.open() is False  # 열기 실패가 먼저 구간을 연다
    led._pin_factory = factory

    caplog.clear()
    with caplog.at_level(logging.ERROR):
        led.open()  # 핀이 돌아왔다 → _repick 이 쓰다 **처음** 예외를 낸다
    wrote = [r.getMessage() for r in caplog.records if "쓰다 예외가 났다" in r.getMessage()]
    assert len(wrote) == 1, f"첫 쓰기 실패가 {len(wrote)}줄이다 — 열기 실패가 먹었다"
    assert led.write_failed == 1
    led.close()


def test_다른_실패가_먼저여도_첫_점멸_죽음은_적힌다(factory, caplog):
    """⚠️ **가장 나쁜 칸이 통째로 조용해지던 자리다.**

    핀 LogGate 하나로 열기 실패·쓰기 실패·점멸 죽음을 다 누르면, 먼저 난 열기 실패가 「점멸이
    멈춰 있다」의 **첫 번째를 먹는다.** 부르는 쪽에 watchdog 이 없으면 구간이 안 닫혀서
    그 침묵이 영영 간다 — 연결 끊김 빨강 점멸이 죽었는데 로그가 없는 모양이다.
    """
    led = StatusLed(pin_factory=BrokenFactory())
    assert led.open() is False  # 열기 실패가 먼저 구간을 연다
    led._pin_factory = factory
    assert led.open() is True
    led.show(state_of(DeviceStatus.DISCONNECTED))

    caplog.clear()
    with caplog.at_level(logging.ERROR):
        led._led._blink_thread = None  # **첫 번째** 점멸 죽음
        assert led.check() is False
    died = [r.getMessage() for r in caplog.records if "점멸이 멈춰 있다" in r.getMessage()]
    assert len(died) == 1, f"첫 점멸 죽음이 {len(died)}줄이다 — 다른 실패가 먹었다"
    assert "1번째" in died[0], died[0]
    assert led.blink_died == 1
    led.close()


def test_오타_난_역할로도_객체는_만들어진다(factory, caplog):
    """⚠️ 설정의 role 이 오타면 그것 자체가 설정 오류다.

    설정 오류를 빨강 점등으로 **보여 주려면** StatusLed 객체가 있어야 한다. 생성자가 죽으면
    show_local(CONFIG_ERROR) 를 부를 대상이 없다 — 알리려고 만든 표시가 정작 그 경우에만
    못 켜진다.
    """
    with caplog.at_level(logging.ERROR):
        led = StatusLed(role="superuser", pin_factory=factory)
    assert led.role is Role.PARTICIPANT, "모르는 역할인데 객체가 안 만들어졌거나 엉뚱하다"
    assert led.bad_role == "superuser", "오타를 조용히 삼켰다"
    assert any("아는 값이 아니라" in r.getMessage() for r in caplog.records)

    led.open()
    led.show_local(Local.CONFIG_ERROR)
    assert led.pattern == Pattern(Color.RED, blink=False), "설정 오류를 못 보여 준다"
    led.close()


def test_두_번째_장애도_처음처럼_적힌다(factory, clock, caplog):
    """⚠️ **이것이 이 스토리의 목적이다** (S15P31E111-143).

    앞 판은 blink_died·revived 가 리셋 없이 올라가고 1·10·100번째에만 적어서, 한 번 복구된
    뒤의 **두 번째 장애는 실패 로그도 복구 로그도 없었다** (MR !54 리뷰, 김상해님).
    세는 칸(누계)과 누르는 수(이번 구간에서 몇 번째냐)를 한 칸으로 쓴 탓이다.
    """
    led = StatusLed(pin_factory=factory, now=clock)
    led.open()
    led.show(state_of(DeviceStatus.DISCONNECTED))  # 빨강 점멸 — check() 가 스레드를 보는 패턴

    with caplog.at_level(logging.INFO):
        led._led._blink_thread = None  # 점멸 스레드가 죽었다
        assert led.check() is False

        assert led.open() is True  # 다시 잡았다
        clock.tick(DEFAULT_SETTLE_S)  # 한동안 멀쩡하다 — 여기서 구간이 닫힌다
        assert led.check() is True

        led._led._blink_thread = None  # 또 죽었다
        assert led.check() is False

    died = [r.getMessage() for r in caplog.records if "점멸이 멈춰 있다" in r.getMessage()]
    revived = [r.getMessage() for r in caplog.records if "다시 열었다" in r.getMessage()]
    assert len(died) == 2, f"두 번 죽었는데 {len(died)}번 적혔다"
    assert "2번째" in died[1], f"두 번째 장애를 1번째로 적었다: {died[1]}"
    assert len(revived) == 1, f"한 번 복구했는데 {len(revived)}번 적혔다"
    assert (led.blink_died, led.revived) == (2, 1)
    led.close()


def test_장애와_복구가_번갈아_나도_되살아났다는_줄이_안_쌓인다(factory, caplog):
    """⚠️ check() 가 점멸 죽음에 장애를 세우면 **다음 open() 은 성공한다.**

    RGBLED() 생성은 되고 blink() 도 스레드를 띄우고 바로 돌아오기 때문이다. 그 스레드가
    또 죽으면 같은 일이 반복된다 — 1초 watchdog 이면 하루 86,400줄이고 **게다가 거짓말이다.**
    _apply 에서 눌러 둔 것이 check() 를 통해 되살아나는 자리다.
    """
    led = StatusLed(pin_factory=factory)
    with caplog.at_level(logging.INFO):
        for _ in range(5):
            led._pin_gate.fail()  # check() 가 점멸 죽음을 본 셈
            led._report_alive()  # open() 이 되살아났다고 적는 자리
    lines = [r for r in caplog.records if "다시 열었다" in r.getMessage()]
    assert lines == [], f"번갈이인데 {len(lines)}번 적혔다"
    assert led.revived == 0, "번갈이를 복구로 셌다"
    assert led._pin_gate.total == 5, "눌렀다고 세는 것까지 멈추면 안 된다"


def test_설정_오류_중에_온_모르는_상태도_센다(factory, caplog):
    """⚠️ 표에서 세면 설정 오류일 때 **표까지 가기 전에 돌아가** 0 으로 남는다.

    설정 오류는 흔한 운용 상태다(infra/device-config.md 4번). 계약에 상태가 늘어도
    그동안은 아무도 모르게 된다 — 못 세는 쪽으로 조용히 틀린다.
    """
    sixth = DeviceState(status="sixth", has_requests=False, moderator=None)  # type: ignore[arg-type]
    with StatusLed(pin_factory=factory) as led:
        led.show_local(Local.CONFIG_ERROR)
        with caplog.at_level(logging.ERROR):
            led.show(sixth)
        assert led.unknown_status == 1, "설정 오류 중이라 세지 않았다"
        assert led.pattern == Pattern(Color.RED, blink=False)  # 설정 오류가 이긴다


def test_모르는_상태는_도착할_때만_센다(factory):
    """다시 그릴 때마다 또 세면 그 수는 도착 횟수도 전이 횟수도 아니게 된다."""
    sixth = DeviceState(status="sixth", has_requests=False, moderator=None)  # type: ignore[arg-type]
    with StatusLed(pin_factory=factory) as led:
        led.show(sixth)
        assert led.unknown_status == 1
        for lo in (Local.SETUP, Local.NORMAL, Local.SETUP):
            led.show_local(lo)
        assert led.unknown_status == 1, "다시 그릴 때마다 또 셌다"


def test_점멸_주기가_0_이면_바닥으로_올린다(caplog):
    """⚠️ 0 이면 gpiozero 의 wait(0) 이 바로 돌아와 핀을 쉬지 않고 쓴다 — 코어 하나를 문다.

    D-57 이 정해지면 설정에서 들어올 값이라 오타 하나가 그대로 단말에 간다.
    """
    with caplog.at_level(logging.ERROR):
        t = LedTiming(blink_on_s=0.0, blink_off_s=-1.0)
    assert t.blink_on_s == MIN_BLINK_S
    assert t.blink_off_s == MIN_BLINK_S
    assert len([r for r in caplog.records if "점멸 주기" in r.getMessage()]) == 2


def test_점멸_주기가_nan_이면_기본값으로_돌린다(caplog):
    """⚠️ **NaN 은 바닥 검사를 그냥 지나간다.** NaN 과의 크기 비교가 전부 거짓이라서다.

    설정 파일로 들어올 수 있는 값이다 — json.loads 가 NaN 을 받아 준다. 그대로 두면
    점멸 스레드가 쉬지 않고 돌아 코어 하나를 문다 (MR !54 리뷰, 김상해님).

    바닥도 천장도 못 쓴다. 어느 쪽으로 자를지 NaN 이 말해 주지 않아서 기본값으로 돌린다.
    """
    nan = float("nan")
    assert not (nan < MIN_BLINK_S) and not (nan > MAX_BLINK_S), "이 시험의 전제가 깨졌다"
    with caplog.at_level(logging.ERROR):
        t = LedTiming(blink_on_s=nan, blink_off_s=nan)
    assert (t.blink_on_s, t.blink_off_s) == (0.4, 0.4)
    assert len([r for r in caplog.records if "NaN·무한대" in r.getMessage()]) == 2


def test_점멸_주기가_무한대면_기본값으로_돌린다(caplog):
    """무한대는 예외가 난다 — Event.wait(inf) 가 OverflowError 다. 점멸 스레드가 그 자리에서
    죽고 켜져 있던 색이 굳는다. 바닥 검사는 inf 를 안 걸러 낸다 (inf < 0.05 는 거짓)."""
    with caplog.at_level(logging.ERROR):
        t = LedTiming(blink_on_s=float("inf"), blink_off_s=float("-inf"))
    assert (t.blink_on_s, t.blink_off_s) == (0.4, 0.4)
    assert len([r for r in caplog.records if "NaN·무한대" in r.getMessage()]) == 2


def test_점멸_주기가_너무_길면_천장으로_내린다(caplog):
    """0.4 를 40 으로 잘못 적는 쪽은 예외가 나지 않는다. 대신 **점멸이 점등으로 보인다.**"""
    with caplog.at_level(logging.ERROR):
        t = LedTiming(blink_on_s=40.0, blink_off_s=1e300)
    assert t.blink_on_s == MAX_BLINK_S
    assert t.blink_off_s == MAX_BLINK_S
    assert len([r for r in caplog.records if "점등으로 보인다" in r.getMessage()]) == 2


def test_천장_위아래가_서로_다른_값이다():
    """바닥·천장·기본값이 셋 다 다른 값이어야 위 시험들이 서로를 못 덮는다."""
    assert MIN_BLINK_S < 0.4 < MAX_BLINK_S


def test_밝기가_쓸_수_없는_값이면_기본값으로_돌린다(caplog):
    """⚠️ **글자 밝기는 점등을 거는 순간 예외가 난다.** 설정 파일에서 따옴표가 붙어 오는 모양이다.

    NaN 은 예외가 나지 않는 대신 모든 칸을 0 으로 내보낸다 — max(0.0, nan) 이 0.0 이라서다.
    `nan <= 0` 도 거짓이라 아래 0 검사에 안 걸린다. 둘 다 쓸 수 없는 값이라 되돌린다.
    """
    nan = float("nan")
    assert not (nan <= 0), "이 시험의 전제가 깨졌다"
    with pytest.raises(TypeError):
        LedColors().rgb(Color.RED, "0.5")  # 되돌리지 않으면 여기서 예외가 난다
    for bad in (nan, float("inf"), "0.5", None):
        with caplog.at_level(logging.ERROR):
            caplog.clear()
            t = LedTiming(brightness=bad)
        assert t.brightness == 1.0, f"{bad!r} 를 안 되돌렸다"
        assert any("숫자가 아니거나" in r.getMessage() for r in caplog.records), bad


def test_밝기가_글자여도_led_가_계속_돈다(factory, caplog):
    """되돌리는 것이 왜 필요한가. 그냥 두면 **LED 가 영영 깜깜하고 로그도 안 남는다.**"""
    with caplog.at_level(logging.ERROR):
        led = StatusLed(pin_factory=factory, timing=LedTiming(brightness="0.5"))
        assert led.open() is True
        led.show(state_of(DeviceStatus.DISCONNECTED))
    assert led.is_open, "쓰다 예외가 나 핀을 해제했다"
    assert led.write_failed == 0
    assert wait_pins(factory, led.pins, LedColors().red) == LedColors().red
    led.close()


def test_밝기가_1_을_넘으면_천장으로_내린다(caplog):
    """⚠️ 1 을 넘기면 색이 밝아지는 게 아니라 **비율이 틀어진다.**

    rgb() 가 칸마다 따로 1.0 에서 깎기 때문이다 — 이미 1.0 인 칸은 더 못 오르고 작은 칸만
    오른다. 핀 값은 안 넘쳐서 아무 데서도 예외가 안 난다. 조용히 다른 색이 된다.

    ⚠️ **색값을 여기서 집어 준다.** 기본값이 바뀌어도(2026-11-05 에 주황에서 노랑으로) 이
    시험이 같은 것을 보게 한다. 기본값 자체는 test_기본값이_실물에_꽂힌_번호다 가 따로 못 박는다.
    """
    assert LedColors(yellow=(1.0, 0.35, 0.0)).rgb(Color.YELLOW, 3.0) == (1.0, 1.0, 0.0), (
        "가운데 칸만 올라 색이 바뀌어야 한다"
    )
    # 가운데가 작은 색일수록 덜 눈에 띄지만 비율은 똑같이 틀어진다 — 가운데만 세 배가 된다
    assert LedColors(yellow=(1.0, 0.02, 0.0)).rgb(Color.YELLOW, 3.0) == (1.0, pytest.approx(0.06), 0.0)
    with caplog.at_level(logging.ERROR):
        t = LedTiming(brightness=3.0)
    assert t.brightness == 1.0
    assert any("색 비율이 틀어진다" in r.getMessage() for r in caplog.records)


def test_밝기가_0_과_1_사이면_안_건드린다():
    """위 둘이 「아무 값이나 덮어쓴다」를 지키는 게 아닌지 보려면 이것이 같이 있어야 한다."""
    assert LedTiming(brightness=0.25).brightness == 0.25
    assert LedTiming(brightness=1.0).brightness == 1.0


def test_멀쩡한_주기는_안_건드린다():
    """위 시험이 「아무 값이나 덮어쓴다」를 지키는 게 아닌지 보려면 이것이 같이 있어야 한다."""
    t = LedTiming(blink_on_s=0.4, blink_off_s=0.2)
    assert (t.blink_on_s, t.blink_off_s) == (0.4, 0.2)


def test_밝기가_0_이면_적지만_고치지는_않는다(caplog):
    """밝기 0 도 「꺼 두고 싶다」일 수 있어 내가 정할 자리가 아니다. 대신 조용히 두지 않는다."""
    with caplog.at_level(logging.WARNING):
        t = LedTiming(brightness=0.0)
    assert t.brightness == 0.0
    assert any("밝기가" in r.getMessage() for r in caplog.records)


def test_핀을_해제할_때_끄고_나서_닫는다(factory):
    """⚠️ **핀 값으로는 확인이 안 된다.** mock 핀은 닫히면서 0 을 쓰는데(pins/mock.py 269행)
    그건 핀 공장에 기댄 것이고 실물 lgpio 가 같은지는 확인하지 않았다. 부른 차례를 본다.

    끄는 것이 필요한 이유: rgb() 에서 예외가 나면 핀에 **아무것도 안 쓰고** 해제하는 길로 간다 —
    앞 색이 켜진 채다. close() 는 점멸만 멈추고 값을 0 으로 쓰지 않는다
    (output_devices.py 882행). 그대로 두면 백엔드는 깜깜하다고 믿는데 LED 는 앞 색이다.
    """

    class Recorder:
        def __init__(self, boom_off=False):
            object.__setattr__(self, "calls", [])
            object.__setattr__(self, "boom_off", boom_off)

        def __setattr__(self, name, value):
            self.calls.append(f"set {name}")

        def off(self):
            self.calls.append("off")
            if self.boom_off:
                raise OSError("못 끈다")

        def close(self):
            self.calls.append("close")

    for boom_off, why in ((False, "멀쩡할 때"), (True, "끄다 터질 때")):
        led = StatusLed(pin_factory=factory)
        led.open()
        led._led.close()  # 진짜 핀은 제대로 해제하고
        rec = Recorder(boom_off)
        led._led = rec
        led.close()
        # ⚠️ 끄다 예외가 나도 **닫는 것은 한다.** 못 끈 것보다 핀을 안 해제하는 쪽이 나쁘다 —
        #    남으면 다음 기동이 점유 오류로 죽는다.
        assert rec.calls == ["off", "close"], f"{why}: {rec.calls}"


def test_닫고_다시_열_수_있다(factory):
    led = StatusLed(pin_factory=factory)
    assert led.open() is True
    led.close()
    assert led.open() is True, "닫은 핀을 다시 못 잡았다 — 점유가 남았다"
    led.close()


def test_close_를_두_번_불러도_된다(factory):
    led = StatusLed(pin_factory=factory)
    led.open()
    led.close()
    led.close()
    assert not led.is_open


def test_열지_않고_닫아도_된다():
    """한 번도 안 연 것을 닫아도 예외가 나지 않고, 닫힌 것으로 남는다.

    ⚠️ 앞 판은 close() 를 부르기만 하고 아무것도 안 봤다 — 예외만 안 나면 통과했다.
    「예외가 안 났다」만 보는 시험은 아무것도 안 지킨다.
    """
    led = StatusLed(pin_factory=BrokenFactory())
    led.close()
    assert not led.is_open
    led.close()  # 두 번 불러도 된다
    assert not led.is_open


def test_show_local_에_모르는_값이_와도_예외가_안_난다(factory, caplog):
    """⚠️ __init__ 은 오타 난 값을 받아 넘기는데 여기만 안 그러면 안 된다.

    부르는 쪽의 오타 하나가 이벤트 루프를 멈춰 오디오와 MQTT 까지 죽이는 길이 된다.
    """
    with StatusLed(pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.DISCONNECTED))
        led.show_local(Local.SETUP)
        before = led.pattern
        with caplog.at_level(logging.ERROR):
            led.show_local("setup_scren")  # 오타. 예외가 안 난다
        assert led.local is Local.SETUP, "모르는 값으로 덮어썼다"
        assert led.pattern == before
        assert led.bad_local == 1
        assert any("모르는 값이 왔다" in r.getMessage() for r in caplog.records)


def test_아는_값만_오면_bad_local_이_0_이다(factory):
    with StatusLed(pin_factory=factory) as led:
        for lo in Local:
            led.show_local(lo)
        assert led.bad_local == 0


def test_진행자에게_요청_중이_오면_세고_그린다(factory, caplog):
    """표에 없는 줄이다. 그려 주되 조용히 넘기지 않는다."""
    with caplog.at_level(logging.WARNING):
        with StatusLed(role=Role.MODERATOR, pin_factory=factory) as led:
            led.show(state_of(DeviceStatus.REQUESTING))
            assert led.pattern == Pattern(Color.YELLOW, blink=True)
            assert led.off_table == 1
    assert any("표에 없는 줄" in r.message for r in caplog.records)


def test_표에_없던_줄을_안_받으면_0_이다(factory):
    """위 시험의 1 이 진짜인지 보려면 "안 왔을 때 0" 이 같이 있어야 한다."""
    with StatusLed(role=Role.MODERATOR, pin_factory=factory) as led:
        for s in (DeviceStatus.IDLE, DeviceStatus.SPEAKING, DeviceStatus.DISCONNECTED):
            led.show(state_of(s))
        assert led.off_table == 0


def test_참여자에게_요청_중은_표에_있는_줄이다(factory):
    with StatusLed(role=Role.PARTICIPANT, pin_factory=factory) as led:
        led.show(state_of(DeviceStatus.REQUESTING))
        assert led.off_table == 0


def test_import_에_gpiozero_가_안_딸려_온다():
    """핀 라이브러리는 open() 안에서만 import 한다. 그래야 gpiozero 가 없는 데서도 백엔드가 뜬다.

    test_audio_out.py 가 sounddevice 를 두고 하는 것과 같은 확인이다.
    """
    snippet = "import sys; import device.gpio_led; print('gpiozero' in sys.modules)"
    r = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path.insert(0, '.'); {snippet}"],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False", f"gpiozero 가 import 됐다: {r.stdout!r}"
