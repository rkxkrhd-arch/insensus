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

from device.silence import VOICE_GRACE_S, SilenceWatch, deadline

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


# ---- 말소리로도 다시 센다 (S15P31E111-197) ----
#
# 규칙(deadline)은 **진짜 한도 10초·20초**로 본다. 재는 스레드는 짧은 한도로 본다 - 한도만큼 실제로 기다리기
# 때문이다. 스레드가 쓰는 시한 계산이 바로 이 deadline 이다 (SilenceWatch._deadline_locked).


def released_at(limit_s, texts, voice_until=None, voice_from=0.0, end_s=120.0, step_s=0.01):
    """연 때 0초. texts 는 문장이 나온 시각들, 말소리는 voice_from ~ voice_until 동안 이어진다.
    deadline 으로 반납 시각을 잰다. 끝까지 안 가면 None."""
    for k in range(int(round(end_s / step_s)) + 1):
        t = round(k * step_s, 6)  # 더해 가면 부동소수 오차가 쌓여 10.0 이 10.01 로 잡힌다
        heard = max([0.0, *(x for x in texts if x <= t)])
        voice = None
        if voice_until is not None and t >= voice_from:
            voice = min(t, voice_until)
        if t >= round(deadline(heard, limit_s, voice), 6):
            return t
    return None


# 11/09 발언 16 (ssafy-01, 마이크 연 11:26:07.586 기준 초). 문장 5개 뒤 「계속 말했다」(진술)
TURN16_TEXTS = [5.29, 13.36, 17.88, 21.03, 28.12]
TURN16_CLOSED = 48.12  # 실제 반납 = #5 + 20.0초


@pytest.mark.parametrize("limit_s", [10.0, 20.0])
def test_real_silence_is_released_at_the_limit(limit_s):
    """말소리도 문장도 없으면 지금처럼 한도에서 반납한다."""
    assert released_at(limit_s, texts=[]) == limit_s
    assert released_at(limit_s, texts=[3.0]) == 3.0 + limit_s


@pytest.mark.parametrize("limit_s", [10.0, 20.0])
def test_silence_after_speech_is_released_one_limit_after_the_voice(limit_s):
    """말을 멈추면 그때부터 한도다. 마지막 문장부터가 아니다."""
    assert released_at(limit_s, texts=[2.0], voice_until=6.0) == 6.0 + limit_s


def test_turn_16_was_released_while_talking_before_and_is_not_now():
    """발언 16 재생. 고치기 전 규칙(말소리 모름)은 실제 반납 시각과 같고, 말소리가 있으면 말하는 동안 안 간다."""
    assert released_at(20.0, TURN16_TEXTS) == TURN16_CLOSED  # 고치기 전 = Pi 에서 본 그대로
    assert released_at(10.0, TURN16_TEXTS) == 38.12  # 10초 한도(-196)면 10초 더 일찍

    for limit_s in (10.0, 20.0):
        got = released_at(limit_s, TURN16_TEXTS, voice_until=TURN16_CLOSED)
        assert got == TURN16_CLOSED + limit_s, f"한도 {limit_s}: 말하는 중({got}초)에 반납"


def test_turn_17_first_sentence_is_not_cut_at_ten_seconds():
    """발언 17 첫 문장은 11.56초에 나왔다. 10초 한도면 문장 전에 끊기던 자리다 (보고서 R4)."""
    assert released_at(10.0, texts=[11.56]) == 10.0  # 고치기 전
    # 0.5초에 말을 시작해 11.4초까지 이어 갔다. 문장이 나온 뒤 조용하면 그 문장 + 10초에 간다
    assert released_at(10.0, texts=[11.56], voice_from=0.5, voice_until=11.4) == 21.56


@pytest.mark.parametrize("limit_s, released", [(10.0, 30.0), (20.0, 40.0)])
def test_voice_alone_holds_the_floor_only_up_to_the_grace(limit_s, released):
    """메아리 · 잡음 · 걸러지는 말: 문장 없이 말소리만 끝없이 이어져도 연 때 + 한도 + 20초에 반납한다."""
    assert VOICE_GRACE_S == 20.0
    assert released_at(limit_s, texts=[], voice_until=999.0) == released


def test_the_grace_counts_again_from_each_sentence():
    """문장이 나오면 한계도 그 문장부터 다시 센다. 쉬지 않는 긴 말은 15초마다 문장이 나온다."""
    texts = [18.5, 35.0, 52.0]  # 노트북 재현: 쉬지 않는 말의 첫 문장 18.46초
    assert released_at(10.0, texts, voice_until=60.0) == 70.0


def test_voice_from_before_the_opening_is_not_counted():
    """지난 발언의 말소리 시각이 남아 있어도 이번 시계를 밀지 않는다."""
    assert deadline(heard_at=100.0, limit_s=10.0, voice_at=99.0) == 110.0
    assert deadline(heard_at=100.0, limit_s=10.0, voice_at=None) == 110.0
    assert deadline(heard_at=100.0, limit_s=10.0, voice_at=103.0) == 113.0


class Voice:
    """voice_at 자리. 켜져 있으면 부를 때마다 「지금」을 돌려준다. boom 이면 예외를 일으킨다.

    ⚠️ 끌 때 그 시각을 적는다 (quiet). 진짜 말소리 시각은 읽든 안 읽든 계속 갱신된다 - 마지막으로
       **읽은** 때를 남기면 말이 멎은 시각보다 이른 값이 되어 시험이 한도를 덜 기다린다.
    """

    def __init__(self, on=False, boom=False):
        self.on = on
        self.boom = boom
        self.at = None
        self.calls = 0

    def quiet(self):
        self.at = time.monotonic()
        self.on = False

    def __call__(self):
        self.calls += 1
        if self.boom:
            raise RuntimeError("말소리를 못 읽는다")
        if self.on:
            self.at = time.monotonic()
        return self.at


@pytest.fixture
def voiced_watch():
    reached, voice = Reached(), Voice()
    watcher = SilenceWatch(reached, voice_at=voice, voice_grace_s=0.4)
    watcher.start()
    try:
        yield watcher, reached, voice
    finally:
        watcher.stop()


def test_voice_keeps_the_clock_back_and_silence_after_it_tells(voiced_watch):
    """⚠️ 대조군이 든 시험이다. 말소리가 멎으면 신호가 가는 것까지 본다."""
    watcher, reached, voice = voiced_watch
    limit_s = 0.1
    voice.on = True
    watcher.open(1, limit_s)

    time.sleep(limit_s * 3)
    assert reached.turns == [], "말소리가 있는데 반납했다"

    voice.quiet()
    stopped = time.monotonic()
    assert wait_until(lambda: len(reached) == 1)
    assert time.monotonic() - stopped >= limit_s * 0.8


def test_voice_alone_is_cut_at_the_grace(voiced_watch):
    """말소리만 이어지면 연 때 + 한도 + grace 에 반납한다 (메아리 · 잡음)."""
    watcher, reached, voice = voiced_watch
    limit_s = 0.1  # grace 0.4 → 0.5초에 간다
    voice.on = True
    opened = time.monotonic()
    watcher.open(1, limit_s)

    assert wait_until(lambda: len(reached) == 1)
    took = time.monotonic() - opened
    assert 0.45 <= took < 0.5 + 0.3, f"{took:.2f}초에 갔다"


def test_the_elapsed_time_stays_low_while_voiced(voiced_watch):
    """화면의 silenceSec 도 같은 시한에서 잰다."""
    watcher, _reached, voice = voiced_watch
    voice.on = True
    watcher.open(1, 10.0)
    time.sleep(0.05)

    assert watcher.elapsed_s < 0.01

    voice.quiet()
    time.sleep(0.05)
    assert watcher.elapsed_s >= 0.05  # 대조군: 말소리가 멎으면 오른다


def test_a_failing_voice_reader_falls_back_to_texts(caplog):
    """말소리를 못 읽으면 고치기 전처럼 글자만 본다. 재는 스레드는 안 죽는다."""
    reached, voice = Reached(), Voice(boom=True)
    watcher = SilenceWatch(reached, voice_at=voice)
    watcher.start()
    try:
        watcher.open(1, LIMIT_S)
        assert wait_until(lambda: len(reached) == 1)
        watcher.open(2, LIMIT_S)  # 스레드가 살아 있다
        assert wait_until(lambda: len(reached) == 2)
    finally:
        watcher.stop()
    assert reached.turns == [1, 2]
    assert voice.calls >= 2
    assert sum("말소리 시각을 읽다" in r.message for r in caplog.records) == 1, "시한마다 쌓였다"


def test_a_voice_reader_that_knows_nothing_changes_nothing(voiced_watch):
    """None 만 돌려주면 (VAD 를 안 돌리는 엔진) 고치기 전과 같다."""
    watcher, reached, voice = voiced_watch
    watcher.open(1, LIMIT_S)
    assert wait_until(lambda: len(reached) == 1)
    assert voice.calls >= 1
