# test_device_b.py: 단말 입출력 객체 (S15P31E111-160, -162, -178)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.
#
# ⚠️ 여기서 보는 것은 **지시가 지시를 따라잡는 자리**다. device_b.py 머리의 조합표가 축이다.
#    작업 스레드가 따로 돌기 때문에 "몇 ms 뒤에 됐겠지"로 쓰면 기계가 느린 날 흔들린다.
#    그래서 기다리는 자리는 전부 wait_until 로 조건을 보고, 아무 일도 없어야 하는 자리는
#    **뒤에 지시 하나를 더 보내 그것이 처리된 것을 보고** 앞의 것도 처리됐다고 읽는다 (FIFO).

import logging
import re
import threading
import time
import wave
from types import SimpleNamespace

import pytest

from contract.events import (
    ButtonPress,
    DeviceFault,
    DeviceState,
    DeviceStatus,
    EndReason,
    FaultKind,
    LangChanged,
    MicClose,
    MicOpen,
    Play,
    SilenceReached,
    Spoken,
    StopPlay,
)
from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, WavSource
from device.audio_out import CardGoneError, DeviceSink
from device import device_b
from device.device_b import DeviceB
from device.gpio_in import GpioInput, GpioPins, MockDial

WAIT_S = 3.0  # 조건이 설 때까지 기다리는 한도. 느린 기계에서도 넉넉하다


def wait_until(predicate, timeout=WAIT_S):
    """predicate 가 참이 될 때까지 기다린다. 시간 초과면 거짓."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.001)
    return predicate()


def logged(caplog, text):
    """text 가 든 로그 줄이 찍힐 때까지 기다린다.

    ⚠️ source.stops·starts 가 바뀐 것만으로는 로그가 아직이다. _stop_mic 은 마이크를 닫고(stops)
       받아 적는 쪽을 멈춘 **뒤에** 「마이크 닫힘」을 적고, 장치 줄(「기본 입력 장치」·「다시 찾았다」)은
       연(starts) 뒤 finally 의 _note_device 가 적는다.
       pytest -n 2(CI) 에서 그 틈에 확인해 fail 났다 (-214, develop 파이프라인 288106).
       info 줄이면 caplog.at_level 블록 **안에서** 기다린다. 블록을 나간 뒤 찍히면 안 잡힌다
    """
    return wait_until(lambda: any(text in r.getMessage() for r in caplog.records))


def write_wav(path, frames, rate=16_000):
    """16kHz·모노·int16 WAV 하나. 톱니 모양이라 무음이 아니다."""
    samples = bytearray()
    for i in range(frames):
        samples += ((i % 1000) * 30).to_bytes(2, "little", signed=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(samples))
    return path


class MockSource:
    """AudioSource 를 흉내 내는 mock. 블록은 **다른 스레드에서** 밀어 넣는다.

    진짜 장치도 제 스레드에서 밀어 넣으므로, 받는 쪽이 둘을 구별하지 않는다.
    """

    def __init__(self, *, fell_back=False, fail_times=0, device_name="mock card"):
        self.starts = 0
        self.stops = 0
        self.fell_back_to_default = fell_back
        self.device_name = device_name
        self.block_threads = []  # 블록을 넘긴 스레드 이름들
        self._fail = fail_times
        self._on_block = None
        self._lock = threading.Lock()

    @property
    def running(self):
        return self._on_block is not None

    def start(self, on_block):
        if self._fail:
            self._fail -= 1
            raise OSError("장치가 점유됐다")
        with self._lock:
            self.starts += 1
            self._on_block = on_block

    def stop(self):
        with self._lock:
            self.stops += 1
            self._on_block = None

    def push(self, pcm=None):
        """블록 하나를 다른 스레드에서 넘긴다. 넘겼으면 참."""
        with self._lock:
            on_block = self._on_block
        if on_block is None:
            return False
        pcm = pcm if pcm is not None else b"\x00" * BLOCK_BYTES
        thread = threading.Thread(target=on_block, args=(pcm,), name="mock-source")
        self.block_threads.append(thread.name)
        thread.start()
        thread.join()
        return True


@pytest.fixture
def started():
    """start() 한 DeviceB 와 그 소스. 시험이 끝나면 반드시 close() 한다."""
    made = []

    def make(source=None, **models):
        source = source if source is not None else MockSource()
        if "mt" in models:
            models.setdefault("sink", lambda rate: MockSink(rate))  # 모델을 주면 이어폰도 흉내로. 진짜 장치를 안 건드린다
        b = DeviceB(source, **models)
        b.start(lambda event: None)  # B → A 입구. 이번 스토리에서는 보낼 것이 없다
        made.append(b)
        return b, source

    yield make
    for b in made:
        b.close()


# --- 조합표: 지시가 지시를 따라잡는 자리 -------------------------------------


def test_mic_opens_on_mic_open(started):
    b, source = started()

    b.handle(MicOpen(1, 10.0))

    assert wait_until(lambda: source.starts == 1), "마이크가 안 열렸다"
    assert source.running


def test_the_same_mic_open_twice_opens_once(started):
    """발언권은 멱등이다. 같은 지시가 두 번 와도 결과가 같다."""
    b, source = started()

    b.handle(MicOpen(1, 10.0))
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.starts >= 1)

    # 뒤에 보낸 지시가 처리된 것을 보고 앞의 둘도 처리됐다고 읽는다 (FIFO)
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1)
    assert source.starts == 1, f"두 번 열었다: {source.starts}회"


def test_mic_close_closes_the_source(started):
    b, source = started()
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.starts == 1)

    b.handle(MicClose(EndReason.MODERATOR))

    assert wait_until(lambda: source.stops == 1), "마이크가 안 닫혔다"
    assert not source.running


def test_mic_close_without_open_does_nothing(started):
    """안 연 상태에서 닫으라는 지시. 예외가 발생하지 않고 아무 일도 없다."""
    b, source = started()

    b.handle(MicClose(EndReason.DISCONNECT))
    b.handle(MicClose(EndReason.DISCONNECT))
    b.handle(MicOpen(1, 10.0))  # 뒤에 보낸 것이 처리되면 앞의 둘도 처리됐다

    assert wait_until(lambda: source.starts == 1)
    assert source.stops == 0, f"안 열었는데 닫았다: {source.stops}회"


def test_open_then_close_arriving_together_ends_closed(started):
    """발언권이 승인되자마자 회수된 경우. 지시가 붙어서 와도 순서가 안 뒤집힌다.

    ⚠️ 이것이 작업 스레드를 **하나**로 두는 이유다. 지시마다 스레드를 띄우면 닫기가 먼저
       끝나고 열기가 나중에 끝나, 마이크가 열린 채 남는다.
    """
    b, source = started()

    b.handle(MicOpen(7, 10.0))
    b.handle(MicClose(EndReason.BARGE_IN))

    assert wait_until(lambda: source.starts == 1 and source.stops == 1)
    assert not source.running, "열기가 닫기를 따라잡아 마이크가 열린 채 남았다"


def test_a_new_turn_reopens_the_mic(started, caplog):
    """닫기 없이 다음 발언의 열기가 왔다. 두 발언이 한 개방을 나눠 쓰지 않게 닫고 다시 연다.

    ⚠️ 그때 닫는 사유를 「끝내기」로 적으면 안 된다. 끝나는 것이 아니라 다음 발언이고,
       로그만 보는 사람은 단말이 종료된 줄로 읽는다.
    """
    b, source = started()

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.starts == 1)
        b.handle(MicOpen(2, 10.0))
        assert wait_until(lambda: source.starts == 2), "새 발언으로 다시 안 열었다"

    assert source.stops == 1, "앞 개방을 안 닫고 다시 열었다"
    close_lines = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert close_lines, "닫은 자국이 없다"
    assert "새 발언 2" in close_lines[0], f"닫은 사유가 틀렸다: {close_lines[0]}"


# --- 블록 ------------------------------------------------------------------


def test_blocks_arrive_and_are_counted(started, caplog):
    b, source = started()
    b.handle(MicOpen(3, 10.0))
    assert wait_until(lambda: source.running)

    for _ in range(5):
        assert source.push()

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: source.stops == 1)
        assert logged(caplog, "마이크 닫힘")

    적은줄 = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert 적은줄, f"닫은 자국이 없다: {[r.getMessage() for r in caplog.records]}"
    assert "블록 5개" in 적은줄[0], 적은줄[0]
    assert f"{BLOCK_BYTES}바이트" in 적은줄[0], 적은줄[0]


def test_zero_blocks_is_a_warning_not_a_quiet_success(started, caplog):
    """⚠️ 대조군. 마이크가 빠진 판이 「조용한 방」으로 읽히면 안 된다.

    뽑아도 예외가 발생하지 않고 플래그도 안 선다. 여기서 셀 수 있는 것은 블록 수뿐이고,
    0 은 결과가 아니라 질문이다. 그래서 info 가 아니라 경고로 낸다.
    """
    b, source = started()
    b.handle(MicOpen(4, 10.0))
    assert wait_until(lambda: source.running)

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: source.stops == 1)
        assert logged(caplog, "마이크 닫힘")

    적은줄 = [r for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert 적은줄, "닫은 자국이 없다"
    assert 적은줄[0].levelno == logging.WARNING, f"0개가 {적은줄[0].levelname} 로 조용히 지나갔다"
    assert "하나도 못 받았다" in 적은줄[0].getMessage()


def test_a_wrong_sized_block_is_logged_once(started, caplog):
    b, source = started()
    b.handle(MicOpen(5, 10.0))
    assert wait_until(lambda: source.running)

    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        for _ in range(4):
            source.push(b"\x00" * 100)  # 640바이트가 아니다

    길이줄 = [r.getMessage() for r in caplog.records if "블록 길이" in r.getMessage()]
    assert len(길이줄) == 1, f"콜백 안에서 네 번 적었다 - 그 I/O 가 입력을 흘린다: {길이줄}"
    assert "100바이트" in 길이줄[0]


def test_the_mic_is_not_closed_from_the_block_thread(started, caplog):
    """⚠️ 블록을 주는 스레드에서 닫으면 그 스레드가 자기를 기다린다 (MicContractError).

    닫는 일은 작업 스레드가 한다. 만약 블록 스레드에서 닫았다면 MicInput 이 예외를 일으키고
    작업 스레드가 그것을 오류로 적는다. 그래서 **오류가 하나도 없는 것**으로 본다.
    """
    b, source = started()
    b.handle(MicOpen(6, 10.0))
    assert wait_until(lambda: source.running)
    for _ in range(3):
        source.push()

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: source.stops == 1)

    assert source.block_threads, "블록을 넘긴 스레드가 없다 - 시험이 아무것도 안 봤다"
    assert [r.getMessage() for r in caplog.records] == []


# --- 장치가 기본으로 떨어진 것을 읽는다 (4-4절) -------------------------------


def test_falling_back_to_the_default_device_is_logged_once(started, caplog):
    """마이크는 발화마다 여닫는다. 카드가 빠진 채 회의가 도는 동안 줄이 쌓이면 안 된다."""
    b, source = started(MockSource(fell_back=True, device_name="어떤 기본 장치"))

    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        for turn in range(1, 4):
            b.handle(MicOpen(turn, 10.0))
            assert wait_until(lambda t=turn: source.starts == t)
            b.handle(MicClose(EndReason.SELF))
            assert wait_until(lambda t=turn: source.stops == t)

    떨어진줄 = [r.getMessage() for r in caplog.records if "기본 입력 장치" in r.getMessage()]
    assert len(떨어진줄) == 1, f"발화 세 번에 {len(떨어진줄)}줄이 쌓였다: {떨어진줄}"
    assert "어떤 기본 장치" in 떨어진줄[0], "어느 장치를 골랐는지가 줄에 없다"
    assert "열었다" not in 떨어진줄[0], "이 줄은 못 열었을 때도 적힌다 - 열었다고 쓰면 안 된다"


def test_having_no_input_device_at_all_reads_differently(started, caplog):
    """⚠️ 이름조차 못 읽은 판. 파이에서 카드를 뽑으면 기본 입력 장치가 아예 없다 (-1).

    「이름이 다른 카드가 잡혔다」와 「입력 장치가 하나도 없다」는 손을 대는 자리가 다르다.
    한 줄로 뭉뚱그리면 멀쩡한 케이블부터 뽑아 보게 된다.
    """
    b, source = started(MockSource(fell_back=True, device_name=None))

    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.starts == 1)
        logged(caplog, "기본 입력 장치")   # 못 찾으면 아래 assert 가 같은 말로 fail 낸다

    떨어진줄 = [r.getMessage() for r in caplog.records if "기본 입력 장치" in r.getMessage()]
    assert 떨어진줄, "한 줄도 안 남았다"
    assert "하나도 없을 수 있다" in 떨어진줄[0], 떨어진줄[0]
    assert "None" not in 떨어진줄[0], f"None 을 그대로 내보냈다: {떨어진줄[0]}"


def test_finding_the_card_again_is_logged(started, caplog):
    source = MockSource(fell_back=True)
    b, _ = started(source)

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.starts == 1)
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: source.stops == 1)

        source.fell_back_to_default = False  # USB 카드를 다시 꽂았다
        b.handle(MicOpen(2, 10.0))
        assert wait_until(lambda: source.starts == 2)
        assert logged(caplog, "다시 찾았다")


# --- 끝내기 (4-6절) ---------------------------------------------------------


def test_close_stops_the_worker_and_the_mic():
    """단말은 끝내라는 신호 뒤 5초 안에 끝나야 한다. 마이크를 연 채로도 본다."""
    source = MockSource()
    b = DeviceB(source)
    b.start(lambda event: None)
    worker = b._thread  # 다른 시험이 남긴 같은 이름의 스레드와 섞이지 않게 이것을 쥐고 본다
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    started_at = time.monotonic()
    b.close()
    took_s = time.monotonic() - started_at

    assert source.stops == 1, "연 채로 끝냈다"
    assert took_s < 5.0, f"끝내는 데 {took_s:.2f}초 걸렸다"
    assert not worker.is_alive(), "작업 스레드가 남았다"


def test_close_without_start_and_twice_is_quiet():
    b = DeviceB(MockSource())
    b.close()  # start() 전
    b.start(lambda event: None)
    b.close()
    b.close()  # 두 번째


def test_the_mic_is_closed_after_close_even_with_commands_queued():
    """큐에 지시가 남은 채로 끝내라는 신호가 왔다. 끝난 자리에서 마이크는 닫혀 있어야 한다.

    ⚠️ 어디까지 처리되고 끝나는지는 기계 속도에 달렸다 — _stopping 이 서기 전에 작업 스레드가
       다 처리할 수도 있다. 그래서 「몇 번 열었나」가 아니라 **끝난 자리가 닫혀 있나**로 본다.
       남은 열기 지시를 건너뛰는 것은 147 ms 를 아끼는 일이지 닫힘을 보장하는 장치가 아니다.
    """
    source = MockSource()
    b = DeviceB(source)
    b.start(lambda event: None)
    b.handle(MicOpen(1, 10.0))
    b.handle(MicClose(EndReason.SESSION_END))
    b.handle(MicOpen(2, 10.0))
    b.close()

    assert not source.running, "끝낸 뒤에 마이크가 열린 채 남았다"
    assert source.stops == source.starts, f"연 {source.starts}회 중 {source.stops}회만 닫았다"


# --- 그 밖 ------------------------------------------------------------------


def test_other_events_are_ignored(started):
    """재생·단말 상태는 다른 스토리다. 받아도 예외가 발생하지 않는다."""
    b, source = started()

    b.handle(Play("ssafy-01", 1, 0, "ko", "안녕하세요", True, None))
    b.handle(DeviceState(DeviceStatus.IDLE, False, None))
    b.handle(MicOpen(1, 10.0))  # 뒤의 것이 처리되면 앞의 것도 지나갔다

    assert wait_until(lambda: source.starts == 1)


def test_a_failed_open_still_says_which_device_it_tried(started, caplog):
    """⚠️ 카드가 빠진 판. 파이는 기본 입력 장치가 아예 없어서 **여는 자리에서 예외가 발생한다**
    (2026-11-04 교육장 대조군). 그때가 「무엇을 열려고 했나」가 제일 궁금한 자리다.

    처음에 이 줄을 open() 뒤에만 뒀다가, 하필 이 경우에 한 줄도 안 남는 것을 기기에서 봤다.
    """
    b, source = started(MockSource(fail_times=1, fell_back=True, device_name="기본 장치"))

    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: any("예외가 발생했다" in r.getMessage() for r in caplog.records))

    떨어진줄 = [r.getMessage() for r in caplog.records if "기본 입력 장치" in r.getMessage()]
    assert 떨어진줄, "열다 터졌더니 무엇을 열려고 했는지가 한 줄도 안 남았다"
    assert "기본 장치" in 떨어진줄[0]


def test_a_failed_open_does_not_kill_the_worker(started, caplog):
    """장치가 잠깐 점유된 판. 다음 발언권에서 다시 열어야 한다."""
    b, source = started(MockSource(fail_times=1))

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        b.handle(MicOpen(2, 10.0))
        assert wait_until(lambda: source.starts == 1), "첫 실패 뒤에 작업 스레드가 죽었다"

    assert [r for r in caplog.records if "예외가 발생했다" in r.getMessage()]


def test_wav_source_stands_in_for_the_mic(tmp_path, caplog):
    """노트북에서는 파일로 마이크를 대신한다. 블록이 실제로 오는 것을 끝에서 끝까지 본다."""
    path = write_wav(tmp_path / "ko.wav", BLOCK_FRAMES * 5)
    source = WavSource(path)
    b = DeviceB(source)
    b.start(lambda event: None)

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicOpen(1, 10.0))
        # 「마이크 열림」이 적힌 뒤라야 WavSource 가 읽는 스레드를 띄운 것이다.
        # 그 전에 wait() 를 부르면 아직 아무것도 안 돌아서 바로 참이 돌아온다
        assert wait_until(lambda: any("마이크 열림" in r.getMessage() for r in caplog.records))
        assert wait_until(lambda: source.wait(0.01)), "파일을 다 읽지 못했다"
        b.handle(MicClose(EndReason.SELF))
        b.close()

    close_lines = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert close_lines, f"닫은 자국이 없다: {[r.getMessage() for r in caplog.records]}"
    assert "블록 5개" in close_lines[0], close_lines[0]


def test_a_worker_that_will_not_stop_is_logged_as_an_error(monkeypatch, caplog):
    """⚠️ 대조군 — **안 끝나는 판.**

    닫는 판은 0.001초다(노트북 실측 2026-11-04). 안 닫는 판도 비슷하게 빨라서 그 둘로는
    「끝내기가 되는가」가 안 갈린다. 갈리는 것은 **작업 스레드가 안 끝날 때**이고, 그때
    조용히 지나가면 마이크가 열린 채 남은 것을 아무도 모른다. 여기서 그 자리를 본다.
    """
    monkeypatch.setattr("device.device_b._JOIN_S", 0.05)  # 시험을 2초 동안 세워 두지 않는다
    풀어줄것 = threading.Event()

    class StuckSource(MockSource):
        def stop(self):
            풀어줄것.wait(WAIT_S)  # 끝내라는 신호를 받고도 안 끝난다
            super().stop()

    source = StuckSource()
    b = DeviceB(source)
    b.start(lambda event: None)
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    try:
        with caplog.at_level(logging.ERROR, logger="device.device_b"):
            started_at = time.monotonic()
            b.close()
            took_s = time.monotonic() - started_at

        assert took_s < 1.0, f"안 끝나는 스레드를 {took_s:.2f}초나 기다렸다"
        오류줄 = [r.getMessage() for r in caplog.records if "작업 스레드가" in r.getMessage()]
        assert 오류줄, "안 끝났는데 조용히 지나갔다"
        assert "마이크가 열린 채 남았을 수 있다" in 오류줄[0]
    finally:
        풀어줄것.set()


# --- 재생: 모델 올리기 (S15P31E111-162) ---------------------------------------


class BareModel:
    """번역기·합성기를 흉내 내는 mock. 계약(mt/base.py · tts/base.py)대로 load() 와 is_ready 만 있다.

    close() 가 **없다** - Supertonic 래퍼처럼. 닫는 쪽이 있다고 믿으면 거기서 터진다.
    """

    name = "mock"
    samplerate = 24_000

    def __init__(self, *, fail=False):
        self.is_ready = False
        self.loaded_in = None  # load() 를 부른 스레드 이름
        self._fail = fail

    def load(self):
        if self._fail:
            raise RuntimeError("모델 파일이 없다")
        self.loaded_in = threading.current_thread().name
        self.is_ready = True


class MockModel(BareModel):
    """close() 까지 있는 쪽 (quickmt · gemma)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.closed = 0

    def close(self):
        self.closed += 1
        self.is_ready = False


class MockSink:
    """이어폰을 흉내 내는 mock. test_audio_out.py 의 ManualSink 에 DeviceSink 가 내놓는 값 둘을 더했다."""

    def __init__(self, samplerate, *, fail=False, fell_back=False, device_name="mock card"):
        self.samplerate = samplerate
        self.opened = self.closed = 0
        self.fell_back_to_default = fell_back
        self.device_name = device_name
        self._fail = fail
        self._pull = None

    def open(self, pull):
        if self._fail:
            raise OSError("Invalid sample rate")
        self.opened += 1
        self._pull = pull

    def close(self):
        self.closed += 1


def test_each_model_is_loaded_on_its_own_thread_at_start(started, caplog):
    """올리는 데 파이에서 수 초가 걸린다. 루프도, 마이크 작업 스레드도 아닌 제 스레드가 올린다.

    ⚠️ -178 부터 **올리는 스레드가 둘**이다. 번역기는 재생 스레드, 합성기는 이어폰 스레드다 -
       합성이 번역을 붙잡지 않게 뗐기 때문이다 (device_b.py 머리).
    """
    mt, tts = MockModel(), BareModel()
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        started(mt=mt, tts=tts)
        # is_ready 는 로그보다 먼저 선다. 로그를 기다린다
        assert wait_until(lambda: "번역 모델 올림" in caplog.text and "합성 모델 올림" in caplog.text)

    assert (mt.loaded_in, tts.loaded_in) == ("device-b-play", "device-b-ear")
    assert "번역 모델 올림 (mock," in caplog.text
    assert "합성 모델 올림 (mock, 24000Hz" in caplog.text


def test_close_closes_the_models_that_can_be_closed():
    mt, tts = MockModel(), BareModel()  # tts 에는 close() 가 없다
    b = DeviceB(MockSource(), mt=mt, tts=tts)
    b.start(lambda event: None)
    assert wait_until(lambda: mt.is_ready)

    b.close()

    assert mt.closed == 1
    assert not b._play_thread  # 지웠다. 두 번 닫아도 또 안 닫는다
    b.close()
    assert mt.closed == 1


def test_a_translator_that_fails_to_load_is_an_error_and_the_mic_still_works(started, caplog):
    """모델이 없어도 단말은 뜬다. 다만 **조용히** 뜨지 않는다 - 받은 발화가 안 되는 것을 알려야 한다.

    ⚠️ **합성기는 그래도 올라간다** (-178). -162 까지는 한 스레드가 둘을 차례로 올려서 번역기에서
       멈추면 합성기까지 안 갔다. 지금은 스레드가 갈려 서로 안 기다린다.
    """
    mt, tts = MockModel(fail=True), BareModel()
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source = started(mt=mt, tts=tts)
        assert wait_until(lambda: "번역 모델을 못 올렸다" in caplog.text)
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)

    assert wait_until(lambda: tts.is_ready), "합성기는 다른 스레드가 올린다 - 번역기를 안 기다린다"
    assert "모델 파일이 없다" in caplog.text  # 왜 못 올렸는지가 남는다


def test_a_synthesizer_that_fails_to_load_still_lets_the_subtitles_through(started, caplog):
    """⚠️ -178. 소리만 안 난다 - 자막은 그대로 간다. 로그도 그렇게 읽혀야 한다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, _ = started(lang="ko", mt=MockTranslator(["Hello."]), tts=BareModel(fail=True), split=split)
        seen = watch_subtitles(b)
        assert wait_until(lambda: "합성 모델을 못 올렸다" in caplog.text)
        b.handle(play())
        assert wait_until(lambda: seen and seen[-1][2])

    assert [text for _, text, done, _ in seen if done] == ["Hello."]
    assert "자막은 뜬다" in caplog.text


def test_without_models_there_is_no_play_thread(started):
    b, _ = started()
    assert b._play_thread is None


def test_a_model_that_fails_to_close_is_logged_not_raised(caplog):
    class StuckModel(MockModel):
        def close(self):
            raise OSError("닫다 터졌다")

    b = DeviceB(MockSource(), mt=StuckModel(), tts=BareModel())
    b.start(lambda event: None)
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.close()

    assert "모델을 닫다 예외가 발생했다" in caplog.text


# --- 재생: 이어폰 열기 (티켓 3-2: 모델을 올린 뒤, 합성 모델이 알려 준 표본율로) ---------


def test_the_ear_opens_after_the_models_with_the_synthesizer_samplerate(started, caplog):
    sinks = []

    def make_sink(rate):
        sinks.append(MockSink(rate))
        return sinks[-1]

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _ = started(mt=MockModel(), tts=BareModel(), sink=make_sink)
        assert wait_until(lambda: "이어폰 열림" in caplog.text)

    assert b._ear.is_open
    assert [s.samplerate for s in sinks] == [24_000]  # 내가 고른 값이 아니라 합성기의 값
    assert sinks[0].opened == 1
    assert "이어폰 열림 (24000Hz, mock card)" in caplog.text
    assert caplog.text.index("모델 올림") < caplog.text.index("이어폰 열림")


def test_an_ear_that_fails_to_open_is_an_error_and_the_mic_still_works(started, caplog):
    """단말에서 목 합성기(24000)로 띄우면 USB 카드가 그 값을 안 받아 여기서 난다. 단말은 뜬다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source = started(mt=MockModel(), tts=BareModel(), sink=lambda rate: MockSink(rate, fail=True))
        assert wait_until(lambda: "이어폰을 못 열었다 (24000Hz)" in caplog.text)
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)

    assert b._ear is None
    assert "Invalid sample rate" in caplog.text


def test_falling_back_to_the_default_output_device_is_a_warning(started, caplog):
    """DeviceSink 는 「이름으로 못 찾았다」까지만 적는다. 어디로 열렸는지는 여기서 적는다 (티켓 4-1)."""
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        started(mt=MockModel(), tts=BareModel(),
                sink=lambda rate: MockSink(rate, fell_back=True, device_name="HDMI (ALSA)"))
        assert wait_until(lambda: "이어폰 열림" in caplog.text)

    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warned) == 1
    assert "기본 출력 장치로 열렸다: HDMI (ALSA)" in warned[0].getMessage()


def test_close_closes_the_ear_before_the_synthesizer():
    """이어폰이 꺼내 가는 동안 합성 모델을 닫으면 안 된다. 둘은 **한 스레드**라 순서가 선다.

    ⚠️ 번역기는 다른 스레드(재생)가 닫는다. 이어폰과 순서를 다툴 일이 없다 - 통을 같이 안 쓴다.
    """
    order = []

    class Synthesizer(BareModel):
        def close(self):
            order.append("model")

    class Sink(MockSink):
        def close(self):
            order.append("ear")

    mt = MockModel()
    b = DeviceB(MockSource(), mt=mt, tts=Synthesizer(), sink=lambda rate: Sink(rate))
    b.start(lambda event: None)
    assert wait_until(lambda: b._ear is not None)

    b.close()

    assert order == ["ear", "model"]
    assert b._ear is None
    assert mt.closed == 1, "번역기도 닫힌다 - 닫는 스레드만 다르다"


def test_the_ear_is_not_opened_when_the_synthesizer_fails(started, caplog):
    """⚠️ 가르는 것은 **합성기**다. 번역기가 못 올라가도 이어폰은 열린다 - 스레드가 다르다."""
    sinks = []
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        started(mt=MockModel(), tts=BareModel(fail=True), sink=lambda rate: sinks.append(rate))
        assert wait_until(lambda: "합성 모델을 못 올렸다" in caplog.text)

    assert sinks == []


# --- 재생: 지시 → 옮기기 → 합성 → 이어폰 (티켓 1절·2-4) --------------------------


def split(text):
    """interp.tts.split_clauses 의 흉내. 문장부호 뒤 공백에서 자르고 공백을 한 칸으로 줄인다. 짧은 구 붙이기는 뺐다."""
    text = " ".join(text.split())
    return [c for c in re.split(r"(?<=[,.!?])\s+", text) if c]


class MockTranslator(MockModel):
    """조각을 정해 둔 대로 흘린다. 흘릴 때마다 trace 에 적어 합성과의 순서를 본다."""

    def __init__(self, pieces=(), *, trace=None, fail=False, fail_load=False):
        super().__init__(fail=fail_load)
        self.pieces, self.trace, self.calls = list(pieces), trace if trace is not None else [], []
        self.cancelled = False
        self._broken = fail  # BareModel 의 _fail(fail_load)은 「못 올린다」다. 이쪽은 「옮기다 터진다」

    def translate(self, text, src, tgt, glossary=None):
        self.calls.append((text, src, tgt, glossary))
        if self._broken:
            raise RuntimeError("번역기가 터졌다")
        for piece in self.pieces:
            if self.cancelled:
                return
            self.trace.append(f"mt:{piece}")
            yield piece

    def cancel(self):
        self.cancelled = True


class MockSynthesizer(BareModel):
    """구 하나를 글자 수만큼의 샘플로 바꾼다. 조각마다 delay 만큼 쉰다 (중단 시험용)."""

    def __init__(self, *, trace=None, chunks=1, delay=0.0):
        super().__init__()
        self.trace, self.calls = trace if trace is not None else [], []
        self.chunks, self.delay = chunks, delay
        self.cancelled = False
        self.voice = 0  # 기본 목소리 번호 (Supertonic 래퍼처럼 구마다 읽는다). voices 에 구마다 그때 값을 적는다
        self.voices = []

    def synthesize(self, text, lang):
        self.calls.append((text, lang))
        self.voices.append(self.voice)
        self.trace.append(f"tts:{text}")
        for _ in range(self.chunks):
            if self.cancelled:
                return
            if self.delay:
                time.sleep(self.delay)
            yield b"\x01\x00" * len(text)

    def cancel(self):
        self.cancelled = True


class PullingSink(MockSink):
    """꺼내 간 소리를 모아 둔다. 시험이 pull() 로 장치 역할을 한다."""

    def __init__(self, samplerate, **kw):
        super().__init__(samplerate, **kw)
        self.taken = b""

    def pull(self, want=1 << 20):
        out = self._pull(want)
        self.taken += out
        return out


def watch_subtitles(b):
    """화면에 민 번역 자막을 (seq, 글, 끝났나) 로 모은다. 모은 목록을 돌려준다.

    ⚠️ **가로채는 까닭**: 화면 서버는 루프가 없으면 미는 쪽이 전부 조용히 지나간다
       (screen_ws.py start). 이 파일에는 루프가 없으므로 여기서 받아 본다. 메시지 모양 자체는
       device/tests/test_screen_ws.py 가 진짜 WebSocket 으로 본다.
    """
    seen = []
    b.screen.translated = lambda seq, text, done, stopped=False: seen.append((seq, text, done, stopped))
    return seen


def playing(started, *, pieces=(), lang="ko", trace=None, **models):
    """재생까지 준비된 DeviceB 와 (번역기, 합성기, 이어폰). trace 하나를 둘이 같이 쓴다.

    번역기·합성기를 직접 주면서 둘의 순서를 보려면 같은 trace 를 여기에도 준다.
    """
    trace = [] if trace is None else trace
    mt = models.pop("mt", None) or MockTranslator(pieces, trace=trace)
    tts = models.pop("tts", None) or MockSynthesizer(trace=trace)
    sinks = []

    def make_sink(rate):
        sinks.append(PullingSink(rate))
        return sinks[-1]

    b, _ = started(lang=lang, mt=mt, tts=tts, split=split, sink=make_sink, **models)
    assert wait_until(lambda: b._ear is not None and b._ear.is_open)
    return b, mt, tts, sinks[0], trace


def play(sender="ssafy-03", turn=1, index=1, lang="en", text="Hello.", translate=True):
    return Play(sender, turn, index, lang, text, translate, None)


def test_an_untranslated_play_goes_straight_to_the_synthesizer(started, caplog):
    """translate=False: 번역기를 안 거치고 원문 언어 그대로 구로 나눠 합성한다."""
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, mt, tts, sink, _ = playing(started)
        b.handle(play(lang="ko", text="안녕하세요. 반갑습니다.", translate=False))
        assert wait_until(lambda: "재생 [ssafy-03]" in caplog.text)

    assert mt.calls == []
    assert tts.calls == [("안녕하세요.", "ko"), ("반갑습니다.", "ko")]
    assert sink.pull(1 << 20)[: 2 * 12] == b"\x01\x00" * 12  # 통에 든 것이 장치로 나간다 (6글자 + 6글자)
    assert "(ko→ko, 그대로): 구 2개" in caplog.text


@pytest.mark.parametrize(("play_voice", "my_voice", "sid"), [
    ("male", "female", 8),   # 말한 사람이 고른 것이 먼저다
    (None, "female", 2),     # 안 실려 왔으면(옛 단말) 내 설정
    (None, None, 0),         # 아무도 안 골랐으면 합성기 기본값
], ids=["speaker", "mine", "default"])
def test_the_voice_is_the_speakers_then_mine_then_the_synthesizers_default(started, play_voice, my_voice, sid):
    b, _, tts, _, _ = playing(started, voice=my_voice)
    b.handle(Play("ssafy-03", 1, 1, "ko", "안녕하세요. 반갑습니다.", False, play_voice))
    assert wait_until(lambda: len(tts.calls) == 2)
    assert tts.voices == [sid, sid]


def test_each_play_picks_its_own_voice(started):
    """진행자(남성)와 참여자(여성)가 번갈아 말하면 같은 이어폰에서 둘이 다른 목소리로 들린다."""
    b, _, tts, _, _ = playing(started)
    b.handle(Play("ssafy-01", 1, 1, "ko", "안녕하세요.", False, "male"))
    b.handle(Play("ssafy-03", 2, 1, "ko", "반갑습니다.", False, "female"))
    b.handle(Play("ssafy-04", 3, 1, "ko", "네.", False, None))
    assert wait_until(lambda: len(tts.calls) == 3)
    assert tts.voices == [8, 2, 0]


def test_a_sentence_i_say_carries_my_voice_and_set_voice_changes_the_next_one(speaking):
    """Spoken.voice = 내 설정. 설정 화면에서 바꾸면 다음 문장부터다 (set_voice)."""
    b, source, asr, control = speaking(voice="female")
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)
    asr.say("하나")
    assert wait_until(lambda: any(isinstance(e, Spoken) for e in control.events))
    b.set_voice("male")
    asr.say("둘")
    assert wait_until(lambda: sum(isinstance(e, Spoken) for e in control.events) == 2)
    assert [(e.text, e.voice) for e in control.events if isinstance(e, Spoken)] == [("하나", "female"), ("둘", "male")]


def test_a_translated_play_is_split_into_clauses_for_the_ear(started):
    """옮긴 글을 구로 나눠 하나씩 합성한다. 번역기는 발화마다 **한 번** 돈다."""
    b, mt, tts, _, _ = playing(started, pieces=["Hello, ", "every", "one. Good ", "morning."], lang="en")
    b.handle(play(lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: len(tts.calls) == 3)

    assert mt.calls == [("안녕하세요 여러분. 좋은 아침입니다.", "ko", "en", None)]
    assert [c[0] for c in tts.calls] == ["Hello,", "everyone.", "Good morning."]
    assert [c[1] for c in tts.calls] == ["en"] * 3


def test_the_translation_does_not_wait_for_the_synthesizer(started):
    """⚠️ **-178 이 하는 일이 이것이다.** 합성이 느려도 번역은 끝까지 간다.

    -162 까지는 한 스레드가 「옮기고 바로 합성」을 되풀이해서, 다음 구를 옮기는 일이 **합성이
    끝나야** 일어났다. 그러면 자막이 소리를 따라 늦는다 - 2026-11-06 파이 실측에서 한 발화의
    번역이 다 끝나는 시각이 0.772초 ↔ 5.710초로 갈린 자리다 (device_b.py 머리).

    구 하나를 만드는 데 0.1초를 쓰게 해 둔다. 번역기는 안 쉬므로, 안 떼어 놓았으면 마지막
    조각이 **둘째 구를 만들기 시작한 뒤에야** 나온다.
    """
    trace = []
    b, _, tts, _, _ = playing(started, lang="en", trace=trace,
                              mt=MockTranslator(["Hello, ", "every", "one. Good ", "morning."], trace=trace),
                              tts=MockSynthesizer(trace=trace, delay=0.1))
    b.handle(play(lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: len(tts.calls) == 3)

    assert trace.index("mt:morning.") < trace.index("tts:everyone."), \
        f"번역이 합성을 기다렸다: {trace}"


def test_the_target_language_is_mine_not_the_senders(started):
    b, mt, tts, _, _ = playing(started, pieces=["안녕하세요."], lang="ko")
    b.handle(play(lang="en", text="Hello.", translate=True))
    assert wait_until(lambda: tts.calls)

    assert mt.calls[0][1:3] == ("en", "ko")
    assert tts.calls == [("안녕하세요.", "ko")]


def test_the_glossary_is_handed_to_the_translator(started):
    b, mt, tts, _, _ = playing(started, pieces=["x."], glossary="용어집")
    b.handle(play())
    assert wait_until(lambda: tts.calls)

    assert mt.calls[0][3] == "용어집"


def test_a_play_without_an_open_ear_still_shows_the_subtitle(started, caplog):
    """⚠️ -178. 이어폰이 안 열려도 **소리만** 안 난다. 버리는 것은 발화가 아니라 소리다."""
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b, _ = started(lang="ko", mt=MockTranslator(["x."]), tts=MockSynthesizer(), split=split,
                       sink=lambda rate: MockSink(rate, fail=True))
        seen = watch_subtitles(b)
        assert wait_until(lambda: "이어폰을 못 열었다" in caplog.text)
        b.handle(play(text="안 들린다"))
        assert wait_until(lambda: "소리를 못 낸다" in caplog.text)

    assert "[ssafy-03] 5자" in caplog.text  # 원문은 --log-text 일 때만 (S15P31E111-183)
    assert "안 들린다" not in caplog.text
    assert [text for _, text, done, _ in seen if done] == ["x."], "소리는 못 내도 자막은 갔어야 한다"


def test_a_failing_translation_does_not_kill_the_play_thread(started, caplog):
    b, mt, tts, sink, _ = playing(started, mt=MockTranslator(fail=True))
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(play(text="터진다"))
        assert wait_until(lambda: "옮기다 예외가 발생했다" in caplog.text)
    b.handle(play(lang="ko", text="다음.", translate=False))
    assert wait_until(lambda: tts.calls)

    assert tts.calls == [("다음.", "ko")]
    assert "번역기가 터졌다" in caplog.text


def test_plays_are_spoken_one_at_a_time_in_order(started):
    b, _, tts, _, _ = playing(started)
    b.handle(play(index=1, lang="ko", text="하나.", translate=False))
    b.handle(play(index=2, lang="ko", text="둘.", translate=False))
    assert wait_until(lambda: len(tts.calls) == 2)

    assert [c[0] for c in tts.calls] == ["하나.", "둘."]


def test_close_stops_a_running_synthesis(started, caplog):
    """단말은 끝내라는 신호 뒤 5초 안에 끝나야 한다. 합성 중이면 그 구를 다 만들지 않고 멈춘다."""
    tts = MockSynthesizer(chunks=200, delay=0.02)  # 안 멈추면 4초
    b, mt, tts, sink, _ = playing(started, tts=tts)
    b.handle(play(lang="ko", text="긴 말.", translate=False))
    assert wait_until(lambda: tts.calls)

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        started_at = time.monotonic()
        b.close()

    assert time.monotonic() - started_at < 1.0
    assert tts.cancelled and mt.cancelled
    assert "안 끝났다" not in caplog.text
    assert sink.closed == 1


def test_the_start_rule_holds_short_clauses_and_the_switch_turns_it_off(started, caplog):
    """티켓 3-3: ②는 다음 구를 만드는 동안 들을 소리가 없으면 하나 더 만들고 시작한다. ③은 바로 시작한다.

    합성이 글자당 0.01초, 소리는 글자당 1샘플(거의 0초)이라 ②는 끝까지 쌓았다가 넣는다. 규칙 자체는 test_play.py 가 본다.
    """
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _, _, _, _ = playing(started, tts=MockSynthesizer(delay=0.01))
        b.handle(play(lang="ko", text="하나. 둘.", translate=False))
        assert wait_until(lambda: "시작 전 쌓은 구 2개" in caplog.text)

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _, _, _, _ = playing(started, tts=MockSynthesizer(delay=0.01), fill_first=False)
        b.handle(play(lang="ko", text="하나. 둘.", translate=False))
        assert wait_until(lambda: "구 2개 (시작 전 쌓은 구 0개)" in caplog.text)


def test_close_during_a_play_stops_at_the_next_clause_even_if_the_synthesizer_ignores_cancel(started):
    """⚠️ 2호기에서 본 것: Supertonic 은 cancel() 을 받아도 만들던 구를 끝까지 만들고, 다음 synthesize() 가
    그 표를 지운다. 래퍼만 믿으면 발화 끝까지 간다. 구 사이에서 끝내는 중인지 본다."""

    class DeafSynthesizer(MockSynthesizer):
        def cancel(self):
            pass  # 못 듣는다

    tts = DeafSynthesizer(chunks=5, delay=0.04)  # 구 하나 0.2초
    b, _, _, _, _ = playing(started, tts=tts)
    b.handle(play(lang="ko", text="하나. 둘. 셋. 넷. 다섯.", translate=False))
    assert wait_until(lambda: tts.calls)

    started_at = time.monotonic()
    b.close()

    assert time.monotonic() - started_at < 1.0
    assert len(tts.calls) <= 2, f"끝내라는데 구를 {len(tts.calls)}개나 만들었다"
# --- 번역 자막 (S15P31E111-178) ------------------------------------------------
#
# ⚠️ 여기서 보는 것은 **B 가 화면에 무엇을 몇 번 미나**다. 메시지 모양(봉투·칸 이름)은
#    device/tests/test_screen_ws.py 가 진짜 WebSocket 으로 본다.


class SteppedTranslator(MockTranslator):
    """앞쪽 조각을 내고 **신호를 기다렸다가** 나머지를 낸다.

    끼어들기를 **구 사이에** 끼워 넣으려고 둔다. 안 그러면 조각이 한꺼번에 나가 버려서
    「멈춘 뒤 더 안 흐르나」를 볼 자리가 없다.
    """

    def __init__(self, pieces, *, hold_after, **kw):
        super().__init__(pieces, **kw)
        self.hold_after = hold_after
        self.go = threading.Event()

    def translate(self, text, src, tgt, glossary=None):
        self.calls.append((text, src, tgt, glossary))
        for i, piece in enumerate(self.pieces):
            if i == self.hold_after:
                assert self.go.wait(WAIT_S), "신호를 못 받았다"
            if self.cancelled:
                return
            self.trace.append(f"mt:{piece}")
            yield piece


def held(trace=None):
    """구 하나를 내고 멈춰 서는 번역기. 조각 넷이 구 셋이 된다 (Hello, / everyone. / Good morning.)."""
    return SteppedTranslator(["Hello, ", "every", "one. Good ", "morning."], hold_after=2, trace=trace)


def test_the_translated_subtitle_grows_clause_by_clause_under_the_same_seq(started):
    """구가 나올 때마다 한 번씩, **같은 seq 를 가리켜** 간다. 글은 지금까지 옮긴 전부다."""
    b, _, _, _, _ = playing(started, pieces=["Hello, ", "every", "one. Good ", "morning."], lang="en")
    seen = watch_subtitles(b)
    b.handle(play(lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: seen and seen[-1][2])

    assert seen == [
        (1, "Hello,", False, False),
        (1, "Hello, everyone.", False, False),
        (1, "Hello, everyone. Good morning.", False, False),
        (1, "Hello, everyone. Good morning.", True, False),  # 마침 신호. 잘린 것이 아니다
    ]


def test_one_utterance_costs_one_subtitle_message_per_clause_plus_one(started):
    """티켓 2-2: 구 단위면 발화 하나에 최악 4개다. 조각 단위로 바꾸면 긴 문장 하나에 30개가 된다.

    ⚠️ 마침 신호가 **하나 더** 든다. done 을 마지막 구에 얹으려면 구를 하나 쥐고 다음 구를
       기다려야 알 수 있는데, 그러면 첫 자막이 0.21초에서 0.4초 안팎으로 밀린다(짐작) (screen_ws.py 머리).
    """
    b, _, _, _, _ = playing(started, pieces=["Hello, ", "every", "one. Good ", "morning."], lang="en")
    seen = watch_subtitles(b)
    b.handle(play(lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: seen and seen[-1][2])

    assert [done for _, _, done, _ in seen] == [False, False, False, True]  # 구 3 + 마침 1


def test_a_play_in_my_own_language_sends_no_subtitle(started):
    """⚠️ 원문 줄이 「번역이 안 온다」를 이미 싣고 갔다 (screen_ws willTranslate). 더 보낼 것이 없다."""
    b, _, tts, _, _ = playing(started)
    seen = watch_subtitles(b)
    b.handle(play(lang="ko", text="안녕하세요.", translate=False))
    b.handle(play(lang="ko", text="다음.", translate=False))  # 뒤의 것이 처리되면 앞의 것도 지나갔다
    assert wait_until(lambda: len(tts.calls) == 2)

    assert seen == []


def test_the_subtitle_flows_without_a_synthesizer(started):
    """**이어폰을 빼고도 화면에 번역이 흐르면 끝난 것이다** (티켓 완료 조건).

    --play 를 안 준 단말이 이 회차다. 합성기가 없으니 이어폰 스레드도 안 선다.
    """
    b, _ = started(lang="ko", mt=MockTranslator(["안녕하세요, ", "여러", "분."]), split=split)
    seen = watch_subtitles(b)
    b.handle(play(lang="en", text="Hello, everyone."))
    assert wait_until(lambda: seen and seen[-1][2])

    assert b._ear_thread is None and b._ear is None
    assert seen == [(1, "안녕하세요,", False, False),
                    (1, "안녕하세요, 여러분.", False, False),
                    (1, "안녕하세요, 여러분.", True, False)]


def test_a_play_without_a_translator_is_dropped_with_a_warning(started, caplog):
    """⚠️ 조합표 ② 의 마지막 칸. -162 까지는 꺼낼 쪽이 없는데 큐에 쌓였다."""
    b, _ = started()  # 번역기도 합성기도 없다
    seen = watch_subtitles(b)
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b.handle(play(text="아무도 안 꺼낸다"))

    assert "번역기가 없어 받은 발화를 버린다" in caplog.text
    assert "[ssafy-03] 아무도 안 꺼낸다" in caplog.text
    assert len(b._plays) == 0, "꺼낼 쪽이 없는데 줄에 쌓였다"
    # ⚠️ 원문 줄은 willTranslate=true 로 이미 나갔다. 안 닫으면 회의 내내 「번역 중」이다
    assert seen == [(1, "", True, False)], "버린 발화의 자막을 안 닫았다"


def test_a_translator_that_never_loaded_still_closes_every_subtitle(started, caplog):
    """⚠️ **모델이 없는 단말에서는 받은 발화가 전부 이 길로 온다.** 안 닫으면 화면이 통째로
    「번역 중」이 된다 - 단말은 멀쩡히 뜨는데 화면만 거짓말을 한다."""
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b, _ = started(lang="ko", mt=MockTranslator(["x."], fail_load=True), split=split)
        seen = watch_subtitles(b)
        assert wait_until(lambda: "번역 모델을 못 올렸다" in caplog.text)
        b.handle(play(index=1, text="첫째"))
        b.handle(play(index=2, text="둘째"))
        assert wait_until(lambda: len(seen) == 2)

    assert seen == [(1, "", True, False), (2, "", True, False)]
    assert "번역기가 안 올라가 옮길 발화를 버린다" in caplog.text


def test_a_play_without_my_language_still_closes_the_subtitle(started, caplog):
    """lang 을 안 받은 회차(main.py 가 안 줬다). 옮길 수 없지만 자막 줄은 닫아 줘야 한다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, _ = started(mt=MockTranslator(["x."]), split=split)  # lang 없음
        seen = watch_subtitles(b)
        b.handle(play())
        assert wait_until(lambda: seen)

    assert seen == [(1, "", True, False)]
    assert "내 언어를 모른다" in caplog.text


# --- 끼어들기 (StopPlay, S15P31E111-178. device_b.py 머리 조합표 ③) ----------------


def test_a_barge_in_stops_the_translation_and_the_subtitle_stops_growing(started):
    """소리만 멈추고 자막이 계속 흐르면 화면과 귀가 어긋난다. 멈춘 뒤 **한 줄도 더 안 간다.**"""
    mt = held()
    b, _, _, _, _ = playing(started, mt=mt, lang="en")
    seen = watch_subtitles(b)
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: seen), "첫 구가 아직 안 나갔다"

    b.handle(StopPlay("ssafy-03"))
    mt.go.set()  # 번역기를 풀어 준다. 그래도 더 나가면 안 된다
    assert wait_until(lambda: seen[-1][2])

    assert mt.cancelled
    assert seen == [(1, "Hello,", False, False),
                    (1, "Hello,", True, True)], "멈춘 뒤에 자막이 더 흘렀다"


def test_a_barge_in_before_any_clause_closes_the_subtitle_as_stopped(started):
    """⚠️ **빈 글로 닫히는 일이 흔하다.** 2026-11-06 노트북 회차에서 본 자리다.

    발화 하나가 보통 구 하나라(실측 중앙 1개), 문장 중간에 끼어들면 구가 **하나도** 안 끝난
    채 잘린다. 그때 translated 가 "" 인데, stopped 가 없으면 화면이 그것을 「번역 결과가 빈
    글」로 읽는다 - 잘린 것과 구별이 안 된다.
    """
    mt = SteppedTranslator(["Hello, ", "every"], hold_after=1)  # 구 하나가 닫히기 전에 멈춰 선다
    b, _, _, _, _ = playing(started, mt=mt, lang="en")
    seen = watch_subtitles(b)
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요 여러분."))
    assert wait_until(lambda: mt.calls), "번역이 아직 시작도 안 했다"

    b.handle(StopPlay("ssafy-03"))
    mt.go.set()
    assert wait_until(lambda: seen)

    assert seen == [(1, "", True, True)], "빈 글이 「다 왔다」로 닫혔다"


def test_a_barge_in_drops_the_waiting_plays_from_that_sender(started, caplog):
    """표만 세우고 두면 **소리는 안 나도 자막은 끝까지 흐른다.** 대기 중인 것도 같이 버린다."""
    mt = held()
    b, _, _, _, _ = playing(started, mt=mt, lang="en")
    seen = watch_subtitles(b)
    b.handle(play(sender="ssafy-03", index=1, lang="ko", text="첫째."))
    assert wait_until(lambda: seen)
    b.handle(play(sender="ssafy-03", index=2, lang="ko", text="둘째."))  # 큐에서 기다린다
    b.handle(play(sender="ssafy-03", index=3, lang="ko", text="셋째."))

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(StopPlay("ssafy-03"))
    mt.go.set()
    # 다른 단말 것을 뒤에 보내, 그것이 처리된 것을 보고 앞의 둘도 지나갔다고 읽는다 (FIFO)
    b.handle(play(sender="ssafy-04", index=1, lang="ko", text="다음."))
    assert wait_until(lambda: len(mt.calls) == 2)

    assert [c[0] for c in mt.calls] == ["첫째.", "다음."], "버려야 할 대기 발화를 옮겼다"
    assert "버린 대기 발화 2개" in caplog.text
    # ⚠️ 버린 둘도 원문은 willTranslate=true 로 나갔다. _play 를 한 번도 안 지나므로
    #    닫아 줄 자리가 _stop_play 밖에 없다 - 안 닫으면 그 두 줄이 회의 내내 「번역 중」이다
    closed = [(seq, text, stopped) for seq, text, done, stopped in seen if done]
    assert (2, "", True) in closed and (3, "", True) in closed, f"버린 대기 발화의 자막이 안 닫혔다: {seen}"


def test_a_barge_in_leaves_another_senders_play_alone(started):
    """⚠️ 걸리지도 않은 쪽에 cancel 을 걸면 **엉뚱한 사람의 발화가 끊긴다** (조합표 ③)."""
    mt = held()
    b, _, _, _, _ = playing(started, mt=mt, lang="en")
    seen = watch_subtitles(b)
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: seen)

    b.handle(StopPlay("ssafy-09"))  # 상관없는 단말이다
    mt.go.set()
    assert wait_until(lambda: seen[-1][2])

    assert not mt.cancelled
    assert seen[-1] == (1, "Hello, everyone. Good morning.", True, False), "남의 끼어들기에 끊겼다"


def test_a_barge_in_does_not_let_the_next_sender_start_before_the_cancel_lands(started):
    """⚠️ 멈추라는 말을 **락을 놓고 나서** 전하면 늦는다.

    그 틈에 재생 스레드가 멈춘 발화를 끝내고 **다음 사람 발화**를 꺼내 번역에 들어갈 수 있다.
    그때 닿는 mt.cancel() 이 엉뚱한 사람의 번역을 자르는데, 그 발화에는 멈춤 표가 없어
    자막이 **「다 왔다」로 닫힌다** - 잘린 줄을 화면이 멀쩡한 번역으로 읽는다.

    틈을 손으로 벌려 본다. cancel() 을 붙잡아 두고, 그 동안 멈춘 발화를 끝나게 한 뒤
    **다음 사람 발화가 시작됐는가**를 본다. 락 안에서 전하면 재생 스레드가 _done 에서
    기다리므로 시작될 수 없다.
    """

    class HeldCancel(SteppedTranslator):
        """cancel() 이 신호를 받을 때까지 돌아오지 않는다."""

        def __init__(self, pieces, **kw):
            super().__init__(pieces, **kw)
            self.in_cancel = threading.Event()
            self.let_cancel_finish = threading.Event()

        def cancel(self):
            self.in_cancel.set()
            assert self.let_cancel_finish.wait(WAIT_S), "신호를 못 받았다"
            super().cancel()

    mt = HeldCancel(["Hello, ", "every", "one. Good ", "morning."], hold_after=2)
    b, _, _, _, _ = playing(started, mt=mt, lang="en")
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요 여러분."))
    assert wait_until(lambda: mt.calls), "번역이 아직 시작도 안 했다"
    b.handle(play(sender="ssafy-04", lang="ko", text="다음 사람."))  # 줄에서 기다린다. 안 버려진다

    threading.Thread(target=lambda: b.handle(StopPlay("ssafy-03")), name="barge-in", daemon=True).start()
    assert mt.in_cancel.wait(WAIT_S), "멈추라는 말이 안 왔다"
    mt.go.set()  # 멈춘 발화를 풀어 준다 - 멈춤 표를 보고 바로 끝난다
    time.sleep(0.2)  # 재생 스레드가 다음 것으로 넘어갈 만한 시간

    assert len(mt.calls) == 1, f"멈추라는 말이 닿기 전에 다음 사람 발화가 시작됐다: {mt.calls}"
    mt.let_cancel_finish.set()
    assert wait_until(lambda: len(mt.calls) == 2), "끼어들기가 끝났는데 다음 사람 발화가 안 간다"


def test_a_translator_that_raises_immediately_does_not_wedge_the_ear_thread(started, caplog):
    """⚠️ 래퍼 계약(mt/base.py)이 약속한 것은 Iterator 뿐이다. 제너레이터가 아니라 **부르는 그
    자리에서** 터지는 래퍼가 오면, try 밖에서 부를 때 이어폰 스레드가 끝 표를 못 받아 영영 기다린다.
    그러면 _now_speaking 이 영영 차 있어 **그 뒤 발화가 하나도 소리로 안 난다.**
    """

    class EagerlyBroken(MockTranslator):
        def translate(self, text, src, tgt, glossary=None):
            self.calls.append((text, src, tgt, glossary))
            raise RuntimeError("부르자마자 터졌다")  # yield 가 없다 - 제너레이터가 아니다

    b, _, tts, _, _ = playing(started, mt=EagerlyBroken(["x."]))
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(play(index=1, text="터진다"))
        assert wait_until(lambda: "옮기다 예외가 발생했다" in caplog.text)

    b.handle(play(index=2, lang="ko", text="다음.", translate=False))
    assert wait_until(lambda: tts.calls), "이어폰 스레드가 걸렸다 - 끝 표를 못 받았다"
    assert [c[0] for c in tts.calls] == ["다음."]


def test_a_screen_that_throws_while_closing_a_subtitle_does_not_kill_the_loop(started, caplog):
    """⚠️ handle 은 **A 의 루프 스레드**다. 여기서 예외가 올라가면 루프가 끝나고 MQTT·마이크·
    발언권이 같이 죽는다. 화면이 안 그려지는 것과 단말이 꺼지는 것은 다르다.

    자막을 닫는 길은 handle 의 screen.handle 경계 **밖**이라 따로 막아야 한다.
    """
    b, _ = started()  # 번역기가 없다 - handle 이 바로 자막을 닫는 길이다

    def boom(*args, **kw):
        raise RuntimeError("화면이 터졌다")

    b.screen.translated = boom
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(play(text="화면이 터진다"))  # 올라오면 여기서 시험이 깨진다
        b.handle(MicOpen(1, 10.0))  # 뒤의 것이 처리되면 앞의 것도 지나갔다

    assert "화면에 번역 자막을 닫다 예외가 발생했다" in caplog.text


def test_a_barge_in_that_throws_does_not_kill_the_loop(started, caplog):
    """끼어들기 한 번 때문에 단말이 꺼지면 안 된다. 이어폰·래퍼를 건드리는 길이라 경계가 필요하다."""
    tts = MockSynthesizer(chunks=50, delay=0.02)  # 구 하나 1초. 그동안 이어폰 쪽이 「쥔 것」이 된다
    b, _, tts, _, _ = playing(started, pieces=["Hello."], tts=tts, lang="en")
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요."))
    assert wait_until(lambda: tts.calls), "합성이 아직 시작도 안 했다"

    def boom():
        raise RuntimeError("이어폰이 터졌다")

    original, b._ear.stop = b._ear.stop, boom
    try:
        with caplog.at_level(logging.ERROR, logger="device.device_b"):
            b.handle(StopPlay("ssafy-03"))  # 올라오면 여기서 시험이 깨진다
            b.handle(MicOpen(1, 10.0))  # 뒤의 것이 처리되면 앞의 것도 지나갔다
    finally:
        b._ear.stop = original  # 끝낼 때 또 터지지 않게 되돌린다

    assert "멈추라는 말을 못 전했다: 이어폰" in caplog.text
    assert "이어폰이 터졌다" in caplog.text


def test_a_barge_in_waits_for_the_thread_that_is_taking_a_play(started):
    """⚠️ 꺼내기와 「내가 쥐었다」를 적기는 **한 자리**여야 한다.

    갈라져 있으면 그 사이에 든 끼어들기가 **큐에도 없고 쥔 것도 아닌** 발화를 못 보고 지나간다 -
    창이 마이크로초라 눈에 안 띄는데, 그때 나는 것이 하필 「멈춘 뒤에도 자막이 흐른다」다.
    그 자리를 잡고 있는 동안 끼어들기가 못 들어오는 것으로 본다 (device_b.py __init__ 의 락 주석).
    """
    b, _, _, _, _ = playing(started, pieces=["Hello."], lang="en")
    done = threading.Event()

    def barge_in():
        b.handle(StopPlay("ssafy-03"))
        done.set()

    with b._play_lock:
        threading.Thread(target=barge_in, name="barge-in", daemon=True).start()
        assert not done.wait(0.2), "끼어들기가 꺼내는 자리를 지나쳐 들어왔다"

    assert done.wait(WAIT_S), "락을 놓았는데도 끼어들기가 안 끝났다"


def test_a_barge_in_does_not_block_that_senders_next_play(started):
    """끼어들기는 발언권이 옮겨간 것이지 그 사람을 끊은 것이 아니다. 다음 발화는 그대로 간다."""
    b, _, _, _, _ = playing(started, pieces=["Hello."], lang="en")
    b.handle(StopPlay("ssafy-03"))  # 쥔 것도 대기도 없다
    seen = watch_subtitles(b)

    b.handle(play(sender="ssafy-03"))
    assert wait_until(lambda: seen and seen[-1][2])

    assert seen[-1][1] == "Hello."


class GatedSynthesizer(MockSynthesizer):
    """gate 가 든 구에서 go 가 설 때까지 선다. cancel 이 오면 바로 풀리고 소리를 안 낸다 (S15P31E111-242)."""

    def __init__(self, gate):
        super().__init__()
        self.gate, self.waiting, self.go = gate, threading.Event(), threading.Event()

    def synthesize(self, text, lang):
        if self.gate in text:
            self.waiting.set()
            self.go.wait(WAIT_S)
            if self.cancelled:
                return
        yield from super().synthesize(text, lang)

    def cancel(self):
        super().cancel()
        self.go.set()


def test_a_stop_after_the_synthesis_finished_still_empties_the_ear(started):
    """합성은 끝나고 소리만 통에 남아 들리는 중이다. 그 사람 StopPlay 면 그래도 비운다 (S15P31E111-242, _sounding).

    11/16 ssafy-02 10:21:25 진행자 회수가 이 자리였다 (1.5초 더 났다). StopPlay 가 왔어도 「소리 내던 중」이 아니라 안 비웠을 자리다."""
    b, _, _, _, _ = playing(started)
    b.handle(play(sender="ssafy-03", lang="ko", text="안녕하세요.", translate=False))
    assert wait_until(lambda: b._ear.queued_bytes > 0 and b._now_speaking is None), "합성을 마치고 쉬지 않는다"

    b.handle(StopPlay("ssafy-03"))

    assert b._ear.queued_bytes == 0, "합성을 마친 소리가 통에 남았다"


def test_a_stop_on_the_previous_sender_leaves_the_next_sender_being_synthesized(started):
    """⚠️ 남는 한계: 다음 사람 발화를 합성 중이면 앞 사람 꼬리는 안 비운다. 통이 사람별로 안 나뉘어, 비우면 다음
    사람 발화까지 끊긴다 (_stop_play sounding). 회수 · 세션 종료 때 앞 사람 발화가 뒤에 밀려 있는 일은 드물다."""
    tts = GatedSynthesizer("둘째")
    b, _, _, _, _ = playing(started, tts=tts)
    b.handle(play(sender="ssafy-03", lang="ko", text="첫째.", translate=False))
    b.handle(play(sender="ssafy-04", lang="ko", text="둘째.", translate=False))
    assert wait_until(tts.waiting.is_set), "둘째 합성에 아직 안 들어갔다"
    before = b._ear.queued_bytes

    b.handle(StopPlay("ssafy-03"))
    left = b._ear.queued_bytes
    tts.go.set()

    assert left == before > 0 and not tts.cancelled, "앞 사람을 멈추다 다음 사람 발화를 끊었다"
    assert wait_until(lambda: b._ear.queued_bytes > before), "다음 사람 소리가 통에 안 들어갔다"


class FailingSynthesizer(MockSynthesizer):
    """fail 이 든 구에서 소리를 하나도 안 내고 터진다."""

    def __init__(self, fail):
        super().__init__()
        self.fail, self.failed = fail, threading.Event()

    def synthesize(self, text, lang):
        if self.fail in text:
            self.failed.set()
            raise RuntimeError("합성하다 터졌다")
        yield from super().synthesize(text, lang)


def test_a_stop_on_a_sender_whose_play_failed_before_any_sound_leaves_the_previous_sound(started):
    """앞 사람(04) 소리가 통에 남은 채 03 발화가 소리를 하나도 못 넣고 예외로 끝났다. 03 StopPlay 는 통을 안 비운다 -
    통에 든 것은 04 소리다 (_sounding 은 실제로 넣은 발화만, !153 리뷰 2)."""
    tts = FailingSynthesizer("터짐")
    b, _, _, _, _ = playing(started, tts=tts)
    b.handle(play(sender="ssafy-04", lang="ko", text="첫째.", translate=False))
    b.handle(play(sender="ssafy-03", lang="ko", text="터짐.", translate=False))
    assert wait_until(lambda: tts.failed.is_set() and b._now_speaking is None), "03 발화가 끝나지 않았다"
    before = b._ear.queued_bytes

    b.handle(StopPlay("ssafy-03"))

    assert b._ear.queued_bytes == before > 0, "소리를 못 낸 사람을 멈추다 앞 사람 소리를 버렸다"


# --- 늦은 발화의 소리 건너뛰기 (S15P31E111-193) ------------------------------
#
# 들리기까지 지연 = 받은 지 지난 시간 + 이어폰 버퍼에 남은 소리 길이. 버퍼가 실제 시간으로 줄어야
# 판정이 단말과 같아진다 - 그래서 이 묶음은 장치 역할을 하는 스레드가 실제 시간으로 꺼내 간다 (realtime_ear).
# 버퍼가 안 줄어야 숫자가 정해지는 시험은 붙이지 않는다.


class SecondsSynthesizer(BareModel):
    """구 하나를 seconds 초짜리 소리로 바꾼다. 샘플레이트를 낮춰 바이트 수를 작게 둔다."""

    samplerate = 1_000

    def __init__(self, seconds):
        super().__init__()
        self.calls = []
        self._pcm = b"\x01\x00" * int(self.samplerate * seconds)

    def synthesize(self, text, lang):
        self.calls.append((text, lang))
        yield self._pcm

    def cancel(self):
        pass


@pytest.fixture
def realtime_ear():
    """playing() 의 이어폰을 실제 시간으로 꺼내 가는 스레드를 붙인다. 시험이 끝나면 세운다.

    붙이면 **꺼내기를 세우는 함수**를 돌려준다. 버퍼가 더 줄면 안 되는 자리 앞에서 부른다 - 안 세우면
    그 사이에도 버퍼가 줄어, 기계가 붐빌 때 「남아 있어야 할 소리」가 이미 다 빠져 있다.
    """
    stops = []

    def attach(sink, step_s=0.01):
        stop = threading.Event()
        want = int(sink.samplerate * step_s) * 2

        def drain():
            while not stop.wait(step_s):
                sink.pull(want)

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        stops.append(stop)

        def pause():
            stop.set()
            thread.join()  # 꺼내던 한 번까지 끝난 뒤에 돌아간다

        return pause

    yield attach
    for stop in stops:
        stop.set()


class EchoTranslator(MockTranslator):
    """받은 글을 그대로 한 조각으로 돌려준다. 발화마다 자막이 달라 어느 것이 닫혔는지 보인다."""

    def translate(self, text, src, tgt, glossary=None):
        self.calls.append((text, src, tgt, glossary))
        yield text


def six_plays_at_once(b):
    """⚠️ translate=True 로 보낸다. 옮기지 않는 발화(같은 언어)는 번역 자막을 안 보내서 done 을 셀 수 없다."""
    for index in range(1, 7):
        b.handle(play(index=index, lang="en", text=f"{index}번."))


def test_without_a_limit_every_late_play_is_still_heard(started, realtime_ear, monkeypatch):
    """대조군. STALE_S = 0 이면 지금과 같다 - 1초짜리 6개를 한꺼번에 받아도 6개 다 소리가 된다."""
    monkeypatch.setattr(device_b, "STALE_S", 0)
    b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(1.0))
    realtime_ear(sink)
    seen = watch_subtitles(b)

    six_plays_at_once(b)
    assert wait_until(lambda: len(tts.calls) == 6)

    assert [c[0] for c in tts.calls] == [f"{i}번." for i in range(1, 7)]
    assert wait_until(lambda: sum(done for _, _, done, _ in seen) == 6)


def test_a_play_that_would_be_heard_too_late_skips_its_sound_but_not_its_subtitle(started, realtime_ear,
                                                                                    monkeypatch, caplog):
    """1초짜리 6개를 한꺼번에, 한도 1.5초. 들리기까지 지연이 0 · 1.0 · 2.0 · … 이라 앞 둘만 들린다.

    경계에서 양쪽으로 0.5초씩 떨어뜨렸다 - 실제 시간으로 도는 시험이라 기계가 붐비면 지연이 는다.
    ⚠️ 자막은 6개 다 **정상 done** 이다 (stopped 아님). 건너뛰는 것은 소리뿐이다.
    """
    monkeypatch.setattr(device_b, "STALE_S", 1.5)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(1.0))
        realtime_ear(sink)
        seen = watch_subtitles(b)

        six_plays_at_once(b)
        assert wait_until(lambda: caplog.text.count("늦어서 소리를 건너뛴다") == 4)
        assert wait_until(lambda: sum(done for _, _, done, _ in seen) == 6)

    assert [c[0] for c in tts.calls] == ["1번.", "2번."]
    assert [(text, stopped) for _, text, done, stopped in seen if done] == \
        [(f"{i}번.", False) for i in range(1, 7)], "건너뛴 발화의 자막이 정상으로 안 닫혔다"
    assert "[ssafy-03] 발언 1-3" in caplog.text


def test_after_the_ear_catches_up_the_next_play_is_heard_again(started, realtime_ear, monkeypatch):
    """지연은 버퍼가 줄면 같이 준다. 한 번 건너뛰었다고 그 뒤가 계속 건너뛰어지지 않는다."""
    monkeypatch.setattr(device_b, "STALE_S", 1.5)
    b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(1.0))
    realtime_ear(sink)

    six_plays_at_once(b)
    assert wait_until(lambda: len(tts.calls) == 2)
    assert wait_until(lambda: b._ear.queued_bytes == 0, timeout=6.0), "이어폰이 버퍼를 안 비웠다"
    b.handle(play(index=7, lang="en", text="7번."))
    assert wait_until(lambda: len(tts.calls) == 3)

    assert tts.calls[-1][0] == "7번."


class SlowTranslator(MockTranslator):
    """옮기는 데 delay 초가 걸린다. 받은 글을 그대로 한 조각으로 돌려준다."""

    def __init__(self, delay):
        super().__init__()
        self.delay = delay

    def translate(self, text, src, tgt, glossary=None):
        self.calls.append((text, src, tgt, glossary))
        time.sleep(self.delay)
        yield text


def test_a_play_that_waited_too_long_for_translation_skips_its_sound(started, realtime_ear, monkeypatch, caplog):
    """버퍼는 0.1초뿐이어도, 번역이 밀려 받은 지 오래된 발화는 건너뛴다 (지연 식의 「받은 지 지난 시간」 쪽).

    4개를 한꺼번에 받고 번역에 1초씩 걸린다. 이어폰이 꺼낼 때의 지연이 0 · 1 · 2 · 3초쯤이라, 한도 1.5초에서
    앞 둘만 들린다. 위 묶음은 번역이 바로 끝나 받은 지 지난 시간이 늘 0 에 가까워서 이 쪽을 못 지킨다.
    """
    monkeypatch.setattr(device_b, "STALE_S", 1.5)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _, tts, sink, _ = playing(started, mt=SlowTranslator(1.0), tts=SecondsSynthesizer(0.1))
        realtime_ear(sink)
        for index in range(1, 5):
            b.handle(play(index=index, lang="en", text=f"{index}번."))
        assert wait_until(lambda: caplog.text.count("늦어서 소리를 건너뛴다") == 2, timeout=6.0)

    assert [c[0] for c in tts.calls] == ["1번.", "2번."]


def test_without_an_open_ear_the_real_reason_is_logged_not_lateness(started, monkeypatch, caplog):
    """이어폰이 안 열렸으면 늦었는지 가르지 않는다. 진짜 까닭(「소리를 못 낸다」)이 로그에 남아야 한다."""
    monkeypatch.setattr(device_b, "STALE_S", 1e-9)  # 가르기만 하면 무조건 늦은 값 (0.001 은 손에 넘기는 사이보다 길 때가 있다)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _ = started(lang="ko", mt=EchoTranslator(), tts=SecondsSynthesizer(1.0), split=split,
                       sink=lambda rate: MockSink(rate, fail=True))
        assert wait_until(lambda: "이어폰을 못 열었다" in caplog.text)
        b.handle(play(text="안 들린다."))
        assert wait_until(lambda: "소리를 못 낸다" in caplog.text)

    assert "늦어서 소리를 건너뛴다" not in caplog.text
    # try/except 가 들어간 뒤로는 가드를 지워도 AttributeError 를 except 가 받아 위 줄은 그대로다.
    # 가드가 있으면 가르지도 않으니 이 오류도 없어야 한다
    assert "늦은 발화인지 가르다" not in caplog.text


def test_a_failure_while_judging_lateness_plays_the_sound_and_keeps_the_ear_thread(started, caplog):
    """가르다 예외가 나도 이어폰 스레드가 안 죽는다. 그 발화는 건너뛰지 않고 소리를 내고, 예외는 오류로 남는다."""
    b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(0.1))
    sink.samplerate = 0  # 버퍼 길이를 초로 바꾸다 ZeroDivisionError
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(play(index=1, text="하나."))
        assert wait_until(lambda: len(tts.calls) == 1)
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: len(tts.calls) == 2), "이어폰 스레드가 죽었다"

    assert caplog.text.count("늦은 발화인지 가르다 예외가 발생했다") == 2
    assert "ZeroDivisionError" in caplog.text


def test_a_barge_in_after_a_skip_empties_the_ear_of_that_sender_only(started, monkeypatch, caplog):
    """건너뛰고 쉬는 중에 끼어들기가 오면 이어폰 버퍼를 비운다 (머리 조합표 ③ 「건너뛰고 쉬는 중」).

    건너뛴 발화는 _now_speaking 에 안 적혀서, 「소리 내던 중」으로만 가르면 버퍼에 남은 그 사람 소리가
    끝까지 나온다. 건너뛰지 않았다면 이어폰 스레드는 그 사람의 다음 발화를 소리 내는 중이었을 자리다.
    ⚠️ 남의 끼어들기로는 안 비운다 - 마지막에 건너뛴 것이 그 사람 것일 때만이다.
    ⚠️ 이어폰을 꺼내 가지 않는다(realtime_ear 없음). 버퍼가 안 줄어 지연이 0 · 1 · 2 · 2 · … 초로 정해지고,
       끼어들기 전 버퍼(2초)가 기계 속도와 상관없이 남는다
    """
    monkeypatch.setattr(device_b, "STALE_S", 1.5)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(1.0))
        six_plays_at_once(b)
        assert wait_until(lambda: caplog.text.count("늦어서 소리를 건너뛴다") == 4)
        assert b._now_speaking is None, "이어폰 스레드가 쉬는 중이 아니다 - 이 시험이 보려는 자리가 아니다"
        assert b._ear.queued_bytes > 0, "끼어들기 전에 버퍼가 비어 있다 - 비웠는지 가를 수 없다"

        b.handle(StopPlay("ssafy-02"))
        assert b._ear.queued_bytes > 0, "남의 끼어들기로 버퍼를 비웠다"

        b.handle(StopPlay("ssafy-03"))
        assert b._ear.queued_bytes == 0, "건너뛰고 쉬는 중의 끼어들기가 버퍼를 안 비웠다"


def test_after_the_next_play_is_heard_a_barge_in_on_the_skipped_sender_leaves_the_ear(started, realtime_ear,
                                                                                       monkeypatch):
    """건너뛴 표는 다음 발화를 꺼내면 지워진다. 그 뒤 버퍼에 든 것은 다른 사람 소리라 안 비운다."""
    monkeypatch.setattr(device_b, "STALE_S", 1.5)
    b, _, tts, sink, _ = playing(started, mt=EchoTranslator(), tts=SecondsSynthesizer(1.0))
    pause = realtime_ear(sink)
    six_plays_at_once(b)
    assert wait_until(lambda: len(tts.calls) == 2)
    assert wait_until(lambda: b._ear.queued_bytes == 0, timeout=6.0), "이어폰이 버퍼를 안 비웠다"
    pause()  # 여기부터 버퍼가 안 준다 - 다음 발화의 소리가 끼어들기 때까지 그대로 남는다
    b.handle(play(sender="ssafy-02", index=1, lang="en", text="둘째 사람."))
    assert wait_until(lambda: len(tts.calls) == 3 and b._now_speaking is None)
    assert b._ear.queued_bytes > 0, "끼어들기 전에 버퍼가 비어 있다 - 안 비웠는지 가를 수 없다"

    b.handle(StopPlay("ssafy-03"))
    assert b._ear.queued_bytes > 0, "건너뛴 사람의 끼어들기가 다른 사람 소리를 버렸다"


# --- 이어폰 출력이 죽으면 다시 연다 (S15P31E111-204) ------------------------------
#
# 2026-11-09 17:07~17:14 실기: 카드를 뺐다 꽂은 뒤 두 단말 다 소리가 안 났다. 콜백이 멎어 버퍼가 10.1초에서
# 안 줄었고, -193 이 그 길이를 지연으로 읽어 그 뒤 소리를 전부(20회) 건너뛰었다.
# 여기서는 「콜백이 멎었다」를 stalled_s 로 준다. DeviceSink 가 그 값을 콜백 시각으로 내는 것은 test_audio_out.py 가
# 보고, 둘을 이은 것은 맨 끝 시험(가짜 sounddevice)이 본다.


class DyingSink(PullingSink):
    """콜백이 멎는 이어폰. stalled_s 는 시험이 정한다. card 가 거짓이면 다시 열 때 카드 확인에서 막힌다."""

    def __init__(self, samplerate, **kw):
        super().__init__(samplerate, **kw)
        self.stalled_s = 0.0
        self.card = True
        self.tries = 0  # 열어 본 횟수 (막힌 것 포함). opened 는 열린 횟수다
        self.aborted = 0
        self.abort_in_time = True  # 거짓이면 「닫다 시간이 찼다」

    def open(self, pull):
        self.tries += 1
        if not self.card:
            raise CardGoneError("이어폰 카드가 없다: card2 가 없다")
        super().open(pull)
        self.stalled_s = 0.0  # 새 스트림이다

    def abort(self, timeout):
        self.aborted += 1
        return self.abort_in_time


def dying_ear(started, tts):
    """DyingSink 를 단 DeviceB 와 그 이어폰. 옮기지 않고 받은 글을 그대로 합성한다."""
    sinks = []

    def make_sink(rate):
        sinks.append(DyingSink(rate))
        return sinks[-1]

    b, _ = started(lang="ko", mt=EchoTranslator(), tts=tts, split=split, sink=make_sink)
    assert wait_until(lambda: b._ear is not None and b._ear.is_open)
    return b, sinks[0]


def ear_idle(b):
    """이어폰 스레드가 넘어온 발화를 다 꺼내 끝냈다."""
    return not b._speeches and b._now_speaking is None


TEN_S = 10_000 * 2  # SecondsSynthesizer(10.0) 한 구의 바이트 (1000Hz · int16)


def test_a_dead_ear_is_reopened_and_what_piled_up_is_dropped_not_counted_as_lateness(started, caplog):
    """11/09 실기 그대로. 죽은 출력에 10초가 쌓였다. 다음 발화는 건너뛰지 않고, 쌓인 것을 버리고 다시 열어 낸다.

    ⚠️ 고치기 전: 둘째 발화가 「늦어서 소리를 건너뛴다 … (버퍼 10.0초) > 8.0초」로 버려지고 출력은 죽은 채다.
    """
    tts = SecondsSynthesizer(10.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, sink = dying_ear(started, tts)
        b.handle(play(index=1, text="하나."))
        assert wait_until(lambda: b._ear.queued_bytes == TEN_S and ear_idle(b))
        sink.stalled_s = 5.0  # 카드가 빠졌다. 장치가 안 가져간다 - 버퍼가 10초에서 안 준다
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-2" in caplog.text)

    assert "늦어서 소리를 건너뛴다" not in caplog.text
    assert [c[0] for c in tts.calls] == ["하나.", "둘."]
    assert (sink.aborted, sink.opened, sink.closed) == (1, 2, 0), "abort 로 닫고 같은 출력을 다시 열었다"
    assert b._ear.queued_bytes == TEN_S, "죽은 동안 쌓인 10초를 안 버렸다 (버렸으면 둘째 발화 10초만 남는다)"
    assert sink.pull(4)[:4] == b"\x01\x00\x01\x00", "다시 연 출력이 새 소리를 가져간다"
    assert "이어폰 출력이 죽었다 - 장치가 5.0초 동안 소리를 안 가져갔다. 닫고 쌓인 소리 10.0초를 버린다" in caplog.text
    assert "이어폰 출력을 다시 열었다 (1000Hz, mock card)" in caplog.text


def test_an_ear_that_is_only_slow_is_not_reopened_and_its_buffer_still_counts_as_lateness(started, caplog):
    """대조군. EAR_DEAD_S 안쪽은 산 것이다 - 다시 열지 않고, 버퍼는 지금처럼 지연으로 센다 (-193)."""
    tts = SecondsSynthesizer(10.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, sink = dying_ear(started, tts)
        b.handle(play(index=1, text="하나."))
        assert wait_until(lambda: b._ear.queued_bytes == TEN_S and ear_idle(b))
        sink.stalled_s = device_b.EAR_DEAD_S - 0.1
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: "늦어서 소리를 건너뛴다" in caplog.text)

    assert (sink.aborted, sink.tries) == (0, 1)
    assert "이어폰 출력이 죽었다" not in caplog.text


def test_while_the_card_is_gone_the_sound_waits_and_the_play_after_it_returns_is_heard(started, caplog):
    """죽음 → 닫기 → 카드가 없다 → 재생마다 다시 열어 본다(그동안 자막은 간다) → 같은 번호로 돌아오면 연다."""
    tts = SecondsSynthesizer(1.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, sink = dying_ear(started, tts)
        seen = watch_subtitles(b)
        sink.stalled_s, sink.card = 5.0, False  # 빠진 채다
        b.handle(play(index=1, text="하나."))
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: sum(done for _, _, done, _ in seen) == 2), "카드가 없어도 자막은 간다"
        assert wait_until(lambda: sink.tries == 3 and ear_idle(b)), "띄울 때 1 + 재생마다 1"
        assert tts.calls == [], "닫힌 이어폰에 합성하면 버려지고 CPU 만 쓴다"
        assert not b._ear.is_open

        sink.card = True  # 같은 card2 로 돌아왔다
        b.handle(play(index=3, text="셋."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-3" in caplog.text)

    assert [c[0] for c in tts.calls] == ["셋."]
    assert b._ear.is_open and (sink.aborted, sink.opened) == (1, 2)
    assert caplog.text.count("이어폰 출력이 죽었다") == 1
    assert caplog.text.count("소리를 못 낸다") == 1, "카드가 없는 동안의 재생은 LogGate 로 누른다"
    assert "이어폰 출력을 다시 못 열었다" not in caplog.text, "카드가 없는 까닭은 CardWatch 가 적는다 - 또 적지 않는다"
    assert caplog.text.count("이어폰 출력을 다시 열었다") == 1


def test_a_reopen_that_fails_for_another_reason_is_logged_once_and_tried_again(started, caplog):
    """카드 말고 다른 까닭(PortAudio 가 거절)으로 못 열면 여기서 적는다. LogGate 로 누르고 다음 재생에 또 열어 본다."""
    tts = SecondsSynthesizer(1.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, sink = dying_ear(started, tts)
        sink.stalled_s, sink._fail = 5.0, True  # MockSink: OSError("Invalid sample rate")
        b.handle(play(index=1, text="하나."))
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: sink.tries == 3 and ear_idle(b))
        sink._fail = False
        b.handle(play(index=3, text="셋."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-3" in caplog.text)

    assert caplog.text.count("이어폰 출력을 다시 못 열었다 - 다음 재생 때 다시 본다 (자막은 간다): Invalid sample rate") == 1
    assert [c[0] for c in tts.calls] == ["셋."]
    assert "이어폰 출력을 다시 열었다" in caplog.text


def test_a_dead_ear_that_will_not_close_in_time_is_left_alone_and_never_reopened(started, caplog):
    """PortAudio 가 닫다 막혔다. 막힌 채로 같은 카드를 또 열지 않는다 - 「다시 켜야 한다」 한 줄, 자막은 간다."""
    tts = SecondsSynthesizer(1.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, sink = dying_ear(started, tts)
        seen = watch_subtitles(b)
        sink.stalled_s, sink.abort_in_time = 5.0, False
        b.handle(play(index=1, text="하나."))
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: sum(done for _, _, done, _ in seen) == 2)
        assert wait_until(lambda: ear_idle(b))

    assert tts.calls == []
    assert (sink.aborted, sink.tries) == (1, 1), "막힌 뒤로는 다시 열어 보지 않는다"
    assert caplog.text.count("백엔드를 다시 켜야 소리가 난다") == 1


def test_close_aborts_a_dead_ear_instead_of_waiting_for_it_to_drain(started):
    """끝낼 때도 죽은 출력에는 stop() 대신 abort 를 쓴다. stop() 은 남은 버퍼가 다 나가기를 기다린다."""
    b, sink = dying_ear(started, SecondsSynthesizer(1.0))
    sink.stalled_s = 5.0

    b.close()

    assert (sink.aborted, sink.closed) == (1, 0)


def test_a_dead_device_sink_is_reopened_through_the_card_check(started, monkeypatch, caplog):
    """가짜 sounddevice 로 진짜 DeviceSink 를 단다. 콜백(fire)을 멈추고 시계를 밀면 → 감지 → abort → 다시 연 스트림이 새 소리를 가져간다."""
    from device.tests.test_audio_out import PI_CARDS, Clock, fake_sounddevice

    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS)
    clock = Clock()
    tts = SecondsSynthesizer(10.0)
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b, _ = started(lang="ko", mt=EchoTranslator(), tts=tts, split=split,
                       sink=lambda rate: DeviceSink(rate, now=clock))
        assert wait_until(lambda: b._ear is not None and b._ear.is_open)
        b.handle(play(index=1, text="하나."))
        assert wait_until(lambda: b._ear.queued_bytes == TEN_S and ear_idle(b))
        clock.t += 5.0  # 콜백이 5초 동안 한 번도 안 왔다
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-2" in caplog.text)

    assert len(streams) == 2 and streams[0].aborted and not streams[0].stopped
    assert b._ear.queued_bytes == TEN_S
    streams[1].fire()
    assert streams[1].written[-1][:4] == b"\x01\x00\x01\x00"
    assert "늦어서 소리를 건너뛴다" not in caplog.text
    assert "이어폰 출력을 다시 열었다 (1000Hz, USB Audio Device: - (hw:2,0) (ALSA))" in caplog.text


# --- 오디오 장치가 빠지고 돌아오는 것을 늘 본다 (S15P31E111-218) -------------------------
#
# 가짜 /proc/asound(FakeCards)와 가짜 PortAudio(FakePortAudio)를 준다. 감시 스레드는 진짜로 돌지만 **시험이 한 번씩 읽게
# 한다** (Stepper, card_wait) - step() 이 돌아오면 그 읽기의 사건 처리와 _card_tick 까지 끝나 있다. 시계도 가짜다 (card_clock).
# ⚠️ 처음에는 실제 시간(0.02초 간격, 「1초 안에」, sleep)으로 봤다가 동시 4 잡 CI 에서 흔들렸다 (!137 1차 파이프라인).
#    작업 스레드(마이크)와 이어폰 스레드처럼 이 시험이 박자를 쥐지 않는 쪽은 **그 일의 마지막 표시**(로그 줄 · 올라간 사건)를 기다린다.
# 이어폰은 -204 의 DyingSink 에 「열 때 카드 확인」을 이은 것이다 (WatchedSink). 맨 끝 시험은 진짜 DeviceSink · PortAudio 로 잇는다.

from device import alsa_card  # noqa: E402
from device.alsa_card import parse_card_table, pick_card  # noqa: E402
from device.audio_out import OUTPUT_NAME_HINTS  # noqa: E402
from device.tests.test_alsa_card import (  # noqa: E402
    PI_CARDS as CARDS,
    PI_CARDS_MOVED as CARDS_MOVED,
    PI_CARDS_UNPLUGGED as CARDS_UNPLUGGED,
    FakeCards,
    FakeClock,
    Stepper,
)

# 이어폰 스레드 · 감시 스레드가 일을 **끝낸 뒤** 적는 줄. is_open 만 보면 흔들린다 - EarOutput 은 _open 을 먼저 바꾸고
# 장치를 나중에 다룬다 (open: _open=True → sink.open, close_dead: _open=False → stop → abort)
SHUT = "이어폰 출력을 닫았다 (오디오 장치 빠짐)"
REOPENED = "이어폰 출력을 다시 열었다 (오디오 장치 돌아옴"


class FakePortAudio:
    """PortAudio 목록 흉내. 다시 읽으면(reload) 그때 꽂힌 카드 번호를 안다. streams 는 시험이 정한다."""

    def __init__(self, cards):
        self._cards = cards
        self.known = set(parse_card_table(cards.text or ""))
        self.inputs = set(self.known)  # 입력 쪽까지 뜬 카드 번호 (-241). 시험이 input_lag 로 늦춘다
        self.input_lag = 0  # 다시 읽기 몇 번 동안 새 카드의 입력 쪽이 안 뜨나
        self.streams = 0
        self.reloads = 0

    def knows(self, card, *, capture=False):
        return card.num in self.known and (not capture or card.num in self.inputs)

    def reload(self):
        if self.streams:
            return f"열린 스트림이 {self.streams}개 남아 있다"
        self.reloads += 1
        self.known = set(parse_card_table(self._cards.text or ""))
        if self.input_lag:
            self.input_lag -= 1
            self.inputs &= self.known  # 새로 뜬 카드는 재생 쪽만 보인다
        else:
            self.inputs = set(self.known)
        return None


class WatchedSink(DyingSink):
    """열 때 카드를 본다 (CardWatch 흉내): 카드가 꽂혀 있고 PortAudio 목록이 그 번호를 알아야 열린다."""

    def __init__(self, samplerate, cards, pa):
        self._cards, self._pa = cards, pa
        super().__init__(samplerate)

    @property
    def card(self):
        found = pick_card(parse_card_table(self._cards.text or ""), OUTPUT_NAME_HINTS)
        return found is not None and self._pa.knows(found)

    @card.setter
    def card(self, value):
        pass  # DyingSink 가 띄울 때 적는 값. 여기서는 위 카드 확인이 정한다


def card_kit(cards=None):
    """카드 감시에 주는 가짜 넷: /proc, PortAudio, 박자(Stepper), 시계."""
    cards = cards if cards is not None else FakeCards()
    return SimpleNamespace(cards=cards, pa=FakePortAudio(cards), stepper=Stepper(), clock=FakeClock())


def watch_args(kit):
    return dict(cards=kit.cards, portaudio=kit.pa, card_wait=kit.stepper.wait, card_clock=kit.clock)


def watched(started, *, tts=None):
    """카드 감시를 단 DeviceB. 이어폰이 열리고 감시가 첫 읽기를 끝낸 뒤에 돌려준다. kit.b · kit.sink 를 더한다."""
    kit = card_kit()
    sinks = []

    def make_sink(rate):
        sinks.append(WatchedSink(rate, kit.cards, kit.pa))
        return sinks[-1]

    kit.b, _ = started(lang="ko", mt=EchoTranslator(), tts=tts or SecondsSynthesizer(1.0), split=split,
                       sink=make_sink, **watch_args(kit))
    kit.stepper.ready()
    assert wait_until(lambda: kit.b._ear is not None and kit.b._ear.is_open)  # 이어폰 스레드가 _ear 를 채운 뒤다
    kit.sink = sinks[0]
    return kit


def unplug(kit):
    kit.cards.text = CARDS_UNPLUGGED
    kit.stepper.step()


def replug(kit, text=CARDS, num=2, usb="003/016"):
    kit.cards.text, kit.cards.usbs = text, {num: usb}
    kit.stepper.step()


def test_without_cards_there_is_no_card_watch_thread(started):
    """시험 · WAV 회차는 카드를 안 본다. 진짜 장치를 쓰는 회차에만 main.py 가 cards 를 준다."""
    b, _ = started(mt=MockModel(), tts=BareModel())
    assert b._card_monitor is None


def test_a_pulled_card_closes_the_ear_at_the_next_read_without_waiting_for_a_play(started, caplog):
    """완료 조건 「빠지면 이어폰 스트림을 바로 닫는다」. 빠진 뒤 **첫 읽기 안에서** 닫는다 - 읽기 간격이 POLL_S 라
    빠짐 → 닫힘이 1초 안이다 (간격은 test_alsa_card 의 test_감시_스레드는_읽을_때마다_POLL_S_를_자고… 가 본다).

    ⚠️ 고치기 전(-204): 다음 재생이 와야 「죽었다」를 알았다. 11/10 01 은 408.1초 동안 열린 채였고 그동안 한 코어 100%.
    """
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)

    assert SHUT in caplog.text and not kit.b._ear.is_open
    assert (kit.sink.aborted, kit.sink.closed) == (1, 0), "빠진 카드는 stop() 이 아니라 abort 로 닫는다 - 남은 버퍼가 나갈 곳이 없다"
    assert "오디오 장치 빠짐 card=2 id=Device" in caplog.text
    assert kit.b.screen._audio == "missing", "화면 앱에 「오디오 장치 없음」 (device.info audio)"


def test_a_card_back_on_the_same_number_reopens_the_ear_before_any_play(started, caplog):
    """완료 조건 「같은 번호로 돌아오면 다음 재생을 기다리지 않고 이어폰을 다시 연다」. PortAudio 목록은 안 다시 읽는다."""
    tts = SecondsSynthesizer(1.0)
    with caplog.at_level(logging.INFO):
        kit = watched(started, tts=tts)
        unplug(kit)
        kit.clock.t += 377.0
        replug(kit)  # 돌아온 읽기 안에서 연다 (_on_card → _card_tick)

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert tts.calls == [], "재생 지시가 하나도 없었다"
    assert (kit.sink.aborted, kit.sink.opened, kit.pa.reloads) == (1, 2, 0)
    assert "오디오 장치 돌아옴 card=2 id=Device 빠져 있던 시간=377.0s" in caplog.text
    assert "이어폰 출력을 다시 열었다 (오디오 장치 돌아옴, 1000Hz, mock card)" in caplog.text
    assert kit.b.screen._audio == "ok"


def test_a_card_back_on_another_number_rereads_the_portaudio_list_then_reopens(started, caplog):
    """완료 조건 「다른 번호로 돌아오면 열린 스트림이 없는 것을 확인한 뒤 PortAudio 목록을 다시 읽고 연다」.

    ⚠️ 고치기 전(-200): CardWatch 가 「백엔드를 다시 켜야 잡는다」를 적고 막았다.
    """
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)
        replug(kit, CARDS_MOVED, num=3, usb="003/012")

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.pa.reloads == 1 and kit.pa.known == {0, 1, 3}
    assert kit.sink.tries == 2, "다시 읽은 뒤에만 연다 - 낡은 목록으로 열어 보지 않는다"
    assert "오디오 장치 돌아옴 card=3 id=Device" in caplog.text


def test_the_list_is_not_reread_while_a_stream_is_still_open_and_it_is_tried_again(started, caplog):
    """마이크를 아직 닫는 중이거나 닫다 막힌 스트림이 있으면 Pa_Terminate 가 그것까지 닫는다 - 읽을 때마다 다시 해 본다."""
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)
        kit.pa.streams = 1
        replug(kit, CARDS_MOVED, num=3, usb="003/012")
        kit.stepper.step(5)  # 다섯 번 더 읽는다
        assert kit.pa.reloads == 0 and not kit.b._ear.is_open and kit.sink.tries == 1
        kit.pa.streams = 0
        kit.stepper.step()

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.pa.reloads == 1
    assert caplog.text.count("PortAudio 목록을 아직 못 다시 읽는다 (열린 스트림이 1개 남아 있다)") == 1, "읽을 때마다 쌓이지 않게 누른다"


def test_a_list_that_cannot_be_reread_in_time_is_given_up_with_one_line(started, caplog):
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)
        kit.pa.streams = 1  # 닫다 막힌 스트림이 남았다
        replug(kit, CARDS_MOVED, num=3, usb="003/012")
        kit.clock.t += device_b.REOPEN_TRY_S + 0.1
        kit.stepper.step(3)

    assert caplog.text.count("백엔드를 다시 켜야 잡는다") == 1
    assert kit.b._card_back is None, "접었다 - 더는 안 해 본다"
    assert kit.pa.reloads == 0


def test_a_reread_list_that_still_lacks_the_card_is_reread_again_before_opening(started, caplog):
    """카드가 /proc 에 뜬 직후 PortAudio 가 훑으면 그 카드를 빼먹을 수 있다 (장치 파일 권한, 짐작). 그 목록으로 열면 기본 장치(HDMI)로
    떨어져 거기 남는다 (!137 리뷰). 다시 읽은 뒤에도 목록이 그 번호를 모르면 열지 않고 다음 읽기에서 또 읽는다."""
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)
        reload = kit.pa.reload
        misses = [True]

        def reload_too_early():
            if misses.pop() if misses else False:
                kit.pa.reloads += 1
                return None  # 다시 읽었지만 card3 가 목록에 없다
            return reload()

        kit.pa.reload = reload_too_early
        replug(kit, CARDS_MOVED, num=3, usb="003/012")
        assert not kit.b._ear.is_open and kit.sink.tries == 1, "모르는 목록으로 열어 보지 않는다"
        kit.stepper.step()

    assert REOPENED in caplog.text and kit.pa.reloads == 2
    assert "다시 읽었는데 목록에 card3 가 아직 없다" in caplog.text


def test_an_ear_that_falls_back_to_the_default_device_on_return_is_closed_and_tried_again(started, caplog):
    """돌아온 카드로 열었는데 기본 장치(단말이면 HDMI)로 열렸다. 그 스트림이 남으면 소리는 HDMI 로 가고 목록도 다시 못 읽는다."""
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        unplug(kit)
        kit.sink.fell_back_to_default = True  # 다음 열기가 기본 장치로 떨어진다
        replug(kit)
        assert not kit.b._ear.is_open and (kit.sink.opened, kit.sink.closed) == (2, 1)
        kit.sink.fell_back_to_default = False
        kit.stepper.step()

    assert REOPENED in caplog.text and kit.b._ear.is_open and kit.sink.opened == 3
    assert "USB 카드가 아닌 기본 출력 장치로 열렸다" in caplog.text


def test_nothing_is_reread_or_reopened_once_closing_has_begun(started):
    """끝내는 중에 감시 스레드가 늦게 들어와도 Pa_Terminate 를 부르거나 이어폰을 열지 않는다 (!137 리뷰).
    sounddevice 의 atexit(_exit_handler)와 겹치면 안 된다."""
    kit = watched(started)
    unplug(kit)
    kit.b._stopping.set()  # _close_threads 가 감시를 세우기 전에 세우는 표
    card3 = alsa_card.Card(3, "Device", "USB Audio Device")
    kit.cards.text = CARDS_MOVED

    assert kit.b._reload_portaudio(card3) and kit.b._reopen_ear()
    assert kit.pa.reloads == 0 and kit.sink.tries == 1


def test_a_card_pulled_while_playing_drops_what_piled_up_and_the_subtitles_keep_going(started, caplog):
    """완료 조건 「재생 중 빠짐」. 쌓인 소리를 버리고 닫는다. 빠진 동안 자막은 가고 소리는 안 만든다. 돌아오면 다시 난다."""
    tts = SecondsSynthesizer(10.0)
    with caplog.at_level(logging.INFO):
        kit = watched(started, tts=tts)
        b = kit.b
        seen = watch_subtitles(b)
        b.handle(play(index=1, text="하나."))
        assert wait_until(lambda: b._ear.queued_bytes == TEN_S and ear_idle(b))
        unplug(kit)
        assert SHUT in caplog.text and b._ear.queued_bytes == 0
        b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: sum(done for _, _, done, _ in seen) == 2), "카드가 없어도 자막은 간다"
        assert wait_until(lambda: ear_idle(b))
        replug(kit)
        assert REOPENED in caplog.text
        b.handle(play(index=3, text="셋."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-3" in caplog.text)

    assert [c[0] for c in tts.calls] == ["하나.", "셋."], "빠진 동안 온 발화는 합성하지 않는다 - 버려지고 CPU 만 쓴다"
    assert "이어폰 출력을 닫았다 (오디오 장치 빠짐). 쌓인 소리 10.0초를 버린다" in caplog.text
    assert "늦어서 소리를 건너뛴다" not in caplog.text


def test_a_card_pulled_while_speaking_closes_the_mic_and_hands_the_floor_back(speaking, caplog):
    """완료 조건 「발언 중이면 기존처럼 device_fault 로 반납」. 알리는 것은 DeviceFault(mic_lost) 하나다 - 반납은 A 가 한다.

    ⚠️ 고치기 전: 마이크는 뽑혀도 예외가 안 나서 무음 한도까지 발언 중으로 남았다 (머리 "여기서 안 하는 것").
    ⚠️ !137 1차 파이프라인에서 이 시험이 흔들렸다. 소스가 멎은 것(source.running 거짓)을 보고 바로 「마이크 닫힘」 줄을 봤는데,
       그 줄은 _stop_mic 끝(asr.stop 뒤)에 적힌다. 지금은 그 줄을 기다린다 - 작업 스레드가 그 일을 끝냈다는 표시다.
    """
    kit = card_kit()
    with caplog.at_level(logging.INFO):
        b, source, _, control = speaking(**watch_args(kit))
        kit.stepper.ready()
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)
        unplug(kit)  # 이 읽기 안에서 작업 스레드 큐에 「빠짐」이 들어간다 (_on_card)
        assert wait_until(lambda: "마이크 닫힘 (발언 1, 사유 오디오 장치 빠짐)" in caplog.text)

    fault = DeviceFault(FaultKind.MIC_LOST, 1)
    assert fault in control.events
    assert control.threads[control.events.index(fault)] == "device-b", "마이크는 작업 스레드만 여닫는다 - 감시 스레드가 직접 닫지 않는다"
    assert source.stops == 1 and not source.running
    assert "발언 1 중에 오디오 장치가 빠졌다" in caplog.text


def test_a_pulled_card_without_an_open_mic_sends_no_fault(speaking):
    """마이크가 닫혀 있으면 알릴 발언이 없다. 다음 열기는 카드 확인에서 막혀 지금처럼 mic_open 실패로 간다 (_lose_mic)."""
    kit = card_kit()
    b, source, _, control = speaking(**watch_args(kit))
    kit.stepper.ready()
    unplug(kit)  # step() 이 돌아오면 「빠짐」이 작업 스레드 큐에 들어가 있다
    b.handle(MicOpen(1, 10.0))  # 그 뒤에 지시 하나를 더 보내 앞의 빠짐이 처리된 것을 본다 (FIFO, 머리). 흉내 소스는 카드를 안 본다
    assert wait_until(lambda: source.running)

    assert not any(isinstance(e, DeviceFault) for e in control.events)
    assert source.starts == 1 and source.stops == 0


def test_while_the_card_is_gone_nothing_spins(started):
    """추가(관제): 카드가 없는 동안 한 코어 100%. 우리 쪽에서 도는 것이 없어야 한다.

    PortAudio 의 C 콜백 스레드가 돌던 것은 이 시험이 못 본다 (가짜 이어폰이다). 그 스트림을 닫는 것은 위 시험들이 본다.
    여기서 보는 것: 빠진 채 20번 읽는 동안 감시 스레드가 매번 POLL_S 를 자라고 했나 · 이어폰을 열어 보지 않았나 ·
    목록을 다시 읽지 않았나. 실제 시간은 안 잰다.
    """
    kit = watched(started)
    unplug(kit)
    reads, tries, slept = kit.cards.reads, kit.sink.tries, len(kit.stepper.periods)
    kit.stepper.step(20)

    assert kit.cards.reads - reads == 20
    assert kit.stepper.periods[slept:] == [alsa_card.POLL_S] * 20, "읽기 한 번에 잠 한 번"
    assert (kit.sink.tries, kit.pa.reloads) == (tries, 0), "카드가 없는데 열어 보거나 다시 읽지 않는다"


def test_a_card_missing_from_the_start_is_shown_but_closes_nothing(started, caplog):
    """띄울 때부터 없다. 화면에는 「없음」을 알리고, 닫을 것은 없다 (이어폰이 기본 장치로 열렸으면 -204 처럼 그대로 둔다)."""
    kit = card_kit(FakeCards(CARDS_UNPLUGGED))
    with caplog.at_level(logging.INFO):
        b, _ = started(mt=MockModel(), tts=BareModel(), **watch_args(kit))
        kit.stepper.ready()
        assert b.screen._audio == "missing"
        assert wait_until(lambda: b._ear is not None and b._ear.is_open)
        kit.stepper.step(3)

    assert b._ear.is_open and b._ear.sink.closed == 0
    assert "오디오 장치가 없다" in caplog.text and "오디오 장치 빠짐" not in caplog.text


def test_close_stops_the_card_watch_and_nothing_reopens_after_it(started):
    kit = watched(started)
    unplug(kit)
    thread = kit.b._card_monitor._thread
    kit.b.close()
    assert wait_until(lambda: not thread.is_alive()), "감시 스레드가 끝나야 한다 - 남았으면 아래 꽂음을 읽을 수 있다"
    kit.cards.text, kit.cards.usbs = CARDS, {2: "003/016"}

    assert kit.b._card_monitor is None
    assert kit.sink.opened == 1


def test_a_device_sink_card_that_comes_back_on_another_number_is_reopened_through_the_real_portaudio_list(
        started, monkeypatch, caplog):
    """가짜 sounddevice 로 진짜 DeviceSink · PortAudio · CardWatch 를 잇는다.

    빠짐 → 스트림을 abort 로 닫아 열린 스트림 0개 → card3 으로 돌아옴 → Pa_Terminate · Pa_Initialize(가짜) → 새 목록의
    hw:3,0 으로 연다. 백엔드를 다시 켜지 않는다.
    """
    from device.tests.test_audio_out import PI_DEVICES, fake_sounddevice

    devices = [dict(d) for d in PI_DEVICES]
    streams = fake_sounddevice(monkeypatch, devices=devices)
    kit = card_kit()
    monkeypatch.setattr(alsa_card, "_read_cards_text", lambda: kit.cards.text)  # 열 때 보는 카드 확인도 같은 가짜를 본다
    sd = __import__("sys").modules["sounddevice"]
    sd._initialized, calls = 1, []

    def _terminate():
        calls.append("terminate")
        sd._initialized -= 1

    def _initialize():
        calls.append("initialize")
        sd._initialized += 1
        now = pick_card(parse_card_table(kit.cards.text), OUTPUT_NAME_HINTS)
        devices[1]["name"] = f"USB Audio Device: - (hw:{now.num},0)"  # PortAudio 가 새로 훑은 목록

    sd._terminate, sd._initialize = _terminate, _initialize
    pa = alsa_card.PortAudio()
    with caplog.at_level(logging.INFO):
        b, _ = started(lang="ko", mt=EchoTranslator(), tts=SecondsSynthesizer(1.0), split=split,
                       sink=lambda rate: DeviceSink(rate, portaudio=pa), cards=kit.cards, portaudio=pa,
                       card_wait=kit.stepper.wait, card_clock=kit.clock)
        kit.stepper.ready()
        assert wait_until(lambda: b._ear is not None and b._ear.is_open)
        assert pa.streams == 1
        unplug(kit)
        assert SHUT in caplog.text and pa.streams == 0, "abort 가 돌아온 뒤에 줄을 적는다 - 스트림 수는 그 전에 내려가 있다"
        assert streams[0].aborted and streams[0].closed
        replug(kit, CARDS_MOVED, num=3, usb="003/012")

    assert REOPENED in caplog.text
    assert calls == ["terminate", "initialize"]
    assert len(streams) == 2 and streams[1].kwargs["device"] == 1 and pa.streams == 1
    assert "PortAudio 장치 목록을 다시 읽었다" in caplog.text
    assert "이어폰 출력을 다시 열었다 (오디오 장치 돌아옴, 1000Hz, USB Audio Device: - (hw:3,0) (ALSA))" in caplog.text


# --- 받아 적기와 무음 한도 (S15P31E111-161) ----------------------------------
#
# ⚠️ 여기서 보는 축이 하나 더 는다 — **어느 스레드에서 올라갔나.** 문장은 받아 적는 쪽의
#    작업 스레드에서, 무음 신호는 무음을 재는 스레드에서 온다. 둘 다 루프가 아니다.
#    그래서 올라간 사건마다 스레드 이름을 같이 모은다.


class FakeAsr:
    """모델 래퍼를 대신한다. load · start · feed · stop 넷만 갖춘다 (계약 v2 2절).

    say(글) 로 문장 하나를 **제 스레드에서** 올린다. 진짜 래퍼도 제 작업 스레드에서 부른다.
    say_on_stop 에 적어 둔 글은 stop() 안에서 나온다 - 마이크를 닫은 뒤에 오는 그 문장이다
    (D-32).
    """

    name = "fake"

    def __init__(self, load_s=0.0, say_on_stop=()):
        self.steps = []  # 「모델 올리기」·「시작」 같은 자국. 순서를 보려고 모은다
        self.blocks = 0
        self.lang = None
        self._load_s = load_s
        self._say_on_stop = list(say_on_stop)
        self._on = None

    def load(self):
        time.sleep(self._load_s)
        self.steps.append("load")

    def start(self, lang, on_utterance):
        self.lang, self._on = lang, on_utterance
        self.steps.append("start")

    def feed(self, pcm):
        self.blocks += 1

    def stop(self):
        for text in self._say_on_stop:
            self.say(text)
        self._say_on_stop = []
        self._on = None
        self.steps.append("stop")

    def say(self, text, lang=None):
        """문장 하나를 올린다. **다른 스레드에서** 부른다 - 진짜 래퍼와 같게."""
        on = self._on
        assert on is not None, "start 전에 문장을 올리려 했다"
        spoken_rows = SimpleNamespace(text=text, lang=lang or self.lang)
        thread = threading.Thread(target=on, args=(spoken_rows,), name="fake-asr")
        thread.start()
        thread.join()


class Control:
    """B → A 로 올라간 사건과 그것을 올린 스레드 이름을 모은다."""

    def __init__(self, boom=False):
        self.events = []
        self.threads = []
        self._boom = boom
        self._lock = threading.Lock()

    def __call__(self, event):
        with self._lock:
            self.events.append(event)
            self.threads.append(threading.current_thread().name)
        if self._boom:
            raise RuntimeError("Event loop is closed")  # 루프가 이미 닫혔다

    def of(self, kind):
        with self._lock:
            return [e for e in self.events if isinstance(e, kind)]


@pytest.fixture
def speaking():
    """받아 적는 쪽까지 붙인 DeviceB. (b, source, asr, control) 을 준다."""
    made = []

    def make(asr=None, source=None, control=None, lang="ko", **kw):
        source = source if source is not None else MockSource()
        asr = asr if asr is not None else FakeAsr()
        control = control if control is not None else Control()
        b = DeviceB(source, transcriber=asr, lang=lang, **kw)
        b.start(control)
        made.append(b)
        return b, source, asr, control

    yield make
    for b in made:
        b.close()


# --- 모델은 켤 때 올린다 -----------------------------------------------------


def test_the_model_is_loaded_when_the_device_starts(speaking):
    """⚠️ 첫 발언권을 받을 때 올리면 **첫 발언이 9초 늦는다** (파이 8.91초)."""
    b, source, asr, _ = speaking()

    assert wait_until(lambda: asr.steps == ["load"]), f"안 올렸다: {asr.steps}"


def test_a_mic_open_waits_for_the_model(speaking):
    """큐가 FIFO 라, 올리는 동안 들어온 열기 지시는 올라간 뒤에 선다."""
    asr = FakeAsr(load_s=0.2)
    b, source, _, _ = speaking(asr)

    b.handle(MicOpen(1, 10.0))

    assert wait_until(lambda: source.starts == 1)
    assert asr.steps[:2] == ["load", "start"], f"모델보다 마이크가 먼저 섰다: {asr.steps}"


# --- 받아 적어 올린다 --------------------------------------------------------


def test_a_finished_sentence_goes_up_as_a_spoken(speaking):
    b, source, asr, control = speaking()
    b.handle(MicOpen(9, 10.0))
    assert wait_until(lambda: source.running)

    asr.say("안녕하세요.")

    spoken = control.of(Spoken)
    assert len(spoken) == 1, f"{len(spoken)}개가 올라갔다"
    assert spoken[0].text == "안녕하세요."
    assert spoken[0].lang == "ko"
    assert spoken[0].local_id, "로그 두 줄을 잇는 이름표가 비었다"


def test_the_turn_comes_from_mic_open(speaking):
    """⚠️ B 가 제 번호를 매기지 않는다. 마이크 열기 지시가 준 값을 그대로 돌려준다."""
    b, source, asr, control = speaking()
    b.handle(MicOpen(42, 10.0))
    assert wait_until(lambda: source.running)

    asr.say("첫 문장입니다.")

    assert [m.turn for m in control.of(Spoken)] == [42]


def test_each_sentence_gets_its_own_name_tag(speaking):
    """local_id 는 단말 안에서 겹치지 않는다. 겹치면 로그 두 줄을 엉뚱하게 잇는다."""
    b, source, asr, control = speaking()
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    asr.say("하나.")
    asr.say("둘.")

    name_tags = [m.local_id for m in control.of(Spoken)]
    assert len(set(name_tags)) == 2, f"이름표가 겹쳤다: {name_tags}"


def test_the_language_is_the_one_the_device_runs_with(speaking):
    """언어는 마이크 열기 지시에 없다. 단말이 뜰 때 받은 것을 쓴다."""
    b, source, asr, control = speaking(lang="en")
    b.handle(MicOpen(1, 10.0))

    assert wait_until(lambda: asr.lang == "en"), f"받아 적는 쪽에 넘긴 언어: {asr.lang}"


def test_blocks_are_fed_to_the_transcriber(speaking):
    """⚠️ 소리 콜백 안에서 그대로 먹인다. 노트북 0.04 ms · 파이 0.01 ms 라 큐를 안 둔다."""
    b, source, asr, _ = speaking()
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    for _ in range(5):
        assert source.push()

    assert asr.blocks == 5


def test_the_last_sentence_after_close_keeps_the_closing_turn(speaking):
    """⚠️ 마이크를 닫은 뒤에도 하던 문장 하나가 온다 (D-32).

    그 문장에 **다음** 발언 번호가 붙으면 A 가 엉뚱한 발언의 글로 보낸다. 그래서 발언
    번호는 받아 적는 쪽이 멈춘 뒤에 지운다. 보낼지 말지는 A 가 가린다.
    """
    asr = FakeAsr(say_on_stop=["닫은 뒤에 온 문장입니다."])
    b, source, _, control = speaking(asr)
    b.handle(MicOpen(3, 10.0))
    assert wait_until(lambda: source.running)

    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1)
    # ⚠️ 마이크가 멈춘 것만으로는 모자라다. 늦은 문장은 그 **다음** 단계(_stop_asr)에서 올라온다 -
    #    바로 읽으면 그 사이에 끼어 빈 목록을 본다 (2026-11-08 CI 에서 한 번 실패했다)
    assert wait_until(lambda: control.of(Spoken))

    spoken = control.of(Spoken)
    assert len(spoken) == 1, f"늦은 문장이 안 올라갔다: {spoken}"
    assert spoken[0].turn == 3, f"닫은 발언의 번호가 아니다: {spoken[0].turn}"


def test_a_new_turn_closes_the_old_one_before_it_starts(speaking):
    """닫기 없이 다음 발언이 왔다. 앞 개방의 늦은 문장은 **앞 번호**를 달고 간다."""
    asr = FakeAsr(say_on_stop=["앞 발언의 끝 문장."])
    b, source, _, control = speaking(asr)
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.starts == 1)

    b.handle(MicOpen(2, 10.0))
    assert wait_until(lambda: source.starts == 2)

    assert [m.turn for m in control.of(Spoken)] == [1]


def test_sentences_go_up_from_the_transcriber_thread(speaking):
    """⚠️ 루프 스레드가 아니다. to_control 이 loop.call_soon_threadsafe 로 넘긴다."""
    b, source, asr, control = speaking()
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    asr.say("한 문장.")

    assert control.threads == ["fake-asr"], f"올린 스레드: {control.threads}"


def test_a_closed_loop_does_not_kill_the_transcriber_thread(speaking, caplog):
    """⚠️ 끝내는 중에 마지막 문장이 오는 자리다. 여기서 예외가 올라가면 안 된다.

    받아 적는 쪽의 작업 스레드가 죽으면 stop() 이 기다리는 스레드가 없어져 끝내기가
    _JOIN_S 를 다 쓴다. 적어 두고 지나간다.
    """
    b, source, asr, control = speaking(control=Control(boom=True))
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)

    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        asr.say("루프가 닫힌 뒤에 온 문장.")
        asr.say("그다음 문장.")

    closed_loop_lines = [r.getMessage() for r in caplog.records if "루프가 닫혀" in r.getMessage()]
    assert len(closed_loop_lines) == 1, f"두 문장에 {len(closed_loop_lines)}줄이 쌓였다: {closed_loop_lines}"
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1), "예외가 올라가 그 뒤가 안 돌았다"


def test_no_transcriber_means_no_spoken(speaking):
    """받아 적는 쪽을 안 준 회차 - 마이크만 보는 회차다. 블록은 그냥 세기만 한다."""
    source = MockSource()
    control = Control()
    b = DeviceB(source)  # transcriber 없이
    b.start(control)
    try:
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)
        assert source.push()
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: source.stops == 1)
    finally:
        b.close()

    assert control.of(Spoken) == []


# --- 무음 한도 --------------------------------------------------------------


def test_silence_is_told_once_per_opening(speaking):
    """두 번 보내면 A 가 두 번 반납한다 (contract SilenceReached)."""
    b, source, asr, control = speaking()

    b.handle(MicOpen(8, 0.05))

    assert wait_until(lambda: control.of(SilenceReached))
    time.sleep(0.3)  # 한도의 여섯 배
    signals = control.of(SilenceReached)
    assert [s.turn for s in signals] == [8], f"{len(signals)}번 올라갔다"


def test_silence_is_told_even_when_no_block_ever_arrives(speaking):
    """⚠️ 이것이 소리 콜백 밖에서 재는 이유다.

    마이크는 뽑혀도 예외가 발생하지 않고 플래그도 안 선다. 콜백 안에서 재면 블록이 끊긴
    회차에서 **신호가 영영 안 나려** 발언권이 안 풀린다 (2026-11-04 실측, 네 회차 중 넷째).
    """
    b, source, asr, control = speaking()

    b.handle(MicOpen(1, 0.05))  # 블록을 한 개도 안 넣는다

    assert wait_until(lambda: control.of(SilenceReached)), "블록이 없으니 신호가 안 갔다"
    assert source.block_threads == [], "시험이 블록을 넣어 버렸다 - 보려던 자리가 아니다"


def test_a_sentence_puts_the_silence_clock_back(speaking):
    """⚠️ 대조군이 든 시험이다. 글자가 나오는 동안은 **신호가 안 가야** 한다.

    신호가 안 가는 것만 보면 재는 스레드가 죽어 있어도 통과한다. 그래서 글자를 끊고
    **신호가 가는 것까지** 본다.
    """
    b, source, asr, control = speaking()
    limit_s = 0.3
    b.handle(MicOpen(2, limit_s))
    assert wait_until(lambda: source.running)

    until = time.monotonic() + limit_s * 3
    while time.monotonic() < until:
        asr.say("말하는 중입니다.")
        time.sleep(limit_s / 6)

    assert control.of(SilenceReached) == [], "말하는 중에 반납했다"

    # 대조군 - 말을 멈추면 신호가 간다
    assert wait_until(lambda: control.of(SilenceReached))
    assert [s.turn for s in control.of(SilenceReached)] == [2]


def test_closing_the_mic_stops_the_silence_clock(speaking):
    """제때 닫은 개방이다. 닫은 뒤에 신호가 가면 A 가 다음 발언을 반납한다."""
    b, source, asr, control = speaking()
    b.handle(MicOpen(1, 0.05))
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1)

    time.sleep(0.3)  # 한도의 여섯 배
    assert control.of(SilenceReached) == []

    # 대조군 - 같은 객체로 다시 열면 신호가 간다. 닫기가 재는 스레드를 죽인 것이 아니다
    b.handle(MicOpen(2, 0.05))
    assert wait_until(lambda: control.of(SilenceReached))
    assert [s.turn for s in control.of(SilenceReached)] == [2]


def test_the_silence_limit_comes_from_mic_open(speaking):
    """⚠️ 10 을 여기에 박지 않는다. 값을 A 가 쥐고 열 때마다 보낸다 (D-30)."""
    b, source, asr, control = speaking()

    b.handle(MicOpen(1, 10.0))  # 시험이 끝날 때까지 안 닿는 한도
    assert wait_until(lambda: source.running)
    time.sleep(0.3)
    assert control.of(SilenceReached) == []

    # 대조군 - 짧은 한도로 다시 열면 바로 신호가 간다
    b.handle(MicOpen(2, 0.05))
    assert wait_until(lambda: control.of(SilenceReached))


def test_silence_goes_up_from_its_own_thread(speaking):
    """소리 콜백도 루프도 아니다. 블록이 안 와도 도는 자리라는 뜻이다."""
    b, source, asr, control = speaking()

    b.handle(MicOpen(1, 0.05))

    assert wait_until(lambda: control.of(SilenceReached))
    assert control.threads == ["silence-watch"], f"올린 스레드: {control.threads}"


def test_silence_is_armed_even_when_the_mic_fails_to_open(speaking, caplog):
    """⚠️ 마이크가 안 열려도 A 는 열린 줄로 알고 발언권을 쥔다.

    여기서 안 걸면 그 발언권이 영영 안 풀린다. 글자가 아직 없으면 연 시각부터 잰다.
    """
    b, source, asr, control = speaking(source=MockSource(fail_times=1))

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(MicOpen(5, 0.05))

    assert wait_until(lambda: control.of(SilenceReached)), "못 연 개방이 영영 안 풀린다"
    assert [s.turn for s in control.of(SilenceReached)] == [5]
    assert source.starts == 0, "시험이 보려던 자리가 아니다 - 마이크가 열렸다"


# --- 말소리로 무음 시계를 다시 센다 (S15P31E111-197) ---------------------------
#
# 11/09 발언 16: 마지막 문장 뒤 20초 동안 문장이 안 나와 말하는 중에 반납됐다. 문장은 쉬어야 나오고
# 걸러지기도 한다. 그래서 받아 적는 쪽 VAD 가 말로 본 시각도 시계를 다시 센다.
# 단 **1초 크기가 문턱(-50 dBFS) 이상**일 때만이다 - 받아 적는 쪽이 버릴 만큼 작은 소리는 발언을 못 잡는다.
#
#   VAD 말소리   1초 크기       시계
#   있다         문턱 이상      다시 센다 (아래 첫 시험)
#   있다         문턱 아래      안 센다 - 작은 말 · 먼 메아리
#   없다         문턱 이상      안 센다 - 잡음
#   모른다       문턱 이상      안 센다 - VAD 를 안 돌리는 엔진. 고치기 전과 같다


class VoicedAsr(FakeAsr):
    """VAD 를 돌리는 래퍼처럼 voice_at 을 갖는다. hear() 가 「지금 말소리가 있다」를 적는다."""

    voice_at = None

    def hear(self):
        self.voice_at = time.monotonic()


LOUD = (b"\xb8\x0b" + b"\x48\xf4") * (BLOCK_BYTES // 4)  # ±3000, 1초 크기 -20.8 dBFS
QUIET = (b"\x64\x00" + b"\x9c\xff") * (BLOCK_BYTES // 4)  # ±100, -50.3 dBFS - 문턱 바로 아래
SECOND = 16_000 // BLOCK_FRAMES  # 1초를 채우는 블록 수 (크기는 1초 단위로 닫힌다)


def talk(source, asr, block, seconds, *, voiced=True, step_s=0.03):
    """seconds 동안 step_s 마다 1초어치 블록을 넣고, voiced 면 말소리도 적는다. 문장은 안 낸다."""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        for _ in range(SECOND):
            source.push(block)
        if voiced and hasattr(asr, "hear"):
            asr.hear()
        time.sleep(step_s)


def test_talking_without_a_sentence_keeps_the_floor(speaking):
    """발언 16 장면이다. 문장 없이 한도의 네 배를 말해도 반납하지 않는다.

    ⚠️ 대조군이 든 시험이다. 말을 멈추면 신호가 가는 것까지 본다 - 재는 스레드가 죽어 있어도
       앞 단언은 통과하기 때문이다.
    """
    asr = VoicedAsr()
    b, source, _, control = speaking(asr)
    limit_s = 0.3
    b.handle(MicOpen(16, limit_s))
    assert wait_until(lambda: source.running)

    talk(source, asr, LOUD, limit_s * 4)

    assert control.of(SilenceReached) == [], "문장 없이 말하는 중에 반납했다 (발언 16)"

    # 대조군 - 말을 멈추면 한도 뒤 신호가 간다
    stopped = time.monotonic()
    assert wait_until(lambda: control.of(SilenceReached))
    assert [s.turn for s in control.of(SilenceReached)] == [16]
    assert time.monotonic() - stopped >= limit_s * 0.8, "말을 멈추자마자 갔다 - 한도를 안 기다렸다"


@pytest.mark.parametrize(
    "asr_kind, block, why",
    [
        ("voiced", QUIET, "말소리지만 문턱 아래 - 받아 적는 쪽이 low_energy 로 버리는 크기"),
        ("voiced-silent", LOUD, "크지만 VAD 가 말로 안 봤다 - 잡음"),
        ("plain", LOUD, "VAD 를 안 돌리는 엔진 - 고치기 전과 같게 문장만 본다"),
    ],
)
def test_sound_that_is_not_loud_speech_does_not_hold_the_floor(speaking, asr_kind, block, why):
    asr = FakeAsr() if asr_kind == "plain" else VoicedAsr()
    b, source, _, control = speaking(asr)
    limit_s = 0.3
    b.handle(MicOpen(3, limit_s))
    assert wait_until(lambda: source.running)

    talk(source, asr, block, limit_s * 4, voiced=asr_kind == "voiced")

    assert [s.turn for s in control.of(SilenceReached)] == [3], f"반납이 안 됐다: {why}"


def test_the_screen_silence_follows_the_voice_too(speaking):
    """화면의 silenceSec 도 같은 시계다. 말하는 동안 한도의 절반을 안 넘는다."""
    asr = VoicedAsr()
    b, source, _, control = speaking(asr)
    limit_s = 0.6
    b.handle(MicOpen(4, limit_s))
    assert wait_until(lambda: source.running)

    seen = []
    until = time.monotonic() + limit_s * 3
    while time.monotonic() < until:
        talk(source, asr, LOUD, 0.05)
        seen.append(b.screen._silence_elapsed())

    assert control.of(SilenceReached) == []
    assert max(seen) < limit_s / 2, f"말하는 중에 무음이 올랐다: 최대 {max(seen):.2f}초"


def test_nothing_is_told_after_close(speaking):
    """끝낸 뒤에 무음 신호가 나가면 닫힌 루프에 넣는 일이 된다."""
    source = MockSource()
    control = Control()
    b = DeviceB(source, transcriber=FakeAsr(), lang="ko")
    b.start(control)
    b.handle(MicOpen(1, 0.05))
    assert wait_until(lambda: source.running)

    b.close()
    time.sleep(0.3)  # 한도의 여섯 배

    assert control.of(SilenceReached) == [], "끝낸 뒤에 올라갔다"


def test_close_ends_in_time_while_speaking(speaking):
    """끝내라는 신호 뒤 5초 안에 끝난다. **말하는 중**에 끝내도 같다."""
    source = MockSource()
    control = Control()
    b = DeviceB(source, transcriber=FakeAsr(), lang="ko")
    b.start(control)
    worker = b._thread
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)
    for _ in range(5):
        source.push()

    started_at = time.monotonic()
    b.close()
    took_s = time.monotonic() - started_at

    assert took_s < 5.0, f"끝내는 데 {took_s:.2f}초 걸렸다"
    assert not worker.is_alive(), "작업 스레드가 남았다"
    assert source.stops == 1, "연 채로 끝냈다"


def test_a_new_turn_after_a_failed_open_keeps_the_old_turn_on_the_late_sentence(speaking):
    """⚠️ 조합표에 빠져 있던 칸 — **열다 실패한 뒤** 닫기 없이 다음 발언이 왔다.

    마이크는 안 열렸는데 받아 적는 쪽은 이미 돌고 있다(그쪽을 먼저 시작하므로). 앞 개방을
    닫을지를 「마이크가 열려 있나」로 가르면 이 칸에서 건너뛰고, 앞 발언의 늦은 문장(D-32)에
    **다음 발언 번호**가 붙는다. 그걸 막으려고 번호를 쥐고 있는 것인데 거꾸로 된다.
    """
    asr = FakeAsr(say_on_stop=["앞 발언의 끝 문장."])
    b, source, _, control = speaking(asr, source=MockSource(fail_times=1))
    b.handle(MicOpen(1, 10.0))  # 여는 데 실패한다
    assert wait_until(lambda: asr.steps[:2] == ["load", "start"]), f"받아 적는 쪽이 안 섰다: {asr.steps}"

    b.handle(MicOpen(2, 10.0))  # 닫기 없이 다음 발언
    assert wait_until(lambda: source.starts == 1), "두 번째 열기가 안 됐다"

    spoken = control.of(Spoken)
    assert [m.turn for m in spoken] == [1], f"늦은 문장이 받은 번호: {[m.turn for m in spoken]}"


def test_reopening_the_same_turn_after_a_failed_open_tries_again(speaking):
    """실패한 뒤 **같은 번호**가 다시 오면 다시 열어 봐야 한다.

    ⚠️ 멱등을 「번호가 같으면 아무것도 안 한다」로만 적으면, 한 번 실패한 발언은 영영 안 열린다.
       멱등은 **열려 있을 때** 같은 지시를 무시하는 것이지, 실패를 기억하는 것이 아니다.
    """
    b, source, asr, _ = speaking(source=MockSource(fail_times=1))
    b.handle(MicOpen(1, 10.0))  # 실패
    assert wait_until(lambda: asr.steps[:2] == ["load", "start"])

    b.handle(MicOpen(1, 10.0))  # 같은 번호로 다시

    assert wait_until(lambda: source.starts == 1), "실패한 발언을 다시 안 열었다"


def test_the_held_time_in_the_log_is_the_mic_time_not_the_transcriber_time(speaking, caplog):
    """⚠️ 「몇 초 동안 열려 있었나」에 받아 적는 쪽 마무리 시간이 섞이면 안 된다.

    asr.stop() 은 남은 구간을 확정하느라 막힌다(긴 발언에서 노트북 2.5초). 그 뒤에 재면
    0.3초 연 마이크가 2.8초로 찍힌다. 「블록 0개」 경고에도 같은 값이 들어가서, 「몇 초 동안
    0개인가」를 근거로 쓰면 실제보다 길게 읽는다.
    """
    class SlowStopAsr(FakeAsr):
        def stop(self):
            time.sleep(0.5)
            super().stop()

    b, source, _, _ = speaking(SlowStopAsr())
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running)
    source.push()

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicClose(EndReason.SELF))
        # ⚠️ source.stops 로 기다리면 **이르다.** 그 줄은 asr.stop() 이 끝난 뒤에 찍힌다
        assert wait_until(lambda: any("마이크 닫힘" in r.getMessage() for r in caplog.records))

    close_lines = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    held_s = float(close_lines[0].split("사유 self): ")[1].split("초")[0])
    assert held_s < 0.4, f"받아 적는 쪽 멈추는 0.5초가 섞여 들어갔다: {held_s}초"


# --- 조합표 ②: 마이크 쪽과 재생 쪽이 서로 안 기다리는가 -----------------------
#
# ⚠️ 이 둘이 **스레드를 가른 이유** 그 자체인데 시험이 없었다 (조합표에 재생 축이 없었다).
#    모델 올리는 데 받아 적기 3.6초 · 합성 3.8초가 걸린다(2026-11-04 파이). 한 줄에 세우면
#    둘 중 하나가 먼저 올라갈 때까지 다른 쪽이 통째로 멈춘다.


def test_a_mic_open_does_not_wait_for_the_play_models(started):
    """재생 모델이 올라가는 **동안** 마이크가 열려야 한다."""
    slow_tts = BareModel()
    real_load = slow_tts.load

    def slow_load():
        time.sleep(0.5)
        real_load()

    slow_tts.load = slow_load
    b, source = started(transcriber=FakeAsr(), lang="ko", mt=MockModel(), tts=slow_tts)

    b.handle(MicOpen(1, 10.0))

    assert wait_until(lambda: source.starts == 1, timeout=0.4), "재생 모델을 기다리느라 마이크가 밀렸다"
    assert not slow_tts.is_ready, "시험이 보려던 자리가 아니다 - 재생 모델이 벌써 올라갔다"


def test_the_play_models_do_not_wait_for_the_transcriber(started):
    """받아 적는 모델이 올라가는 **동안** 재생 모델이 올라가야 한다."""
    tts = BareModel()
    b, source = started(transcriber=FakeAsr(load_s=0.5), lang="ko", mt=MockModel(), tts=tts)

    assert wait_until(lambda: tts.is_ready, timeout=0.4), "받아 적는 모델을 기다리느라 재생이 밀렸다"
    assert source.starts == 0, "시험이 보려던 자리가 아니다 - 마이크가 열렸다"


def test_the_two_workers_load_on_their_own_threads(started):
    """올리는 자리가 루프가 아니라 **제 스레드**인가. 로그 줄이 아니라 스레드 이름으로 본다."""
    tts = BareModel()
    asr = FakeAsr()
    b, _ = started(transcriber=asr, lang="ko", mt=MockModel(), tts=tts)

    assert wait_until(lambda: tts.is_ready and asr.steps[:1] == ["load"])
    assert tts.loaded_in == "device-b-ear", f"합성 모델을 올린 스레드: {tts.loaded_in}"


def test_a_play_arriving_while_stopping_is_not_spoken(started):
    """끝내는 중에 들어온 재생 지시는 안 튼다. 마이크 지시와 같은 규칙이다."""
    tts, mt = BareModel(), MockModel()
    b, source = started(transcriber=FakeAsr(), lang="ko", mt=mt, tts=tts)
    assert wait_until(lambda: tts.is_ready)

    b._stopping.set()  # close() 가 서는 그 순간을 만든다
    b.handle(Play("ssafy-01", 1, 0, "en", "hello", True, None))
    b.handle(MicOpen(1, 10.0))  # 뒤의 것이 지나가면 앞의 것도 지나갔다 (FIFO)
    time.sleep(0.2)

    assert source.starts == 0, "끝내는 중에 마이크를 열었다"


def test_without_a_transcriber_the_floor_is_not_released_by_silence(speaking):
    """⚠️ 받아 적는 쪽이 없으면 **글자가 영영 안 나온다.** 그런데 시계를 걸면 한도마다 신호가 간다.

    신호가 가면 A 가 Release(TIMEOUT) 을 만들어 **말하는 중에 발언권을 뺏는다.** -160 에서는
    이 회차에 무음 반납이 아예 없었다(main.py 가 그렇게 적어 뒀다). 되돌아가면 안 된다.
    """
    source = MockSource()
    control = Control()
    b = DeviceB(source)  # 받아 적는 쪽 없이 - 마이크만 보는 회차
    b.start(control)
    try:
        b.handle(MicOpen(1, 0.05))
        assert wait_until(lambda: source.running)
        time.sleep(0.4)  # 한도의 여덟 배
        assert control.of(SilenceReached) == [], "글자가 날 수 없는 회차에서 발언권을 뺏었다"
    finally:
        b.close()


def test_with_a_transcriber_that_cannot_run_the_floor_is_still_released(speaking):
    """⚠️ 거꾸로 — 받아 적는 쪽이 **있는데 못 쓰는** 회차(언어를 못 받았다)는 신호를 보내야 한다.

    마이크는 돌지만 글자는 안 나온다. 여기서도 안 신호가 가면 그 사람이 발언권을 쥔 채
    회의가 멈춘다. 「없다」와 「있는데 못 쓴다」는 손을 대는 자리가 다르다.
    """
    source = MockSource()
    control = Control()
    b = DeviceB(source, transcriber=FakeAsr(), lang=None)  # 언어를 안 줬다
    b.start(control)
    try:
        b.handle(MicOpen(1, 0.05))
        assert wait_until(lambda: control.of(SilenceReached)), "글이 안 나오는데 발언권이 안 풀린다"
        assert [s.turn for s in control.of(SilenceReached)] == [1]
    finally:
        b.close()


def test_a_transcriber_that_fails_to_load_does_not_take_the_mic_down(speaking, caplog):
    """⚠️ 모델이 안 올라가면 start() 가 매 발언 예외를 일으키고, 그 앞에 있는 **마이크가 안 열린다.**

    그러면 장치 쪽 자국(기본 장치로 떨어졌나 · 블록 0개)이 **한 줄도 안 남아** 모델 탓인데
    하드웨어부터 의심하게 된다. 못 쓰는 받아 적는 쪽은 끄고 마이크는 살려 둔다 -
    언어를 못 받은 회차(lang=None)와 같은 자리로 모은다.
    """
    b, source, _, control = speaking(UnloadableAsr())

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicOpen(1, 0.05))
        assert wait_until(lambda: source.starts == 1), "모델이 안 올라갔다고 마이크까지 안 열렸다"

    assert wait_until(lambda: control.of(SilenceReached)), "글이 안 나오는데 발언권이 안 풀린다"
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1)
    assert logged(caplog, "블록을 **하나도 못 받았다**"), "마이크 쪽 자국이 한 줄도 안 남았다"   # 경고 줄이라 블록 밖에서도 잡힌다


# ---- 장치 실패를 A 에 알린다 (S15P31E111-187) ----
#
# A 는 MicOpen 을 보낸 뒤 마이크가 열린 줄로 안다. 실패를 안 알리면 아무도 말 못 하는 채로
# 무음 한도까지 발언 중으로 남는다 (contract DeviceFault "왜 필요한가").
#
#   실패한 것           STT 켜짐                 STT 꺼짐(못 올렸다 · 언어 없음)
#   없음               알릴 것 없음 (대조군)       STT_LOAD(turn)
#   마이크 열기          MIC_OPEN(turn)          STT_LOAD(turn) → MIC_OPEN(turn)
#   STT 를 안 받은 회차   마이크만 보는 진단 회차 - 글자가 날 리 없으니 STT_LOAD 를 안 보낸다


def faults(control):
    return [(f.kind, f.turn) for f in control.of(DeviceFault)]


class UnloadableAsr(FakeAsr):
    """모델 파일이 없는 받아 적는 쪽."""

    def load(self):
        raise RuntimeError("모델 파일이 없다")

    def start(self, lang, on_utterance):
        raise RuntimeError("load() 먼저")  # 진짜 래퍼는 NotReady 를 일으킨다


def test_a_good_opening_tells_no_fault(speaking):
    """대조군. 열리면 아무것도 안 알린다 - 이게 0 이 아니면 아래 시험들이 무엇을 세는지 모른다."""
    b, source, _, control = speaking()

    b.handle(MicOpen(1, 10.0))
    b.handle(MicClose(EndReason.SELF))
    b.handle(MicOpen(2, 10.0))  # 뒤의 것이 처리되면 앞의 것도 지나갔다
    assert wait_until(lambda: source.starts == 2)

    assert faults(control) == []


def test_a_mic_that_fails_to_open_tells_the_turn_it_was_opened_for(speaking, caplog):
    """마이크를 못 열면 **그 발언 번호**로 알린다. A 는 지금 발언일 때만 반납한다."""
    b, source, _, control = speaking(source=MockSource(fail_times=1))

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(MicOpen(5, 10.0))
        assert wait_until(lambda: control.of(DeviceFault))
        # 예외는 그대로 올라가 작업 스레드가 적는다 - 기기에서 찾는 줄이 그대로 남는다.
        # ⚠️ 그 줄은 사건을 보낸 **뒤에** 적힌다. 사건만 기다리고 보면 느린 기계에서 진다
        #    (2026-11-06 파이 ssafy-03 에서 1회 떨어졌다)
        assert wait_until(lambda: [r for r in caplog.records if "지시를 처리하다 예외가 발생했다" in r.getMessage()]), \
            "예외가 작업 스레드의 로그로 안 올라갔다"

    assert faults(control) == [(FaultKind.MIC_OPEN, 5)]
    assert control.threads[-1] == "device-b", "작업 스레드가 아닌 곳에서 올렸다"
    assert source.starts == 0, "시험이 보려던 자리가 아니다 - 마이크가 열렸다"


def test_after_a_failed_open_the_release_closes_cleanly_and_the_next_turn_opens(speaking, caplog):
    """A 가 반납하면 MicClose 가 온다. 지금 닫는 길(_stop_mic)이 그대로 돌고, 다음 발언은 열린다."""
    b, source, _, control = speaking(source=MockSource(fail_times=1))

    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(MicOpen(5, 10.0))
        assert wait_until(lambda: control.of(DeviceFault))
        b.handle(MicClose(EndReason.DEVICE_FAULT))
        b.handle(MicOpen(6, 10.0))
        assert wait_until(lambda: source.running)

    assert faults(control) == [(FaultKind.MIC_OPEN, 5)], "다음 발언에서 또 알렸다"
    assert b._turn == 6


def test_a_transcriber_that_fails_to_load_is_told_once_without_a_turn(speaking, caplog):
    """켤 때 모델을 못 올렸다. 걸린 발언이 없어 A 는 로그만 남긴다 (contract DeviceFault.turn)."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source, asr, control = speaking(UnloadableAsr())
        assert wait_until(lambda: control.of(DeviceFault))

    assert faults(control) == [(FaultKind.STT_LOAD, None)]
    assert control.threads == ["device-b"]


def test_opening_a_turn_without_a_transcriber_tells_a_fault_for_that_turn(speaking, caplog):
    """STT 가 꺼진 채 발언이 열렸다. 글자가 영영 안 나오니 무음 한도를 기다리지 않고 알린다.

    ⚠️ 마이크는 그래도 연다 - 장치 쪽 자국을 남기는 자리가 그대로 돈다
       (test_a_transcriber_that_fails_to_load_does_not_take_the_mic_down).
    """
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source, _, control = speaking(UnloadableAsr())
        b.handle(MicOpen(3, 10.0))
        assert wait_until(lambda: source.starts == 1)

    assert faults(control) == [(FaultKind.STT_LOAD, None), (FaultKind.STT_LOAD, 3)]


def test_a_device_without_a_language_tells_a_fault_when_a_turn_opens(speaking, caplog):
    """언어를 못 받은 회차도 STT 가 꺼진 회차다 - 같은 자리로 모인다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source, _, control = speaking(lang=None)
        b.handle(MicOpen(4, 10.0))
        assert wait_until(lambda: source.starts == 1)

    assert faults(control) == [(FaultKind.STT_LOAD, 4)]


def test_both_failing_tells_both_for_the_same_turn(speaking, caplog):
    """STT 도 꺼졌고 마이크도 안 열린다. 둘 다 알린다 - A 는 두 번째를 지난 발언으로 보고 로그만 남긴다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source, _, control = speaking(UnloadableAsr(), source=MockSource(fail_times=1))
        b.handle(MicOpen(7, 10.0))
        assert wait_until(lambda: len(control.of(DeviceFault)) == 3)

    assert faults(control) == [(FaultKind.STT_LOAD, None), (FaultKind.STT_LOAD, 7), (FaultKind.MIC_OPEN, 7)]


def test_silence_is_still_armed_when_the_transcriber_is_off(speaking, caplog):
    """⚠️ 장치 실패가 A 에 못 닿아도 발언권은 무음 한도에서 풀린다. 안전망을 걷어내지 않는다."""
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source, _, control = speaking(UnloadableAsr())
        b.handle(MicOpen(2, 0.05))
        assert wait_until(lambda: control.of(SilenceReached)), "실패를 알렸다고 무음 재기를 껐다"

    assert [s.turn for s in control.of(SilenceReached)] == [2]


def test_a_mic_only_run_tells_no_transcriber_fault():
    """마이크만 보는 진단 회차(transcriber 를 안 준다)는 글자가 날 리 없다. STT 실패로 알리면
    발언마다 반납돼 진단을 못 한다 - 무음 반납을 안 거는 것과 같은 까닭이다."""
    source = MockSource()
    control = Control()
    b = DeviceB(source)
    b.start(control)
    try:
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.starts == 1)
    finally:
        b.close()

    assert faults(control) == []


def test_a_mic_only_run_still_tells_a_mic_that_fails_to_open(caplog):
    """진단 회차라도 마이크가 안 열린 것은 장치 실패다."""
    source = MockSource(fail_times=1)
    control = Control()
    b = DeviceB(source)
    b.start(control)
    try:
        with caplog.at_level(logging.ERROR, logger="device.device_b"):
            b.handle(MicOpen(1, 10.0))
            assert wait_until(lambda: control.of(DeviceFault))
    finally:
        b.close()

    assert faults(control) == [(FaultKind.MIC_OPEN, 1)]


# ---- 화면 쪽 예외가 단말을 안 죽인다 (S15P31E111-163) ----


def test_a_broken_screen_does_not_take_the_device_down(caplog):
    """⚠️ -162 까지 handle() 은 큐에 넣기만 해서 예외가 날 수 없었다. 화면 서버가 들어오면서
    **보낼 값을 만드는 일**이 그 안에서 돌게 됐는데, A 쪽에는 이것을 감싸는 자리가 없다
    (control/node.py consume). 그대로 올려 보내면 화면 하나 때문에 루프가 끝나고
    **MQTT · 마이크 · 발언권이 같이 죽는다.** 화면이 안 그려지는 것과 단말이 꺼지는 것은 다르다.
    """
    class BrokenScreen:
        def __init__(self):
            self.seen = 0

        def start(self, _to_control, _on_suggest=None):
            pass

        def handle(self, _event):
            self.seen += 1
            raise RuntimeError("화면에 보낼 값을 만들다 터졌다")

        def spoken(self, *_args):
            pass

        def close(self):
            pass

    b = DeviceB(MockSource())
    b.screen = BrokenScreen()

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(DeviceState(DeviceStatus.IDLE, False, None))  # 예외가 여기서 멈춰야 한다
        b.handle(MicOpen(1, 0.05))  # ⚠️ 대조군 - 뒤에 오는 마이크 지시가 그대로 큐에 서나

    assert b.screen.seen == 2, "화면에 넘기는 일 자체가 안 일어났다"
    assert b._commands.qsize() == 1, "화면이 터지면서 마이크 지시가 같이 없어졌다"
    assert [r for r in caplog.records if "화면에 알리다 예외가 발생했다" in r.getMessage()], \
        "조용히 삼켰다 - 화면이 왜 안 그려지는지 아무도 모른다"
    b.close()


def test_a_broken_screen_does_not_stop_the_device_from_closing(caplog):
    """⚠️ close() 의 **첫 줄**이 화면 닫기다. 거기서 터지면 아래가 통째로 안 돈다 -
    마이크가 열린 채 남고 두 스레드도 안 선다. 1회차 리뷰에서 handle() 에만 경계를 세우고
    여기를 안 봤다 (같은 종류인데 한 자리만 고쳤다).
    """
    class BrokenScreen:
        def start(self, _to_control, _on_suggest=None):
            pass

        def handle(self, _event):
            pass

        def spoken(self, *_args):
            pass

        def close(self):
            raise RuntimeError("화면을 닫다 터졌다")

    source = MockSource()
    b = DeviceB(source)
    b.screen = BrokenScreen()
    b.start(lambda _event: None)
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.starts == 1), "마이크가 안 열렸으면 아래가 아무것도 안 잰다"

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.close()

    assert wait_until(lambda: source.stops == 1), "화면이 터지면서 마이크가 열린 채 남았다"
    assert [r for r in caplog.records if "화면을 닫다 예외가 발생했다" in r.getMessage()]


# --- 물리 버튼 (S15P31E111-205) ------------------------------------------------
# 핀은 gpiozero 의 mock 핀(MockFactory)이다. mock 핀은 민 스레드에서 콜백을 부른다 (test_main.py).
# 시계는 시험이 쥔다 - 상태가 바뀐 직후 0.3초(GpioTiming.settle_s)를 시험이 넘긴다.


@pytest.fixture
def pinned():
    from gpiozero.pins.mock import MockFactory

    factory = MockFactory()  # ⚠️ 시험마다 새로 (test_gpio_in.py factory)
    pins = GpioPins()
    rig = SimpleNamespace(factory=factory, pins=pins, dial=MockDial(pins, factory=factory),
                          clock=[1000.0], made=[])

    def buttons(**callbacks):
        rig.made.append(GpioInput(pins=pins, pin_factory=factory, now=lambda: rig.clock[0], **callbacks))
        return rig.made[-1]

    rig.buttons = buttons
    yield rig
    factory.close()


def test_a_physical_press_reaches_a_as_one_button_press_without_intent(pinned):
    control = Control()
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    b.start(control)
    try:
        assert pinned.made[0].is_open and pinned.made[0].missing == ()
        assert control.of(ButtonPress) == []  # 대조군 - 누르기 전에는 0
        pinned.dial.press(pinned.pins.button)
        assert wait_until(lambda: control.of(ButtonPress))
        assert control.of(ButtonPress) == [ButtonPress()]
        assert control.of(ButtonPress)[0].intent is None  # 물리 버튼 - 뜻은 A 가 상태로 정한다
    finally:
        b.close()


def test_the_dial_goes_to_the_screen_and_not_to_a(pinned):
    """다이얼은 A 를 안 거치고 화면 서버로만 간다 (S15P31E111-206). 화면 서버 쪽 길은 test_screen_ws.py 가 본다."""
    control = Control()
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    seen = []
    b.screen.dial = lambda step: seen.append(("dial", step))  # start() 전에 바꿔 둔다 - start() 가 이것을 넘긴다
    b.screen.select = lambda: seen.append(("select",))
    b.start(control)
    try:
        assert seen == []  # 대조군 - 돌리기 전에는 0
        pinned.dial.turn(+1)
        pinned.dial.turn(+1)
        pinned.dial.turn(-1)
        pinned.dial.press(pinned.pins.dial_switch)
        pinned.dial.press(pinned.pins.button)  # 뒤에 하나를 더 보내 앞의 것이 처리된 것으로 읽는다
        assert wait_until(lambda: control.of(ButtonPress))
        assert seen == [("dial", 1), ("dial", 1), ("dial", -1), ("select",)]
        assert control.events == [ButtonPress()]  # 다이얼은 A 로 안 간다
    finally:
        b.close()


def test_the_dial_after_close_goes_nowhere(pinned):
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    seen = []
    b.screen.dial = lambda step: seen.append(step)
    b.start(Control())
    try:
        pinned.dial.turn(+1)
        assert seen == [1]  # 대조군 - 닫기 전에는 간다
    finally:
        b.close()
    pinned.dial.turn(+1)  # 핀을 해제했다 - 아무 데도 안 간다
    assert seen == [1]


def test_a_press_right_after_a_state_change_is_blocked_for_0_3_s(pinned):
    control = Control()
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    b.start(control)
    try:
        gpio = pinned.made[0]
        b.handle(DeviceState(DeviceStatus.IDLE, False, None))  # 상태가 바뀌었다 - 0.3초 막는다
        pinned.dial.press(pinned.pins.button)
        assert gpio.blocked == 1 and control.of(ButtonPress) == []
        pinned.clock[0] += 0.31  # 0.3초가 지났다
        pinned.dial.press(pinned.pins.button)
        assert wait_until(lambda: len(control.of(ButtonPress)) == 1)
        # ⚠️ 통과한 누름도 0.3초 창을 연다 (연타가 둘이 되지 않게, gpio_in.py _PressGate). 그 창을 먼저 넘긴다
        pinned.clock[0] += 0.31
        b.handle(DeviceState(DeviceStatus.IDLE, True, None))  # 같은 상태 - 다시 막지 않는다
        pinned.dial.press(pinned.pins.button)
        assert wait_until(lambda: len(control.of(ButtonPress)) == 2)
        assert gpio.blocked == 1
    finally:
        b.close()


def test_close_releases_the_button_pins(pinned):
    control = Control()
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    b.start(control)
    gpio = pinned.made[0]
    b.close()
    assert not gpio.is_open
    pinned.dial.press(pinned.pins.button)  # 해제한 뒤 누름은 아무 데도 안 간다
    assert control.of(ButtonPress) == []
    again = GpioInput(pins=pinned.pins, pin_factory=pinned.factory)  # 점유 오류 없이 다시 잡힌다
    try:
        assert again.open() is True
    finally:
        again.close()


def test_start_twice_opens_the_pins_once(pinned):
    b = DeviceB(MockSource(), buttons=pinned.buttons)
    b.start(Control())
    b.start(Control())
    try:
        assert len(pinned.made) == 1
    finally:
        b.close()


def test_without_buttons_no_pins_are_opened():
    b = DeviceB(MockSource())
    b.start(Control())
    try:
        assert b._buttons is None
    finally:
        b.close()


def test_the_device_starts_without_buttons_when_the_pins_cannot_open(pinned, caplog):
    """핀 공장이 핀을 못 준다 - 배포 venv 에 lgpio 가 없을 때 단말이 이 길로 온다. 예외 없이 뜨고 닫힌다."""

    class BoomFactory(type(pinned.factory)):
        def pin(self, *args, **kwargs):
            raise RuntimeError("핀 공장이 핀을 못 준다")

    made = []

    def buttons(**callbacks):
        made.append(GpioInput(pin_factory=BoomFactory(), **callbacks))
        return made[-1]

    b = DeviceB(MockSource(), buttons=buttons)
    with caplog.at_level(logging.ERROR, logger="device.gpio_in"):
        b.start(Control())
    try:
        assert made[0].is_open is False
        assert made[0].missing == ("버튼", "다이얼", "다이얼 누름")
        b.handle(DeviceState(DeviceStatus.IDLE, False, None))  # 못 연 채로 상태가 와도 예외가 없다
    finally:
        b.close()


# --- 화면에서 언어 바꾸기 (S15P31E111-203) ------------------------------------
#
# 2026-11-09 17:02 실기기: 화면에서 고른 언어가 백엔드에 안 닿아, 한국어 발화가 en 꼬리표로 나갔다.
# set_lang 은 화면 앱의 PUT /api/config 가 부른다 (device/rest_api.py). 여기서는 B 안만 본다 -
# A 까지 잇는 것은 backend/tests/test_device_b_end_to_end.py 가 본다.


def test_a_new_language_is_used_from_the_next_turn_not_the_open_one(speaking):
    """발언 중에 바꾸면 **그 발언은 옛 언어로 끝나고** 다음 발언부터 새 언어로 받아 적는다."""
    b, source, asr, control = speaking(lang="en")
    b.handle(MicOpen(1, 10.0))
    assert wait_until(lambda: source.running and asr.lang == "en")

    assert b.set_lang("ko") is True
    asr.say("이 발언은 en 으로 열렸다.")
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: not source.running)
    b.handle(MicOpen(2, 10.0))
    assert wait_until(lambda: source.running and asr.lang == "ko"), f"다음 발언의 언어: {asr.lang}"
    asr.say("이 발언은 ko 다.")

    assert [(m.turn, m.lang) for m in control.of(Spoken)] == [(1, "en"), (2, "ko")]
    assert control.of(LangChanged) == [LangChanged("ko")]
    assert b.screen.lang == "ko"  # device.info 는 부른 쪽(PUT)이 mark_configured 로 보낸다 (set_lang 독스트링)


def test_a_turn_granted_before_the_change_keeps_its_language_while_the_model_loads(speaking):
    """승인(MicOpen)을 받은 뒤 모델을 올리는 동안 바꿔도 그 발언은 받은 때의 언어다 - 이미 발언 중이다."""
    asr = FakeAsr(load_s=0.3)
    b, source, _, _ = speaking(asr, lang="en")
    b.handle(MicOpen(1, 10.0))
    b.set_lang("ko")  # 작업 스레드는 아직 모델을 올리는 중이다

    assert wait_until(lambda: source.running)
    assert asr.lang == "en"


def test_the_same_language_is_not_a_change(speaking):
    b, _, _, control = speaking(lang="ko")

    assert b.set_lang("ko") is False
    assert control.of(LangChanged) == []


def test_a_new_language_retargets_only_the_plays_received_after_it(started):
    """도착 언어는 **받은 때** 정한다. 바꾸기 전에 받아 번역을 기다리던 발화는 옛 언어로 옮긴다.

    ⚠️ 옮길지(translate)는 A 가 받은 때 내 언어로 판정했다. 꺼낼 때 도착 언어를 읽으면 그사이 바꾼 회차에
       판정과 어긋난다 - en 으로 바꾼 뒤 en 발화를 en→en 으로 옮기게 된다.
    """
    gate = threading.Event()

    class GatedTranslator(EchoTranslator):
        def translate(self, text, src, tgt, glossary=None):
            assert gate.wait(WAIT_S), "신호를 못 받았다"
            yield from super().translate(text, src, tgt, glossary)

    b, mt, tts, _, _ = playing(started, lang="ko", mt=GatedTranslator())
    b.handle(play(index=1, lang="en", text="first.", translate=True))   # 옮기는 중 (막혀 있다)
    b.handle(play(index=2, lang="en", text="second.", translate=True))  # 줄에서 기다린다
    b.set_lang("en")
    b.handle(play(index=3, lang="ko", text="셋째.", translate=True))    # 바꾼 뒤에 받았다 (A 가 en 으로 판정)
    gate.set()
    assert wait_until(lambda: len(tts.calls) == 3)

    assert [(c[1], c[2]) for c in mt.calls] == [("en", "ko"), ("en", "ko"), ("ko", "en")]
    assert [c[1] for c in tts.calls] == ["ko", "ko", "en"]


def test_a_play_judged_untranslated_before_a_hears_of_the_change_is_spoken_in_its_own_language(started):
    """B 는 바꿨고 A 는 아직 LangChanged 를 못 받았다 (계약 LangChanged 「순서」의 틈). A 가 옛 언어 en 으로
    「같은 말, 안 옮김」이라 판정한 en 발화는 원문 언어 en 으로 소리 낸다 - 내 새 언어 ko 로 읽으면 영어 글을 한국어 목소리로 읽는다.
    """
    b, mt, tts, _, _ = playing(started, lang="en")
    b.set_lang("ko")
    b.handle(play(lang="en", text="Still English.", translate=False))
    assert wait_until(lambda: tts.calls)

    assert mt.calls == []
    assert tts.calls == [("Still English.", "en")]


class LangSuggester:
    """아무것도 의심하지 않는다. 어느 언어 것이 어느 문장에 불렸는지만 calls 에 남긴다."""

    def __init__(self, lang, calls):
        self.lang, self.calls = lang, calls

    def suggest(self, text):
        self.calls.append((self.lang, text))
        return []


def test_the_underline_uses_the_suggester_of_the_language_the_sentence_was_heard_in(speaking):
    """밑줄 찾는 것은 언어마다 하나다 (-203). 받아 적은 문장의 언어 것을 쓴다 - 바꾼 뒤 다음 발언은 새 언어 것."""
    calls = []
    asr, source, control = FakeAsr(), MockSource(), Control()
    b = DeviceB(source, transcriber=asr, lang="en", hold_s=3.0,
                suggesters={"ko": LangSuggester("ko", calls), "en": LangSuggester("en", calls)})
    b.screen.attached = lambda: True  # 고를 화면이 붙어 있어야 찾는다 (_suspects)
    b.start(control)
    try:
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)
        asr.say("Hello.")
        b.set_lang("ko")
        asr.say("Still English.")  # 발언 1 은 en 으로 열렸다
        b.handle(MicClose(EndReason.SELF))
        assert wait_until(lambda: not source.running)
        b.handle(MicOpen(2, 10.0))
        assert wait_until(lambda: source.running and asr.lang == "ko")
        asr.say("안녕하세요.")
    finally:
        b.close()

    assert calls == [("en", "Hello."), ("en", "Still English."), ("ko", "안녕하세요.")]


# --- 카드 없이 켠 단말도 나중에 꽂으면 소리가 난다 (S15P31E111-240) ------------------------
#
# 11/13 ssafy-02: 카드 없이 켰다 → 「이어폰을 못 열었다」 → 13분 뒤 꽂았는데 _ear 가 None 이라 백엔드를 다시 켤 때까지 소리가 없었다.
# 위 -218 의 가짜(FakeCards · FakePortAudio · Stepper)를 그대로 쓴다. 다른 것은 **처음부터 카드가 없다**는 것 하나다.

AWAITS = "USB 사운드카드가 없다. 꽂으면 연다"


class FallbackSink(WatchedSink):
    """진짜 DeviceSink 처럼 군다: USB 카드를 못 찾으면 기본 장치로 떨어진다. default_opens 가 거짓이면 그 장치가 안 열린다."""

    def __init__(self, samplerate, cards, pa, *, default_opens):
        super().__init__(samplerate, cards, pa)
        self.default_opens = default_opens
        self.fell_back_to_default = False
        self.opened_on = []  # 열린 곳을 차례로

    def open(self, pull):
        self.fell_back_to_default = not self.card
        if not self.fell_back_to_default:
            self._pa.streams = 0  # 시험이 세운 「HDMI 에 열린 스트림」은 닫힌 뒤다
            super().open(pull)
            self.opened_on.append("usb")
            return
        self.tries += 1
        if not self.default_opens:
            raise RuntimeError("Error opening RawOutputStream: Sample format not supported [PaErrorCode -9994]")
        PullingSink.open(self, pull)
        self._pa.streams = 1  # 열린 스트림이 있으면 PortAudio 목록을 못 다시 읽는다
        self.opened_on.append("default")

    def close(self):
        super().close()
        self._pa.streams = 0


def cardless(started, make, *, tts=None, watch=True):
    """USB 카드 없이 켠 DeviceB. 이어폰 스레드가 열어 보기를 끝낸 뒤에 돌려준다. kit.b · kit.sink 를 더한다."""
    kit = card_kit(FakeCards(CARDS_UNPLUGGED, usb={}))
    sinks = []

    def make_sink(rate):
        sinks.append(make(rate, kit))
        return sinks[-1]

    kit.b, _ = started(lang="ko", mt=EchoTranslator(), tts=tts or SecondsSynthesizer(1.0), split=split,
                       sink=make_sink, **(watch_args(kit) if watch else {}))
    if watch:
        kit.stepper.ready()
    assert wait_until(lambda: sinks and sinks[0].tries == 1)
    kit.sink = sinks[0]
    return kit


def test_an_ear_that_could_not_open_for_lack_of_a_card_opens_when_the_card_is_plugged_in(started, caplog):
    """11/13 ssafy-02 그대로. 카드 없이 켰다 → 기본 장치로 떨어져 못 열었다 → 꽂으면 재생을 안 기다리고 연다.

    ⚠️ 고치기 전: _ear 가 None 으로 남아 꽂아도 안 열렸다. 받은 발화마다 「소리를 못 낸다」였다 (14:54 ~ 16:33).
    """
    tts = SecondsSynthesizer(1.0)
    with caplog.at_level(logging.INFO):
        kit = cardless(started, lambda rate, kit: FallbackSink(rate, kit.cards, kit.pa, default_opens=False), tts=tts)
        assert wait_until(lambda: AWAITS in caplog.text)
        assert kit.b._ear is not None and not kit.b._ear.is_open

        kit.b.handle(play(index=1, text="하나."))  # 카드가 없는 동안 받은 발화
        assert wait_until(lambda: "소리를 못 낸다" in caplog.text and ear_idle(kit.b))
        assert kit.sink.tries == 1, "카드가 없는 동안에는 재생 때 다시 열어 보지 않는다"

        kit.clock.t += 814.0
        replug(kit)
        assert REOPENED in caplog.text and kit.b._ear.is_open

        kit.b.handle(play(index=2, text="둘."))
        assert wait_until(lambda: "재생 [ssafy-03] 발언 1-2" in caplog.text)

    assert [c[0] for c in tts.calls] == ["둘."], "카드가 없는 동안 받은 발화는 합성하지 않았다"
    assert kit.sink.opened_on == ["usb"] and not kit.sink.fell_back_to_default
    assert kit.pa.reloads == 1, "띄울 때 없던 카드라 PortAudio 목록을 다시 읽은 뒤에 연다"
    assert kit.sink.pull(4)[:4] == b"\x01\x00\x01\x00", "꽂은 뒤 받은 발화가 소리로 나간다"
    assert not kit.b._ear_awaits_card
    assert "오디오 장치 돌아옴 card=2 id=Device" in caplog.text


def test_an_ear_blocked_by_the_card_check_at_start_also_opens_when_the_card_comes(started, caplog):
    """PortAudio 목록에는 있는데 /proc 에 없어서 막힌 것(CardGoneError)도 같은 길이다."""
    with caplog.at_level(logging.INFO):
        kit = cardless(started, lambda rate, kit: WatchedSink(rate, kit.cards, kit.pa))
        assert wait_until(lambda: AWAITS in caplog.text)
        replug(kit)

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert (kit.sink.tries, kit.sink.opened) == (2, 1)


def test_an_ear_opened_on_the_default_output_moves_to_the_card_when_it_is_plugged_in(started, caplog):
    """카드 없이 켰는데 기본 장치(모니터 소리)가 열린 단말. 꽂으면 그 스트림을 닫고 USB 카드로 다시 연다.

    ⚠️ 고치기 전: 열려 있으니 「열 것이 없다」로 지나쳤다. 그 스트림 때문에 목록도 못 다시 읽고 소리는 HDMI 에 남았다.
    """
    with caplog.at_level(logging.INFO):
        kit = cardless(started, lambda rate, kit: FallbackSink(rate, kit.cards, kit.pa, default_opens=True))
        assert wait_until(lambda: kit.b._ear is not None and kit.b._ear.is_open)
        assert "USB 사운드카드가 아닌 기본 출력 장치로 열렸다" in caplog.text
        replug(kit)

    assert "기본 출력 장치로 열려 있던 이어폰을 닫았다 (오디오 장치 돌아옴)" in caplog.text
    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.sink.opened_on == ["default", "usb"] and kit.pa.reloads == 1
    assert kit.sink.closed == 1 and kit.sink.aborted == 0, "기본 장치는 살아 있다 - abort 가 아니라 close 로 닫는다"


def test_an_ear_that_failed_at_start_with_the_card_present_is_still_left_alone(started, caplog):
    """대조군. 카드는 있는데 못 열었다(표본율 같은 설정)면 지금처럼 _ear 를 비워 두고 다시 열어 보지 않는다."""

    class WrongRate(WatchedSink):
        def open(self, pull):
            self.tries += 1
            raise RuntimeError("Invalid sample rate [PaErrorCode -9997]")

    kit = card_kit()
    sinks = []

    def make_sink(rate):
        sinks.append(WrongRate(rate, kit.cards, kit.pa))
        return sinks[-1]

    with caplog.at_level(logging.INFO):
        b, _ = started(lang="ko", mt=EchoTranslator(), tts=SecondsSynthesizer(1.0), split=split, sink=make_sink,
                       **watch_args(kit))
        kit.stepper.ready()
        assert wait_until(lambda: "이어폰을 못 열었다 (1000Hz). 받은 발화는 소리로 안 난다" in caplog.text)
        kit.b = b
        unplug(kit)
        replug(kit)

    assert b._ear is None and not b._ear_awaits_card and sinks[0].tries == 1
    assert AWAITS not in caplog.text


def test_without_a_card_watch_an_ear_that_could_not_open_is_not_kept(started, caplog):
    """대조군. 카드를 안 보는 회차(시험 · WAV · 노트북)는 열어 줄 쪽이 없다 - 지금처럼 _ear 를 비워 둔다."""
    with caplog.at_level(logging.INFO):
        kit = cardless(started, lambda rate, kit: WatchedSink(rate, kit.cards, kit.pa), watch=False)
        assert wait_until(lambda: "이어폰을 못 열었다 (1000Hz). 받은 발화는 소리로 안 난다" in caplog.text)

    assert kit.b._ear is None and not kit.b._ear_awaits_card


# --- 꽂은 직후의 목록에 마이크 쪽이 없으면 굳히지 않는다 (S15P31E111-241) -------------------
#
# 11/13 ssafy-02: 꽂고 0.54초에 읽은 목록으로 이어폰이 열렸다. 그 목록에 입력 쪽이 없어서(짐작) 마이크가 「걸리는 입력 장치가
# 없다」로 9번 실패했다. 열린 이어폰 스트림 때문에 목록은 못 다시 읽는다 - 백엔드를 다시 켜야 풀렸다.

INPUT_MISSING = "입력 쪽이 아직 없다"


def with_mic(kit):
    """그 카드에 마이크 쪽이 있다고 /proc 이 말한다 (ProcCards.captures)."""
    kit.cards.captures = lambda num: True
    return kit


def test_a_list_that_only_shows_the_playback_side_is_reread_before_the_ear_opens(started, caplog):
    """다른 번호로 돌아온 카드. 처음 다시 읽은 목록에는 재생 쪽만 있다 → 이어폰을 안 열고 다음 읽기에서 다시 읽는다.

    ⚠️ 고치기 전: 카드 번호만 보고 「안다」고 쳐서 첫 목록으로 이어폰을 열었다. 마이크는 그 목록에서 못 찾는다.
    """
    with caplog.at_level(logging.INFO):
        kit = with_mic(watched(started))
        unplug(kit)
        kit.pa.input_lag = 1
        replug(kit, CARDS_MOVED, num=3, usb="003/012")
        assert INPUT_MISSING in caplog.text and not kit.b._ear.is_open, "재생 쪽만 뜬 목록으로는 안 연다"
        assert kit.pa.reloads == 1
        kit.stepper.step()

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.pa.reloads == 2 and kit.pa.inputs == {0, 1, 3}


def test_a_card_back_on_the_same_number_with_a_stale_list_missing_its_input_is_reread(started, caplog):
    """11/13 17:29 그대로. 같은 번호로 돌아왔는데 쥐고 있는 목록에 그 카드의 입력 쪽이 없다 → 「아는 카드」로 넘기지 않고 다시 읽는다."""
    with caplog.at_level(logging.INFO):
        kit = with_mic(watched(started))
        unplug(kit)
        kit.pa.inputs.discard(2)  # 앞서 굳은 낡은 목록
        replug(kit)

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.pa.reloads == 1 and 2 in kit.pa.inputs


def test_a_card_without_a_microphone_does_not_wait_for_an_input_side(started, caplog):
    """대조군. /proc 에 입력 쪽이 없는 카드(재생만 한다)는 지금처럼 번호만 보고 연다."""
    with caplog.at_level(logging.INFO):
        kit = watched(started)
        kit.cards.captures = lambda num: False
        unplug(kit)
        kit.pa.input_lag = 99
        replug(kit, CARDS_MOVED, num=3, usb="003/012")

    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert kit.pa.reloads == 1 and INPUT_MISSING not in caplog.text


def test_if_the_input_side_never_shows_up_the_ear_still_opens_when_the_time_is_up(started, caplog):
    """입력 쪽이 끝내 안 뜬다. REOPEN_TRY_S 가 차면 적고, 재생 쪽은 목록에 있으니 이어폰은 연다 - 소리까지 잃지 않게."""
    with caplog.at_level(logging.INFO):
        kit = with_mic(watched(started))
        unplug(kit)
        kit.pa.input_lag = 99
        replug(kit, CARDS_MOVED, num=3, usb="003/012")
        assert not kit.b._ear.is_open
        kit.clock.t += device_b.REOPEN_TRY_S + 0.1
        kit.stepper.step()

    assert "PortAudio 목록을 못 다시 읽었다 - 백엔드를 다시 켜야 잡는다" in caplog.text
    assert REOPENED in caplog.text and kit.b._ear.is_open
    assert 3 not in kit.pa.inputs
