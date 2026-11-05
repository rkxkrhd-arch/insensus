# test_device_b.py: 단말 입출력 객체 (S15P31E111-160, -162)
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
    DeviceState,
    DeviceStatus,
    EndReason,
    MicClose,
    MicOpen,
    Play,
    SilenceReached,
    Spoken,
)
from device.audio_in import BLOCK_BYTES, BLOCK_FRAMES, WavSource
from device.device_b import DeviceB

WAIT_S = 3.0  # 조건이 설 때까지 기다리는 한도. 느린 기계에서도 넉넉하다


def wait_until(predicate, timeout=WAIT_S):
    """predicate 가 참이 될 때까지 기다린다. 시간 초과면 거짓."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.001)
    return predicate()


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

    assert [r.getMessage() for r in caplog.records if "다시 찾았다" in r.getMessage()]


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

    b.handle(Play("ssafy-01", 1, 0, "ko", "안녕하세요", True))
    b.handle(DeviceState(DeviceStatus.IDLE, False))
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


def test_models_are_loaded_on_the_play_thread_at_start(started, caplog):
    """올리는 데 파이에서 수 초가 걸린다. 루프도, 마이크 작업 스레드도 아닌 재생 스레드가 올린다."""
    mt, tts = MockModel(), BareModel()
    with caplog.at_level(logging.INFO, logger="device.device_b"):
        started(mt=mt, tts=tts)
        assert wait_until(lambda: "모델 올림" in caplog.text)  # is_ready 는 로그보다 먼저 선다. 로그를 기다린다

    assert (mt.loaded_in, tts.loaded_in) == ("device-b-play", "device-b-play")
    assert "모델 올림 (mock·mock, 24000Hz" in caplog.text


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


def test_a_model_that_fails_to_load_is_an_error_and_the_mic_still_works(started, caplog):
    """모델이 없어도 단말은 뜬다. 다만 **조용히** 뜨지 않는다 - 받은 발화가 소리로 안 나는 것을 알려야 한다."""
    mt, tts = MockModel(fail=True), BareModel()
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b, source = started(mt=mt, tts=tts)
        assert wait_until(lambda: "못 올렸다" in caplog.text)
        b.handle(MicOpen(1, 10.0))
        assert wait_until(lambda: source.running)

    assert not tts.is_ready  # 번역기에서 멈췄다. 합성기까지 가지 않는다
    assert "모델 파일이 없다" in caplog.text  # 왜 못 올렸는지가 남는다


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


def test_close_closes_the_ear_before_the_models():
    order = []

    class Model(MockModel):
        def close(self):
            order.append("model")

    class Sink(MockSink):
        def close(self):
            order.append("ear")

    b = DeviceB(MockSource(), mt=Model(), tts=BareModel(), sink=lambda rate: Sink(rate))
    b.start(lambda event: None)
    assert wait_until(lambda: b._ear is not None)

    b.close()

    assert order == ["ear", "model"]
    assert b._ear is None


def test_the_ear_is_not_opened_when_the_models_fail(started, caplog):
    sinks = []
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        started(mt=MockModel(fail=True), tts=BareModel(), sink=lambda rate: sinks.append(rate))
        assert wait_until(lambda: "못 올렸다" in caplog.text)

    assert sinks == []


# --- 재생: 지시 → 옮기기 → 합성 → 이어폰 (티켓 1절·2-4) --------------------------


def split(text):
    """interp.tts.split_clauses 의 흉내. 문장부호 뒤 공백에서 자르고 공백을 한 칸으로 줄인다. 짧은 구 붙이기는 뺐다."""
    text = " ".join(text.split())
    return [c for c in re.split(r"(?<=[,.!?])\s+", text) if c]


class MockTranslator(MockModel):
    """조각을 정해 둔 대로 흘린다. 흘릴 때마다 trace 에 적어 합성과의 순서를 본다."""

    def __init__(self, pieces=(), *, trace=None, fail=False):
        super().__init__()
        self.pieces, self.trace, self.calls = list(pieces), trace if trace is not None else [], []
        self.cancelled = False
        self._broken = fail  # BareModel 의 _fail 은 「못 올린다」다. 이쪽은 「옮기다 터진다」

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

    def synthesize(self, text, lang):
        self.calls.append((text, lang))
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


def playing(started, *, pieces=(), lang="ko", **models):
    """재생까지 준비된 DeviceB 와 (번역기, 합성기, 이어폰). trace 하나를 둘이 같이 쓴다."""
    trace = []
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
    return Play(sender, turn, index, lang, text, translate)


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


def test_a_translated_play_speaks_clauses_before_the_translation_ends(started):
    """⚠️ 다 옮기기를 기다리지 않는다. 구가 둘 이상 되면 앞 구를 바로 합성한다 - 그래서 첫 소리가 빨리 난다."""
    b, mt, tts, _, trace = playing(started, pieces=["Hello, ", "every", "one. Good ", "morning."], lang="en")
    b.handle(play(lang="ko", text="안녕하세요 여러분. 좋은 아침입니다."))
    assert wait_until(lambda: len(trace) == 7)  # tts.calls 로 기다리면 마지막 trace 가 아직 안 붙었을 수 있다

    assert trace == ["mt:Hello, ", "mt:every", "tts:Hello,",  # 둘째 조각이 오자 첫 구가 닫혔다
                     "mt:one. Good ", "tts:everyone.",
                     "mt:morning.", "tts:Good morning."]  # 마지막 구는 번역이 끝난 뒤에
    assert mt.calls == [("안녕하세요 여러분. 좋은 아침입니다.", "ko", "en", None)]
    assert [c[1] for c in tts.calls] == ["en"] * 3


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


def test_a_play_without_an_open_ear_is_dropped_with_a_warning(started, caplog):
    with caplog.at_level(logging.WARNING, logger="device.device_b"):
        b, _ = started(lang="ko", mt=MockTranslator(["x."]), tts=MockSynthesizer(), split=split,
                       sink=lambda rate: MockSink(rate, fail=True))
        assert wait_until(lambda: "이어폰을 못 열었다" in caplog.text)
        b.handle(play(text="안 들린다"))
        assert wait_until(lambda: "재생 지시를 버린다" in caplog.text)

    assert "[ssafy-03] 안 들린다" in caplog.text


def test_a_failing_translation_does_not_kill_the_play_thread(started, caplog):
    b, mt, tts, sink, _ = playing(started, mt=MockTranslator(fail=True))
    with caplog.at_level(logging.ERROR, logger="device.device_b"):
        b.handle(play(text="터진다"))
        assert wait_until(lambda: "재생하다 예외가 발생했다" in caplog.text)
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

    def make(asr=None, source=None, control=None, lang="ko"):
        source = source if source is not None else MockSource()
        asr = asr if asr is not None else FakeAsr()
        control = control if control is not None else Control()
        b = DeviceB(source, transcriber=asr, lang=lang)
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
    assert tts.loaded_in == "device-b-play", f"재생 모델을 올린 스레드: {tts.loaded_in}"


def test_a_play_arriving_while_stopping_is_not_spoken(started):
    """끝내는 중에 들어온 재생 지시는 안 튼다. 마이크 지시와 같은 규칙이다."""
    tts, mt = BareModel(), MockModel()
    b, source = started(transcriber=FakeAsr(), lang="ko", mt=mt, tts=tts)
    assert wait_until(lambda: tts.is_ready)

    b._stopping.set()  # close() 가 서는 그 순간을 만든다
    b.handle(Play("ssafy-01", 1, 0, "en", "hello", True))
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
    class UnloadableAsr(FakeAsr):
        def load(self):
            raise RuntimeError("모델 파일이 없다")

        def start(self, lang, on_utterance):
            raise RuntimeError("load() 먼저")  # 진짜 래퍼는 NotReady 를 일으킨다

    b, source, _, control = speaking(UnloadableAsr())

    with caplog.at_level(logging.INFO, logger="device.device_b"):
        b.handle(MicOpen(1, 0.05))
        assert wait_until(lambda: source.starts == 1), "모델이 안 올라갔다고 마이크까지 안 열렸다"

    assert wait_until(lambda: control.of(SilenceReached)), "글이 안 나오는데 발언권이 안 풀린다"
    b.handle(MicClose(EndReason.SELF))
    assert wait_until(lambda: source.stops == 1)
    assert [r.getMessage() for r in caplog.records if "블록을 **하나도 못 받았다**" in r.getMessage()], \
        "마이크 쪽 자국이 한 줄도 안 남았다"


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

        def start(self, _to_control):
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
        b.handle(DeviceState(DeviceStatus.IDLE, False))  # 예외가 여기서 멈춰야 한다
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
        def start(self, _to_control):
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
