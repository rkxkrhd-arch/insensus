# 진짜 B 에 단 상태 LED (S15P31E111-174). 핀은 gpiozero MockFactory + MockPWMPin 으로 돈다 - 기기가 없어도 된다.
#
# 표 자체(상태 → 색·점멸)는 test_led_pattern.py, 핀에 거는 일은 test_gpio_led.py 가 본다.
# 여기는 **잇는 줄**만 본다 - A 가 보낸 DeviceState 가 LED 까지 가나, 설정 오류가 빨강 점등이 되나,
# 1초 확인이 루프에서 돌고 끝낼 때 멈추나.

import asyncio
import functools
import logging
import time

import pytest
from gpiozero.pins.mock import MockFactory, MockPWMPin

from contract.events import DeviceState, DeviceStatus
from device import device_b
from device.device_b import DeviceB
from device.gpio_led import LedColors, StatusLed
from device.led_pattern import OFF, Color, Pattern


class IdleSource:
    """마이크. 이 파일의 시험은 마이크를 안 연다 (MicOpen 을 안 보낸다)."""

    fell_back_to_default = False
    device_name = "mock card"

    def start(self, on_block):
        raise AssertionError("이 시험은 마이크를 안 연다")

    def stop(self):
        pass


@pytest.fixture
def factory():
    f = MockFactory(pin_class=MockPWMPin)
    yield f
    f.close()


def state_of(status, has_requests=False):
    return DeviceState(status=status, has_requests=has_requests, moderator=None)


def make_b(factory, **kwargs):
    """StatusLed 를 mock 핀으로 만드는 함수를 넘긴다. main.py 가 넘기는 StatusLed 와 같은 모양이다."""
    return DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=factory), **kwargs)


def blink_alive(led):
    thread = getattr(led._led, "_blink_thread", None)
    return thread is not None and thread.is_alive()


# ---- A 가 보낸 상태가 LED 까지 간다 ----

# (상태, 대기열에 요청이 있나) → 참여자 · 진행자 패턴. 완료 조건의 다섯 줄이다
PARTICIPANT = [
    (DeviceStatus.REQUESTING, False, Pattern(Color.YELLOW, blink=True)),
    (DeviceStatus.SPEAKING, False, Pattern(Color.GREEN, blink=False)),
    (DeviceStatus.IDLE, False, OFF),  # 반납 · 회수
    (DeviceStatus.DISCONNECTED, False, Pattern(Color.RED, blink=True)),
    (DeviceStatus.SESSION_WAIT, False, OFF),
]
MODERATOR = [
    (DeviceStatus.IDLE, True, Pattern(Color.BLUE, blink=False)),  # 대기열에 요청이 들어왔다
    (DeviceStatus.IDLE, False, OFF),
    (DeviceStatus.SPEAKING, True, Pattern(Color.GREEN, blink=False)),
    (DeviceStatus.DISCONNECTED, True, Pattern(Color.RED, blink=True)),
]


@pytest.mark.parametrize("role, rows", [("participant", PARTICIPANT), ("moderator", MODERATOR)])
def test_device_state_reaches_the_led(factory, role, rows):
    b = make_b(factory, role=role)
    b.start(lambda event: None)
    try:
        led = b._led
        assert led.is_open, "mock 핀인데 안 열렸다 - 아래 패턴을 믿으면 안 된다"
        for status, has_requests, want in rows:
            b.handle(state_of(status, has_requests))
            assert led.pattern == want, f"{role} {status.value} 대기열={has_requests}"
    finally:
        b.close()


def test_requesting_writes_yellow_to_the_pins(factory):
    """패턴 이름만 보지 않고 **핀에 쓰인 값**을 본다. 노랑 (1.0, 0.35, 0.0) 이 나가야 한다."""
    b = DeviceB(IdleSource(), led=functools.partial(
        StatusLed, pin_factory=factory, timing=device_b_timing_slow()))
    b.start(lambda event: None)
    try:
        b.handle(state_of(DeviceStatus.REQUESTING))
        pins = b._led.pins
        end = time.monotonic() + 2.0
        while True:
            got = tuple(round(factory.pin(n).state, 4) for n in (pins.red, pins.green, pins.blue))
            if got == LedColors().yellow or time.monotonic() > end:
                break
            time.sleep(0.005)
        assert got == (1.0, 0.35, 0.0)
    finally:
        b.close()


def device_b_timing_slow():
    from device.gpio_led import LedTiming

    # 켠 값을 읽기 전에 꺼진 값으로 바뀌지 않게 길게 잡는다 (test_gpio_led.py 의 같은 시험)
    return LedTiming(blink_on_s=5.0, blink_off_s=5.0)


def test_role_none_is_a_participant_and_not_a_config_error(factory, caplog):
    """role 을 안 준 회차(시험)는 참여자다. StatusLed 에 None 을 넘겨 「설정의 role 이 틀렸다」가 적히면 안 된다."""
    with caplog.at_level(logging.ERROR, logger="device.gpio_led"):
        b = make_b(factory)
        b.start(lambda event: None)
    try:
        assert b._led.bad_role == ""
        assert not [r for r in caplog.records if "role" in r.getMessage()]
    finally:
        b.close()


# ---- 설정 오류는 빨강 **점등**이다 ----


def test_a_config_error_lights_red_steady_and_stays_over_device_state(factory):
    b = make_b(factory, role="participant", config_error=True)
    b.start(lambda event: None)
    try:
        led = b._led
        steady_red = Pattern(Color.RED, blink=False)
        assert led.pattern == steady_red
        # 설정 오류는 급하지 않은 줄만 덮는다 (led_pattern.py 「설정 화면 × 상태 조합표」).
        # 말하는 중(마이크가 열렸다)과 끊긴 중(D-18)은 그대로 보이고, 끝나면 빨강 점등으로 돌아온다
        want = {
            DeviceStatus.SESSION_WAIT: steady_red,
            DeviceStatus.IDLE: steady_red,
            DeviceStatus.REQUESTING: steady_red,
            DeviceStatus.SPEAKING: Pattern(Color.GREEN, blink=False),
            DeviceStatus.DISCONNECTED: Pattern(Color.RED, blink=True),
        }
        assert set(want) == set(DeviceStatus), "상태가 늘었다 - 이 표도 늘린다"
        for status in [DeviceStatus.IDLE, DeviceStatus.SPEAKING, DeviceStatus.IDLE,
                       DeviceStatus.DISCONNECTED, DeviceStatus.REQUESTING, DeviceStatus.SESSION_WAIT]:
            b.handle(state_of(status))
            assert led.pattern == want[status], status.value
        assert not blink_alive(led), "빨강 점등이어야 하는데 점멸이 돈다"
    finally:
        b.close()


def test_without_a_config_error_nothing_is_lit_at_start(factory):
    b = make_b(factory, role="participant")
    b.start(lambda event: None)
    try:
        assert b._led.pattern == OFF
    finally:
        b.close()


# ---- 핀 공장이 없으면 LED 만 빠진다 ----


def test_without_a_pin_factory_only_the_led_is_missing(caplog):
    class BoomFactory(MockFactory):
        def pin(self, *args, **kwargs):
            raise RuntimeError("핀 공장이 핀을 못 준다")

    f = BoomFactory(pin_class=MockPWMPin)
    sent = []
    try:
        b = DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=f))
        with caplog.at_level(logging.ERROR, logger="device.gpio_led"):
            b.start(sent.append)
        assert not b._led.is_open
        assert [r for r in caplog.records if "LED 핀을 못 열었다" in r.getMessage()], "빠진 것이 로그에 안 남았다"
        b.handle(state_of(DeviceStatus.REQUESTING))  # 예외가 나지 않는다
        assert b._led.pattern == Pattern(Color.YELLOW, blink=True), "핀이 없어도 패턴은 기억한다 (열리면 건다)"
        b.close()
    finally:
        f.close()


def test_without_the_led_flag_nothing_is_made():
    b = DeviceB(IdleSource())
    b.start(lambda event: None)
    b.handle(state_of(DeviceStatus.REQUESTING))
    assert b._led is None
    b.close()


def test_an_led_that_raises_does_not_reach_the_loop(caplog):
    """show() 가 예외를 일으켜도 handle() 이 올려 보내지 않는다 - 올리면 루프가 끝나고 MQTT·마이크가 같이 죽는다."""

    class BadLed:
        def __init__(self, role):
            self.closed = False

        def open(self):
            return True

        def show(self, state):
            raise RuntimeError("show 가 터졌다")

        def close(self):
            raise RuntimeError("close 도 터졌다")

    b = DeviceB(IdleSource(), led=BadLed)
    b.start(lambda event: None)
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(state_of(DeviceStatus.REQUESTING))
        b.handle(state_of(DeviceStatus.SPEAKING))
        b.close()  # close 에서 터져도 나머지는 닫힌다
    assert b._thread is None
    messages = [r.getMessage() for r in caplog.records]
    assert [m for m in messages if "상태 LED 를 다루다" in m]
    assert [m for m in messages if "상태 LED 핀을 해제하다" in m]


def test_start_twice_makes_one_led():
    """버튼과 같은 규칙 (test_device_b.py test_start_twice_opens_the_pins_once).

    막기를 빼면 둘째 LED 는 핀을 못 잡고(GPIOPinInUse), close() 는 둘째만 닫아 첫째가 핀을 해제하지 않은 채 남는다.
    """
    factory = MockFactory(pin_class=MockPWMPin)
    made = []

    def led(**kw):
        made.append(StatusLed(pin_factory=factory, **kw))
        return made[-1]

    b = DeviceB(IdleSource(), led=led)
    b.start(lambda event: None)
    b.start(lambda event: None)
    b.close()
    try:
        assert len(made) == 1
        assert not made[0].is_open, "닫은 뒤에도 핀을 해제하지 않은 LED 가 남았다"
    finally:
        factory.close()


def test_an_led_that_cannot_be_made_does_not_stop_the_start(caplog):
    """StatusLed 를 만들다 예외가 발생해도 start() 는 끝까지 간다.

    안 막으면 node.run 의 link.start 에서 예외가 올라가 백엔드가 안 뜬다.
    """

    def broken(**kw):
        raise RuntimeError("StatusLed 를 못 만들었다")

    b = DeviceB(IdleSource(), led=broken)
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.start(lambda event: None)
    try:
        assert b._thread is not None, "start() 가 LED 에서 멈췄다"
        b.handle(state_of(DeviceStatus.REQUESTING))  # LED 가 없어도 상태는 받는다
        assert [r for r in caplog.records if "상태 LED 를 붙이다" in r.getMessage()]
    finally:
        b.close()


# ---- 1초 확인 (루프에서 돈다) ----


class DeadPin(MockPWMPin):
    """armed 이면 핀에 쓰는 순간 예외를 일으킨다. 점멸 스레드가 거기서 조용히 죽는다."""

    armed = False

    def _set_state(self, value):
        if DeadPin.armed:
            raise OSError("핀이 사라졌다")
        super()._set_state(value)


@pytest.fixture
def dead_factory(monkeypatch):
    monkeypatch.setattr(device_b, "LED_CHECK_S", 0.05)
    DeadPin.armed = False
    f = MockFactory(pin_class=DeadPin)
    yield f
    DeadPin.armed = False
    f.close()


async def wait_for(check, timeout=3.0):
    end = time.monotonic() + timeout
    while not check():
        if time.monotonic() > end:
            return False
        await asyncio.sleep(0.01)
    return True


# 점멸 스레드가 죽는 것이 이 시험의 전제다. gpiozero 가 그 예외를 threading.excepthook 으로 내보낸다
@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_the_check_finds_a_dead_blink_and_reopens(dead_factory):
    """빨강 점멸 중에 핀이 죽는다. 상태는 더 안 온다 (끊겨서). 1초 확인만이 그것을 본다."""

    async def run():
        b = DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=dead_factory))
        b.start(lambda event: None)
        try:
            led = b._led
            b.handle(state_of(DeviceStatus.DISCONNECTED))
            assert await wait_for(lambda: blink_alive(led))

            DeadPin.armed = True  # 여기서 핀이 죽는다
            assert await wait_for(lambda: led.blink_died >= 1), "점멸이 죽었는데 확인이 못 봤다"

            DeadPin.armed = False  # 핀이 돌아왔다
            assert await wait_for(lambda: led.is_open and blink_alive(led)), "다시 열지 않았다"
            assert led.pattern == Pattern(Color.RED, blink=True), "되살아난 LED 가 지금 상태를 안 보여 준다"
        finally:
            b.close()

    asyncio.run(run())


def test_control_a_healthy_led_is_not_reported_dead(dead_factory):
    """대조군. 핀을 안 죽이면 확인이 여러 번 돌아도 「죽었다」가 0 이고 핀을 다시 쓰지도 않는다."""

    async def run():
        b = DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=dead_factory))
        b.start(lambda event: None)
        try:
            led = b._led
            b.handle(state_of(DeviceStatus.DISCONNECTED))
            applied = led.applied
            checks = []
            real_check = led.check
            led.check = lambda: checks.append(1) or real_check()
            assert await wait_for(lambda: len(checks) >= 5), "확인이 안 돈다 - 그러면 아래 0 은 못 믿는다"
            assert (led.blink_died, led.applied) == (0, applied)
            assert blink_alive(led)
        finally:
            b.close()

    asyncio.run(run())


def test_an_exception_in_the_check_does_not_stop_later_checks(dead_factory, caplog):
    async def run():
        b = DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=dead_factory))
        b.start(lambda event: None)
        try:
            calls = []

            def check():
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError("check 가 터졌다")
                return True

            b._led.check = check
            assert await wait_for(lambda: len(calls) >= 3), "한 번 터진 뒤로 확인이 끊겼다"
        finally:
            b.close()

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        asyncio.run(run())
    assert [r for r in caplog.records if "상태 LED 를 다루다" in r.getMessage()]


def test_close_stops_the_check_before_releasing_the_pins(dead_factory):
    """닫은 뒤에 확인이 돌면 check() 가 거짓 → open() 으로 **닫은 LED 가 다시 켜진다** (gpio_led.py close())."""

    async def run():
        b = DeviceB(IdleSource(), led=functools.partial(StatusLed, pin_factory=dead_factory))
        b.start(lambda event: None)
        led = b._led
        b.handle(state_of(DeviceStatus.REQUESTING))
        assert await wait_for(lambda: blink_alive(led))

        timer = b._led_timer
        started_at = time.monotonic()
        b.close()
        took_s = time.monotonic() - started_at

        await asyncio.sleep(device_b.LED_CHECK_S * 5)  # 확인이 살아 있으면 이 사이에 다시 연다
        assert not led.is_open, "닫은 LED 가 다시 열렸다"
        # ⚠️ _check_led 가 _led 가 비면 돌아오므로 위 줄은 취소를 안 해도 선다. 취소는 이것으로 따로 본다
        assert timer is not None and timer.cancelled(), "다음 확인 알람이 안 취소됐다"
        assert took_s < 5.0, f"점멸 중에 끝내는 데 {took_s:.2f}초 걸렸다"

    asyncio.run(run())


# ---- 버튼(-205)과 같이 붙었을 때 ----


def test_one_device_state_reaches_both_the_buttons_and_the_led(factory):
    """DeviceState 를 받는 case 가 둘로 갈리면 match 가 앞의 것만 돌린다 (-205 와 합칠 때 실제로 그렇게 됐다)."""

    class Buttons:
        def __init__(self, on_press):
            self.changed = 0

        def open(self):
            return True

        def state_changed(self):
            self.changed += 1

        def close(self):
            pass

    made = []

    def buttons(on_press, **dial):  # 다이얼 콜백(on_rotate · on_select, -206)은 이 시험이 보는 것이 아니다
        made.append(Buttons(on_press))
        return made[-1]

    b = DeviceB(IdleSource(), buttons=buttons, led=functools.partial(StatusLed, pin_factory=factory))
    b.start(lambda event: None)
    try:
        b.handle(state_of(DeviceStatus.REQUESTING))
        assert made[0].changed == 1, "버튼 막기가 안 돌았다"
        assert b._led.pattern == Pattern(Color.YELLOW, blink=True), "LED 가 안 바뀌었다"
    finally:
        b.close()
