# test_screen_ws.py: 화면 앱이 붙는 WebSocket 서버 시험 (S15P31E111-163 · -178)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests/test_screen_ws.py -q
#
# **진짜 aiohttp 서버를 띄우고 진짜 WebSocket 으로 붙는다.** 흉내 낸 연결로 재면 이 파일이
# 막으려는 것(순서가 뒤집히나 · 끝내기가 늘어지나 · 끊긴 화면에 쓰려 드나)이 전부 빠진다.
# 포트는 0 으로 띄운다 - 비어 있는 것을 OS 가 골라 준다. 8000 을 쓰면 진짜 백엔드와 부딪힌다.
#
# 시험에 asyncio 플러그인을 안 쓴다 (backend/requirements-dev.txt 에 없다). 한 시험이
# asyncio.run 하나를 돌리는 모양이다 - backend/tests/test_httpd.py 와 같다.

import asyncio
import base64
import io
import logging
import json
import pathlib
import re
import threading
import time

import pytest
from aiohttp import ClientSession, web

import httpd
from contract.eventlog import EventLog
from contract.events import (
    ButtonIntent,
    ButtonPress,
    CommandResult,
    DeviceState,
    DeviceStatus,
    EndReason,
    FloorView,
    MicClose,
    MicOpen,
    Play,
    RejectReason,
    ScreenGrant,
    ScreenRevoke,
    ScreenSessionEnd,
    ScreenSessionStart,
    ScreenToggle,
    SessionEnded,
    SessionStarted,
)
from device import screen_ws
from device.screen_ws import COMMANDS, MODERATOR, PARTICIPANT, SCREEN_TYPES, SUGGEST_COMMANDS, V, ScreenServer, to_event

ME = "ssafy-01"
OTHER = "ssafy-02"
WAIT_S = 2.0  # 메시지 하나를 기다리는 한도. 넘으면 시험이 걸려 있지 않고 **터진다**


@pytest.fixture(autouse=True)
def slow_tick(monkeypatch):
    """주기 전송을 한참 뒤로 민다. 안 밀면 1초 타이머가 다른 시험의 메시지 사이에 끼어들어,
    **셈이 맞는 회차와 안 맞는 회차가 시계에 따라 갈린다.**

    ⚠️ 주기 전송 자체를 보는 시험은 제가 다시 당겨 쓴다. 그 시험이 없으면 이 파일은
       주기 전송을 **한 번도 안 보고** 통과한다.
    """
    monkeypatch.setattr("device.screen_ws.TICK_S", 60.0)


# ---- 사건 만들기 ----


def state(status=DeviceStatus.IDLE, has_requests=False, moderator=None):
    return DeviceState(status, has_requests, moderator)


def view(**kw):
    """FloorView 하나. 안 준 칸은 "아무 일도 없다" 값이다."""
    fields = dict(session_id=None, speaker=None, turn=0, queue=(), online=(), offline=(),
                  leaving=(), warnings=(), ended=None, reason=None)
    fields.update(kw)
    return FloorView(**fields)


def server(role=MODERATOR, lang="ko", silence=None, configured=True):
    return ScreenServer(ME, role, lang, configured=configured, silence_elapsed=(lambda: silence))


# ---- 띄우고 붙기 ----


class Run:
    """한 시험이 쓰는 판. scenario 안에서 화면을 붙이고 사건을 밀어 넣는다."""

    def __init__(self, screen_server):
        self.server = screen_server
        self.sent = []  # 화면 서버가 A 에 올린 것 (to_control 이 받은 것)
        self.url = None

    async def open(self, session, name=""):
        """화면 하나를 붙인다. 붙자마자 오는 것은 **읽지 않고** 둔다 - 읽는 것은 시험이 정한다."""
        return await session.ws_connect(self.url + ("?screen=" + name if name else ""))

    def push(self, *events):
        """A → B 사건을 B 가 넘기듯 넘긴다."""
        for event in events:
            self.server.handle(event)


def serve(screen_server, scenario, *, with_httpd=None):
    """서버를 띄우고 scenario(run, session) 를 돌린 뒤 닫는다. scenario 가 돌려준 것을 준다.

    with_httpd 를 주면 **화면 앱을 내주는 진짜 HTTP 서버**(httpd.start)에 달아 띄운다 -
    같은 포트에 /ws 가 더 달리는지를 보는 회차다. 안 주면 빈 aiohttp 앱에 단다.
    """
    run = Run(screen_server)

    async def main():
        if with_httpd is not None:
            runner = await httpd.start(with_httpd, port=0, host="127.0.0.1",
                                       log=lambda _line: None, ws=screen_server.attach)
        else:
            app = web.Application()
            screen_server.attach(app)
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        run.url = f"http://127.0.0.1:{port}/ws"
        run.base = f"http://127.0.0.1:{port}"
        screen_server.start(run.sent.append)
        try:
            async with ClientSession() as session:
                return await scenario(run, session)
        finally:
            screen_server.close()
            await runner.cleanup()

    return asyncio.run(main())


async def take(ws, count=1):
    """메시지를 count 개 받는다. 안 오면 **기다리다 터진다** - 걸려 있는 시험을 만들지 않으려고."""
    got = []
    for _ in range(count):
        got.append(await asyncio.wait_for(ws.receive_json(), WAIT_S))
    return got


async def kinds(ws, count=1):
    return [body["type"] for body in await take(ws, count)]


async def collect_until_quiet(ws, seconds=0.3):
    """조용해질 때까지 받아 버린다. 몇 장이 오는지가 시험의 주제가 아닐 때 쓴다."""
    got = []
    while True:
        body = await nothing_or(ws, seconds)
        if body is None:
            return got
        got.append(body)


async def nothing_or(ws, seconds=0.2):
    """이 동안 온 것 하나, 안 오면 None."""
    try:
        return await asyncio.wait_for(ws.receive_json(), seconds)
    except asyncio.TimeoutError:
        return None


async def nothing_more(ws, seconds=0.3):
    """이 동안 아무것도 안 와야 한다. 오면 그 봉투를 보이며 터진다."""
    try:
        body = await asyncio.wait_for(ws.receive_json(), seconds)
    except asyncio.TimeoutError:
        return
    pytest.fail(f"올 것이 없는데 왔다: {body}")


# ---- 붙자마자 (계약 §3 "접속 직후") ----


def test_a_new_screen_gets_the_device_info_first():
    """아직 A 에게서 아무것도 못 받았어도 이 단말이 무엇인지는 보낸다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            return await take(ws)

    got = serve(server(role=PARTICIPANT, lang="en"), scenario)
    assert got == [{"type": "device.info", "v": V,
                    "payload": {"deviceNo": ME, "role": PARTICIPANT, "lang": "en", "configured": True}}]


def test_audio_device_state_is_left_out_while_nobody_watches_the_card():
    """카드를 안 보는 회차(감시가 없다 · /proc/asound 가 없다)에는 audio 칸째로 뺀다 - 「있다」로 채우지 않는다 (-218)."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            return await take(ws)

    got = serve(server(), scenario)
    assert "audio" not in got[0]["payload"]


def test_a_missing_audio_device_goes_out_on_device_info_and_only_when_it_changes():
    """감시 스레드가 빠짐을 알리면 붙은 화면에 device.info 를 다시 민다 (S15P31E111-218). 같은 값이면 다시 안 민다."""
    screen = server()
    sent_from = []

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # 붙자마자 오는 device.info

            def from_watch_thread(present):
                sent_from.append(threading.current_thread().name)
                screen.audio(present)

            for present in (False, False, True):
                t = threading.Thread(target=from_watch_thread, args=(present,), name="device-b-card")
                t.start()
                t.join()
            got = [await take(ws), await take(ws)]
            await nothing_more(ws)
        async with await run.open(session) as ws:
            got.append(await take(ws))  # 새로 붙은 화면도 지금 값을 받는다
        return got

    got = serve(screen, scenario)
    assert [g[0]["payload"]["audio"] for g in got] == ["missing", "ok", "ok"]
    assert all(g[0]["type"] == "device.info" for g in got)
    assert sent_from == ["device-b-card"] * 3


def test_audio_device_state_set_before_start_is_kept_for_the_first_screen():
    """루프가 서기 전(start 전)에 감시가 먼저 알려도 값을 들고 있다가 붙는 화면에 준다."""
    screen = server()
    screen.audio(False)

    async def scenario(run, session):
        async with await run.open(session) as ws:
            return await take(ws)

    assert serve(screen, scenario)[0]["payload"]["audio"] == "missing"


def test_device_info_carries_configured_as_given():
    """configured 는 받은 대로 싣는다. 판정은 main.py 가 한다 (device/configured.py, S15P31E111-190)."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            return await take(ws)

    got = serve(server(configured=False), scenario)
    assert got[0]["payload"]["configured"] is False


def test_configured_is_false_unless_given():
    """⚠️ 판정을 안 넘긴 자리는 false 다. 빠뜨린 자리를 「설정됨」으로 덮지 않는다."""
    assert ScreenServer(ME, MODERATOR, "ko").configured is False


def test_a_new_screen_is_resent_the_state_b_was_holding():
    """⚠️ A 는 값이 바뀔 때만 B 를 부른다. 화면이 끊겼다 붙는 사이에는 아무것도 안 온다 -
    B 가 마지막으로 받은 것을 들고 있다가 여기서 다시 민다."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.IDLE, moderator=ME), view(session_id="s-1", speaker=OTHER, turn=7),
                 SessionStarted("s-1"))
        async with await run.open(session) as ws:  # 사건이 다 지나간 **뒤에** 붙는다
            return await take(ws, 4)

    got = serve(server(), scenario)
    assert [body["type"] for body in got] == [
        "device.info", "floor.state.moderator", "connection.status", "session"]
    assert got[1]["payload"]["currentSpeaker"] == {"deviceNo": OTHER, "role": PARTICIPANT}
    assert got[1]["payload"]["turn"] == 7
    assert got[2]["payload"] == {"status": "ok", "moderatorDeviceNo": ME}  # 진행자 번호도 다시 민다 (-198)
    assert got[3]["payload"] == {"state": "started", "sessionId": "s-1"}


def test_a_participant_device_sends_the_participant_floor_state():
    async def scenario(run, session):
        run.push(state(DeviceStatus.REQUESTING), view(session_id="s-1"))
        async with await run.open(session) as ws:
            return await take(ws, 3)

    got = serve(server(role=PARTICIPANT), scenario)
    assert [body["type"] for body in got] == ["device.info", "floor.state.participant", "connection.status"]
    assert got[1]["payload"]["status"] == "requesting"
    assert "queue" not in got[1]["payload"]  # 대기열은 진행자에게만 보인다 (계약 §5-2)


def test_the_before_session_status_is_renamed_for_the_screen():
    """⚠️ 계약은 session_idle, contract 는 session_wait 다. 옮기는 자리가 화면 서버다."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.SESSION_WAIT), view())
        async with await run.open(session) as ws:
            return await take(ws, 2)

    got = serve(server(role=PARTICIPANT), scenario)
    assert got[1]["payload"]["status"] == "session_idle"


def test_losing_the_moderator_device_sends_connection_lost():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # device.info
            run.push(state(DeviceStatus.DISCONNECTED), view())
            return await take(ws, 2)

    got = serve(server(role=PARTICIPANT), scenario)
    assert got[0]["type"] == "connection.status"
    # ⚠️ retries · lastSeenSec 는 안 보낸다. 진행자를 한 번도 못 봤으니 번호는 null 이다
    assert got[0]["payload"] == {"status": "lost", "moderatorDeviceNo": None}
    assert got[1]["payload"]["status"] == "disconnected"


# ---- 진행자 단말 번호 (S15P31E111-198, connection.status 의 moderatorDeviceNo) ----


@pytest.mark.parametrize("role", [PARTICIPANT, MODERATOR])
def test_the_moderator_device_no_is_null_until_a_moderator_is_known(role):
    """진행자를 모르면 칸을 빼지 않고 null 을 싣는다. 「아직 모른다」도 화면이 그릴 값이다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # device.info
            run.push(state(DeviceStatus.DISCONNECTED))
            return await take(ws)

    got = serve(server(role=role), scenario)
    assert got == [{"type": "connection.status", "v": V,
                    "payload": {"status": "lost", "moderatorDeviceNo": None}}]


@pytest.mark.parametrize("role, moderator", [(PARTICIPANT, OTHER), (MODERATOR, ME)])
def test_the_moderator_device_no_rides_on_connection_status(role, moderator):
    """참여자 단말에는 진행자 단말 번호가, 진행자 단말에는 제 번호가 간다."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.SESSION_WAIT, moderator=moderator), view())
        async with await run.open(session) as ws:  # 붙자마자 미는 묶음에도 실린다
            return await take(ws, 3)

    got = serve(server(role=role), scenario)
    assert got[2] == {"type": "connection.status", "v": V,
                      "payload": {"status": "ok", "moderatorDeviceNo": moderator}}


@pytest.mark.parametrize("role", [PARTICIPANT, MODERATOR])
def test_learning_the_moderator_resends_connection_status(role):
    """처음 알게 되면 다시 보낸다. 연결 상태가 lost → ok 로 바뀌는 그 사건에 같이 실린다 - 한 장이다."""
    mod = OTHER if role == PARTICIPANT else ME

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # device.info
            run.push(state(DeviceStatus.DISCONNECTED), view())
            before = [body for body in await take(ws, 2) if body["type"] == "connection.status"]
            run.push(state(DeviceStatus.SESSION_WAIT, moderator=mod))
            after = await collect_until_quiet(ws)
            return before, [body["payload"] for body in after if body["type"] == "connection.status"]

    before, after = serve(server(role=role), scenario)
    assert [body["payload"] for body in before] == [{"status": "lost", "moderatorDeviceNo": None}]
    assert after == [{"status": "ok", "moderatorDeviceNo": mod}]  # 「ok · 모름」이 먼저 끼지 않는다


@pytest.mark.parametrize("role", [PARTICIPANT, MODERATOR])
def test_a_new_moderator_resends_connection_status_even_if_the_status_is_the_same(role):
    """진행자가 바뀌면 연결 상태가 그대로 ok 여도 다시 보낸다. 바뀐 칸이 번호 하나뿐이다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # device.info
            run.push(state(DeviceStatus.IDLE, moderator=OTHER), view(session_id="s-1"))
            await take(ws, 2)
            run.push(state(DeviceStatus.IDLE, moderator="ssafy-03"))
            got = await collect_until_quiet(ws)
            return [body["payload"] for body in got if body["type"] == "connection.status"]

    assert serve(server(role=role), scenario) == [{"status": "ok", "moderatorDeviceNo": "ssafy-03"}]


def test_losing_the_link_keeps_the_last_moderator_device_no():
    """끊겨도 마지막으로 안 번호를 싣는다. 화면은 「ssafy-02 와 끊김」으로 읽는다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)  # device.info
            run.push(state(DeviceStatus.IDLE, moderator=OTHER), view(session_id="s-1"))
            await take(ws, 2)
            run.push(state(DeviceStatus.DISCONNECTED, moderator=OTHER))
            got = await collect_until_quiet(ws)
            return [body["payload"] for body in got if body["type"] == "connection.status"]

    assert serve(server(role=PARTICIPANT), scenario) == [{"status": "lost", "moderatorDeviceNo": OTHER}]


# ---- ⚠️ 못 채우는 칸은 **칸째로 뺀다** ----


def test_no_field_carries_another_devices_language():
    """임시 값으로 채우면 화면이 그것을 값으로 그린다. 이 단말 언어를 넣으면
    「남이 다 나와 같은 언어」로 보이는데, 통역 단말에서 그보다 나쁜 거짓말이 없다."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.IDLE),
                 view(session_id="s-1", speaker=OTHER, queue=("ssafy-03",), online=("ssafy-03",)))
        async with await run.open(session) as ws:
            return await take(ws, 2)

    got = serve(server(), scenario)
    payload = got[1]["payload"]
    assert "lang" not in payload["currentSpeaker"]
    assert [set(row) for row in payload["queue"]] == [{"deviceNo", "waitingSec"}]
    assert [set(row) for row in payload["devices"]] == [{"deviceNo", "connection"}]
    # 이 단말 언어는 device.info 에만 있다. 거기 것은 **내 언어**라 거짓말이 아니다
    assert got[0]["payload"]["lang"] == "ko"


def test_another_speakers_silence_is_left_out():
    """무음은 말하는 단말이 제 시계로 잰다. 진행자 단말은 남의 경과를 모른다."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.IDLE), view(session_id="s-1", speaker=OTHER))
        async with await run.open(session) as ws:
            return await take(ws, 2)

    got = serve(server(silence=4.2), scenario)
    assert "silenceSec" not in got[1]["payload"]["currentSpeaker"]


def test_the_moderators_own_speech_carries_the_silence_so_far():
    async def scenario(run, session):
        run.push(state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=3))
        async with await run.open(session) as ws:
            return await take(ws, 2)

    got = serve(server(silence=4.25), scenario)
    speaker = got[1]["payload"]["currentSpeaker"]
    assert speaker["role"] == MODERATOR
    assert speaker["silenceSec"] == 4.2  # 소수 한 자리로 줄인다


# ---- 화면 → 백엔드 (계약 §7) ----


@pytest.mark.parametrize("body, expected", [
    ({"type": "floor.grant", "payload": {"deviceNo": OTHER}}, ScreenGrant(OTHER)),
    ({"type": "floor.revoke", "payload": {"deviceNo": OTHER}}, ScreenRevoke(OTHER)),
    ({"type": "session.start"}, ScreenSessionStart()),
    ({"type": "session.end"}, ScreenSessionEnd()),
    ({"type": "floor.moderator_speak", "payload": {"turn": 7}}, ScreenToggle(7)),
    # 참여자 화면 버튼 셋 (S15P31E111-187). 물리 버튼과 같은 사건에 뜻을 싣는다
    ({"type": "floor.request"}, ButtonPress(ButtonIntent.REQUEST, None)),
    ({"type": "floor.cancel"}, ButtonPress(ButtonIntent.CANCEL, None)),
    ({"type": "floor.release"}, ButtonPress(ButtonIntent.RELEASE, None)),  # 지금 화면 앱이 보내는 모양
    ({"type": "floor.release", "payload": {"turn": 4}}, ButtonPress(ButtonIntent.RELEASE, 4)),
    ({"type": "floor.request", "payload": {"turn": 4}}, ButtonPress(ButtonIntent.REQUEST, 4)),
    # turn 은 선택이라 모양이 틀려도 명령은 간다 - 칸만 비운다
    ({"type": "floor.release", "payload": {"turn": True}}, ButtonPress(ButtonIntent.RELEASE, None)),  # ⚠️ bool 은 int 다
    ({"type": "floor.release", "payload": {"turn": "4"}}, ButtonPress(ButtonIntent.RELEASE, None)),
    ({"type": "floor.release", "payload": "4"}, ButtonPress(ButtonIntent.RELEASE, None)),  # payload 가 객체가 아니다
])
def test_a_press_on_the_screen_reaches_control_unchanged(body, expected):
    """⚠️ 여기서 받을지 말지를 가리지 않는다. 판정은 A 가 한다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            await ws.send_json({**body, "v": V, "cmd_id": "c-1"})
            for _ in range(50):  # 루프가 받아 넘길 틈을 준다
                if run.sent:
                    break
                await asyncio.sleep(0.01)
        return list(run.sent)

    assert serve(server(), scenario) == [expected]


@pytest.mark.parametrize("body", [
    {"type": "floor.grant", "payload": {}},  # 대상이 없다
    {"type": "floor.grant", "payload": {"deviceNo": ""}},
    {"type": "floor.moderator_speak", "payload": {"turn": "7"}},  # 숫자가 아니다
    {"type": "floor.moderator_speak", "payload": {"turn": True}},  # ⚠️ bool 은 int 다
    {"type": "screen.explode"},  # 모르는 type
    {"v": V},  # type 이 없다
])
def test_a_command_that_cannot_be_mapped_is_dropped_without_dying(body):
    """계약 §4 「모르는 type 은 조용히 버린다」. 조용히란 **안 죽는다**는 뜻이다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            await ws.send_json({**body, "cmd_id": "c-1"})
            await ws.send_json({"type": "session.start", "v": V, "cmd_id": "c-2"})  # 뒤가 멀쩡한지 본다
            for _ in range(50):
                if run.sent:
                    break
                await asyncio.sleep(0.01)
            await nothing_more(ws, 0.1)  # 버린 것에는 아무 답도 안 돌려준다
        return list(run.sent)

    assert serve(server(), scenario) == [ScreenSessionStart()]


def test_broken_text_does_not_kill_the_server():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            await ws.send_str("{이건 JSON 이 아니다")
            await ws.send_str("[1, 2, 3]")  # 읽히긴 하는데 봉투가 아니다
            await ws.send_json({"type": "session.end", "v": V})
            for _ in range(50):
                if run.sent:
                    break
                await asyncio.sleep(0.01)
        return list(run.sent)

    assert serve(server(), scenario) == [ScreenSessionEnd()]


# ---- 결과 돌려주기 (계약 §7 command.rejected) ----


async def send_and_get_event(run, ws, body):
    """명령 하나를 보내고, 화면 서버가 A 에 올린 **그 객체**를 집어 온다."""
    before = len(run.sent)
    await ws.send_json(body)
    for _ in range(100):
        if len(run.sent) > before:
            return run.sent[-1]
        await asyncio.sleep(0.01)
    pytest.fail("명령이 A 까지 안 갔다")


def test_a_refusal_goes_with_its_reason_to_the_screen_that_asked():
    async def scenario(run, session):
        async with await run.open(session) as one, await run.open(session) as two:
            await take(one)
            await take(two)
            event = await send_and_get_event(
                run, one, {"type": "floor.grant", "v": V, "cmd_id": "c-17", "payload": {"deviceNo": OTHER}})
            run.server.handle(CommandResult(event, False, RejectReason.SPEAKER_BUSY))
            got = await take(one)
            await nothing_more(two, 0.2)  # ⚠️ 누른 적 없는 화면에 거부가 뜨면 안 된다
            return got

    got = serve(server(), scenario)
    assert got == [{"type": "command.rejected", "v": V,
                    "payload": {"cmd_id": "c-17", "reason": "speaker_busy", "deviceNo": OTHER}}]


def test_a_command_without_a_target_carries_no_device_number():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            event = await send_and_get_event(run, ws, {"type": "session.start", "v": V, "cmd_id": "c-2"})
            run.server.handle(CommandResult(event, False, RejectReason.SESSION_ACTIVE))
            return await take(ws)

    got = serve(server(), scenario)
    assert got[0]["payload"] == {"cmd_id": "c-2", "reason": "session_active"}


def test_an_accepted_command_gets_nothing_back():
    """바뀐 값은 FloorView 로 따로 온다 (계약 §7)."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            event = await send_and_get_event(
                run, ws, {"type": "floor.grant", "v": V, "cmd_id": "c-3", "payload": {"deviceNo": OTHER}})
            run.server.handle(CommandResult(event, True, None))
            await nothing_more(ws, 0.2)
            return len(run.server._pending)  # 받아들여도 기다리는 목록에서 **빠져야** 한다

    assert serve(server(), scenario) == 0


def test_two_screens_sending_the_same_command_get_their_own_results():
    """⚠️ 여기가 이 파일의 핵심이다. 화면 조작 다섯은 frozen dataclass 라 **값이 같으면
    해시도 같다.** 사전 키로 맞추면 두 사건이 한 칸으로 합쳐져 첫 화면만 답을 받는다.
    주소(id)로 맞춰도 안 된다 - 앞 명령이 풀리면 다음 객체가 같은 번호를 받는다."""

    same = {"type": "floor.grant", "v": V, "payload": {"deviceNo": OTHER}}

    async def scenario(run, session):
        async with await run.open(session) as one, await run.open(session) as two:
            await take(one)
            await take(two)
            first = await send_and_get_event(run, one, {**same, "cmd_id": "c-A"})
            second = await send_and_get_event(run, two, {**same, "cmd_id": "c-B"})
            assert first == second and first is not second  # 값은 같고 객체는 둘이다
            # 일부러 **나중 것부터** 답한다. 순서로 맞추고 있으면 여기서 어긋난다
            run.server.handle(CommandResult(second, False, RejectReason.NOT_IN_QUEUE))
            run.server.handle(CommandResult(first, False, RejectReason.SPEAKER_BUSY))
            return (await take(one))[0], (await take(two))[0]

    for_one, for_two = serve(server(), scenario)
    assert for_one["payload"] == {"cmd_id": "c-A", "reason": "speaker_busy", "deviceNo": OTHER}
    assert for_two["payload"] == {"cmd_id": "c-B", "reason": "not_in_queue", "deviceNo": OTHER}


@pytest.mark.parametrize("kind, reason", [
    ("floor.request", RejectReason.WRONG_STATE),  # 이미 요청 중인데 또 눌렀다
    ("floor.cancel", RejectReason.WRONG_STATE),  # 이미 대기로 돌아왔는데 취소를 눌렀다
    ("floor.release", RejectReason.STALE_TURN),  # 누를 때 본 발언이 이미 끝났다
])
def test_a_refused_screen_button_goes_back_to_that_screen_only(kind, reason):
    """⚠️ 화면 버튼은 A 가 결과를 하나 돌려준다 (control/node.py on_button). 진행자 조작과
    **같은 길**(_pending · _result)로 돌아가야 한다 - 누른 적 없는 화면에 거부가 뜨면 안 된다.
    버튼 누름에는 대상 단말이 없으니 deviceNo 칸도 없다."""

    async def scenario(run, session):
        async with await run.open(session) as one, await run.open(session) as two:
            await take(one)
            await take(two)
            event = await send_and_get_event(run, one, {"type": kind, "v": V, "cmd_id": "c-9"})
            assert isinstance(event, ButtonPress)
            run.server.handle(CommandResult(event, False, reason))
            got = await take(one)
            await nothing_more(two, 0.2)
            return got, len(run.server._pending)

    got, waiting = serve(server(role=PARTICIPANT), scenario)
    assert got == [{"type": "command.rejected", "v": V, "payload": {"cmd_id": "c-9", "reason": reason.value}}]
    assert waiting == 0


def test_an_accepted_screen_button_gets_nothing_back():
    """받아들인 누름도 기다리는 목록에서 빠져야 한다. 안 빠지면 누를 때마다 PENDING_MAX 를 민다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            event = await send_and_get_event(run, ws, {"type": "floor.request", "v": V, "cmd_id": "c-1"})
            run.server.handle(CommandResult(event, True, None))
            await nothing_more(ws, 0.2)
            return len(run.server._pending)

    assert serve(server(role=PARTICIPANT), scenario) == 0


def test_a_screen_leaving_before_its_result_breaks_nothing():
    """끊긴 화면의 기다리던 명령은 같이 치운다. 다른 화면에 넘겨 주지 않는다 -
    누른 적 없는 사람에게 거부가 뜨면 안 된다."""

    async def scenario(run, session):
        async with await run.open(session) as other:
            await take(other)
            ws = await run.open(session)
            await take(ws)
            event = await send_and_get_event(
                run, ws, {"type": "floor.revoke", "v": V, "cmd_id": "c-9", "payload": {"deviceNo": OTHER}})
            await ws.close()
            for _ in range(100):  # 처리기가 끊김을 알아챌 틈을 준다
                if len(run.server._pending) == 0:
                    break
                await asyncio.sleep(0.01)
            run.server.handle(CommandResult(event, False, RejectReason.NO_SPEAKER))
            await nothing_more(other, 0.2)
            return len(run.server._pending)

    assert serve(server(), scenario) == 0


# ---- 미는 값은 붙은 화면 전부에게 ----


def test_pushed_values_reach_every_screen():
    async def scenario(run, session):
        async with await run.open(session) as one, await run.open(session) as two:
            await take(one)
            await take(two)
            run.push(state(DeviceStatus.IDLE), view(session_id="s-1", turn=2))
            return await kinds(one, 2), await kinds(two, 2)

    for_one, for_two = serve(server(), scenario)
    # ⚠️ 단말 상태가 먼저 와도 발언권 상태는 아직 못 만든다 - FloorView 를 안 받았다.
    #    그래서 연결 상태 하나와 발언권 상태 하나, 둘이다
    assert for_one == for_two == ["connection.status", "floor.state.moderator"]


def test_session_start_and_end_reach_the_screen():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(SessionStarted("s-7"), SessionEnded("s-7"))
            return await take(ws, 2)

    got = serve(server(), scenario)
    assert [body["payload"] for body in got] == [
        {"state": "started", "sessionId": "s-7"}, {"state": "ended", "sessionId": "s-7"}]


def test_an_incoming_utterance_reaches_the_screen():
    """원문을 **즉시** 내린다. 번역문은 뒤따라 간다 - 기다리면 원문이 0.77초 늦는다 (-178).

    ⚠️ willTranslate 가 「번역이 올 것인가」다. 이것이 없으면 **번역이 늦어 아직 안 온 줄**과
       **원래 같은 언어라 영영 안 올 줄**이 화면에서 구별되지 않는다 - -163 이 번역문을 통째로
       미뤘던 까닭이 그것이다.
    """

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="hello", translate=True, voice=None))
            return await take(ws)

    got = serve(server(), scenario)
    assert got[0]["type"] == "utterance"
    assert got[0]["payload"] == {"seq": 1, "fromDeviceNo": OTHER, "fromRole": PARTICIPANT,
                                 "srcLang": "en", "original": "hello", "willTranslate": True}


def test_an_utterance_in_my_own_language_says_no_translation_is_coming():
    """같은 언어면 false 로 간다. 화면이 「번역 중」으로 기다리지 않는다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="ko", text="안녕하세요", translate=False, voice=None))
            return await take(ws)

    got = serve(server(), scenario)
    assert got[0]["payload"]["willTranslate"] is False


def test_handle_gives_back_the_seq_it_put_on_the_utterance():
    """⚠️ B 가 이 값을 쥐고 있다가 번역문에 그대로 싣는다 (device_b.py _Incoming). 발화가 아니면 None 이다."""
    screen = server()
    assert screen.handle(Play(sender=OTHER, turn=3, index=0, lang="en", text="one", translate=True, voice=None)) == 1
    assert screen.handle(Play(sender=OTHER, turn=3, index=1, lang="en", text="two", translate=True, voice=None)) == 2
    assert screen.handle(MicOpen(3, 10.0)) is None


def test_the_translation_follows_clause_by_clause_under_the_same_seq():
    """구가 나올 때마다 한 번씩. **같은 seq** 를 가리키고, 글은 지금까지 옮긴 전부다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="Hello, everyone.", translate=True, voice=None))
            seq = 1
            run.server.translated(seq, "안녕하세요,", False)
            run.server.translated(seq, "안녕하세요, 여러분.", False)
            run.server.translated(seq, "안녕하세요, 여러분.", True)
            return await take(ws, 4)

    got = serve(server(), scenario)
    assert [body["type"] for body in got] == ["utterance", "utterance.translated",
                                              "utterance.translated", "utterance.translated"]
    assert [body["payload"]["seq"] for body in got] == [1, 1, 1, 1]
    assert [body["payload"] for body in got[1:]] == [
        {"seq": 1, "translated": "안녕하세요,", "done": False},
        {"seq": 1, "translated": "안녕하세요, 여러분.", "done": False},
        # ⚠️ stopped 는 **닫는 메시지에만** 붙는다. done=false 는 어떻게 끝났나를 물을 자리가 아니다
        {"seq": 1, "translated": "안녕하세요, 여러분.", "done": True, "stopped": False},
    ]


def test_a_translation_cut_by_a_barge_in_says_so():
    """구가 하나도 안 끝난 채 잘리면 빈 글로 닫힌다. stopped 가 없으면 화면이 그것을
    「번역 결과가 빈 글」로 읽는다 (screen_ws.py 머리, 2026-11-06 노트북 회차)."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="Please stop.", translate=True, voice=None))
            run.server.translated(1, "", True, stopped=True)
            return await take(ws, 2)

    got = serve(server(), scenario)
    assert got[1]["payload"] == {"seq": 1, "translated": "", "done": True, "stopped": True}


def test_a_translation_without_a_seq_is_dropped():
    """원문을 내리다 터진 회차다 (device_b.py handle 의 경계). 그 줄이 화면에 없어 붙을 자리가 없다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.server.translated(None, "어디에도 안 붙는다", True)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="뒤의 것", translate=False, voice=None))
            return await take(ws)

    got = serve(server(), scenario)
    assert got[0]["type"] == "utterance", "버려야 할 번역문이 먼저 나갔다"
    assert got[0]["payload"]["original"] == "뒤의 것"


def test_the_envelope_carries_the_contract_version():
    """봉투마다 판 번호가 실린다 - 화면 앱만 먼저 갱신된 회차를 로그로 잡으려고."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="hello", translate=True, voice=None))
            run.server.translated(1, "안녕", True)
            return await take(ws, 2)

    got = serve(server(), scenario)
    assert [body["v"] for body in got] == [3, 3]


def test_a_participant_device_cannot_tell_the_senders_role():
    """진행자인지 다른 참여자인지 알 길이 없다. 칸째로 뺀다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(Play(sender=OTHER, turn=3, index=0, lang="en", text="hello", translate=True, voice=None))
            return await take(ws)

    got = serve(server(role=PARTICIPANT), scenario)
    assert "fromRole" not in got[0]["payload"]


def test_a_transcribed_sentence_goes_to_both_the_log_and_the_live_text():
    """자기 발화는 MQTT 를 돌아오지 않는다. 이 단말 화면에 띄울 길은 여기뿐이다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)  # 연결 상태 · 발언권 상태
            run.server.spoken(4, "ko", "안녕하세요")
            run.server.spoken(4, "ko", "반갑습니다")
            return await take(ws, 4)

    got = serve(server(role=PARTICIPANT, silence=1.0), scenario)
    assert [body["type"] for body in got] == [
        "utterance", "floor.state.participant", "utterance", "floor.state.participant"]
    assert got[0]["payload"]["fromRole"] == PARTICIPANT and got[0]["payload"]["fromDeviceNo"] == ME
    assert got[0]["payload"]["seq"] == 1 and got[2]["payload"]["seq"] == 2
    # ⚠️ 글자가 흐르지 않고 **문장이 통째로** 늘어난다
    assert got[1]["payload"]["recognizedText"] == "안녕하세요"
    assert got[3]["payload"]["recognizedText"] == "안녕하세요 반갑습니다"


def test_my_own_speech_never_says_a_translation_is_coming():
    """⚠️ 번역은 **듣는 단말**이 한다. 말하는 사람은 제 번역을 모른다 (계약 v3 §5-2).

    여기에 true 가 실리면 화면이 영영 안 오는 번역을 「번역 중」으로 기다린다.
    """

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0))
            run.server.spoken(4, "ko", "안녕하세요")
            return await take(ws)

    got = serve(server(role=PARTICIPANT), scenario)
    assert got[0]["type"] == "utterance"
    assert got[0]["payload"]["willTranslate"] is False


def test_the_live_text_empties_when_the_next_turn_starts():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)
            run.server.spoken(4, "ko", "먼저 한 말")
            await take(ws, 2)
            # 다음 발언. ⚠️ 발언권 쪽은 **마이크 열기를 먼저** 보낸다 (control/device_link.py sync)
            run.push(MicOpen(5, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=5))
            return await take(ws)

    got = serve(server(role=PARTICIPANT, silence=1.0), scenario)
    assert "recognizedText" not in got[0]["payload"]


def test_the_end_reason_stays_on_the_screen():
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.IDLE),
                     view(session_id="s-1", turn=5, ended=OTHER, reason=EndReason.BARGE_IN))
            return await take(ws, 2)

    got = serve(server(role=PARTICIPANT), scenario)
    assert got[1]["payload"]["lastEndReason"] == "barge_in"


def test_the_live_text_sits_in_one_place_only():
    """⚠️ 받아 적힌 글과 무음 경과가 붙는 자리가 **서로 다르다** (계약 §5-3) -
    무음은 지금 발언자 칸 안, 글은 맨 위다. 둘 다 안쪽에 넣었다가 글이 두 군데로 나갔다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)
            run.server.spoken(4, "ko", "한 문장")
            return await take(ws, 2)

    got = serve(server(silence=3.0), scenario)
    payload = got[1]["payload"]
    assert payload["recognizedText"] == "한 문장"
    assert payload["currentSpeaker"] == {"deviceNo": ME, "role": MODERATOR, "silenceSec": 3.0}


def test_the_session_clock_is_left_out_until_the_session_runs():
    """⚠️ 세션 시작 사건이 발언권 상태보다 **먼저** 온다. 들고 있는 시각만 보면
    「세션 없음인데 경과는 0초」가 한 번 나간다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.IDLE), view())  # 아직 세션 전
            await take(ws, 2)
            run.push(SessionStarted("s-1"))  # 세션 사건이 먼저
            await take(ws)
            before = await nothing_or(ws)
            run.push(view(session_id="s-1"))  # 발언권 상태가 뒤따른다
            return before, (await take(ws))[0]["payload"]

    before, after = serve(server(), scenario)
    assert before is None  # 세션 사건 하나로는 발언권 상태가 다시 안 나간다
    assert after["session"] == "running" and after["sessionElapsedSec"] == 0


def test_the_connection_status_is_sent_only_when_it_changes():
    """⚠️ A 는 대기열만 바뀌어도 단말 상태를 다시 보낸다. 그때 연결 상태는 그대로다 -
    흘려보내면 같은 줄이 회의 내내 쌓인다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.IDLE, moderator=ME), view(session_id="s-1"))
            first = await kinds(ws, 2)
            run.push(state(DeviceStatus.IDLE, has_requests=True, moderator=ME))  # 대기열만 바뀌었다. 진행자도 그대로다
            second = await kinds(ws, 1)
            await nothing_more(ws, 0.2)
            run.push(state(DeviceStatus.DISCONNECTED, moderator=ME))  # 이번에는 진짜로 바뀐다
            return first, second, await kinds(ws, 2)

    first, second, third = serve(server(), scenario)
    assert first == ["connection.status", "floor.state.moderator"]
    assert second == ["floor.state.moderator"]  # 연결 상태는 안 따라온다
    assert third == ["floor.state.moderator", "connection.status"]


def test_the_queue_carries_arrival_order_and_waiting_time():
    """기다린 시간은 **B 가 제 시계로** 잰다 - A 가 넘기는 묶음에 시각이 없다."""
    clock = [100.0]
    screen_server = ScreenServer(ME, MODERATOR, "ko", now=lambda: clock[0])

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.IDLE), view(session_id="s-1", queue=("ssafy-02",)))
            await take(ws, 2)
            clock[0] = 112.0
            run.push(view(session_id="s-1", queue=("ssafy-02", "ssafy-03")))  # 하나가 더 섰다
            return await take(ws)

    got = serve(screen_server, scenario)
    assert got[0]["payload"]["queue"] == [
        {"deviceNo": "ssafy-02", "waitingSec": 12},  # ⚠️ 먼저 선 사람의 시계가 0 으로 안 돌아간다
        {"deviceNo": "ssafy-03", "waitingSec": 0},
    ]


def test_the_device_list_carries_both_connected_and_lost():
    async def scenario(run, session):
        run.push(state(DeviceStatus.IDLE),
                 view(session_id="s-1", online=("ssafy-02",), offline=("ssafy-03",)))
        async with await run.open(session) as ws:
            return await take(ws, 2)

    got = serve(server(), scenario)
    assert got[1]["payload"]["devices"] == [
        {"deviceNo": "ssafy-02", "connection": "ok"},
        {"deviceNo": "ssafy-03", "connection": "lost"},
    ]


# ---- 주기 전송 (계약 §5 "보내는 시점") ----


def test_the_floor_state_repeats_every_second_only_while_speaking(monkeypatch):
    """발언 중이 아닐 때 주기 전송이 있으면 화면이 안 쉰다. ⚠️ 「0 이 나올 수 있는 조건인가」를
    보려고 **발언 중 회차에서 먼저 센다** - 거기서 0 이면 시계가 아예 안 도는 것이다."""
    monkeypatch.setattr("device.screen_ws.TICK_S", 0.05)

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)
            ticks = await kinds(ws, 3)  # 주기 전송만 남았다
            run.push(state(DeviceStatus.IDLE), view(session_id="s-1", turn=4))
            await take(ws, 2)  # 상태가 바뀌어서 오는 둘 (연결 상태는 그대로라 안 온다)
            await nothing_more(ws, 0.3)  # ⚠️ 그 뒤로는 **안 온다**
            return ticks

    assert serve(server(role=PARTICIPANT, silence=2.0), scenario) == ["floor.state.participant"] * 3


# ---- 끝내기 ----


def test_closing_is_quick_even_with_screens_attached():
    """⚠️ 붙어 있는 WebSocket 처리기를 안 닫으면 서버를 내릴 때 그것을 기다린다.
    단말에 주어진 시간은 **5초**다 (끝내라는 신호부터 프로세스가 죽기까지)."""
    screen_server = server()

    async def scenario(run, session):
        sockets = [await run.open(session) for _ in range(5)]
        for ws in sockets:
            await take(ws)
        started = time.monotonic()
        screen_server.close()  # B 의 close() 가 하는 일
        for ws in sockets:
            await asyncio.wait_for(ws.receive(), WAIT_S)  # 닫힘이 온다
        return time.monotonic() - started, [ws.closed for ws in sockets]

    took_s, closed = serve(screen_server, scenario)
    assert all(closed)
    assert took_s < 1.0, f"화면 다섯을 닫는 데 {took_s:.2f}초 걸렸다"


async def deaf_screen(host, port):
    """손으로 WebSocket 악수만 하고 **그 뒤로 한 마디도 안 하는** 연결.

    멈춘 브라우저가 이렇게 보인다 - 연결은 살아 있는데 닫겠다는 말에 답을 안 한다.
    aiohttp 클라이언트로는 못 만든다. 그쪽은 닫기에 꼬박꼬박 답한다.
    """
    reader, writer = await asyncio.open_connection(host, port)
    writer.write(
        b"GET /ws HTTP/1.1\r\n"
        b"Host: localhost\r\n"
        b"Upgrade: websocket\r\n"
        b"Connection: Upgrade\r\n"
        b"Sec-WebSocket-Key: " + base64.b64encode(b"0123456789abcdef") + b"\r\n"
        b"Sec-WebSocket-Version: 13\r\n\r\n"
    )
    await writer.drain()
    head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), WAIT_S)
    assert head.startswith(b"HTTP/1.1 101"), head[:60]  # 악수가 섰다. 여기부터 벙어리다
    return writer


def test_a_screen_that_never_answers_does_not_hold_up_the_shutdown():
    """스토리의 「확인하지 않은 것」에 적혀 있던 회차다 - 멀쩡한 화면으로만 재 봤었다.

    ⚠️ **늘어지는 것을 못 봤다.** 닫을 때 상대의 답을 기다리는 한도를 10초로 둬도 0.3초에
       끝났다 (2026-11-05 대조군). 그래서 이 시험은 「고친 것을 지키는 자리」가 아니라
       **답이 없는 화면이 붙어 있어도 빠르다는 사실**을 적어 두는 자리다.
    ⚠️ 이 흉내가 멈춘 브라우저와 다른 점 - 여기 연결은 커널이 TCP 응답은 해 준다.
       기계가 통째로 멎어 패킷이 사라지는 회차는 이것으로 안 잰다.
    """
    screen_server = server()

    async def main():
        app = web.Application()
        screen_server.attach(app)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        screen_server.start(lambda _event: None)
        deaf = [await deaf_screen("127.0.0.1", port) for _ in range(3)]
        await asyncio.sleep(0.2)  # 셋 다 붙을 틈
        assert len(screen_server._screens) == 3  # ⚠️ 안 붙었으면 아래 숫자는 아무것도 안 잰 것이다
        started = time.monotonic()
        # ⚠️ **B 의 close() 를 안 거친다.** 거기서 닫는 것은 기다리지 않는 작업이라 어차피 빨리
        #    돌아온다 - 늘어지는 자리는 서버를 내리는 쪽(on_shutdown)이고, 거기는 **기다린다**
        await runner.cleanup()
        took_s = time.monotonic() - started
        for writer in deaf:
            writer.close()
        return took_s

    took_s = asyncio.run(main())
    assert took_s < 5.0, f"답 없는 화면 셋에 {took_s:.2f}초 걸렸다 - 단말에 주어진 시간이 5초다"


def test_the_shutdown_signal_only_asks_and_does_not_wait():
    """⚠️ 여기서 기다려도 시한이 안 묶인다 - aiohttp 는 이 신호를 부른 **뒤에** 처리기가
    끝나기를 따로 기다린다 (BaseRunner.cleanup 의 Server.shutdown). 앞서 여기에 2초를 걸어
    두고 「시한을 묶었다」고 적었던 것이 틀렸다. 묶는 자리는 httpd.start 의 cleanup_s 다
    (backend/tests/test_httpd.py 가 거기를 잰다).

    그래서 여기서 보는 것은 **닫으라고 걸어 두고 바로 돌아오는가**다.
    """
    screen_server = server()

    class StuckSocket:
        closed = False

        async def close(self):
            await asyncio.sleep(3600)  # 영영 안 끝난다

    async def main():
        from device.screen_ws import _Screen

        screen = _Screen(StuckSocket(), "멎은 화면")
        screen_server._screens.append(screen)
        screen_server._loop = asyncio.get_running_loop()
        started = time.monotonic()
        await screen_server._shutdown(None)
        return time.monotonic() - started, screen.closing, len(screen_server._closers)

    took_s, asked, held = asyncio.run(main())
    assert took_s < 0.5, f"닫는 일을 기다렸다 ({took_s:.2f}초)"
    assert (asked, held) == (True, 1)  # ⚠️ 안 기다린다고 **안 거는** 것은 아니다


def test_taking_the_server_down_alone_still_closes_the_sockets():
    """close() 를 안 거치고 서버만 내리는 길(시험 · 예외)도 막는다 - on_shutdown 이 받는다."""
    screen_server = server()

    async def main():
        app = web.Application()
        screen_server.attach(app)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        screen_server.start(lambda _event: None)
        async with ClientSession() as session:
            ws = await session.ws_connect(f"http://127.0.0.1:{port}/ws")
            await take(ws)
            started = time.monotonic()
            await runner.cleanup()  # ⚠️ screen_server.close() 를 **안 부른다**
            return time.monotonic() - started

    assert asyncio.run(main()) < 2.0


# ---- 화면 앱을 내주는 서버와 같은 포트 ----


def test_the_screen_attaches_to_the_same_port_that_served_it(tmp_path):
    """계약 §3: 화면 앱이 **자기를 내려받은 주소 그대로** ws 로 바꿔 붙는다.
    ⚠️ 정적 라우트보다 **뒤에** 달아도 걸린다 - aiohttp 가 주소를 긴 쪽부터 찾는다."""
    bundle = tmp_path / "dist"
    bundle.mkdir()
    (bundle / "index.html").write_text("<!doctype html>화면 앱", encoding="utf-8")
    (bundle / "ws").write_text("이 파일이 아니라 WebSocket 이 받아야 한다", encoding="utf-8")

    async def scenario(run, session):
        async with session.get(run.base + "/") as page:
            served = await page.text()
        async with await run.open(session) as ws:
            return served, (await take(ws))[0]["type"]

    served, first = serve(server(), scenario, with_httpd=bundle)
    assert "화면 앱" in served
    assert first == "device.info"


# ---- 밀린 메시지 ----


def test_a_screen_that_cannot_keep_up_does_not_grow_memory():
    """백엔드가 한 화면 때문에 들고 있는 양은 한도까지다.

    ⚠️ 이 통이 **버려도 되는 자리라서** 있는 것이 아니다. 차면 그 화면을 끊는데
    (test_a_screen_that_falls_too_far_behind_is_cut_off), 끊는 일이 끝날 때까지
    미는 값이 더 들어와도 안 자라야 해서 있다.
    """
    from device.screen_ws import OUT_MAX, _Screen

    class Dummy:
        closed = False

    screen = _Screen(Dummy(), "화면1")

    async def main():
        for i in range(OUT_MAX + 20):
            screen.put({"n": i})
        return screen.out.qsize(), screen.dropped, screen.out.get_nowait()

    size, dropped, oldest = asyncio.run(main())
    assert size == OUT_MAX
    assert dropped == 20
    assert oldest == {"n": 20}  # ⚠️ **오래된 것부터** 버린다. 최신이 남아야 화면이 따라잡는다


def test_a_screen_that_falls_too_far_behind_is_cut_off():
    """⚠️ 버리고 이어 가지 않는다. **발화 자막과 명령 거부는 한 번뿐이라** 조용히 버리면
    받아 적힌 줄이 영영 사라지고, 거부가 버려진 쪽이면 누른 사람은 버튼이 아무 일도 안 한
    것으로 본다. 끊으면 화면이 다시 붙어 상태를 받는다 - **빈 자리가 생긴 것이 보인다.**"""
    from device.screen_ws import OUT_MAX

    screen_server = server()

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            # 읽지 않고 통만 채운다. 쓰는 작업이 한 개를 집어 갈 수 있어 넉넉히 민다
            for i in range(OUT_MAX * 3):
                run.server.handle(SessionStarted(f"s-{i}"))
            for _ in range(200):
                if ws.closed or not run.server._screens:
                    break
                await asyncio.sleep(0.01)
            return len(run.server._screens), run.server._slow_gate.total

    left, warned = serve(screen_server, scenario)
    assert left == 0, "못 따라오는 화면이 그대로 붙어 있다"
    assert warned >= 1  # ⚠️ 조용히 끊지 않는다. 안 적으면 자막이 왜 비었는지 아무도 모른다


def test_a_screen_that_stops_answering_is_dropped(monkeypatch):
    """멎은 브라우저 탭은 **끊지도 않고 답도 안 한다.** 심장 박동이 없으면 그 화면이
    붙은 수와 기다리는 명령 칸을 계속 차지한다."""
    monkeypatch.setattr("device.screen_ws.HEARTBEAT_S", 0.3)
    screen_server = server()

    async def main():
        app = web.Application()
        screen_server.attach(app)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        screen_server.start(lambda _event: None)
        writer = await deaf_screen("127.0.0.1", port)
        await asyncio.sleep(0.2)
        attached = len(screen_server._screens)  # ⚠️ 대조군 - 붙긴 했나
        for _ in range(300):
            if not screen_server._screens:
                break
            await asyncio.sleep(0.01)
        left = len(screen_server._screens)
        writer.close()
        await runner.cleanup()
        return attached, left

    attached, left = asyncio.run(main())
    assert attached == 1, "애초에 안 붙었으면 아래 0 은 아무것도 안 잰 것이다"
    assert left == 0, "답 없는 화면이 그대로 남아 있다"


def test_a_late_sentence_does_not_become_the_current_turns_live_text():
    """⚠️ 마이크를 닫은 뒤에 하던 문장 하나가 더 온다 (D-32). 그 문장은 **지난 발언 것**인데
    루프 스레드는 벌써 다음 발언을 받았을 수 있다.

    ⚠️ **세션이 다시 시작되는 회차로 본다.** 발언 번호는 세션이 시작되면 **0 으로 돌아가므로**
       (control/floor.py SessionStart), 「번호가 작으면 지난 것」으로 가르면 여기서 깨진다 -
       새 발언(1)보다 늦게 온 지난 발언(7)이 더 커서 그대로 담기고, 그 뒤 진짜 1번 문장들이
       전부 「늦은 것」으로 버려진다.
    """

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(7, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=7))
            await take(ws, 2)
            run.server.spoken(7, "ko", "지난 세션의 말")
            await take(ws, 2)
            # 세션이 다시 시작됐다. 발언 번호가 7 에서 **1 로 내려간다**
            run.push(MicClose(EndReason.SESSION_END), SessionEnded("s-1"), SessionStarted("s-2"),
                     MicOpen(1, 10.0), state(DeviceStatus.SPEAKING),
                     view(session_id="s-2", speaker=ME, turn=1))
            await collect_until_quiet(ws)
            run.server.spoken(7, "ko", "늦게 온 말")  # ⚠️ 번호가 **더 크지만 지난 것**이다
            late = await take(ws)
            await nothing_more(ws, 0.2)  # 발언권 상태는 다시 안 민다
            run.server.spoken(1, "ko", "새 세션의 말")
            return late, await take(ws, 2)

    late, now = serve(server(role=PARTICIPANT, silence=1.0), scenario)
    # 늦게 온 말도 **자막에는 올린다** - 그 말은 실제로 했다
    assert late[0]["type"] == "utterance" and late[0]["payload"]["original"] == "늦게 온 말"
    assert [b["type"] for b in now] == ["utterance", "floor.state.participant"]
    assert now[1]["payload"]["recognizedText"] == "새 세션의 말"  # 늦게 온 말이 안 섞였다


def test_the_first_message_of_a_turn_carries_no_text_from_the_last_one():
    """⚠️ 발언권 쪽은 **단말 상태를 발언권 상태보다 먼저** 보낸다 (control/device_link.py sync).
    발언권 상태로 글을 비우면, 그 사이에 끼는 단말 상태 한 장이 **앞 발언의 글**을 싣고 나간다.
    마이크 열기가 그 둘보다 먼저 오므로 거기서 비운다.
    """

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)
            run.server.spoken(4, "ko", "앞 발언에서 한 말")
            await take(ws, 2)
            # 다음 발언이 **실제 순서대로** 온다 - 닫기 · 열기 · 단말 상태 · 발언권 상태
            run.push(MicClose(EndReason.SELF), MicOpen(5, 10.0),
                     state(DeviceStatus.SPEAKING, has_requests=True),
                     view(session_id="s-1", speaker=ME, turn=5))
            return await take(ws, 2)

    got = serve(server(role=PARTICIPANT, silence=1.0), scenario)
    assert [b["type"] for b in got] == ["floor.state.participant"] * 2
    assert all("recognizedText" not in b["payload"] for b in got), \
        f"새 발언의 첫 장이 앞 발언의 글을 싣고 나갔다: {got}"


def test_closing_tasks_are_held_until_they_finish():
    """⚠️ asyncio 는 작업을 약한 참조로만 쥔다. 아무도 안 들고 있으면 **도는 중에 거둬질 수 있다.**"""
    screen_server = server()

    class SlowSocket:
        closed = False

        def __init__(self, gate):
            self._gate = gate

        async def close(self):
            await self._gate.wait()

    async def main():
        from device.screen_ws import _Screen

        gate = asyncio.Event()
        screen = _Screen(SlowSocket(gate), "느린 화면")
        screen_server._loop = asyncio.get_running_loop()
        screen_server._close_later(screen_server._loop, screen)
        held = len(screen_server._closers)
        gate.set()
        await asyncio.sleep(0.05)
        return held, len(screen_server._closers), screen.closing

    held, after, closing = asyncio.run(main())
    assert (held, after, closing) == (1, 0, True)  # 끝날 때까지 들고 있다가 놓는다


# ---- 화면과 상관없는 사건 ----


def test_mic_orders_are_not_sent_on_even_though_they_clear_the_text():
    """마이크 지시는 화면에 **나가지 않는다.** 화면이 보는 상태는 단말 상태가 알린다.

    ⚠️ 그래도 **아무 일도 안 하는 것은 아니다** - MicOpen 이 받아 적힌 글을 비운다
    (test_the_first_message_of_a_turn_carries_no_text_from_the_last_one).
    """
    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(3, 10.0), MicClose(EndReason.SELF))
            await nothing_more(ws, 0.2)
            return True

    assert serve(server(), scenario) is True


def test_a_periodic_send_that_blows_up_keeps_ticking(monkeypatch):
    """⚠️ 한 번 터지고 끝나면 그 작업이 죽은 채로 남아, 다시 띄우려는 쪽이 「이미 돌고 있다」고
    본다 - 그 발언 내내 무음 경과와 받아 적힌 글이 **조용히 멈춘다.**"""
    monkeypatch.setattr("device.screen_ws.TICK_S", 0.05)
    screen_server = server(silence=2.0)
    blew = []

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(MicOpen(4, 10.0), state(DeviceStatus.SPEAKING), view(session_id="s-1", speaker=ME, turn=4))
            await take(ws, 2)
            real = screen_server._floor_message

            def once():
                if not blew:
                    blew.append(True)
                    raise RuntimeError("보낼 값을 만들다 터졌다")
                return real()

            screen_server._floor_message = once
            return await kinds(ws, 3)  # 터진 뒤에도 계속 와야 한다

    got = serve(screen_server, scenario)
    assert blew, "터뜨리지도 못했으면 아래 셋은 아무것도 안 잰 것이다"
    assert got == ["floor.state.moderator"] * 3


def test_a_command_sent_without_a_cmd_id_gets_a_refusal_without_one():
    """계약은 명령마다 cmd_id 를 붙이라고 하지만, 안 붙여 보내도 받는다.
    ⚠️ 그때 거부에 `cmd_id: null` 을 실으면 **빈 칸을 값으로 그리게** 된다. 칸째로 뺀다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            event = await send_and_get_event(run, ws, {"type": "session.end", "v": V})  # cmd_id 없이
            run.server.handle(CommandResult(event, False, RejectReason.NO_SESSION))
            return await take(ws)

    got = serve(server(), scenario)
    assert got[0]["payload"] == {"reason": "no_session"}


def test_every_envelope_carries_the_contract_version():
    """양쪽이 같은 이미지에 실리므로 어긋날 일은 드물다. 그래도 넣는 것은
    **화면 앱만 먼저 갱신한 회차를 로그로 잡으려고**다 (계약 §4)."""

    async def scenario(run, session):
        run.push(state(DeviceStatus.IDLE), view(), SessionStarted("s-1"))
        async with await run.open(session) as ws:
            return await take(ws, 4)

    for body in serve(server(), scenario):
        assert body["v"] == V
        assert set(body) == {"type", "v", "payload"}  # 봉투에 다른 칸을 더하지 않는다


def test_only_json_ready_values_are_sent():
    """⚠️ 사건에는 Enum 이 들어 있다 (DeviceStatus · EndReason · RejectReason).
    그대로 실으면 보내는 자리에서 터진다 - 값으로 바꾸는 것은 화면 서버가 한다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.SPEAKING),
                     view(session_id="s-1", speaker=ME, turn=4, queue=(OTHER,),
                          online=(OTHER,), ended=OTHER, reason=EndReason.TIMEOUT))
            got = await take(ws, 2)
            event = await send_and_get_event(run, ws, {"type": "session.end", "v": V, "cmd_id": "c-1"})
            run.server.handle(CommandResult(event, False, RejectReason.NO_SESSION))
            got += await take(ws)
            return got

    for body in serve(server(), scenario):
        json.dumps(body)  # 받아 온 것이라 이미 통과한 셈이지만, 모양이 바뀌면 여기서 걸린다
        assert isinstance(body["type"], str)


def test_a_command_with_a_broken_payload_is_not_logged_as_unknown(caplog):
    """⚠️ 이름은 맞는데 실을 것이 틀린 명령을 「모르는 명령」으로 적으면, 화면 쪽이 **이름을
    틀리게 보낸 줄 알고** 그쪽을 먼저 뒤진다. 실제로 뒤질 자리는 payload 다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            await ws.send_json({"type": "floor.grant", "v": V, "cmd_id": "c-1", "payload": {}})
            await ws.send_json({"type": "screen.explode", "v": V})
            await asyncio.sleep(0.3)
            return True

    with caplog.at_level(logging.INFO, logger="device.screen_ws"):
        serve(server(), scenario)
    lines = [r.getMessage() for r in caplog.records]
    assert [l for l in lines if "명령의 모양이 틀렸다" in l and "floor.grant" in l], lines
    assert not [l for l in lines if "모르는 명령" in l and "floor.grant" in l], lines
    assert [l for l in lines if "모르는 명령" in l and "screen.explode" in l], lines  # 대조군


def test_the_command_names_match_what_the_server_can_map():
    """⚠️ 두 자리가 어긋나면 모양이 틀린 명령이 다시 「모르는 명령」으로 적힌다."""
    from device.screen_ws import COMMANDS

    good = {"floor.grant": {"deviceNo": OTHER}, "floor.revoke": {"deviceNo": OTHER},
            "session.start": {}, "session.end": {}, "floor.moderator_speak": {"turn": 1},
            "floor.request": {}, "floor.cancel": {}, "floor.release": {}}
    assert set(COMMANDS) == set(good)
    for kind, payload in good.items():
        assert to_event({"type": kind, "payload": payload}) is not None, kind


def test_a_slow_screen_after_close_is_not_logged_over_and_over(caplog):
    """close() 뒤에는 닫을 루프가 없다. 깃발을 안 세우면 미는 값마다 같은 줄이 또 적힌다."""
    from device.screen_ws import OUT_MAX, _Screen

    screen_server = server()

    class Dummy:
        closed = False

    async def main():
        screen = _Screen(Dummy(), "화면1")
        screen_server._screens.append(screen)
        screen_server._loop = None  # close() 를 지난 자리
        with caplog.at_level(logging.WARNING, logger="device.screen_ws"):
            for i in range(OUT_MAX * 3):
                screen_server._send(screen, {"n": i})
        return screen.closing, len([r for r in caplog.records if "못 따라와 끊는다" in r.getMessage()])

    closing, lines = asyncio.run(main())
    assert closing is True
    assert lines == 1


def test_the_end_reason_does_not_outlive_the_speech_it_describes():
    """⚠️ 안 지우면 「ssafy-02 발언 끝: 시간 초과」가 **회의 내내** 화면에 남는다.
    누가 말하기 시작하면 지우고, 새 세션에서도 지운다."""

    async def scenario(run, session):
        async with await run.open(session) as ws:
            await take(ws)
            run.push(state(DeviceStatus.IDLE),
                     view(session_id="s-1", turn=5, ended=OTHER, reason=EndReason.TIMEOUT))
            ended = (await take(ws, 2))[1]["payload"]
            run.push(view(session_id="s-1", speaker=OTHER, turn=6))  # 다음 사람이 말한다
            speaking = (await take(ws))[0]["payload"]
            run.push(view(session_id="s-1", turn=6, ended=OTHER, reason=EndReason.SELF))
            await take(ws)
            run.push(SessionStarted("s-2"), view(session_id="s-2", turn=0))
            fresh = (await take(ws, 2))[1]["payload"]
            return ended, speaking, fresh

    ended, speaking, fresh = serve(server(role=PARTICIPANT), scenario)
    assert ended["lastEndReason"] == "timeout"  # ⚠️ 대조군 - 애초에 실리긴 하나
    assert "lastEndReason" not in speaking, speaking
    assert "lastEndReason" not in fresh, fresh


# ---- 다이얼 (S15P31E111-206) ----
# 다이얼 콜백은 gpiozero 스레드에서 온다. 시험은 asyncio.to_thread 로 루프 밖 스레드에서 부른다.


async def _inputs(ws, n):
    """input.* 만 n 개 모은다. 붙자마자 오는 상태 메시지는 건너뛴다."""
    seen = []
    while len(seen) < n:
        body = await asyncio.wait_for(ws.receive_json(), 3)
        if body["type"].startswith("input."):
            seen.append((body["type"], body["v"], body["payload"]))
    return seen


def test_dial_steps_and_select_reach_every_screen_in_order():
    async def scenario(run, session):
        a = await run.open(session, "a")
        c = await run.open(session, "c")
        for ws in (a, c):
            await asyncio.wait_for(ws.receive_json(), 3)  # 붙은 것을 본다
        for step in (1, 1, -1):
            await asyncio.to_thread(run.server.dial, step)
        await asyncio.to_thread(run.server.select)
        return [await _inputs(ws, 4) for ws in (a, c)], list(run.sent)

    out, sent = serve(server(role=PARTICIPANT), scenario)
    want = [("input.dial", 3, {"step": 1}), ("input.dial", 3, {"step": 1}),
            ("input.dial", 3, {"step": -1}), ("input.select", 3, {})]
    assert out == [want, want]  # 화면 둘 다, 돌린 순서대로
    assert sent == []  # A 로는 아무것도 안 간다


def test_dial_with_no_screen_attached_is_dropped():
    async def scenario(run, session):
        await asyncio.to_thread(run.server.dial, 1)  # 붙은 화면이 없다 - 버린다
        await asyncio.to_thread(run.server.select)
        await asyncio.sleep(0)  # 루프에 넘긴 것이 돈다
        a = await run.open(session, "a")
        await asyncio.wait_for(a.receive_json(), 3)
        await asyncio.to_thread(run.server.dial, -1)
        return await _inputs(a, 1)  # 붙기 전 것은 쌓여 있지 않다 - 처음 받는 것이 -1 이다

    assert serve(server(), scenario) == [("input.dial", 3, {"step": -1})]


def test_dial_before_start_and_after_close_is_dropped():
    s = server()
    s.dial(1)  # start() 전 - 루프가 없다. 예외 없이 버린다
    s.select()

    async def scenario(run, session):
        run.server.close()
        await asyncio.to_thread(run.server.dial, 1)  # 닫은 뒤 - 예외 없이 버린다
        await asyncio.to_thread(run.server.select)

    serve(server(), scenario)


# ---- 계측 줄 (S15P31E111-183) ----


async def until(predicate, seconds=WAIT_S):
    end = time.monotonic() + seconds
    while not predicate():
        assert time.monotonic() < end, "기다리던 일이 안 일어났다"
        await asyncio.sleep(0.002)


async def wait_for_sent(run, count=1):
    await until(lambda: len(run.sent) >= count)


def traced(role=MODERATOR):
    out = io.StringIO()
    return ScreenServer(ME, role, "ko", log=EventLog(ME, out)), out


def lines_of(out):
    return [json.loads(x) for x in out.getvalue().splitlines()]


def by_stage(out, stage):
    return [x for x in lines_of(out) if x["stage"] == stage]


def test_a_command_is_a_screen_cmd_line_with_its_cmd_id():
    srv, out = traced()

    async def scenario(run, session):
        srv.handle(SessionStarted("s-1"))
        ws = await run.open(session)
        await ws.send_json({"type": "floor.grant", "v": V, "cmd_id": "c-7", "payload": {"deviceNo": OTHER}})
        await wait_for_sent(run)

    serve(srv, scenario)
    [line] = by_stage(out, "screen_cmd")
    assert line["session"] == "s-1"
    assert line["extra"] == {"cmd_id": "c-7", "kind": "floor.grant", "target": OTHER}


def test_a_command_that_never_reaches_a_says_why():
    """버리는 까닭 둘 (-187 부터 참여자 명령도 A 로 가서 not_yet 은 없다)."""
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json({"type": "floor.grant", "v": V, "cmd_id": "c-2", "payload": {}})
        await ws.send_json({"type": "새 이름", "v": V, "cmd_id": "c-3"})
        await until(lambda: len(by_stage(out, "screen_cmd")) == 2)

    serve(srv, scenario)
    got = {x["extra"]["cmd_id"]: x["extra"]["dropped"] for x in by_stage(out, "screen_cmd")}
    assert got == {"c-2": "bad_shape", "c-3": "unknown"}


def test_a_result_is_a_screen_result_line_with_the_same_cmd_id():
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json({"type": "session.start", "v": V, "cmd_id": "c-1"})
        await ws.send_json({"type": "floor.grant", "v": V, "cmd_id": "c-2", "payload": {"deviceNo": OTHER}})
        await wait_for_sent(run, 2)
        srv.handle(CommandResult(run.sent[0], True, None))
        srv.handle(CommandResult(run.sent[1], False, RejectReason.NOT_IN_QUEUE))

    serve(srv, scenario)
    got = {x["extra"]["cmd_id"]: (x["extra"]["accepted"], x["extra"]["reason"]) for x in by_stage(out, "screen_result")}
    assert got == {"c-1": (True, None), "c-2": (False, "not_in_queue")}


def client_log(*entries, **fields):
    return {"type": "client.log", "v": V, "payload": {"entries": list(entries), **fields}}


def test_client_log_entries_become_lines_and_do_not_reach_a():
    srv, out = traced()
    t_ms = time.time_ns() // 1_000_000 - 500

    async def scenario(run, session):
        srv.handle(SessionStarted("s-1"))
        ws = await run.open(session)
        await ws.send_json(client_log(
            {"ev": "cmd", "t_ms": t_ms, "cmd_id": "c-1", "type": "floor.grant", "device": OTHER},
            {"ev": "state", "t_ms": t_ms + 10, "type": "floor.state.moderator", "status": "running", "turn": 3},
            {"ev": "ws", "t_ms": t_ms + 20, "what": "open", "attempt": 0},
        ))
        await until(lambda: len(lines_of(out)) == 3)
        assert run.sent == []

    serve(srv, scenario)
    cmd, state_, ws_ = by_stage(out, "client_cmd")[0], by_stage(out, "client_state")[0], by_stage(out, "client_ws")[0]
    assert cmd["extra"] == {"client_ms": t_ms, "cmd_id": "c-1", "type": "floor.grant", "device": OTHER}
    assert (state_["session"], state_["turn"]) == ("s-1", 3)
    assert state_["extra"]["status"] == "running"
    assert ws_["extra"]["what"] == "open" and ws_["extra"]["attempt"] == 0


def test_client_log_lines_are_stamped_with_the_time_the_screen_saw_it():
    srv, out = traced()
    t_ms = time.time_ns() // 1_000_000 - 700

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log({"ev": "ws", "t_ms": t_ms, "what": "open"}))
        await until(lambda: lines_of(out))

    serve(srv, scenario)
    [line] = lines_of(out)
    assert abs(line["wall_ms"] - t_ms) <= 2


def test_client_log_keeps_only_known_fields_so_the_text_cannot_slip_in():
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log({"ev": "state", "t_ms": 1, "type": "utterance", "seq": 2, "original": "안전모",
                                       "text": "안전모", "payload": {"original": "안전모"}, "status": "x" * 200}))
        await until(lambda: lines_of(out))

    serve(srv, scenario)
    assert "안전모" not in out.getvalue()
    [line] = lines_of(out)
    assert line["extra"] == {"client_ms": 1, "type": "utterance", "seq": 2, "cut": "status"}, "너무 긴 값도 안 쓴다"


def test_client_log_cuts_a_short_caption_in_any_field_and_names_the_field():
    """글자 수만 보면 64자 아래 자막이 what · reason 같은 칸으로 들어온다 (!116 리뷰 1). 낱말 칸은 정한 낱말만,
    번호 칸은 번호 꼴만 받고, 뺀 칸은 이름만 cut 에 남긴다."""
    srv, out = traced()
    captions = ("안전모 쓰세요", "Wear it.", "Hello", "짧은 자막", "it")

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log({
            "ev": "state", "t_ms": 1, "type": "session", "cmd_id": "c-3", "session_id": "s-1", "from_device": OTHER,
            "what": captions[0], "status": captions[2], "reason": captions[3], "speaker": captions[1],
            "device": captions[4], "seq": "3", "attempt": True, "queue": 2.5,
        }))
        await until(lambda: lines_of(out))

    serve(srv, scenario)
    for caption in captions:
        assert caption not in out.getvalue()
    [line] = lines_of(out)
    assert line["extra"] == {"client_ms": 1, "cmd_id": "c-3", "type": "session", "from_device": OTHER,
                             "session_id": "s-1", "cut": "what,attempt,seq,status,speaker,reason,device,queue"}


def test_client_log_keeps_every_value_the_screen_app_sends():
    """화면 앱(frontend/src/net/clientLog.ts)이 실제로 싣는 값은 하나도 안 잘린다. 잘리면 cut 이 생긴다."""
    srv, out = traced()
    entries = [{"ev": "ws", "t_ms": 1, "what": what, "attempt": 2} for what in ("open", "close")]
    entries += [{"ev": "cmd", "t_ms": 1, "cmd_id": "c-12", "type": kind, "device": OTHER}
                for kind in (*COMMANDS, *SUGGEST_COMMANDS)]
    entries += [{"ev": "state", "t_ms": 1, "type": "floor.state.participant", "status": status, "speaker": OTHER}
                for status in ("session_idle", "idle", "requesting", "speaking", "disconnected")]
    entries += [{"ev": "state", "t_ms": 1, "type": "floor.state.moderator", "status": status, "speaker": None,
                 "turn": 3, "queue": 0} for status in ("running", "none")]
    entries += [{"ev": "state", "t_ms": 1, "type": "connection.status", "status": status} for status in ("ok", "lost")]
    entries += [{"ev": "state", "t_ms": 1, "type": "session", "what": what, "session_id": "s-e0000001-1"}
                for what in ("started", "ended")]
    entries += [{"ev": "state", "t_ms": 1, "type": "command.rejected", "cmd_id": "c-4", "reason": reason.value,
                 "device": OTHER} for reason in RejectReason]
    entries += [{"ev": "state", "t_ms": 1, "type": kind} for kind in SCREEN_TYPES]
    entries += [{"ev": "state", "t_ms": 1, "type": "utterance", "seq": 7, "from_device": OTHER}]

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log(*entries))
        await until(lambda: len(lines_of(out)) == len(entries))

    serve(srv, scenario)
    assert [x["extra"]["cut"] for x in lines_of(out) if "cut" in x["extra"]] == []


def test_screen_types_are_the_messages_the_server_sends():
    """SCREEN_TYPES 가 message(...) 로 보내는 이름과 같다. 새 메시지를 더하고 목록을 안 고치면 그 type 이 cut 으로 잘린다."""
    source = pathlib.Path(screen_ws.__file__).read_text(encoding="utf-8")
    sent = set(re.findall(r'(?<![\w.])message\("([^"]+)"', source))
    assert sent == set(SCREEN_TYPES)


def test_bad_client_log_is_ignored_and_the_screen_stays_connected(caplog):
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        with caplog.at_level(logging.INFO, logger="device.screen_ws"):
            for bad in ({"type": "client.log"}, {"type": "client.log", "payload": 3},
                        {"type": "client.log", "payload": {"entries": "x"}},
                        client_log(3, {"ev": "모름", "t_ms": 1}, {"t_ms": 1})):
                await ws.send_json(bad)
            await ws.send_json(client_log({"ev": "ws", "what": "open"}))  # 시각이 없어도 받은 때로 적는다
            await until(lambda: lines_of(out))
        assert not ws.closed

    serve(srv, scenario)
    assert [x["stage"] for x in lines_of(out)] == ["client_ws"]
    assert "모르는 명령" not in caplog.text


def test_a_huge_client_log_is_cut_and_says_so(monkeypatch):
    monkeypatch.setattr("device.screen_ws.CLIENT_LOG_MAX", 3)
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log(*[{"ev": "ws", "t_ms": 1, "what": "open"} for _ in range(5)], dropped=7))
        await until(lambda: len(lines_of(out)) == 4)

    serve(srv, scenario)
    [note] = [x for x in lines_of(out) if x["extra"].get("what") == "dropped"]
    assert note["extra"]["n"] == 9, "화면이 버린 7개 + 여기서 자른 2개"


def test_without_a_log_client_log_is_silently_ignored(caplog):
    srv = server()

    async def scenario(run, session):
        ws = await run.open(session)
        with caplog.at_level(logging.INFO, logger="device.screen_ws"):
            await ws.send_json(client_log({"ev": "ws", "t_ms": 1, "what": "open"}))
            await asyncio.sleep(0.05)
        assert run.sent == [] and not ws.closed

    serve(srv, scenario)
    assert "모르는 명령" not in caplog.text


def test_the_end_of_another_session_keeps_this_session_on_the_caption_key():
    """다른 번호의 SessionEnded 는 세션을 안 비운다 (!116 리뷰 3). B(device_b.py _session_id)·session_log.ended 와 같다.

    화면에는 그 끝을 그대로 알린다 - 받은 번호를 싣고 가서, 고를지는 화면이 정한다.
    """
    srv, out = traced()

    async def scenario(run, session):
        srv.handle(SessionStarted("s-2"))
        async with await run.open(session) as ws:
            await collect_until_quiet(ws)
            srv.handle(SessionEnded("s-1"))  # 늦게 온 앞 세션의 끝
            srv.handle(Play(OTHER, 4, 2, "en", "Hello.", True, None))
            srv.handle(SessionEnded("s-2"))
            got = await take(ws, 3)
            return [body["payload"] for body in got if body["type"] == "session"], srv._session

    ended, after = serve(srv, scenario)
    assert ended == [{"state": "ended", "sessionId": "s-1"}, {"state": "ended", "sessionId": "s-2"}]
    assert [x["utt"] for x in by_stage(out, "screen_push")] == [f"s-2/4/{OTHER}/2"]
    assert after is None, "같은 번호의 끝은 비운다"


def test_a_caption_push_ties_the_seq_to_the_utterance_key():
    srv, out = traced()

    async def scenario(run, session):
        srv.handle(SessionStarted("s-1"))
        await run.open(session)
        srv.handle(Play(OTHER, 4, 2, "en", "Hello.", True, None))

    serve(srv, scenario)
    [line] = by_stage(out, "screen_push")
    assert line["utt"] == f"s-1/4/{OTHER}/2"
    assert line["extra"] == {"seq": 1}
    assert "Hello" not in out.getvalue()


@pytest.mark.parametrize("ev", [[], {}, 3, None, True])
def test_a_client_log_entry_with_a_strange_ev_does_not_cut_the_screen(ev):
    srv, out = traced()

    async def scenario(run, session):
        ws = await run.open(session)
        await ws.send_json(client_log({"ev": ev, "t_ms": 1}, {"ev": "ws", "what": "open"}))
        await until(lambda: lines_of(out))
        assert not ws.closed

    serve(srv, scenario)
    assert [x["stage"] for x in lines_of(out)] == ["client_ws"]
