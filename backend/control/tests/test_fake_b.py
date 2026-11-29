# test_fake_b.py: 가짜 B 시험 (S15P31E111-99)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/control/tests/test_fake_b.py -q
#
# 표준 입력 자리에는 queue 로 한 줄씩 넣는 반복자를 둔다. 줄을 언제 넣을지 시험이 정한다.

import asyncio
import queue
import threading
import time

import pytest

from contract.events import (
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
    SilenceReached,
    Spoken,
    StopPlay,
)
from control.fake_b import FakeB, to_loop


async def until(check, timeout=2):
    end = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < end, "기다린 일이 안 일어남"
        await asyncio.sleep(0.01)


def test_마이크가_열려_있을_때만_친_줄을_보낼_발화로_넘긴다(capsys):
    lines = queue.Queue()
    got, commands = [], []

    async def scenario():
        b = FakeB("en", iter(lines.get, None), commands.append)
        b.start(got.append)
        lines.put("닫힌 마이크\n")
        lines.put("/btn\n")
        await until(lambda: commands == ["/btn"])
        b.handle(MicOpen(3, 10.0))
        for line in ("hello\n", "\n", "   \n", " bye \n", "/end\n"):
            lines.put(line)
        await until(lambda: commands[-1] == "/end")
        b.handle(MicClose(EndReason.SELF))
        lines.put("닫은 뒤\n")
        lines.put(None)  # 입력 끝
        await until(lambda: commands[-1] is None)
        b.close()

    asyncio.run(scenario())
    assert [(s.turn, s.lang, s.text) for s in got] == [(3, "en", "hello"), (3, "en", "bye")]
    assert all(isinstance(s, Spoken) for s in got) and got[0].local_id != got[1].local_id
    assert commands == ["/btn", "/end", None]  # 빈 줄은 넘기지 않는다
    assert capsys.readouterr().err.splitlines() == ["못 보냄: 마이크 닫힘", "못 보냄: 마이크 닫힘"]


def test_무음_한도가_지나면_무음_신호를_한_번_보낸다():
    got = []

    async def scenario():
        b = FakeB("ko")
        b.start(got.append)
        b.handle(MicOpen(5, 0.05))
        await asyncio.sleep(0.3)

    asyncio.run(scenario())
    assert got == [SilenceReached(5)]


def test_친_줄이_있으면_무음을_처음부터_다시_잰다():
    lines = queue.Queue()
    got = []

    async def scenario():
        b = FakeB("ko", iter(lines.get, None), lambda line: None)
        b.start(got.append)
        b.handle(MicOpen(5, 0.3))
        await asyncio.sleep(0.2)
        lines.put("하나\n")
        await asyncio.sleep(0.2)  # 연 때부터 0.4초, 친 때부터 0.2초
        assert [type(e) for e in got] == [Spoken]
        await asyncio.sleep(0.3)
        lines.put(None)

    asyncio.run(scenario())
    assert got[1:] == [SilenceReached(5)]


def test_마이크를_닫으면_무음을_재지_않는다():
    got = []

    async def scenario():
        b = FakeB("ko")
        b.start(got.append)
        b.handle(MicOpen(5, 0.05))
        b.handle(MicClose(EndReason.MODERATOR))
        await asyncio.sleep(0.2)

    asyncio.run(scenario())
    assert got == []


@pytest.mark.parametrize("late", [["늦은 줄\n", None], [None]], ids=["친_줄", "입력_끝"])
def test_루프가_닫힌_뒤에_온_줄은_버리고_입력_스레드는_죽지_않는다(late, monkeypatch):
    """입력 스레드는 데몬이라 루프보다 오래 산다 (S15P31E111-145)

    루프가 닫힌 "뒤에" 줄을 넣어 경합을 확정적으로 만든다. 고치기 전에는 닫힌 루프에 넘기다 RuntimeError 로 죽었고,
    그 경고가 다음 시험 이름에 붙었다.
    """
    lines = queue.Queue()
    crashed = []
    monkeypatch.setattr(threading, "excepthook", crashed.append)
    before = set(threading.enumerate())

    async def scenario():
        FakeB("ko", iter(lines.get, None), lambda line: None).start(lambda event: None)
        return set(threading.enumerate()) - before

    (reader,) = asyncio.run(scenario())  # 여기서 루프가 닫힌다. 입력 스레드는 lines.get 에서 기다린다
    for line in late:
        lines.put(line)
    reader.join(2)
    assert not reader.is_alive()
    assert crashed == []


def test_닫히지_않은_루프가_낸_RuntimeError_는_그대로_올린다():
    class Loop:
        def call_soon_threadsafe(self, fn, *args):
            raise RuntimeError("다른 이유")

        def is_closed(self):
            return False

    with pytest.raises(RuntimeError, match="다른 이유"):
        to_loop(Loop(), print, "버리면 안 됨")


def test_재생_지시는_표준_출력에_찍고_번역이면_표시를_단다(capsys):
    b = FakeB("en")
    b.handle(Play("ssafy-01", 1, 1, "ko", "출구는 어디에 있나요?", True, None))
    b.handle(Play("ssafy-03", 2, 1, "en", "Where is the exit?", False, None))
    b.handle(StopPlay("ssafy-01"))
    out, err = capsys.readouterr()
    assert out.splitlines() == ["[ssafy-01] 출구는 어디에 있나요? (번역 ko→en)", "[ssafy-03] Where is the exit?"]
    assert err.splitlines() == ["재생 멈춤: ssafy-01"]


def test_세션_시작과_끝은_표준_오류에_한_줄씩_찍는다(capsys):
    b = FakeB("ko")
    b.handle(SessionStarted("s-e0000001-1"))
    b.handle(SessionEnded("s-e0000001-1"))
    out, err = capsys.readouterr()
    assert out == ""  # 표준 출력은 재생한 발화만 (node.py 머리 주석)
    assert err.splitlines() == ["세션 로그 시작: s-e0000001-1", "세션 로그 끝: s-e0000001-1"]


class Buttons:
    """device/gpio_in.GpioInput 자리. 부른 것을 적는다."""

    def __init__(self, on_press):
        self.on_press = on_press
        self.calls = []

    def open(self):
        self.calls.append("open")

    def close(self):
        self.calls.append("close")

    def state_changed(self):
        self.calls.append("state_changed")


def test_버튼_누름은_루프_스레드에서_친_btn_과_같은_길로_넘기고_상태가_바뀔_때만_알린다():
    made, commands = [], []

    def buttons(on_press):
        made.append(Buttons(on_press))
        return made[-1]

    async def scenario():
        loop_thread = threading.get_ident()
        b = FakeB("ko", None, lambda line: commands.append((line, threading.get_ident() == loop_thread)), buttons)
        b.start(lambda event: None)
        await asyncio.to_thread(made[0].on_press)  # gpiozero 처럼 다른 스레드에서 누른다
        await until(lambda: commands)
        for status in (DeviceStatus.IDLE, DeviceStatus.IDLE, DeviceStatus.REQUESTING):
            b.handle(DeviceState(status, False, None))
        b.close()

    asyncio.run(scenario())
    made[0].on_press()  # 루프가 닫힌 뒤에 눌러도 버린다 (-145)
    assert commands == [("/btn", True)]
    assert made[0].calls == ["open", "state_changed", "state_changed", "close"]


def view(turn):
    return FloorView("s-1", None, turn, (), (), (), (), (), None, None)


def test_screen_명령은_화면_조작_사건으로_B_입구에_넘기고_토글은_마지막_발언_번호를_싣는다(capsys):
    lines = queue.Queue()
    got, commands = [], []

    async def scenario():
        b = FakeB("ko", iter(lines.get, None), commands.append)
        b.start(got.append)
        lines.put("/screen toggle\n")  # FloorView 를 받기 전
        await until(lambda: got)
        b.handle(view(3))
        for line in ("/screen start", "/screen grant ssafy-02", "/screen revoke ssafy-02", "/screen toggle",
                     "/screen end", "/screen", "/screen grant", "/screen fly", "/screenx", "/btn"):
            lines.put(line + "\n")
        lines.put(None)
        await until(lambda: commands[-1:] == [None])
        b.handle(CommandResult(ScreenGrant("ssafy-02"), False, RejectReason.NOT_IN_QUEUE))
        b.handle(CommandResult(ScreenSessionEnd(), True, None))

    asyncio.run(scenario())
    assert got == [
        ScreenToggle(0),
        ScreenSessionStart(),
        ScreenGrant("ssafy-02"),
        ScreenRevoke("ssafy-02"),
        ScreenToggle(3),
        ScreenSessionEnd(),
    ]
    assert commands == ["/screenx", "/btn", None]  # /screen 이 아닌 / 줄은 A 에 그대로 넘긴다
    help_ = "(/screen start · end · grant <단말> · revoke <단말> · toggle)"
    assert capsys.readouterr().err.splitlines() == [
        f"모르는 화면 조작: /screen {help_}",
        f"모르는 화면 조작: /screen grant {help_}",
        f"모르는 화면 조작: /screen fly {help_}",
        "화면 조작 거부: ScreenGrant(device='ssafy-02') not_in_queue",
    ]
