# test_silence.py: 무음을 재는 자리 (S15P31E111-161)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.
#
# ⚠️ **「신호를 안 보낸다」를 보는 시험에는 대조군을 붙인다.** 스레드가 아예 안 돌아도 「신호를 안 보낸다」는
#    통과한다 - 0 은 결과가 아니라 질문이다. 그래서 신호가 안 가는 것을 본 시험은 **조건을 풀고
#    신호가 가는 것까지** 본다. 그러면 그 0 은 「셀 수 있는 자리에서 센 0」이 된다.
#
# 시간을 쓰는 시험이다. 한도는 짧게 주고(LIMIT_S), 기다리는 자리는 조건을 본다.

import threading
import time

import pytest

from device.silence import SilenceWatch

LIMIT_S = 0.05  # 시험에서 쓰는 무음 한도. 진짜 값(10초)은 MicOpen 이 준다
WAIT_S = 3.0  # 조건이 설 때까지 기다리는 한도. 느린 기계에서도 넉넉하다


def wait_until(predicate, timeout=WAIT_S):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.001)
    return predicate()


class Reached:
    """on_reached 로 온 발언 번호를 모은다."""

    def __init__(self, boom=False):
        self.turns = []
        self.threads = []
        self._boom = boom
        self._lock = threading.Lock()

    def __call__(self, turn):
        with self._lock:
            self.turns.append(turn)
            self.threads.append(threading.current_thread().name)
        if self._boom:
            raise RuntimeError("알리는 쪽이 터졌다")

    def __len__(self):
        with self._lock:
            return len(self.turns)


@pytest.fixture
def watch():
    """재는 스레드를 띄우고, 시험이 끝나면 세운다."""
    reached = Reached()
    watcher = SilenceWatch(reached)
    watcher.start()
    try:
        yield watcher, reached
    finally:
        watcher.stop()


def test_it_tells_the_turn_it_was_opened_with(watch):
    watcher, reached = watch

    watcher.open(7, LIMIT_S)

    assert wait_until(lambda: len(reached) == 1)
    assert reached.turns == [7]


def test_it_tells_only_once_for_one_opening(watch):
    """두 번 보내면 A 가 두 번 반납한다 (contract SilenceReached)."""
    watcher, reached = watch

    watcher.open(1, LIMIT_S)
    assert wait_until(lambda: len(reached) == 1)

    # 한도의 열 배를 더 기다려도 한 번 그대로다
    time.sleep(LIMIT_S * 10)
    assert reached.turns == [1]
    assert watcher.is_watching is False


def test_a_text_puts_the_clock_back_to_the_start(watch):
    """⚠️ 대조군이 든 시험이다. 글자가 계속 나오는 동안은 **신호가 안 가야** 한다.

    신호가 안 가는 것만 보면 스레드가 죽어 있어도 통과한다. 그래서 글자를 끊고 **신호가 가는 것까지**
    본다. 그 뒤에야 앞의 「신호 없음」이 셀 수 있는 자리에서 센 0 이 된다.
    """
    watcher, reached = watch
    limit = 0.3

    watcher.open(2, limit)
    until = time.monotonic() + limit * 3  # 한도의 세 배 동안 글자를 흘려 넣는다
    while time.monotonic() < until:
        watcher.mark()
        time.sleep(limit / 6)

    assert reached.turns == [], "글자가 계속 나오는 동신호가 안 갔다"

    # 대조군 - 글자를 끊으면 신호가 간다
    assert wait_until(lambda: len(reached) == 1)
    assert reached.turns == [2]


def test_closing_before_the_limit_tells_nothing(watch):
    """마이크를 제때 닫은 개방이다. 대조군으로 같은 자리에서 신호가 가는 것을 본다."""
    watcher, reached = watch

    watcher.open(3, 10.0)  # 시험이 끝날 때까지 안 닿는 한도
    watcher.close()
    time.sleep(LIMIT_S * 4)

    assert reached.turns == []
    assert watcher.is_watching is False

    # 대조군 - 같은 객체로 다시 열면 신호가 간다. 닫기가 스레드를 죽인 것이 아니다
    watcher.open(4, LIMIT_S)
    assert wait_until(lambda: len(reached) == 1)
    assert reached.turns == [4]


def test_a_mark_outside_an_opening_does_nothing(watch):
    """닫힌 뒤에 늦게 온 글자다. 그것 때문에 다시 재기 시작하면 안 된다."""
    watcher, reached = watch

    watcher.mark()  # 아직 연 적이 없다
    watcher.open(5, LIMIT_S)
    assert wait_until(lambda: len(reached) == 1)

    watcher.mark()  # 신호를 보낸 뒤에 왔다
    time.sleep(LIMIT_S * 4)

    assert reached.turns == [5]


def test_reopening_with_a_new_turn_times_the_new_one(watch):
    """발언이 바뀌었다. 앞 발언 번호로 신호가 가면 A 가 엉뚱한 발언을 반납한다."""
    watcher, reached = watch

    watcher.open(1, 10.0)
    watcher.open(2, LIMIT_S)

    assert wait_until(lambda: len(reached) == 1)
    assert reached.turns == [2]


def test_it_tells_on_its_own_thread(watch):
    """⚠️ 소리 콜백이 아니라 제 스레드다. 블록이 안 와도 도는 자리라는 뜻이다."""
    watcher, reached = watch

    watcher.open(1, LIMIT_S)

    assert wait_until(lambda: len(reached) == 1)
    assert reached.threads == ["silence-watch"]


def test_a_failing_listener_does_not_kill_the_thread():
    """알리다 예외가 발생해도 **다음 발언**은 신호를 보내야 한다. 한 발언을 잃는 것과 다르다."""
    reached = Reached(boom=True)
    watcher = SilenceWatch(reached)
    watcher.start()
    try:
        watcher.open(1, LIMIT_S)
        assert wait_until(lambda: len(reached) == 1)

        watcher.open(2, LIMIT_S)
        assert wait_until(lambda: len(reached) == 2)
        assert reached.turns == [1, 2]
    finally:
        watcher.stop()


def test_stop_ends_the_thread():
    reached = Reached()
    watcher = SilenceWatch(reached)
    watcher.start()
    thread = watcher._thread

    watcher.stop()

    assert thread.is_alive() is False
    watcher.stop()  # 두 번 세워도 예외가 발생하지 않는다


def test_start_twice_runs_one_thread():
    reached = Reached()
    watcher = SilenceWatch(reached)
    watcher.start()
    thread = watcher._thread
    try:
        watcher.start()
        assert watcher._thread is thread
    finally:
        watcher.stop()


def test_stop_is_not_swallowed_by_the_wake_clear():
    """⚠️ 깨우기 깃발을 **읽기 전에 지우는데**, _stopping 은 그 지우기보다 먼저 읽는다.

    그 사이에 stop() 이 들어오면 지우기가 그 신호를 지워 버리고, 재는 자리가 없을 때는
    시한 없는 wait() 에 걸려 영영 안 깬다. join 이 시한을 통째로 쓰고 **거짓 오류**를 남기며,
    끝내기 예산(3.5초)에서 그만큼이 사라진다.

    창을 손으로 만든다 - 지우는 그 순간에 stop() 이 끝난 것으로 한다.
    """
    reached = Reached()
    watcher = SilenceWatch(reached)
    real_clear = watcher._wake.clear
    once = []

    def clear_after_stop_lands():
        if not once:
            once.append(True)
            watcher._stopping.set()   # stop() 이 하는 두 가지를
            watcher._wake.set()       # 여기서 다 해 버린다
        real_clear()                   # 그리고 지운다 - 방금 그 set 이 지워진다

    watcher._wake.clear = clear_after_stop_lands
    watcher.start()
    thread = watcher._thread

    thread.join(timeout=WAIT_S)
    assert not thread.is_alive(), "stop 신호가 지워져 재는 스레드가 안 깼다"


# ---- 밖에서 읽는 무음 경과 (S15P31E111-163, 화면의 silenceSec) ----


def test_the_elapsed_time_is_none_while_nothing_is_watched(watch):
    """⚠️ 대조군이다. 안 재고 있을 때 None 인 것만 보면 **늘 None 인 구현**도 통과한다.
    그래서 열고 나서 숫자가 나오는 것까지 본다 - 그 뒤에야 이 None 이 셀 수 있는 자리의 None 이다."""
    watcher, _reached = watch

    assert watcher.elapsed_s is None  # 아직 안 열었다

    watcher.open(1, 10.0)  # 한도를 길게 준다. 이 시험에서 신호는 안 간다
    assert isinstance(watcher.elapsed_s, float)

    watcher.close()
    assert watcher.elapsed_s is None


def test_the_elapsed_time_grows_from_the_opening(watch):
    watcher, _reached = watch

    watcher.open(1, 10.0)
    first = watcher.elapsed_s
    time.sleep(0.05)
    second = watcher.elapsed_s

    assert 0.0 <= first < 0.05
    assert second > first


def test_a_text_puts_the_elapsed_time_back_to_zero(watch):
    """화면의 「무음 n/10초」가 글자마다 0 으로 돌아가는 자리다."""
    watcher, _reached = watch

    watcher.open(1, 10.0)
    time.sleep(0.05)
    assert watcher.elapsed_s >= 0.05

    watcher.mark()

    assert watcher.elapsed_s < 0.05


def test_the_elapsed_time_is_none_after_the_signal_went_out(watch):
    """⚠️ 신호를 보낸 뒤에는 개방이 닫힌 것으로 본다 - 개방 한 번에 한 번만 알리기 때문이다.
    그 직후 A 가 마이크를 닫으므로 화면도 곧 발언 중이 아니게 된다."""
    watcher, reached = watch

    watcher.open(1, LIMIT_S)
    assert wait_until(lambda: len(reached) == 1)

    assert watcher.elapsed_s is None


def test_reading_the_elapsed_time_does_not_push_the_deadline(watch):
    """⚠️ 읽기만 한다. 읽을 때마다 시한이 밀리면 **화면을 보는 동안 발언권이 영영 안 풀린다.**"""
    watcher, reached = watch

    watcher.open(1, LIMIT_S)
    end = time.monotonic() + LIMIT_S * 4
    while time.monotonic() < end:  # 한도의 네 배 동안 계속 읽는다
        watcher.elapsed_s

    assert reached.turns == [1]
