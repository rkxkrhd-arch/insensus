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
        b.handle(DeviceState(DeviceStatus.REQUESTING, False, None))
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

    async def fake_run(got, device=None, buttons=None, log=None):  # node.run 자리. 브로커 없이 돈다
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

    async def fake_run(got, device=None, buttons=None, log=None):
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


def test_the_flag_makes_a_device_b_on_the_real_mic(monkeypatch):
    fake_interp(monkeypatch)
    from device.audio_in import DeviceSource
    from device.device_b import DeviceB

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    assert isinstance(device, DeviceB)
    assert isinstance(device._source, DeviceSource)


def test_the_card_watch_is_given_only_when_a_real_audio_device_is_used(tmp_path, monkeypatch):
    """카드 감시(S15P31E111-218)는 진짜 마이크나 진짜 이어폰을 쓰는 회차에만 건다. WAV 로만 도는 회차에는 볼 카드가 없다."""
    fake_interp(monkeypatch)
    from device.alsa_card import ProcCards

    wav = str(write_wav(tmp_path / "ko.wav"))
    out = str(tmp_path / "out.wav")
    real_mic = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))
    wav_only = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav", wav]))
    wav_both = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav", wav, "--play", "--play-wav", out]))

    assert isinstance(real_mic._cards, ProcCards)
    assert wav_only._cards is None and wav_both._cards is None


def write_wav(path, frames=320):
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(b"\x00\x00" * frames)
    return path


def test_a_device_that_never_picked_a_voice_carries_the_default_the_screen_shows(tmp_path, monkeypatch):
    """파일에 voice 가 없는 단말 (S15P31E111-237). 화면은 처음부터 「여성」 을 보이고 눌러서 바꿀 때만 저장한다 — 빈 값이면
    내 문장에 목소리가 안 실려 듣는 단말이 제 설정으로 낸다 (11/12 3호기). 기본값이 문장에 실리고 GET 에도 보여야 한다."""
    from control.settings import DEFAULT_VOICE, FIELDS
    from device.device_b import VOICE_SID

    assert DEFAULT_VOICE == "female" and DEFAULT_VOICE in FIELDS["voice"][1] and DEFAULT_VOICE in VOICE_SID
    fake_interp(monkeypatch)
    config = tmp_path / "device.json"
    config.write_text(json.dumps({"schema": 1, "device_id": "ssafy-03", "role": "participant", "lang": "ko"}), encoding="utf-8")
    args = main.parse_args(["--mic", "--config", str(config), "--bundle", str(tmp_path / "없는-번들"),
                            "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port()),
                            "--session-db", str(tmp_path / "session.db")])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        seen["booted"] = device._voice
        async with ClientSession() as session, session.get(f"http://127.0.0.1:{args.http_port}/api/config") as r:
            seen["get"] = (await r.json())["voice"]
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert seen == {"booted": "female", "get": "female"}
    assert "voice" not in json.loads(config.read_text(encoding="utf-8"))  # 기본값은 파일에 쓰지 않는다 — 고른 것만 남긴다


def test_the_saved_voice_rides_on_the_real_b_and_a_put_changes_it_at_once(tmp_path, monkeypatch):
    """저장한 목소리는 다시 켠 뒤에도 내 문장에 실리고, 켠 채로 PUT 하면 바로 바뀐다 (S15P31E111-211).
    main.py 의 연결 넷을 한 번에 지킨다 - 파일의 voice 읽기, DeviceB 에 넘기기, RestApi 의 voices · apply_voice (!125 리뷰)."""
    fake_interp(monkeypatch)
    config = tmp_path / "device.json"
    config.write_text(json.dumps({"schema": 1, "device_id": "ssafy-02", "role": "participant", "lang": "ko",
                                  "voice": "male"}), encoding="utf-8")
    args = main.parse_args(["--mic", "--config", str(config), "--bundle", str(tmp_path / "없는-번들"),
                            "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port()),
                            "--session-db", str(tmp_path / "session.db")])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        seen["booted"] = device._voice
        async with ClientSession() as session, \
                session.put(f"http://127.0.0.1:{args.http_port}/api/config", json={"voice": "female"}) as r:
            seen["put"] = r.status
        seen["now"] = device._voice
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert seen == {"booted": "male", "put": 200, "now": "female"}


@pytest.mark.parametrize("in_unit", [True, False], ids=["유닛 안", "노트북"])
def test_api_quit_stops_both_units_only_inside_a_systemd_unit(tmp_path, monkeypatch, in_unit):
    """설정 화면 「종료」(S15P31E111-224).  유닛 안(INVOCATION_ID)에서는 200 뒤 systemctl --user stop 으로 화면 앱 · 백엔드 유닛을
    같이 멈추고, 노트북(유닛 밖)에서는 404 — 끌 것이 없다."""
    import subprocess

    fake_interp(monkeypatch)
    if in_unit:
        monkeypatch.setenv("INVOCATION_ID", "abc123")
    else:
        monkeypatch.delenv("INVOCATION_ID", raising=False)
    popen = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: popen.append((cmd, kw.get("start_new_session"))))
    args = main.parse_args(["--name", "ssafy-02", "--mic", "--config", str(tmp_path / "device.json"),
                            "--bundle", str(tmp_path / "없는-번들"), "--common", str(tmp_path / "없음.json"),
                            "--http-port", str(free_port()), "--session-db", str(tmp_path / "session.db")])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        async with ClientSession() as session, session.post(f"http://127.0.0.1:{args.http_port}/api/quit") as r:
            seen["status"] = r.status
        await asyncio.sleep(1.0)  # QUIT_DELAY_S(0.5) 뒤에 끄는 함수가 돈다
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    if in_unit:
        assert seen["status"] == 200
        assert popen == [(["systemctl", "--user", "--no-block", "stop", "e111-kiosk.service", "e111-backend.service"], True)]
    else:
        assert seen["status"] == 404 and popen == []


@pytest.mark.parametrize("in_unit", [True, False], ids=["유닛 안", "노트북"])
def test_a_role_change_try_restarts_the_backend_unit_only_inside_a_systemd_unit(tmp_path, monkeypatch, in_unit):
    """역할이 바뀐 PUT (S15P31E111-221).  유닛 안(INVOCATION_ID)에서는 200 뒤 systemctl --user --no-block try-restart 로
    백엔드 유닛만 다시 띄운다 — infra/scripts/e111 role 과 같은 명령, 화면 앱(키오스크)은 그대로.  노트북에서는 저장만 한다."""
    import subprocess

    from device import rest_api

    fake_interp(monkeypatch)
    if in_unit:
        monkeypatch.setenv("INVOCATION_ID", "abc123")
    else:
        monkeypatch.delenv("INVOCATION_ID", raising=False)
    popen = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: popen.append((cmd, kw.get("start_new_session"))))
    monkeypatch.setattr(rest_api, "QUIT_DELAY_S", 0.05)
    config = tmp_path / "device.json"
    config.write_text(json.dumps({"schema": 1, "device_id": "ssafy-02", "role": "participant", "lang": "ko"}),
                      encoding="utf-8")
    args = main.parse_args(["--mic", "--config", str(config), "--bundle", str(tmp_path / "없는-번들"),
                            "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port()),
                            "--session-db", str(tmp_path / "session.db")])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        async with ClientSession() as session, \
                session.put(f"http://127.0.0.1:{args.http_port}/api/config", json={"role": "moderator"}) as r:
            seen["put"] = (r.status, (await r.json())["role"])
        await asyncio.sleep(0.3)  # QUIT_DELAY_S(0.05) 뒤에 다시 띄우는 함수가 돈다
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert seen["put"] == (200, "moderator")
    if in_unit:
        assert popen == [(["systemctl", "--user", "--no-block", "try-restart", "e111-backend.service"], True)]
    else:
        assert popen == []


def test_the_device_carries_its_number_and_role_to_the_screen(monkeypatch):
    """화면에 내리는 device.info 가 이 값으로 찬다 (계약 §5-1). A 는 제 것을 따로 안다."""
    fake_interp(monkeypatch)

    device = main._device(main.parse_args(
        ["--name", "ssafy-02", "--role", "participant", "--lang", "en", "--mic"]))

    assert (device.screen.device_no, device.screen.role, device.screen.lang) == ("ssafy-02", "participant", "en")


def test_the_screen_socket_is_attached_only_with_the_mic_flag(tmp_path, monkeypatch):
    """⚠️ 화면 서버는 **진짜 B 가 들고 있다.** 가짜 B 회차에는 /ws 가 없고, 화면 조작은
    지금까지처럼 표준 입력의 /screen 으로 들어온다 (control/fake_b.py)."""
    fake_interp(monkeypatch)
    seen = {}

    def run_once(argv):
        args = main.parse_args([*argv, "--bundle", str(tmp_path / "없는-번들"),
                                "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port())])

        async def fake_run(_got, device=None, buttons=None, log=None):
            base = f"http://127.0.0.1:{args.http_port}"
            async with ClientSession() as session:
                try:
                    async with session.ws_connect(base + "/ws") as ws:
                        seen["first"] = (await ws.receive_json())["type"]
                        seen["attached"] = True
                except Exception as e:  # 라우트가 없으면 404 로 돌아온다
                    seen["attached"] = False
                    seen["why"] = type(e).__name__
            if device is not None:
                device.close()  # 띄운 작업 스레드를 거둔다

        monkeypatch.setattr(main.node, "run", fake_run)
        asyncio.run(main._run(args))
        return dict(seen)

    without = run_once(["--name", "ssafy-02"])
    with_mic = run_once(["--name", "ssafy-02", "--role", "moderator", "--lang", "ko", "--mic"])

    assert without["attached"] is False, "가짜 B 회차에 /ws 가 열렸다"
    assert with_mic["attached"] is True
    assert with_mic["first"] == "device.info"  # 붙자마자 이 단말이 무엇인지 온다



def test_role_and_lang_given_as_arguments_are_pinned_for_the_rest_api():
    """명령 인자가 설정 파일보다 앞선다. 화면에서 저장해도 적용되지 않는 칸을 RestApi 에 알린다 (S15P31E111-194)."""
    assert main.parse_args(["--name", "ssafy-02"]).pinned == set()
    assert main.parse_args(["--name", "ssafy-02", "--lang=en"]).pinned == {"lang"}
    assert main.parse_args(["--name", "ssafy-02", "--role", "moderator", "--lang", "ko"]).pinned == {"role", "lang"}


def test_the_rest_api_is_attached_with_the_mic_flag_and_saves_to_the_config_file(tmp_path, monkeypatch):
    """/api/* 는 /ws 와 같이 진짜 B 회차에만 선다 (S15P31E111-194). 저장은 --config 파일에 가고,
    대화 기록은 --session-db 파일에서 읽는다. ⚠️ 돌고 있는 역할은 안 바뀐다 - 다시 띄운 뒤 적용."""
    fake_interp(monkeypatch)
    config = tmp_path / "e111" / "device.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"schema": 1, "device_id": "ssafy-02"}), encoding="utf-8")  # 첫 부팅

    def run_once(argv):
        seen = {}
        args = main.parse_args([*argv, "--config", str(config), "--bundle", str(tmp_path / "없는-번들"),
                                "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port()),
                                "--session-db", str(tmp_path / "session.db")])

        async def fake_run(_got, device=None, buttons=None, log=None):
            base = f"http://127.0.0.1:{args.http_port}"
            async with ClientSession() as session:
                async with session.put(base + "/api/config", json={"role": "moderator", "lang": "en"}) as r:
                    seen["put"] = r.status
                async with session.get(base + "/api/config") as r:
                    seen["get"] = (r.status, await r.json() if r.status == 200 else None)
                async with session.get(base + "/api/log") as r:
                    seen["log"] = r.status
            if device is not None:
                seen["running_role"] = device.screen.role
                seen["running_lang"] = (device._lang, device.screen.lang)  # 언어는 바로 걸린다 (S15P31E111-203)
                seen["configured"] = device.screen.configured
                device.close()

        monkeypatch.setattr(main.node, "run", fake_run)
        asyncio.run(main._run(args))
        return seen

    without = run_once(["--name", "ssafy-02"])
    assert (without["put"], without["get"][0], without["log"]) == (404, 404, 404), "가짜 B 회차에 /api 가 열렸다"
    assert "role" not in json.loads(config.read_text(encoding="utf-8"))

    with_mic = run_once(["--mic"])  # 단말 번호는 파일의 device_id 에서 온다
    assert with_mic["put"] == 200 and with_mic["log"] == 200
    assert with_mic["get"] == (200, {"deviceNo": "ssafy-02", "role": "moderator", "lang": "en", "langs": ["ko", "en"], "voice": "female"})
    assert (with_mic["running_role"], with_mic["configured"]) == ("participant", True)
    assert with_mic["running_lang"] == ("en", "en"), "PUT 한 언어가 돌고 있는 단말에 안 걸렸다 (on_lang = device.set_lang)"
    saved = json.loads(config.read_text(encoding="utf-8"))
    assert (saved["schema"], saved["device_id"], saved["role"], saved["lang"]) == (1, "ssafy-02", "moderator", "en")


def test_a_language_saved_from_the_screen_survives_a_restart_unless_an_argument_pins_it(tmp_path, capsys):
    """화면에서 고른 언어는 설정 파일에 남아 다시 띄워도 돈다 (S15P31E111-203).
    ⚠️ 명령 인자(--lang)가 있으면 시작할 때는 인자가 이긴다 (control/settings.py apply_config, -194 그대로).
       그때는 한 줄 남긴다 - 다시 띄운 뒤 「화면에서 고른 언어가 풀렸다」를 단말 로그에서 찾게."""
    from control.settings import read_config
    from device.rest_api import write_config

    config = tmp_path / "device.json"
    write_config(config, "participant", "en", device_no="ssafy-02", app_version="0", read_config=read_config)

    restarted = main.parse_args(["--config", str(config), "--common", str(tmp_path / "없음.json")])
    assert (restarted.name, restarted.lang, restarted.configured) == ("ssafy-02", "en", True)
    assert "앞선다" not in capsys.readouterr().err

    pinned = main.parse_args(["--config", str(config), "--common", str(tmp_path / "없음.json"), "--lang", "ko"])
    assert pinned.lang == "ko"
    assert "명령 인자 --lang ko 가 설정 파일의 lang en 보다 앞선다" in capsys.readouterr().err

    main.parse_args(["--config", str(config), "--common", str(tmp_path / "없음.json"), "--lang", "en"])
    assert "앞선다" not in capsys.readouterr().err  # 같은 값이면 부딪힌 것이 아니다


def test_mic_wav_stands_in_for_the_device(tmp_path, monkeypatch):
    """노트북에는 USB 사운드카드가 없어도 된다. 파일로 마이크를 대신한다."""
    fake_interp(monkeypatch)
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


def test_mic_with_gpio_hands_the_buttons_to_the_real_b(capsys, monkeypatch):
    """--mic 과 --gpio 를 같이 주면 버튼은 진짜 B 가 쥔다 (S15P31E111-205). 「안 붙는다」 줄은 없어졌다."""
    fake_interp(monkeypatch)
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--gpio"]))

    assert device is not None
    assert device._make_buttons is GpioInput
    assert "버튼이 안 붙는다" not in capsys.readouterr().err


def test_mic_without_gpio_opens_no_pins(monkeypatch):
    """--gpio 가 없으면 진짜 B 도 핀을 안 연다."""
    fake_interp(monkeypatch)
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    assert device._make_buttons is None


def test_with_the_mic_the_buttons_are_not_handed_to_node_too(tmp_path, monkeypatch):
    """진짜 B 회차면 node.run 에 buttons 를 안 넘긴다. 버튼은 진짜 B 가 쥔다.

    ⚠️ 넘겨도 핀이 두 번 열리지는 않는다 - node.run 은 device 를 받으면 가짜 B 를 안 만들고 buttons 를 안 쓴다
    (control/node.py run). 「버튼을 누가 쥐나」를 main.py 에서 한 곳으로 보이게 하려는 조건이다.
    """
    fake_interp(monkeypatch)
    args = main.parse_args(["--name", "ssafy-02", "--mic", "--gpio", "--bundle", str(tmp_path / "없는-번들"),
                            "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port())])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        seen["device"], seen["buttons"] = device, buttons
        if device is not None:
            device.close()  # 대화 기록 스레드를 거둔다 (start 전이라 핀은 안 열렸다)

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))

    assert seen["device"] is not None and seen["device"]._make_buttons is GpioInput
    assert seen["buttons"] is None


def test_the_mic_flag_says_typing_does_nothing(tmp_path, capsys, monkeypatch):
    """⚠️ node.run 이 「한 줄 = 발화 하나」를 찍는데 이 판에서는 거짓이다.

    표준 입력을 읽는 것은 가짜 B 다. --mic 판에는 읽는 쪽이 없어 쳐도 아무 일이 없다.
    그 줄은 control/ 에 있어 여기서 못 고치므로 앞에서 바로잡는 줄이 나가야 한다.
    """
    fake_interp(monkeypatch)
    main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--mic-wav",
                                  str(write_wav(tmp_path / "ko.wav"))]))

    적은줄 = capsys.readouterr().err
    assert "한 줄 = 발화 하나" in 적은줄, "node.run 이 찍을 줄을 집어서 바로잡아야 한다"
    assert "안 먹는다" in 적은줄


def test_printed_lines_carry_no_warning_emoji(tmp_path, capsys, monkeypatch):
    """찍는 글에는 ⚠️ 를 안 쓴다 (S15P31E111-153 에서 걷어냈다). 주석에는 그대로 쓴다.

    ⚠️ 한 번 되돌아온 자리다. 그 글자는 윈도 기본 코드페이지에 없어서, -X utf8 없이
    출력을 파일로 돌리면 거기서 멈춘다. 저장소가 쓰는 말은 「주의:」다 (audio_in.py).
    """
    fake_interp(monkeypatch)
    wav = str(write_wav(tmp_path / "ko.wav"))
    # ⚠️ 다섯 줄이 **서로 다른 깃발 조합**에서 찍힌다. 한 번만 부르면 몇 줄을 안 지나간다
    main._device(main.parse_args(["--name", "ssafy-02", "--mic-wav", wav]))          # --mic 없이 (1)
    main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--gpio"]))         # --play 없음 · 치는 글 (2)
    main._device(main.parse_args(["--name", "ssafy-02", "--play-wav", wav]))         # --play 없이 --play-wav (1)
    main._device(main.parse_args(["--name", "ssafy-02", "--play"]))                  # --mic 없이 --play (1)
    적은줄 = capsys.readouterr().err

    assert 적은줄.count("주의:") == 5, f"다섯 줄을 다 안 지나갔다: {적은줄}"
    assert "⚠️" not in 적은줄, f"찍는 글에 ⚠️ 가 들어갔다: {적은줄}"


# 재생: 번역기는 늘, 합성기는 --play 일 때만 만들어 단말 객체에 넘긴다 (S15P31E111-162 · -178)

def fake_interp(monkeypatch):
    """interp 를 흉내 내는 모듈. 백엔드 가상환경에는 ai 의존성(numpy 등)이 없어 진짜를 못 들여온다.

    받아 적기(-161)와 재생(-162)이 **같은 모듈**을 들여오므로 여기 하나로 둘 다 덮는다.
    돌려주는 것: load_config 에 간 프로필 목록. **둘이 같은 설정을 보는가**를 보는 데 쓴다.
    """
    import sys
    import types
    from types import SimpleNamespace

    class Model:
        name = "fake"
        samplerate = 24_000
        is_ready = False

        def load(self):
            self.is_ready = True

        def start(self, lang, on_utterance):  # 받아 적는 쪽만 쓴다 (계약 v2 2절)
            pass

        def feed(self, pcm):
            pass

        def stop(self):
            pass

    seen = SimpleNamespace(profiles=[])

    def load_config(*profiles):
        seen.profiles.append(profiles)
        return SimpleNamespace(path=lambda key: f"경로:{key}")

    mod = types.ModuleType("interp")
    mod.load_config = load_config
    mod.create_transcriber = lambda config: Model()
    mod.create_translator = lambda config: Model()
    mod.create_synthesizer = lambda config: Model()
    mod.Glossary = SimpleNamespace(load=lambda path: f"용어집:{path}")
    tts = types.ModuleType("interp.tts")
    tts.split_clauses = lambda text: [text]
    suggest = types.ModuleType("interp.asr.suggest")
    suggest.load_suggester = lambda lang, paths, picks=(): f"밑줄:{lang}:{','.join(map(str, paths))}"
    monkeypatch.setitem(sys.modules, "interp", mod)
    monkeypatch.setitem(sys.modules, "interp.tts", tts)
    monkeypatch.setitem(sys.modules, "interp.asr", types.ModuleType("interp.asr"))
    monkeypatch.setitem(sys.modules, "interp.asr.suggest", suggest)
    return seen


def test_the_play_flag_is_off_by_default():
    assert main.parse_args(["--name", "ssafy-02", "--mic"]).play is False
    assert main.parse_args(["--name", "ssafy-02", "--mic", "--play"]).play is True


def test_a_broken_glossary_for_the_underline_does_not_stop_the_device(monkeypatch, capsys):
    """밑줄은 단말 기본값에서 꺼져 있다 (S15P31E111-191). 꺼진 기능 때문에 못 뜨면 안 된다."""
    import sys

    fake_interp(monkeypatch)

    def broken(lang, paths, picks=()):
        raise ValueError("용어집 항목 모양이 틀렸다")

    monkeypatch.setattr(sys.modules["interp.asr.suggest"], "load_suggester", broken)

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    assert device._suggesters == {}
    assert "의심 단어 찾기를 못 만들었다" in capsys.readouterr().err


def test_play_hands_the_models_to_device_b(monkeypatch, capsys):
    fake_interp(monkeypatch)

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--play"]))

    assert (device._mt.name, device._tts.name) == ("fake", "fake")
    assert device._glossary == "용어집:경로:mt.glossary"
    assert device._split("한 구") == ["한 구"]
    assert device._lang == "ko"  # 옮길 때 도착 언어. 설정 파일·--lang 에서 온다
    # 의심 단어 찾기는 번역기와 **같은 용어집 파일**을 읽는다 (S15P31E111-191).
    # 받을 수 있는 언어마다 만든다 - 화면에서 언어를 바꾸면 그 언어 것을 쓴다 (S15P31E111-203)
    assert device._suggesters == {"ko": "밑줄:ko:경로:mt.glossary", "en": "밑줄:en:경로:mt.glossary"}
    assert device._hold_s == 5.0, "단말 기본값은 보류 5초다 (S15P31E111-201 에서 켰다)"
    assert not device._mt.is_ready  # 여기서 올리지 않는다. 올리는 것은 각 스레드다
    assert "모델: 번역 fake · 합성 fake" in capsys.readouterr().err


def test_the_translator_is_made_even_without_play(capsys, monkeypatch):
    """⚠️ -178. 이어폰이 없어도 **번역 자막은 떠야 한다.** 여기서 번역기를 안 만들면 재생
    스레드가 아예 안 서서 번역이 하나도 안 만들어진다 (티켓 2-1 실측: 0건 ↔ 14건)."""
    fake_interp(monkeypatch)

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    assert device._mt.name == "fake", "--play 가 없어도 번역기는 있어야 한다"
    assert device._tts is None, "--play 가 없으면 합성기는 안 만든다"
    assert device._glossary == "용어집:경로:mt.glossary" and device._split("한 구") == ["한 구"]
    적은줄 = capsys.readouterr().err
    assert "받은 발화는 소리로 안 난다" in 적은줄
    assert "번역 자막은 화면에 그대로 뜬다" in 적은줄, "「버린다」로 읽히면 안 된다"
    assert "모델: 번역 fake · 합성 없음(--play 가 없다)" in 적은줄


def test_play_without_the_flag_says_so(capsys):
    assert main._device(main.parse_args(["--name", "ssafy-02", "--play"])) is None
    assert "--play 는 --mic 과 같이 줘야" in capsys.readouterr().err


@pytest.mark.parametrize("flags", [["--mic", "--play"], ["--mic"]])
def test_models_without_interp_stop_at_startup(monkeypatch, flags):
    """⚠️ 서버가 뜬 뒤 그 스레드에서 죽으면 「왜 소리가 안 나나」를 이어폰부터 의심하게 된다. 띄우는 자리에서 막는다.

    ⚠️ -178 부터 **--play 가 없어도** 걸린다. 번역기를 늘 만들기 때문이다.
    """
    import sys

    monkeypatch.setitem(sys.modules, "interp", None)  # None 이면 import 가 ImportError 를 낸다

    with pytest.raises(SystemExit) as e:
        main._device(main.parse_args(["--name", "ssafy-02", *flags]))

    assert "interp" in str(e.value) and "가상환경" in str(e.value)


def test_play_wav_stands_in_for_the_ear(monkeypatch, tmp_path):
    """WSL 에는 오디오 장치가 0개다. 이어폰을 파일로 대신한다."""
    from device.audio_out import DeviceSink, WavSink

    fake_interp(monkeypatch)
    args = ["--name", "ssafy-02", "--mic", "--play"]

    assert main._device(main.parse_args(args))._make_sink is DeviceSink
    with_wav = main._device(main.parse_args([*args, "--play-wav", str(tmp_path / "out.wav")]))
    assert isinstance(with_wav._make_sink(24_000), WavSink)


def test_a_play_wav_in_a_missing_folder_stops_at_startup(monkeypatch, tmp_path):
    fake_interp(monkeypatch)
    args = main.parse_args(["--name", "ssafy-02", "--mic", "--play", "--play-wav", str(tmp_path / "없다" / "out.wav")])

    with pytest.raises(SystemExit) as e:
        main._device(args)

    assert "없다" in str(e.value)
def test_the_mic_flag_hands_the_transcriber_and_the_language_to_device_b(monkeypatch):
    """받아 적는 쪽과 언어는 main 이 쥐여 준다. DeviceB 는 MicOpen 에서 언어를 못 받는다.

    ⚠️ lang 은 **받아 적는 쪽과 재생 쪽이 같이 쓴다** - 말하는 말의 언어이자 옮길 때 도착 언어다.
    """
    fake_interp(monkeypatch)

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--lang", "en"]))

    assert device._asr is not None
    assert device._asr.name == "fake"
    assert device._lang == "en"


def test_the_transcriber_and_the_models_read_the_same_profile(monkeypatch):
    """⚠️ 프로필을 가르는 깃발을 두지 않는다. 둘 다 환경변수 INTERP_PROFILE 하나를 본다.

    가르면 **받아 적기는 진짜 모델, 번역·합성은 목**인 회차가 조용히 생긴다. 소리는 나는데
    그 소리가 모델이 낸 것이 아니고, 로그 한 줄 말고는 알 길이 없다.
    """
    seen = fake_interp(monkeypatch)

    main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--play"]))

    assert seen.profiles == [(), ()], f"어느 쪽이 프로필을 따로 넘겼다: {seen.profiles}"


def test_a_missing_asr_wrapper_stops_at_startup(monkeypatch):
    """⚠️ 모델 래퍼는 단말 설치 목록에 없다. 못 들이면 **단말이 뜨기 전에** 멈춰야 한다.

    여기서 안 막으면 단말이 멀쩡히 뜬 뒤 작업 스레드에서 예외가 발생하고, 그 회차는
    발언 내내 글이 한 줄도 안 올라간다 - A 는 받아 적는 중인 줄로 안다.
    """
    import sys

    monkeypatch.setitem(sys.modules, "interp", None)  # None 이면 import 가 ImportError 를 낸다

    with pytest.raises(SystemExit) as e:
        main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))

    printed = str(e.value)
    assert "가상환경" in printed and "E2E_AI_SRC" in printed, f"어디를 고쳐야 하는지 안 적었다: {printed}"


# ---- 화면에 보내는 「설정을 마쳤나」 (device.info.configured, S15P31E111-190) ----
# role · lang 이 **각각** 명령 인자나 설정 파일 중 한 곳에서 왔을 때만 true. 기본값으로 채워졌으면 false

CONFIG_FILES = {
    "none": None,
    "role": {"schema": 1, "device_id": "ssafy-03", "role": "moderator"},  # e111 role 이 쓰는 모양
    "both": {"schema": 1, "device_id": "ssafy-03", "role": "moderator", "lang": "en"},
    "broken": "{ 닫는 괄호가 없다",
    "bad_value": {"schema": 1, "device_id": "ssafy-03", "role": "moderator", "lang": "ja"},  # 파일 통째로 무시된다
}
CONFIG_ARGS = {
    "none": [],
    "role": ["--role", "participant"],
    "lang": ["--lang", "ko"],
    "both": ["--role", "participant", "--lang", "ko"],
}
# 인자 × 파일 → configured. 표로 적어 둔다 - 규칙을 시험 안에서 다시 계산하면 같은 실수를 같이 한다
CONFIGURED = {
    ("none", "none"): False, ("none", "role"): False, ("none", "both"): True,
    ("none", "broken"): False, ("none", "bad_value"): False,
    ("role", "none"): False, ("role", "role"): False, ("role", "both"): True,
    ("role", "broken"): False, ("role", "bad_value"): False,
    ("lang", "none"): False, ("lang", "role"): True, ("lang", "both"): True,
    ("lang", "broken"): False, ("lang", "bad_value"): False,
    ("both", "none"): True, ("both", "role"): True, ("both", "both"): True,
    ("both", "broken"): True, ("both", "bad_value"): True,
}


def write_config(tmp_path, kind):
    path = tmp_path / "device.json"
    content = CONFIG_FILES[kind]
    if content is not None:
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return path


@pytest.mark.parametrize("args_kind, file_kind", sorted(CONFIGURED))
def test_configured_needs_role_and_lang_from_args_or_the_file(tmp_path, args_kind, file_kind):
    config = write_config(tmp_path, file_kind)
    argv = ["--name", "ssafy-03", "--config", str(config), *CONFIG_ARGS[args_kind]]

    assert main.parse_args(argv).configured is CONFIGURED[(args_kind, file_kind)]


def test_the_table_covers_every_combination():
    assert set(CONFIGURED) == {(a, f) for a in CONFIG_ARGS for f in CONFIG_FILES}


def test_configured_reaches_the_screen_over_the_websocket(tmp_path, monkeypatch):
    """화면이 처음 받는 device.info 에 판정이 실린다. 단말을 띄우고 진짜 /ws 로 붙는다."""
    fake_interp(monkeypatch)

    def first_info(argv):
        args = main.parse_args([*argv, "--mic", "--bundle", str(tmp_path / "없는-번들"),
                                "--common", str(tmp_path / "없음.json"), "--http-port", str(free_port())])
        seen = {}

        async def fake_run(_got, device=None, buttons=None, log=None):
            async with ClientSession() as session:
                async with session.ws_connect(f"http://127.0.0.1:{args.http_port}/ws") as ws:
                    seen.update(await ws.receive_json())
            device.close()

        monkeypatch.setattr(main.node, "run", fake_run)
        asyncio.run(main._run(args))
        return seen

    role_only = write_config(tmp_path, "role")
    first_boot = first_info(["--name", "ssafy-03", "--config", str(tmp_path / "없음.json")])
    with_lang = first_info(["--name", "ssafy-03", "--config", str(role_only), "--lang", "en"])

    assert first_boot["type"] == with_lang["type"] == "device.info"
    assert first_boot["payload"]["configured"] is False
    assert with_lang["payload"]["configured"] is True
    assert (with_lang["payload"]["role"], with_lang["payload"]["lang"]) == ("moderator", "en")


# ---- 받아 적기 구간 기록을 단말 로그로 (S15P31E111-197) ----


def asr_segment_record(**fields):
    import logging

    record = logging.LogRecord("interp.asr", logging.INFO, __file__, 1, "asr_segment", None, None)
    record.fields = fields
    return record


def test_the_asr_segment_line_carries_the_reason_but_not_the_words():
    """원문(text · raw_text)은 단말 로그에 안 남긴다. 글자 수만 남긴다."""
    line = main.FieldsFormatter("%(name)s %(message)s").format(asr_segment_record(
        lang="ko", text="지금 계속 말해야 돼요.", raw_text="지금계속말해야돼요", speech_s=16.2,
        crest=6.3, decode_s=1.96, rejected="low_energy", detected_lang="ko"))

    assert line.startswith("interp.asr asr_segment ")
    assert "speech_s=16.2" in line and "decode_s=1.96" in line and "rejected=low_energy" in line
    assert "chars=13" in line
    assert "지금" not in line and "text=" not in line


def test_a_record_without_fields_is_the_plain_line():
    import logging

    record = logging.LogRecord("interp.asr", logging.INFO, __file__, 1, "asr_loaded", None, None)
    assert main.FieldsFormatter("%(message)s").format(record) == "asr_loaded"


def test_the_mic_flag_sends_the_asr_log_to_the_journal(monkeypatch):
    """--mic 회차에는 interp.asr 에 출력을 단다. 안 달면 asr_segment 가 어디에도 안 남는다 (11/09 발언 16)."""
    import logging

    fake_interp(monkeypatch)
    asr_log = logging.getLogger("interp.asr")
    monkeypatch.setattr(asr_log, "handlers", [])

    main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))
    main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))  # 두 번 띄워도 한 번만 단다

    assert len(asr_log.handlers) == 1
    assert isinstance(asr_log.handlers[0].formatter, main.FieldsFormatter)
    assert asr_log.level == logging.INFO


# ---- 대화 기록 --session-db (S15P31E111-192) ----


def test_the_session_log_is_on_by_default_under_xdg_data_home(monkeypatch, tmp_path, capsys):
    """단말 유닛이 이 인자를 안 주므로 기본으로 켜져 있어야 단말이 기록을 남긴다."""
    fake_interp(monkeypatch)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic"]))
    try:
        assert device._session_log is not None
        assert device._session_log.path == tmp_path / "data" / "e111" / "session.db"
    finally:
        device.close()
    assert "대화 기록:" in capsys.readouterr().err


def test_an_empty_session_db_turns_the_log_off(monkeypatch):
    fake_interp(monkeypatch)
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--session-db", ""]))
    assert device._session_log is None


def test_a_given_session_db_path_is_used(monkeypatch, tmp_path):
    fake_interp(monkeypatch)
    path = tmp_path / "여기" / "s.db"
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--session-db", str(path)]))
    try:
        assert device._session_log.path == path
    finally:
        device.close()


def test_a_session_db_that_cannot_be_made_still_starts_the_device(monkeypatch, tmp_path, capsys):
    """기록이 없는 것과 단말이 안 뜨는 것은 다르다."""
    fake_interp(monkeypatch)
    (tmp_path / "file").write_text("x")
    bad = tmp_path / "file" / "s.db"

    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--session-db", str(bad)]))

    assert device is not None and device._session_log is None
    assert "대화 기록 파일을 못 만들었다" in capsys.readouterr().err


def test_without_mic_there_is_no_session_log_file(tmp_path, monkeypatch):
    """가짜 B 회차는 DeviceB 가 없어 기록도 없다. 파일을 만들지 않는다."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert main._device(main.parse_args(["--name", "ssafy-02"])) is None
    assert not (tmp_path / "data").exists()


def test_a_session_db_path_with_a_tilde_goes_to_the_home(monkeypatch, tmp_path):
    """backend.env 에서 온 '~/…' 는 셸이 안 풀어 준다. 안 풀면 작업 폴더에 「~」 폴더가 생긴다."""
    fake_interp(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--session-db", "~/e111/s.db"]))
    try:
        assert device._session_log.path == tmp_path / "e111" / "s.db"
    finally:
        device.close()


def test_session_db_without_mic_says_it_is_not_used(capsys):
    """--mic-wav · --play 와 같이 조용히 지나가지 않는다."""
    assert main._device(main.parse_args(["--name", "ssafy-02", "--session-db", "/tmp/x.db"])) is None
    assert "--session-db 는 --mic 과 같이" in capsys.readouterr().err



# ---- 상태 LED (S15P31E111-174) ----

# 설정 파일 → 설정 오류인가. 깨졌거나 값이 틀린 파일만이다 - 없는 파일은 첫 부팅이지 오류가 아니다
CONFIG_ERROR = {"none": False, "role": False, "both": False, "broken": True, "bad_value": True}


def test_the_config_error_table_covers_every_file():
    assert set(CONFIG_ERROR) == set(CONFIG_FILES)


@pytest.mark.parametrize("file_kind", sorted(CONFIG_ERROR))
def test_a_broken_config_file_is_a_config_error_and_the_backend_still_starts_with_a_name(tmp_path, file_kind):
    config = write_config(tmp_path, file_kind)

    # 깨진 파일에도 멈추지 않는다 - 번호를 --name 으로 줄 때만이다. 파일의 device_id 도 같이 버려지기 때문이다
    args = main.parse_args(["--name", "ssafy-03", "--config", str(config)])

    assert args.config_error is CONFIG_ERROR[file_kind]


def test_a_misspelled_role_in_the_file_is_a_config_error(tmp_path):
    config = tmp_path / "device.json"
    config.write_text(json.dumps({"schema": 1, "role": "moderater", "lang": "ko"}), encoding="utf-8")

    assert main.parse_args(["--name", "ssafy-03", "--config", str(config)]).config_error is True


def test_the_status_led_rides_on_device_b_only_with_gpio(monkeypatch, tmp_path):
    from device.gpio_led import StatusLed

    fake_interp(monkeypatch)
    config = write_config(tmp_path, "broken")
    with_gpio = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--gpio", "--config", str(config)]))
    without = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--config", str(config)]))

    assert (with_gpio._make_led, with_gpio._config_error) == (StatusLed, True)
    assert without._make_led is None, "--gpio 없이 핀을 잡으면 노트북에서 띄운 회차가 핀 공장을 찾는다"


def test_a_and_b_get_the_same_event_log(tmp_path, monkeypatch):
    """A 와 B 가 같은 EventLog 하나에 쓴다. 따로 만들면 락이 둘이라 표준 출력에서 줄이 섞인다 (S15P31E111-183)."""
    fake_interp(monkeypatch)
    args = main.parse_args(["--name", "ssafy-02", "--role", "moderator", "--lang", "ko", "--mic", "--log", "--log-text",
                            "--bundle", str(tmp_path / "없는-번들"), "--common", str(tmp_path / "없음.json"),
                            "--http-port", str(free_port())])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        seen["node"], seen["device"] = log, device._log
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert seen["node"] is seen["device"]
    assert seen["node"].enabled and seen["node"].keep_text


def test_without_the_log_flag_nothing_is_written(tmp_path, monkeypatch):
    fake_interp(monkeypatch)
    args = main.parse_args(["--name", "ssafy-02", "--role", "moderator", "--lang", "ko", "--mic",
                            "--bundle", str(tmp_path / "없는-번들"), "--common", str(tmp_path / "없음.json"),
                            "--http-port", str(free_port())])
    seen = {}

    async def fake_run(_got, device=None, buttons=None, log=None):
        seen["log"] = log
        device.close()

    monkeypatch.setattr(main.node, "run", fake_run)
    asyncio.run(main._run(args))
    assert not seen["log"].enabled and not seen["log"].keep_text


def test_past_picks_are_read_from_the_session_log_and_a_new_pick_reaches_that_languages_suggester(tmp_path, monkeypatch):
    """밑줄 후보에서 고른 것을 기억한다 (S15P31E111-239). 켤 때 대화 기록의 picked 행을 언어별로 넘기고(다시 켜도 기억),
    켠 뒤에 고르면 그 언어의 밑줄 찾기에 바로 알린다. 고른 기록을 파일에 남기는 것은 DeviceB 의 일이라 여기서 안 본다."""
    import sys

    from device.session_log import SessionLog

    db = tmp_path / "session.db"
    log = SessionLog(db)
    log.started("s-1")
    for heard, term, lang in [("트레인", "크레인", "ko"), ("트레인", "크레인", "ko"), ("트레인", "포크레인", "ko"), ("train", "crane", "en")]:
        log.add("picked", "s-1", lang=lang, text=term, heard=heard)
    assert log.close()

    fake_interp(monkeypatch)
    made = {}

    class Suggester:
        def __init__(self, lang, picks):
            self.lang, self.loaded, self.added = lang, sorted(picks), []

        def add_pick(self, heard, term):
            self.added.append((heard, term))

    def load(lang, paths, picks=()):
        made[lang] = Suggester(lang, picks)
        return made[lang]

    monkeypatch.setattr(sys.modules["interp.asr.suggest"], "load_suggester", load)
    device = main._device(main.parse_args(["--name", "ssafy-02", "--mic", "--session-db", str(db)]))
    try:
        assert made["ko"].loaded == [("트레인", "크레인", 2), ("트레인", "포크레인", 1)]
        assert made["en"].loaded == [("train", "crane", 1)]

        device._picked("트래인", "타워크레인", "ko")       # 화면에서 후보를 골랐다 (device_b.py _on_suggest 가 부른다)
        device._picked("무엇", "something", "ja")        # 밑줄 찾기가 없는 언어 - 조용히 지나간다
        assert made["ko"].added == [("트래인", "타워크레인")] and made["en"].added == []
    finally:
        device.close()


def test_without_a_session_log_there_are_no_past_picks(monkeypatch):
    fake_interp(monkeypatch)
    assert main._picks("") == []
