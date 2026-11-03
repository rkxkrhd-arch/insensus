# 다이얼·버튼 어댑터 테스트 (S15P31E111-116)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests -q
#
# 기기가 없어도 전부 돈다 — gpiozero 의 가짜 핀(MockFactory)으로 돌린다.
#
# 가짜 핀에 **없는** 것 하나: 접점 튐(채터링). bounce_time 을 얼마로 둘지는 실물에서만 잡힌다.
# 그래서 아래 시험이 거르는 것은 전부 _PressGate 다 — 핀 층이 아니다. 마지막 시험
# (test_가짜핀은_접점튐을_거르지_않는다)이 그 전제를 직접 확인한다. 전제가 깨지면 그 시험이
# 먼저 빨개진다.
#
# 회전 시험 열두 판은 2026-10-28 실측(「엔코더 흉내가 첫 칸을 먹던 것」)의 판을 그대로 옮긴 것이다.
# 대조군(아무것도 안 함)이 맨 앞에 있는 이유: 0 이 "안 들어왔다" 인지 "안 센다" 인지 가르려고.

import logging
import subprocess
import sys
from pathlib import Path

import pytest

from device.gpio_in import (
    GpioContractError,
    GpioInput,
    GpioPins,
    GpioTiming,
    MockDial,
    _PressGate,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def factory():
    """⚠️ 판마다 새로 만든다. close() 가 핀 상태를 지우지 않아서, 공장을 돌려 쓰면 앞 판의
    끝 상태가 다음 판의 출발 상태가 된다 (2026-10-28 에 이것 때문에 좌우가 다르게 나왔다)."""
    from gpiozero.pins.mock import MockFactory

    f = MockFactory()
    yield f
    f.close()


class Events:
    """사건을 종류별로 따로 모은다. 섞여 들어오면 바로 보인다."""

    def __init__(self) -> None:
        self.presses: list[int] = []
        self.rotations: list[int] = []
        self.selects: list[int] = []

    def callbacks(self, **kw):
        return dict(
            on_press=lambda: self.presses.append(1),
            on_rotate=self.rotations.append,
            on_select=lambda: self.selects.append(1),
            **kw,
        )


@pytest.fixture
def rig(factory):
    """다이얼·버튼이 달린 가짜 단말 하나. (Events, GpioInput, MockDial)"""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, **events.callbacks())
    assert gpio.open() is True
    yield events, gpio, dial
    gpio.close()


# --- 다이얼 회전 ----------------------------------------------------------





@pytest.mark.parametrize(
    "name, turns, expected",
    [
        ("대조군 — 아무것도 안 한다", (), 0),
        ("오른쪽 1칸", (+1,), +1),
        ("오른쪽 2칸", (+2,), +2),
        ("오른쪽 3칸", (+3,), +3),
        ("오른쪽 10칸", (+10,), +10),
        ("왼쪽 1칸", (-1,), -1),
        ("왼쪽 2칸", (-2,), -2),
        ("왼쪽 3칸", (-3,), -3),
        ("왼쪽 10칸", (-10,), -10),
        ("오른쪽 3 → 왼쪽 1", (+3, -1), +2),
        ("왼쪽 5 → 오른쪽 5", (-5, +5), 0),
        ("좌우 번갈아 10번", (+1, -1) * 10, 0),
    ],
)
def test_회전_열두판(rig, name, turns, expected):
    """방향을 바꿔도 한 칸도 안 먹는다. 「좌우 번갈아 10번」이 방향 전환 스무 번으로 제일 세다."""
    events, gpio, dial = rig

    for step in turns:
        dial.turn(step)

    assert sum(events.rotations) == expected
    assert gpio.steps == expected
    assert len(events.rotations) == sum(abs(step) for step in turns)  # 한 칸에 사건 하나
    assert set(events.rotations) <= {+1, -1}  # 모아 보내지 않는다. 한 칸이 한 사건이다


def test_회전과_누름이_서로_다른_사건이다(rig):
    events, gpio, dial = rig

    dial.turn(+2)
    dial.press(gpio.pins.dial_switch)

    assert events.rotations == [+1, +1]
    assert len(events.selects) == 1
    assert events.presses == []  # 다이얼 누름은 아케이드 버튼이 아니다 (D-97)


# --- 버튼 ------------------------------------------------------------------


def test_버튼_한번_누름이_사건_하나(rig):
    events, gpio, dial = rig

    dial.press(gpio.pins.button)

    assert len(events.presses) == 1
    assert gpio.blocked == 0  # 막은 것이 없다 — 위의 1 이 걸러진 나머지가 아니다
    assert events.rotations == []


def test_상태가_바뀐_직후_0_3초는_안_받는다(factory):
    """F-08-R8. 시계를 내가 쥐고 돌린다 — 0.3초를 실제로 기다리면 시험이 그만큼 느려진다."""
    clock = [1000.0]
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, now=lambda: clock[0], **events.callbacks())
    gpio.open()

    gpio.state_changed()
    clock[0] += 0.29
    dial.press(pins.button)  # 창 안 — 막힌다
    assert events.presses == []
    assert gpio.blocked == 1  # 안 들어온 것이 아니라 막은 것이다

    clock[0] += 0.02  # 상태 변화로부터 0.31초
    dial.press(pins.button)
    assert len(events.presses) == 1

    gpio.close()


def test_연달아_누르면_뒤엣것이_막힌다(factory):
    """사람이 두 번 누르는 것과 접점이 튀는 것은 다른 층에서 막는다. 이것은 앞쪽이다."""
    clock = [0.0]
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, now=lambda: clock[0], **events.callbacks())
    gpio.open()

    dial.press(pins.button)
    clock[0] += 0.1
    dial.press(pins.button)
    clock[0] += 0.1
    dial.press(pins.button)

    assert len(events.presses) == 1
    assert gpio.blocked == 2

    gpio.close()


def test_다이얼은_상태가_바뀌어도_안_막힌다(rig):
    """막는 창은 발언권 버튼에만 건다. 메뉴 이동은 발언권 상태와 상관이 없다."""
    events, gpio, dial = rig

    gpio.state_changed()
    dial.turn(+2)
    dial.press(gpio.pins.dial_switch)

    assert sum(events.rotations) == +2
    assert len(events.selects) == 1


def test_창_없이도_한번은_한번이다(factory):
    """settle_s=0 이면 거르는 것이 없다. 그때도 한 번 누름이 사건 하나인지 본다
    — 위 시험들의 1 이 창 덕분이 아니라는 대조군이다."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(
        pins=pins,
        pin_factory=factory,
        timing=GpioTiming(settle_s=0.0),
        **events.callbacks(),
    )
    gpio.open()

    dial.press(pins.button)

    assert len(events.presses) == 1
    assert gpio.blocked == 0
    gpio.close()


# --- 거르는 자리만 따로 (핀이 없어도 돈다) --------------------------------


def test_창은_시계만_본다():
    """⚠️ shut() 을 재려면 **창이 닫힌 자리에서** 불러야 한다. 앞서는 allow() 가 막 열어 둔
    창 위에서 불러서, shut() 을 `return None` 으로 바꿔도 이 시험이 초록이었다
    (/code-review 2026-10-28, 4회차)."""
    clock = [0.0]
    gate = _PressGate(0.3, now=lambda: clock[0])

    assert gate.allow() is True  # 창이 0.3 까지 열린다
    assert gate.allow() is False  # 같은 시각 — 막힌다
    clock[0] += 0.3
    assert gate.allow() is True  # 창이 지났다. 다시 0.6 까지 연다

    clock[0] += 0.3  # 0.6. 여기서 창이 닫혀 있다 — 이제부터 막는 것은 shut() 뿐이다
    gate.shut()
    clock[0] += 0.29
    assert gate.allow() is False  # shut() 이 없었으면 통과했을 자리다
    clock[0] += 0.02
    assert gate.allow() is True

    assert (gate.passed, gate.blocked) == (3, 2)


# --- 설정값 ---------------------------------------------------------------


def test_디바운스가_핀까지_내려간다(factory):
    """⚠️ 앞서는 회전 쪽을 `is None` 으로만 봤다. 그건 **무엇을 넣어도 통과하는 시험**이었다
    — 라이브러리가 값을 엉뚱한 이름에 얹어서 핀에는 애초에 아무것도 안 닿았기 때문이다
    (/code-review 2026-10-28). 그래서 넷 다 **값을 넣고** 그 값이 보이는지로 바꿨다."""
    pins = GpioPins()
    gpio = GpioInput(
        pins=pins,
        pin_factory=factory,
        timing=GpioTiming(button_bounce_s=0.08, switch_bounce_s=0.04, rotate_bounce_s=0.002),
    )
    gpio.open()

    assert factory.pin(pins.button).bounce == 0.08
    assert factory.pin(pins.dial_switch).bounce == 0.04
    assert factory.pin(pins.dial_a).bounce == 0.002
    assert factory.pin(pins.dial_b).bounce == 0.002

    gpio.close()


def test_회전은_기본이_디바운스_없음이다(factory):
    """버튼과 다른 값이라는 것이 이 스토리의 조건이다. 걸면 칸을 놓친다."""
    pins = GpioPins()
    gpio = GpioInput(pins=pins, pin_factory=factory)
    gpio.open()

    assert factory.pin(pins.dial_a).bounce is None
    assert factory.pin(pins.dial_b).bounce is None
    assert factory.pin(pins.button).bounce == 0.05  # 같은 값이 아니다

    gpio.close()


def test_핀_번호를_설정값으로_받는다(factory):
    """실물 배선이 바뀌면 코드가 아니라 이 값만 바꾼다.

    ⚠️ 네 번호를 **기본값과 겹치지 않게** 고른다. 하나라도 겹치면 그 핀은 안 넘겨도 통과해서
    「설정값을 받는다」를 안 보게 된다 (기본값은 21·26·5·20 이다).
    """
    pins = GpioPins(button=6, dial_a=16, dial_b=13, dial_switch=19)
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, **events.callbacks())
    assert gpio.open() is True

    dial.turn(+1)
    dial.press(pins.button)

    assert events.rotations == [+1]
    assert len(events.presses) == 1
    gpio.close()


# --- 핀을 못 열 때 (F-08-R12) ---------------------------------------------


def test_버튼_핀이_이미_잡혀_있어도_다이얼은_돈다(factory):
    from gpiozero import Button

    pins = GpioPins()
    other = Button(pins.button, pin_factory=factory)  # 다른 무엇이 이미 쥐고 있다
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, **events.callbacks())

    assert gpio.open() is False  # 터지지 않는다
    assert gpio.missing == ("버튼",)  # 무엇이 빠졌는지 남는다

    dial.turn(+3)
    assert sum(events.rotations) == +3  # 나머지는 그대로 돈다

    gpio.close()
    other.close()


def test_핀_공장이_없어도_백엔드가_안_멈춘다(factory, caplog):
    """gpiozero 는 있는데 핀 공장(pin factory)이 없는 경우다. 단말이 실제로 이 길로 올 수 있다 —
    venv 에 lgpio 가 없으면 그렇고, PyPI 에는 파이썬 3.13·aarch64 용 lgpio 휠이 없다 (2026-10-28 확인).

    ⚠️ 「공장이 없는 기계에서 돌려 본다」로 짜면 안 된다. 파이에서 시험을 돌리면 진짜 공장이
    잡혀서 결과가 뒤집힌다. 그래서 터지는 공장을 끼워 어디서 돌려도 같게 만든다.
    """

    class BoomFactory(type(factory)):
        def pin(self, *args, **kwargs):
            raise RuntimeError("핀 공장이 핀을 못 준다")

    gpio = GpioInput(pin_factory=BoomFactory())

    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        assert gpio.open() is False
    assert gpio.missing == ("버튼", "다이얼", "다이얼 누름")
    assert gpio.is_open is False
    # ⚠️ 하나도 못 열었으면 **크게** 남아야 한다. 이 줄이 없으면 단말이 입력 없이 도는 것을
    # 아무도 모른다 (/code-review 2026-10-28).
    assert [r for r in caplog.records if r.levelno >= logging.ERROR and "하나도 못 열었다" in r.message]
    gpio.close()


def test_못_연_부품만_다시_열어_본다(factory):
    """핀을 잠깐 다른 것이 쥐고 있던 경우다. 다시 open() 하면 빠진 것만 또 열어 본다.
    ⚠️ 이미 잡아 둔 부품은 다시 만들지 않는다 — 만들면 그 순간 사건이 끊긴다."""
    from gpiozero import Button

    pins = GpioPins()
    other = Button(pins.button, pin_factory=factory)
    dial = MockDial(pins, factory=factory)
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, **events.callbacks())

    assert gpio.open() is False
    assert gpio.missing == ("버튼",)
    first_dial = gpio._devices["다이얼"]
    dial.turn(+1)
    assert sum(events.rotations) == +1

    other.close()  # 쥐고 있던 것이 놓았다

    assert gpio.open() is True
    assert gpio.missing == ()
    assert gpio._devices["다이얼"] is first_dial  # 돌던 것은 그대로다

    dial.press(pins.button)
    dial.turn(+1)
    assert len(events.presses) == 1  # 새로 연 것이 사건을 낸다
    assert sum(events.rotations) == +2  # 돌던 것도 안 끊겼다

    gpio.close()


def test_붙이다_터지면_핀을_놓는다():
    """만들어는 졌는데 붙이다 터진 경우다. 안 놓으면 그 장치가 핀을 쥔 채 남아서, 다시 열어 보는
    길이 영영 GPIOPinInUse 로 막힌다 (/code-review 2026-10-28)."""
    from gpiozero.pins.mock import MockFactory, MockPin

    class NoBouncePin(MockPin):
        def _set_bounce(self, value):
            # ⚠️ info.number 는 BCM 번호가 아니라 **헤더의 물리 핀 번호**다 (GPIO5 는 29번).
            #    번호로 고르면 엉뚱한 핀을 집는다 — 이름으로 고른다
            if self.info.name in ("GPIO5", "GPIO6"):  # 다이얼 두 상. 버튼은 멀쩡하다
                raise RuntimeError("이 핀은 디바운스를 못 건다")
            super()._set_bounce(value)

    factory = MockFactory(pin_class=NoBouncePin)
    pins = GpioPins()
    gpio = GpioInput(pins=pins, pin_factory=factory)

    assert gpio.open() is False
    assert gpio.missing == ("다이얼",)  # 붙이다 터진 것만 빠진다

    # ⚠️ 확인은 Button 말고 InputDevice 로 한다. Button 은 생성자가 pin.bounce 를 건드려서
    #    위 가짜 핀에 또 걸린다 — 놓였는지가 아니라 시험 장치가 걸린 것이 된다
    from gpiozero import InputDevice

    released = InputDevice(pins.dial_a, pin_factory=factory)  # 안 놓았으면 여기서 GPIOPinInUse 다
    released.close()

    gpio.close()
    factory.close()


def test_붙이다_터진_뒤_닫다_터지면_그_첫_줄은_적힌다(factory, caplog):
    """⚠️ 두 줄이 서로 다른 말을 한다. 둘 중 하나가 눌리면 거짓말만 남는다.

    「붙이다 터졌다. **핀을 놓고** 이 부품 없이 계속 간다」  → 놓았다고 말한다
    「닫다 터졌다」                                      → 못 놓았다고 말한다

    닫기가 터지면 앞 줄이 거짓이 되는데, 그걸 바로잡을 유일한 줄이 **그 부품의 그릇**을
    보고 눌린다 — 붙이기 실패가 이미 그 그릇을 열어 두었기 때문이다. 다음 기동이
    GPIOPinInUse 로 죽는데 로그가 조용하다.
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    def attach_boom(device):
        raise RuntimeError("붙이다 터졌다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    missing: list[str] = []
    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        got = gpio._open_device(missing, "버튼", BoomClose, attach_boom)

    assert got is None and missing == ["버튼"]
    msgs = [r.getMessage() for r in caplog.records]
    assert any("붙이다 터졌다" in m for m in msgs), msgs
    assert any("닫다 터졌다" in m for m in msgs), (
        f"핀을 놓았다고 적어 놓고, **못 놓은 것**을 안 적었다: {msgs}"
    )


def test_한_번_열리면_닫기_그릇이_0_으로_돌아간다(factory):
    """`close()` 의 주석이 기대는 **불변**이다 — 「열린 부품의 그릇은 늘 닫혀 있다」.

    붙이다 터지는 동안 `_open_device` 가 매번 `_close_device` 를 부르니 닫기 그릇의
    구간이 는다. 그 부품이 **한 번 열리면** 0 으로 돌아가야 한다. 안 그러면 나중에
    `close()` 에서 **일부러** 닫다 터진 것이 눌린 채로 시작하고, 핀을 쥔 채 끝난다.

    ⚠️ **시나리오가 아니라 불변을 붙든다.** 그 한 줄(`_open_device` 의
    `_close_gates[name].clear()`)을 지워도 327개가 다 통과했다 — `close()` 가 같은 일을
    또 해서 서로 덮기 때문이다 (코드 리뷰 2026-11-02, 3회차). `_devices` 에서 부품이
    빠지는 길이 `close()` 하나뿐이라, 그 줄만 일하는 **시나리오는 없다.**
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    boom = True

    def attach(device):
        if boom:
            raise RuntimeError("붙이다 터졌다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    for _ in range(12):
        gpio._open_device([], "버튼", BoomClose, attach)
    assert gpio._close_gates["버튼"].run == 12, (
        f"전제가 깨졌다 — 닫기 그릇이 {gpio._close_gates['버튼'].run} 이다"
    )

    boom = False
    assert gpio._open_device([], "버튼", BoomClose, attach) is not None, "열렸어야 한다"
    assert gpio._close_gates["버튼"].run == 0, (
        f"열렸는데 닫기 그릇이 {gpio._close_gates['버튼'].run} 이다 — "
        "다음에 일부러 닫다 터지면 **눌린 채로** 시작한다"
    )


def test_닫다_터지는_것이_이어져도_그_뒤로는_눌린다(factory, caplog):
    """위 시험의 짝이다. 첫 줄은 적되 **쌓이지는 않아야** 한다.

    ⚠️ 이 줄이 없으면 「늘 적는다」로 고쳐도 위 시험이 통과한다. 감시자가 1초마다 부르면
    붙이기가 계속 터지는 동안 추적이 초당 하나씩 쌓인다.
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    def attach_boom(device):
        raise RuntimeError("붙이다 터졌다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        for _ in range(12):
            gpio._open_device([], "버튼", BoomClose, attach_boom)

    closed = [r for r in caplog.records if "닫다 터졌다" in r.getMessage()]
    assert len(closed) == 1, f"12번 터졌는데 {len(closed)}줄 적혔다"
    # ⚠️ 붙이기 쪽도 같이 본다. 그 자리의 `if gate.fail():` 를 없애 매번 적게 해도
    #    지금까지는 시험이 다 통과했다 (S15P31E111-149 ③).
    attached = [r for r in caplog.records if "붙이다 터졌다" in r.getMessage()]
    assert len(attached) == 1, f"12번 터졌는데 붙이기 쪽이 {len(attached)}줄 적혔다"


def test_못_연_목록이_줄어들면_다시_적는다(factory, caplog):
    """빠진 목록이 **바뀌면** 구간을 새로 연다 — `fail()` 에 목록을 넘겨서 한다.

    ⚠️ 그 인자를 빼도 지금까지는 시험이 다 통과했다 (S15P31E111-149 ③).
    빼면 「셋 다 못 열었다」 뒤에 하나가 돌아와도 **줄어든 것을 아무도 안 알린다** —
    운용하는 사람이 보기에 아직 셋 다 빠진 것으로 남는다.
    """
    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    with caplog.at_level(logging.WARNING, logger="device.gpio_in"):
        gpio._report_missing(("버튼", "다이얼", "다이얼 누름"))
        gpio._report_missing(("버튼", "다이얼", "다이얼 누름"))  # 그대로다 — 눌린다
        첫줄수 = len(caplog.records)
        gpio._report_missing(("다이얼",))  # 둘이 돌아왔다 — **다시 적어야 한다**

    assert 첫줄수 == 1, f"같은 목록을 두 번 적었다: {첫줄수}줄"
    assert len(caplog.records) == 2, (
        f"목록이 줄었는데 안 적었다: {[r.getMessage() for r in caplog.records]}"
    )
    assert "다이얼" in caplog.records[-1].getMessage()


def test_gpiozero_가_없어도_백엔드가_안_멈춘다(monkeypatch, caplog):
    """단말이 아닌 데서 띄우는 경우다. 입력 없이 계속 간다."""
    monkeypatch.setitem(sys.modules, "gpiozero", None)  # import 가 ImportError 가 된다
    gpio = GpioInput()

    with caplog.at_level(logging.WARNING, logger="device.gpio_in"):
        assert gpio.open() is False
    assert gpio.missing == ("버튼", "다이얼", "다이얼 누름")
    assert gpio.is_open is False
    # ⚠️ 이 길로 오면 세 부품이 전부 없다. warning 으로 두면 「하나도 못 열었다」 쪽만 크게
    # 남고 이쪽은 조용하다 — 둘은 무게가 같다 (/code-review 2026-10-28, 3회차)
    assert [r for r in caplog.records if r.levelno >= logging.ERROR and "입력이 없는 채로" in r.getMessage()]
    gpio.close()  # 아무것도 안 열렸어도 닫는 것이 터지지 않는다


def test_다시_열어_봐도_같은_줄을_또_찍지_않는다(factory, caplog):
    """빠진 것만 다시 열어 보는 길을 열어 뒀으니 감시자가 1초마다 부를 수 있다.
    부를 때마다 적으면 그 I/O 가 입력을 흘린다 — 3회차에 추적만 지웠더니 줄은 그대로
    남아 있었다 (/code-review 2026-10-28, 4회차). 목록이 **바뀔 때만** 적는다."""
    from gpiozero import Button

    pins = GpioPins()
    other = Button(pins.button, pin_factory=factory)  # 계속 쥐고 있다
    gpio = GpioInput(pins=pins, pin_factory=factory)

    with caplog.at_level(logging.INFO, logger="device.gpio_in"):
        for _ in range(3):
            assert gpio.open() is False

        traces = [r for r in caplog.records if r.exc_info is not None]
        summaries = [r for r in caplog.records if r.getMessage().startswith("못 연 것")]
        assert len(traces) == 1  # 세 번 불러도 추적은 처음 한 번
        assert len(summaries) == 1  # 요약 줄도 한 번

        other.close()  # 쥐고 있던 것이 놓았다
        assert gpio.open() is True

    revived = [r for r in caplog.records if r.getMessage().startswith("빠졌던 것을 다시 열었다")]
    assert len(revived) == 1  # 바뀌었으니 이때는 적는다

    gpio.close()


def test_close_는_핀을_놓기_전에_구간을_닫는다(factory, caplog):
    """⚠️ **지금 코드로는 드러날 길이 없다.** 열린 부품의 그릇은 _open_device 가 곧바로
    닫아서, _devices 에 든 부품이 장애 구간 안일 수가 없다. 그래서 짝을 억지로 만들어
    **차례만** 박아 둔다.

    차례가 뒤집히면 일부러 닫다 터진 것이 눌린다 — 다음 기동이 핀 점유 오류로 죽는데
    로그가 조용하다 (gpio_led.close() 가 같은 이유로 같은 차례다, 코드 리뷰 2026-10-30).

    ⚠️ **여는 것은 _close_gates 다.** 앞 판은 _part_gates 만 열었는데, S15P31E111-149 가
    닫기 판정을 제 그릇으로 옮기면서 이 시험이 **차례를 아무것도 안 지키게 됐다** —
    뒤집어도 통과했다 (코드 리뷰 2026-11-02, 3회차). 시험이 보는 그릇과 코드가 보는
    그릇이 갈리면, 시험은 파란 채로 아무것도 안 붙든다.
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    assert gpio.open() is True
    gpio._close_device("버튼", gpio._devices["버튼"])  # 진짜 핀은 제대로 놓고
    gpio._devices["버튼"] = BoomClose()
    # 있을 수 없는 짝이지만, 차례를 보려고 연다. 붙이다 터진 부품은 둘 다 열려 있다.
    gpio._part_gates["버튼"].fail()
    gpio._close_gates["버튼"].fail()  # ← _close_device 가 보는 것은 **이쪽**이다

    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        gpio.close()
    assert [r for r in caplog.records if "닫다 터졌다" in r.getMessage()], (
        "일부러 닫다 터진 것을 눌렀다 — 구간을 놓은 **뒤에** 닫는다"
    )


def test_닫다_터지는_것이_이어져도_꼬리가_남는다(factory, caplog):
    """⚠️ **요약 줄이 이 자리를 못 덮는다** (코드 리뷰 2026-11-03).

    _part_gates 가 every=0 이어도 되는 것은 _missing_gate 가 「못 연 것: 버튼」을
    1·10·100·1000 으로 계속 적어 주기 때문이다. 그런데 그 줄이 말하는 것은 **부품이
    빠졌다**이고, 닫다 터진 것이 말하는 것은 **핀을 못 놓았다**다 — 다음 기동이 점유
    오류로 죽는다는 사실은 요약 줄 어디에도 없다. 그래서 닫기 그릇에는 꼬리를 남긴다
    (gpio_led 의 _off_gate · _close_gate 와 같은 값).

    ⚠️ **1001번 돌린다.** 열두 번짜리(바로 위)로는 every=0 과 every=1000 이 안 갈린다 —
    둘 다 한 줄이다.
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    def attach_boom(device):
        raise RuntimeError("붙이다 터졌다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    missing = []
    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        for _ in range(1001):  # 1초 watchdog 이 1001번 돈 셈
            gpio._open_device(missing, "버튼", BoomClose, attach_boom)
    closed = [r for r in caplog.records if "닫다 터졌다" in r.getMessage()]
    assert len(closed) == 2, (
        f"1001번 터졌는데 「닫다 터졌다」가 {len(closed)}줄이다 — 1번째와 1000번째가 나와야 한다"
    )
    assert gpio._close_gates["버튼"].total == 1001, "1001번을 다 세지도 않았다"


def test_일부러_닫다_터진_뒤에도_다음_닫기_실패가_적힌다(factory, caplog):
    """⚠️ gpio_led.close() 에서 나온 것과 **같은 모양**이다 (코드 리뷰 2026-11-02, S15P31E111-152).

    close() 는 핀을 놓기 **전에** 닫기 그릇을 비운다. 그래서 일부러 닫다 터진 것은 비운
    **뒤에** run=1 로 들어앉고, 그대로 두면 **다음 진짜 장애의 첫 줄이 2번째가 되어 눌린다** —
    「핀을 놓고 이 부품 없이 계속 간다」가 거짓인데 바로잡을 줄이 사라진다.

    ⚠️ 여기 그릇은 every=0 이라 **꼬리가 없다.** 그 부품이 다시 열려 _open_device 가 비워
    줄 때까지 **영영 조용하다** — gpio_led 쪽(1000마다 한 줄)보다 나쁘다.
    """

    class BoomClose:
        def close(self):
            raise OSError("닫지도 못한다")

    def attach_boom(device):
        raise RuntimeError("붙이다 터졌다")

    gpio = GpioInput(pins=GpioPins(), pin_factory=factory)
    gpio._devices["버튼"] = BoomClose()  # 열려 있는 셈
    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        gpio.close()  # ① 일부러 닫는다 — 닫다 터진다
        assert [r for r in caplog.records if "닫다 터졌다" in r.getMessage()], (
            "① 이 안 적혔다 — 이 시험이 보려는 자리가 아니다"
        )
        caplog.clear()
        # ② 다시 열어 보다 붙이기에서 터진다 → _close_device 가 또 터진다 (진짜 장애)
        gpio._open_device([], "버튼", BoomClose, attach_boom)
    msgs = [r.getMessage() for r in caplog.records]
    assert any("붙이다 터졌다" in m for m in msgs), msgs
    assert any("닫다 터졌다" in m for m in msgs), (
        f"붙이다 터진 뒤의 닫기 실패가 눌렸다 — 핀을 못 놓았는데 로그가 조용하다: {msgs}"
    )


def test_못_연_목록이_그대로여도_가끔은_다시_적는다(factory, caplog):
    """처음 한 번만 적으면 부품이 하루 종일 빠져 있어도 로그에서 **사라진다.**

    그래서 요약 줄은 1·10·100 그 뒤 1000 마다 한 번씩 벌려 둔다. 바로 위
    test_다시_열어_봐도_같은_줄을_또_찍지_않는다 는 세 번만 돌려서 이 자리를 안 지킨다.
    ⚠️ 추적은 그래도 구간에 하나다 — 비싼 쪽은 좁히고 한 줄짜리는 벌린다.
    """
    from gpiozero import Button

    pins = GpioPins()
    other = Button(pins.button, pin_factory=factory)  # 계속 쥐고 있다
    gpio = GpioInput(pins=pins, pin_factory=factory)

    with caplog.at_level(logging.INFO, logger="device.gpio_in"):
        for _ in range(12):
            assert gpio.open() is False

    summaries = [r for r in caplog.records if r.getMessage().startswith("못 연 것")]
    traces = [r for r in caplog.records if r.exc_info is not None]
    assert len(summaries) == 2, f"12번 불렀는데 요약이 {len(summaries)}줄이다 — 1·10번째여야 한다"
    assert len(traces) == 1, f"추적이 {len(traces)}개다 — 추적은 구간에 하나다"

    other.close()
    gpio.close()


def test_모듈을_열_때_gpiozero_를_import_하지_않는다():
    """gpiozero 가 없는 노트북에서도 이 파일이 열려야 한다. open() 안에서만 import 한다."""
    code = (
        "import sys; sys.path.insert(0, r'%s');"
        " import device.gpio_in; print('gpiozero' in sys.modules)" % (REPO_ROOT / "backend")
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)

    assert out.stdout.strip() == "False"


# --- 닫기 (F-08-R11) ------------------------------------------------------


def test_닫으면_핀을_놓고_다시_열린다(factory):
    """다시 띄웠을 때 점유 오류가 없어야 한다. 안 놓으면 두 번째 open() 이 GPIOPinInUse 다."""
    pins = GpioPins()
    events = Events()
    gpio = GpioInput(pins=pins, pin_factory=factory, **events.callbacks())
    assert gpio.open() is True
    gpio.close()
    assert gpio.is_open is False

    assert gpio.open() is True
    assert gpio.missing == ()

    dial = MockDial(pins, factory=factory)
    dial.turn(+1)
    assert events.rotations == [+1]  # 다시 연 핀이 실제로 사건을 낸다

    gpio.close()


def test_닫은_뒤에는_사건이_안_온다(rig):
    events, gpio, dial = rig

    gpio.close()
    dial.turn(+5)

    assert events.rotations == []


def test_콜백_안에서_close_를_부르면_막는다(factory):
    """audio_in.MicInput 과 같은 규칙이다. 콜백 스레드가 자기가 끝나기를 기다리게 두지 않는다."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    gpio = GpioInput(pins=pins, pin_factory=factory)
    gpio.open()
    raised = []

    def try_close(_step):
        # 삼켜서 받아 둔다. 여기서 다시 올리면 계약 위반은 안 삼키는 규칙에 따라
        # 핀을 민 자리까지 그대로 올라간다 — 그건 아래 시험이 따로 본다.
        try:
            gpio.close()
        except GpioContractError as e:
            raised.append(e)

    gpio._on_rotate = try_close
    dial.turn(+1)

    assert len(raised) == 1
    assert gpio.is_open is True  # 안 닫혔다
    assert gpio.consumer_errors == 0  # 계약 위반은 "받는 쪽이 터진 것" 으로 세지 않는다

    gpio.close()  # 콜백 밖에서는 닫힌다
    assert gpio.is_open is False


def test_계약_위반은_안_삼킨다(factory, caplog):
    """받는 쪽이 터진 것(사건 하나 버리고 간다)과 부르는 쪽을 고쳐야 하는 것을 가른다."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)

    def break_contract(_step):
        raise GpioContractError("부르는 쪽이 틀렸다")

    gpio = GpioInput(pins=pins, pin_factory=factory, on_rotate=break_contract)
    gpio.open()

    with caplog.at_level(logging.ERROR, logger="device.gpio_in"), pytest.raises(GpioContractError):
        dial.turn(+1)

    assert gpio.consumer_errors == 0  # "소비자가 터졌다" 로 묻히지 않는다
    # ⚠️ 올려 보내기 전에 적는다. 단말에서는 이 예외가 핀 스레드를 죽이고 끝나서, 안 적으면
    # 그 부품이 로그 한 줄 없이 먹통이 된다 (/code-review 2026-10-28).
    assert [r for r in caplog.records if "사건 스레드가 여기서 죽는다" in r.message]
    gpio.close()


def test_콜백_안에서_또_사건이_나도_close_는_막힌다(factory):
    """⚠️ 자국을 「들어와 있다/아니다」 한 칸으로 두면 여기서 뚫린다 — 안쪽 사건이 끝나면서
    바깥쪽 자국까지 지워, 바깥 콜백 안의 close() 가 그냥 통과한다 (/code-review 2026-10-28)."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    gpio = GpioInput(pins=pins, pin_factory=factory)
    gpio.open()
    result = []

    def rotate_then_close(_step):
        dial.press(pins.dial_switch)  # 콜백 안에서 또 사건이 난다 (겹친다)
        try:
            gpio.close()
            result.append("닫혔다")
        except GpioContractError:
            result.append("막혔다")

    gpio._on_rotate = rotate_then_close
    dial.turn(+1)

    assert result == ["막혔다"]
    assert gpio.is_open is True

    gpio.close()


def test_받는_쪽이_터져도_계속_돈다(factory):
    """예외를 gpiozero 스레드로 올려 보내면 그 장치의 이벤트 스레드가 죽어서, 그 뒤로는
    눌러도 아무 일이 안 일어난다 — 못 세는 쪽으로 조용히 틀리는 모양이다."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    seen = []

    def raise_once(step):
        seen.append(step)
        if len(seen) == 1:
            raise RuntimeError("받는 쪽이 터졌다")

    gpio = GpioInput(pins=pins, pin_factory=factory, on_rotate=raise_once)
    gpio.open()

    dial.turn(+3)

    assert seen == [+1, +1, +1]  # 터진 뒤에도 다음 칸이 들어온다
    assert gpio.consumer_errors == 1
    assert gpio.steps == +3
    gpio.close()


def test_받는_쪽이_계속_터지면_가끔씩_다시_적는다(factory, caplog):
    """처음 한 번만 적으면, 시작할 때 한 번 터진 뒤로 받는 쪽이 아예 고장 나도 로그가 통째로
    조용하다 (/code-review 2026-10-28). 매번 적는 것도 안 된다 — 그 I/O 가 입력을 흘린다."""
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)

    def raise_always(_step):
        raise RuntimeError("받는 쪽이 고장 났다")

    gpio = GpioInput(pins=pins, pin_factory=factory, on_rotate=raise_always)
    gpio.open()

    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        dial.turn(+12)

    logged = [r for r in caplog.records if "사건을 넘기다 터졌다" in r.message]
    assert gpio.consumer_errors == 12
    assert len(logged) == 2  # 1번째와 10번째. 12줄도 1줄도 아니다
    gpio.close()


# --- 가짜 핀의 한계 -------------------------------------------------------


def test_가짜핀은_접점튐을_거르지_않는다(factory):
    """위 시험들이 선 자리를 확인한다.

    bounce_time 을 크게 줘도 가짜 핀은 두 번 민 것을 두 번 그대로 올린다. 그래서 위에서
    "막혔다" 고 본 것은 전부 _PressGate 가 막은 것이지 핀 층이 막은 것이 아니다.
    ⚠️ 뒤집어 말하면 **채터링은 이 시험들로 못 잡는다.** 부품이 와야 잡힌다.
    """
    pins = GpioPins()
    dial = MockDial(pins, factory=factory)
    seen = []
    gpio = GpioInput(
        pins=pins,
        pin_factory=factory,
        timing=GpioTiming(button_bounce_s=5.0, settle_s=0.0),
        on_press=lambda: seen.append(1),
    )
    gpio.open()

    dial.press(pins.button)
    dial.press(pins.button)

    assert len(seen) == 2
    gpio.close()
