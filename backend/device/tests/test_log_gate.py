# 로그를 누르는 LogGate 테스트 (S15P31E111-143)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/device/tests/test_log_gate.py -q
#
# 기기도 핀도 시계도 안 본다. 이 LogGate 는 횟수만 센다 — 그래서 가짜 시계 없이 닫힌다.
#
# 대조군이 맨 앞에 있는 이유: 0 이 "장애가 없었다" 인지 "안 센다" 인지 가르려고
# (CLAUDE.md 9절). suppressed 칸이 있는 이유도 같다.

import pytest

from device.log_gate import LogGate


class FakeClock:
    """가짜 시계. 판마다 새로 만든다 — 진짜 시계를 보면 시험이 느려지거나 흔들린다.

    gpio_in 의 _PressGate 시험이 쓰는 것과 같은 모양이다.
    """

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def tick(self, dt: float = 1.0) -> None:
        self.t += dt


def gate_with_clock(**kw):
    """시계를 쥐고 LogGate 를 만든다. (LogGate, 시계) 를 돌려준다."""
    clock = FakeClock()
    return LogGate(now=clock, **kw), clock


# --- 대조군 -----------------------------------------------------------------


def test_아무_일도_없으면_전부_0_이다():
    gate = LogGate()
    assert (gate.total, gate.suppressed, gate.runs, gate.run) == (0, 0, 0, 0)
    assert gate.failing is False


def test_장애가_없는데_ok_를_불러도_복구가_아니다():
    """열린 구간이 없으면 알릴 복구도 없다. 여기서 참이 나오면 멀쩡한 단말이 매 tick
    「복구했다」를 찍는다."""
    gate = LogGate()
    assert [gate.ok() for _ in range(50)] == [False] * 50
    assert gate.runs == 0


# --- 누르기 ------------------------------------------------------------------


def test_구간_안에서는_1_10_100_만_적는다():
    gate = LogGate()
    logged = [n for n in range(1, 301) if gate.fail()]
    assert logged == [1, 10, 100]
    assert gate.total == 300
    assert gate.suppressed == 297


def test_1000_번째부터는_1000_마다_적는다():
    """영영 조용해지면 "계속 예외가 나고 있다"가 안 보인다. 1초 watchdog 이면 1000 은 17분쯤이다."""
    gate = LogGate()
    logged = [n for n in range(1, 3001) if gate.fail()]
    assert logged == [1, 10, 100, 1000, 2000, 3000]


def test_처음_한_번만_으로_좁힐_수_있다():
    """추적이 붙거나 실시간 콜백 안이라 I/O 가 비싼 자리다."""
    gate = LogGate(steps=(1,), every=0)
    logged = [n for n in range(1, 3001) if gate.fail()]
    assert logged == [1]
    assert gate.suppressed == 2999


def test_누계는_안_되돌린다():
    gate, clock = gate_with_clock(settle_s=2)
    gate.fail()
    gate.ok()
    clock.tick(2)
    gate.ok()  # 구간이 닫힌다
    gate.fail()
    assert gate.total == 2, "구간이 닫히면서 누계까지 0 으로 돌렸다"
    assert gate.runs == 1


# --- 두 번째 장애 (이 스토리의 목적) --------------------------------------------


def test_복구한_뒤_다시_죽으면_처음처럼_적는다():
    """⚠️ 이것이 이 스토리의 목적이다. 앞 판은 세는 칸이 리셋 없이 올라가서 두 번째
    장애에 실패 로그도 복구 로그도 안 남았다 (MR !54 리뷰, 김상해님)."""
    gate, clock = gate_with_clock(settle_s=3)

    assert gate.fail() is True  # 첫 장애
    gate.ok()
    clock.tick(3)
    assert gate.ok() is True, "한동안 멀쩡했는데 구간이 안 닫혔다"
    assert gate.fail() is True, "복구한 뒤에 다시 죽었는데 조용하다"
    assert gate.total == 2


def test_구간이_닫히면_복구를_한_번만_알린다():
    gate, clock = gate_with_clock(settle_s=3)
    gate.fail()
    got = []
    for _ in range(10):
        got.append(gate.ok())
        clock.tick(1)
    assert got == [False, False, False, True] + [False] * 6
    assert gate.runs == 1


# --- 번갈이 ------------------------------------------------------------------


def test_한_번의_성공으로는_구간이_안_닫힌다():
    """핀이 죽어도 RGBLED() 생성은 되고 blink() 는 스레드를 띄우고 바로 돌아온다. 1초
    watchdog 이면 **매 tick 이 한 번씩 「복구」로 보인다.**"""
    gate, clock = gate_with_clock(settle_s=10)
    gate.fail()
    assert gate.ok() is False
    clock.tick(1)
    assert gate.ok() is False, "1초 만에 닫혔다"
    assert gate.failing is True


def test_장애와_복구가_번갈아_나도_로그가_안_쌓인다():
    """tick 마다 성공 하나 · 실패 하나. 0 으로 되돌리는 고침이 되살리는 것이 이 모양이다."""
    gate, clock = gate_with_clock(settle_s=10)
    lines = 0
    for _ in range(300):  # 1초 watchdog 이면 5분
        clock.tick(1)
        if gate.ok():
            lines += 1
        if gate.fail():
            lines += 1
    assert lines == 3, f"5분에 {lines}줄이다 — 하루면 {lines * 288}줄이다"
    assert gate.runs == 0, "번갈이를 복구로 읽었다"


def test_한_번에_닫는_settle_은_못_만든다():
    """0 을 그대로 받으면 ok() 가 한 번의 성공으로 닫는다 — 막으려고 만든 바로 그 모양이다.
    조용히 올려 주면 "눌리고 있다"고 믿는 채로 틀린다."""
    with pytest.raises(ValueError, match="settle_s"):
        LogGate(settle_s=0)


def test_0_이_든_steps_는_못_만든다():
    """_run 은 1 부터 센다 — 0 은 **영영 안 맞아** 조용한 LogGate 가 된다."""
    with pytest.raises(ValueError, match="steps"):
        LogGate(steps=(0,), every=0)


def test_음수_every_는_못_만든다():
    """_run % every 가 매번 0 이라 **아무것도 안 눌린다** — 막으려고 만든 쪽의 반대다."""
    with pytest.raises(ValueError, match="every"):
        LogGate(every=-1)


def test_아무것도_안_적는_LogGate_는_못_만든다():
    """영영 조용한데 suppressed 만 는다 — 로그가 없는 것이 평온으로 읽힌다."""
    with pytest.raises(ValueError, match="steps"):
        LogGate(steps=(), every=0)


# --- 값이 바뀔 때만 -------------------------------------------------------------


def test_한_시각에_여러_번_알려도_빨리_안_닫힌다():
    """⚠️ **이것 때문에 횟수를 버리고 시계로 왔다.**

    횟수로 세면 답이 「ok() 를 몇 군데서 부르느냐」에 딸려 간다 — 한 tick 에 두 군데서
    부르면 기다리는 시간이 반이 됐다.
    """
    gate, clock = gate_with_clock(settle_s=10)
    gate.fail()
    for _ in range(100):  # 같은 시각에 백 번 알린다
        assert gate.ok() is False
    clock.tick(9)
    assert gate.ok() is False, "시각이 아니라 횟수로 셌다"
    clock.tick(1)
    assert gate.ok() is True


def test_한_군데서만_알려도_닫힌다():
    """⚠️ 반대쪽 함정이다. 횟수로 셀 때는 부르는 자리가 하나면 **영영 안 닫혔다** —
    파이 실측이 찾은 모양이다 (2026-10-30)."""
    gate, clock = gate_with_clock(settle_s=10)
    gate.fail()
    gate.ok()
    clock.tick(10)
    assert gate.ok() is True


def test_값이_바뀌면_구간을_새로_연다():
    """빠진 부품 목록처럼 **무엇이 빠졌나가 바뀌면** 다시 알려야 하는 자리다."""
    gate = LogGate()
    assert gate.fail(("버튼",)) is True
    assert gate.fail(("버튼",)) is False
    assert gate.fail(("버튼", "다이얼")) is True, "더 빠졌는데 조용하다"
    assert gate.fail(("버튼", "다이얼")) is False
    assert gate.total == 4


def test_값이_바뀌어도_복구는_아니다():
    gate = LogGate()
    gate.fail(("버튼",))
    gate.fail(("버튼", "다이얼"))
    assert gate.runs == 0, "구간이 바뀐 것을 복구로 셌다"
    assert gate.failing is True


def test_닫힌_뒤에_같은_값이_오면_다시_적는다():
    gate = LogGate()
    gate.fail(("버튼",))
    assert gate.clear() is True
    assert gate.fail(("버튼",)) is True, "지난 구간의 값을 기억해서 눌렀다"


# --- 뒤따라 나는 예외 -----------------------------------------------------------


def test_한_번_예외가_나면_구간이_열린다():
    """failing 은 **구간이 열려 있나**만 말한다.

    ⚠️ 앞에는 이 칸으로 뒤따라 나는 예외(끄기·닫기)를 눌렀다. 그 길은 거뒀다 —
    줄마다 제 LogGate 를 든다 (S15P31E111-152).
    """
    gate = LogGate()
    assert gate.fail() is True  # 쓰다 예외가 났다
    assert gate.failing is True
    assert gate.total == 1


# --- 표시만 하기 ---------------------------------------------------------------


def test_mark_는_적지_않고_구간만_연다():
    """같은 장애를 **다른 LogGate** 가 적을 때 쓴다. 뒷정리를 누르려면 구간은 열려 있어야 한다."""
    gate = LogGate()
    gate.mark()
    assert gate.failing is True
    assert (gate.total, gate.suppressed, gate.run) == (1, 1, 1)


def test_mark_가_첫_줄을_안_먹는다():
    """⚠️ mark() 가 fail() 이면 **다음 fail() 이 2번째가 되어 눌린다** — 다른 LogGate 가 적는
    줄의 첫 번째를 이 LogGate 가 먹는 모양이다. 그래서 mark() 는 제 LogGate 만 올린다."""
    pin, line = LogGate(), LogGate()
    pin.mark()  # 핀 구간은 이미 열려 있다
    assert line.fail() is True, "다른 LogGate 의 첫 줄이 눌렸다"


def test_mark_도_이어서_멀쩡했다를_끊는다():
    gate, clock = gate_with_clock(settle_s=3)
    gate.fail()
    gate.ok()
    clock.tick(2)
    gate.mark()  # 또 예외가 났다 — 「이어서 멀쩡했다」를 처음부터 다시 잰다
    clock.tick(2)
    assert gate.ok() is False, "끊긴 줄 모르고 앞 시각부터 쟀다"
    clock.tick(3)
    assert gate.ok() is True
    assert gate.runs == 1


# --- 일부러 닫기 ---------------------------------------------------------------


def test_clear_는_구간을_바로_닫는다():
    gate = LogGate(settle_s=10)
    gate.fail()
    assert gate.clear() is True
    assert gate.failing is False
    assert gate.runs == 1
    assert gate.fail() is True


def test_열린_구간이_없으면_clear_는_거짓이다():
    """일부러 close() 할 때마다 「복구했다」가 찍히면 안 된다."""
    gate = LogGate()
    assert gate.clear() is False
    assert gate.runs == 0


# --- 구간 합계 -----------------------------------------------------------------


def test_run_은_이번_구간의_수다():
    """닫을 때 "이번 개방에서 몇 개 버렸다"를 찍는 자리가 이 칸을 본다 (audio_in)."""
    gate = LogGate(steps=(1,), every=0)
    for _ in range(7):
        gate.fail()
    assert gate.run == 7
    assert gate.total == 7
    gate.clear()
    assert gate.run == 0
    assert gate.total == 7
