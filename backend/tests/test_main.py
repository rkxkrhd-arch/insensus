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

import pytest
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

    async def fake_run(got, device=None, buttons=None):  # node.run 자리. 브로커 없이 돈다
        seen["name"] = got.name
        seen["device"] = device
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
    assert seen["device"] is None  # --mic 가 없으면 node.run 이 가짜 B 를 붙인다 (S15P31E111-160)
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

    async def fake_run(got, device=None, buttons=None):
        seen["buttons"] = buttons
        seen["device"] = device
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


# 진짜 단말 입출력 객체를 넣는 깃발 (S15P31E111-160). 시험 이름은 영어로 쓴다 (2026-11-03 결정)

def test_the_mic_flag_is_off_by_default():
    """⚠️ 깃발을 안 주면 지금까지와 같다. 팀 시험 시나리오가 전부 가짜 B 로 돈다."""
    assert main.parse_args(["--name", "ssafy-02"]).mic is False
    assert main.parse_args(["--name", "ssafy-02", "--mic"]).mic is True


def test_without_the_flag_no_device_is_made():
    args = main.parse_args(["--name", "ssafy-02"])
    assert main._device(args) is None


def test_the_flag_makes_a_device_b_on_the_real_mic():
    from device.audio_in import DeviceSource
    from device.device_b import DeviceB

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    assert isinstance(device, DeviceB)
    assert isinstance(device._source, DeviceSource)


def write_wav(path, frames=320):
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(b"\x00\x00" * frames)
    return path


def test_mic_wav_stands_in_for_the_device(tmp_path):
    """노트북에는 USB 사운드카드가 없어도 된다. 파일로 마이크를 대신한다."""
    from device.audio_in import WavSource

    path = write_wav(tmp_path / "ko.wav")
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav", str(path)]))

    assert isinstance(device._source, WavSource)


def test_a_missing_mic_wav_stops_at_startup(tmp_path):
    """⚠️ WavSource 는 만들 때 파일을 안 연다. 여기서 안 보면 단말이 멀쩡히 뜬 뒤
    **첫 발언권 승인 때** 작업 스레드에서 터지고, 그 판은 발언 내내 마이크가 안 열린 채 돈다.
    """
    args = main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav", str(tmp_path / "없다.wav")])

    with pytest.raises(SystemExit) as e:
        main._device(args)

    assert "없다.wav" in str(e.value)


def test_mic_wav_without_the_flag_says_so(tmp_path, capsys):
    """조용히 무시하면 「파일을 줬는데 왜 안 읽나」를 파일부터 의심하게 된다."""
    args = main.parse_args(["--name", "ssafy-02", "--mic-wav", str(tmp_path / "ko.wav")])

    assert main._device(args) is None
    assert "--mic 과 같이 줘야" in capsys.readouterr().err


def test_mic_with_gpio_says_the_buttons_are_not_attached(capsys):
    """버튼은 가짜 B 에만 붙는다(node.run 의 buttons). 이 객체에 얹는 것은 다른 스토리다."""
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--gpio"]))

    assert device is not None
    assert "버튼이 안 붙는다" in capsys.readouterr().err


def test_the_mic_flag_says_typing_does_nothing(tmp_path, capsys):
    """⚠️ node.run 이 「한 줄 = 발화 하나」를 찍는데 이 판에서는 거짓이다.

    표준 입력을 읽는 것은 가짜 B 다. --mic 판에는 읽는 쪽이 없어 쳐도 아무 일이 없다.
    그 줄은 control/ 에 있어 여기서 못 고치므로 앞에서 바로잡는 줄이 나가야 한다.
    """
    main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav",
                                  str(write_wav(tmp_path / "ko.wav"))]))

    적은줄 = capsys.readouterr().err
    assert "한 줄 = 발화 하나" in 적은줄, "node.run 이 찍을 줄을 집어서 바로잡아야 한다"
    assert "안 먹는다" in 적은줄


def test_printed_lines_carry_no_warning_emoji(tmp_path, capsys):
    """찍는 글에는 ⚠️ 를 안 쓴다 (S15P31E111-153 에서 걷어냈다). 주석에는 그대로 쓴다.

    ⚠️ 한 번 되돌아온 자리다. 그 글자는 윈도 기본 코드페이지에 없어서, -X utf8 없이
    출력을 파일로 돌리면 거기서 멈춘다. 저장소가 쓰는 말은 「주의:」다 (audio_in.py).
    """
    wav = str(write_wav(tmp_path / "ko.wav"))
    # ⚠️ 세 줄이 **서로 다른 깃발 조합**에서 찍힌다. 한 번만 부르면 한 줄을 안 지나간다
    main._device(main.parse_args(["--name", "ssafy-02", "--mic-wav", wav]))          # --mic 없이
    main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--gpio"]))         # 깃발 둘
    적은줄 = capsys.readouterr().err

    assert 적은줄.count("주의:") == 3, f"세 줄을 다 안 지나갔다: {적은줄}"
    assert "⚠️" not in 적은줄, f"찍는 글에 ⚠️ 가 들어갔다: {적은줄}"
