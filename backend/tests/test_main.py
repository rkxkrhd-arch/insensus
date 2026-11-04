# test_main.py: 단말 시작점(main.py) 시험. control · device 를 함께 붙이는 곳 (S15P31E111-99)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tests -q
#
# 핀은 gpiozero 의 mock 핀(MockFactory)이다. 기기 없이 돈다. 시계는 시험이 쥔다(test_gpio_in.py 와 같다).
# 누름은 MockDial.press 로 간다. 핀을 어느 쪽으로 미는지는 gpio_in.py 에만 적혀 있다 (S15P31E111-128)

import asyncio
import json
import socket
import threading
import time

from aiohttp import ClientSession

import httpd
import main
from contract.events import DeviceState, DeviceStatus
from control.fake_b import FakeB
from device.gpio_in import GpioInput, GpioPins, MockDial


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
    dial = MockDial(pins, factory=factory)
    clock = [1000.0]
    made, commands = [], []

    def buttons(on_press):
        made.append(GpioInput(on_press=on_press, pins=pins, pin_factory=factory, now=lambda: clock[0]))
        return made[-1]

    async def scenario():
        loop_thread = threading.get_ident()
        b = FakeB("ko", None, lambda line: commands.append((line, threading.get_ident() == loop_thread)), buttons)
        b.start(lambda event: None)
        await asyncio.to_thread(dial.press, pins.button)  # mock 핀은 민 스레드에서 콜백을 부른다
        await until(lambda: commands)
        clock[0] += 0.31  # 앞 누름이 연 창은 지났다
        b.handle(DeviceState(DeviceStatus.REQUESTING, False))
        clock[0] += 0.1
        await asyncio.to_thread(dial.press, pins.button)  # 상태가 바뀐 지 0.1초 — 막힌다 (F-08-R8)
        await asyncio.sleep(0.05)
        b.close()

    asyncio.run(scenario())
    assert commands == [("/btn", True)]
    assert made[0].blocked == 1
    assert not made[0].is_open
    factory.close()


# 화면 앱 서버 (S15P31E111-158). main 이 루프를 쥐고 서버와 node.run 을 같이 얹는다

def free_port():
    """비어 있는 포트 하나. 8000 을 쓰면 돌고 있는 진짜 백엔드와 부딪힌다."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_번들_폴더는_기본이_저장소의_frontend_dist_다(tmp_path):
    assert main.parse_args(["--name", "ssafy-02"]).bundle == httpd.BUNDLE
    assert httpd.BUNDLE.name == "dist" and httpd.BUNDLE.parent.name == "frontend"
    args = main.parse_args(["--name", "ssafy-02", "--bundle", str(tmp_path)])
    assert args.bundle == tmp_path


def test_서버는_node_보다_먼저_뜨고_node_가_끝난_뒤_닫힌다(tmp_path, monkeypatch):
    """브로커에 못 붙어도 /healthz 는 답해야 키오스크가 대기 화면에서 넘어간다."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("APP", encoding="utf-8")
    args = main.parse_args(["--name", "ssafy-02", "--bundle", str(dist),
                            "--common", str(tmp_path / "없음.json")])
    args.http_port = free_port()
    seen = {}

    async def fake_run(got, buttons=None):  # node.run 자리. 브로커 없이 돈다
        seen["name"] = got.name
        seen["buttons"] = buttons
        base = f"http://127.0.0.1:{args.http_port}"
        async with ClientSession() as session:
            async with session.get(base + "/healthz") as r:
                seen["healthz"] = (r.status, json.loads(await r.text()))
            async with session.get(base + "/") as r:
                seen["top"] = (r.status, await r.text())

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))

    assert seen["name"] == "ssafy-02"
    assert seen["buttons"] is None  # --gpio 가 없으면 버튼을 안 붙인다
    assert seen["healthz"] == (200, {"ok": True, "bundle": True})
    assert seen["top"] == (200, "APP")

    async def closed():  # node 가 끝났으니 서버도 닫혔다
        try:
            _, writer = await asyncio.open_connection("127.0.0.1", args.http_port)
        except OSError:
            return True
        writer.close()
        return False

    assert asyncio.run(closed())


def test_gpio_를_주면_버튼을_node_에_넘긴다(tmp_path, monkeypatch):
    args = main.parse_args(["--name", "ssafy-02", "--gpio", "--bundle", str(tmp_path / "없는-번들"),
                            "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port())])
    seen = {}

    async def fake_run(got, buttons=None):
        seen["buttons"] = buttons
        base = f"http://127.0.0.1:{args.http_port}"
        async with ClientSession() as session:
            async with session.get(base + "/") as r:
                seen["top"] = await r.text()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert seen["buttons"] is GpioInput  # 번들이 없어도 여기까지 온다
    assert "ssafy-02" in seen["top"]  # 안내 화면에 단말 번호가 뜬다. main 이 --name 을 넘긴다


def test_http_포트는_인자가_공통_설정보다_먼저다(tmp_path):
    """노트북에서 단말 여러 개를 띄우려면 포트를 달리 줄 수 있어야 한다."""
    common = tmp_path / "common.json"
    common.write_text(json.dumps({"schema": 1, "backend": {"port": 8099}}), encoding="utf-8")
    both = ["--name", "ssafy-02", "--common", str(common)]
    assert main.parse_args(both).http_port == 8099
    assert main.parse_args([*both, "--http-port", "8123"]).http_port == 8123
    assert main.parse_args(["--name", "ssafy-02", "--common", str(tmp_path / "없음.json")]).http_port == 8000
