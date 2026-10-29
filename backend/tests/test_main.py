# test_main.py: 단말 시작점(main.py) 시험. control · device 를 함께 붙이는 곳 (S15P31E111-99)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tests -q
#
# 핀은 gpiozero 의 가짜 핀(MockFactory)이다. 기기 없이 돈다. 시계는 시험이 쥔다(test_gpio_in.py 와 같다).

import asyncio
import threading
import time

import main
from contract.events import DeviceState, DeviceStatus
from control.fake_b import FakeB
from device.gpio_in import GpioInput, GpioPins


def press(pin):
    """버튼 한 번. Button 은 풀업이라 눌림이 drive_low 다. MockDial 메서드 이름에 기대지 않으려고 핀을 직접 민다."""
    pin.drive_low()
    pin.drive_high()


async def until(check, timeout=2):
    end = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < end, "기다린 일이 안 일어남"
        await asyncio.sleep(0.01)


def test_gpio_는_기본이_꺼짐이다():
    assert main.parse_args(["--name", "ssafy-02"]).gpio is False
    assert main.parse_args(["--name", "ssafy-02", "--gpio"]).gpio is True


def test_log_와_gpio_를_같이_준다():
    args = main.parse_args(["--name", "ssafy-02", "--gpio", "--log"])  # 계측 로그 (S15P31E111-55)
    assert (args.gpio, args.log) == (True, True)


def test_핀_버튼_누름은_루프_스레드에서_btn_으로_오고_상태가_바뀐_직후는_막힌다():
    from gpiozero.pins.mock import MockFactory

    factory = MockFactory()
    pins = GpioPins()
    button = factory.pin(pins.button)
    clock = [1000.0]
    made, commands = [], []

    def buttons(on_press):
        made.append(GpioInput(on_press=on_press, pins=pins, pin_factory=factory, now=lambda: clock[0]))
        return made[-1]

    async def scenario():
        loop_thread = threading.get_ident()
        b = FakeB("ko", None, lambda line: commands.append((line, threading.get_ident() == loop_thread)), buttons)
        b.start(lambda event: None)
        await asyncio.to_thread(press, button)  # 가짜 핀은 민 스레드에서 콜백을 부른다
        await until(lambda: commands)
        clock[0] += 0.31  # 앞 누름이 연 창은 지났다
        b.handle(DeviceState(DeviceStatus.REQUESTING, False))
        clock[0] += 0.1
        await asyncio.to_thread(press, button)  # 상태가 바뀐 지 0.1초 — 막힌다 (F-08-R8)
        await asyncio.sleep(0.05)
        b.close()

    asyncio.run(scenario())
    assert commands == [("/btn", True)]
    assert made[0].blocked == 1
    assert not made[0].is_open
    factory.close()
