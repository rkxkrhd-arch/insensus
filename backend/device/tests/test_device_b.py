# test_device_b.py: 단말 입출력 객체 (S15P31E111-160)
#
# 시험 이름은 영어로 쓴다 (2026-11-03 결정). 주석은 한국어다.
#
# ⚠️ 여기서 보는 것은 **지시가 지시를 따라잡는 자리**다. device_b.py 머리의 조합표가 축이다.
#    작업 스레드가 따로 돌기 때문에 "몇 ms 뒤에 됐겠지"로 쓰면 기계가 느린 날 흔들린다.
#    그래서 기다리는 자리는 전부 wait_until 로 조건을 보고, 아무 일도 없어야 하는 자리는
#    **뒤에 지시 하나를 더 보내 그것이 처리된 것을 보고** 앞의 것도 처리됐다고 읽는다 (FIFO).

import logging
import threading
import time
import wave

import pytest

from contract.events import DeviceState, DeviceStatus, EndReason, MicClose, MicOpen, Play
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

    def make(source=None):
        source = source if source is not None else MockSource()
        b = DeviceB(source)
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
    닫은줄 = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert 닫은줄, "닫은 자국이 없다"
    assert "새 발언 2" in 닫은줄[0], f"닫은 사유가 틀렸다: {닫은줄[0]}"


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
    걸린시간 = time.monotonic() - started_at

    assert source.stops == 1, "연 채로 끝냈다"
    assert 걸린시간 < 5.0, f"끝내는 데 {걸린시간:.2f}초 걸렸다"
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

    닫은줄 = [r.getMessage() for r in caplog.records if "마이크 닫힘" in r.getMessage()]
    assert 닫은줄, f"닫은 자국이 없다: {[r.getMessage() for r in caplog.records]}"
    assert "블록 5개" in 닫은줄[0], 닫은줄[0]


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
            걸린시간 = time.monotonic() - started_at

        assert 걸린시간 < 1.0, f"안 끝나는 스레드를 {걸린시간:.2f}초나 기다렸다"
        오류줄 = [r.getMessage() for r in caplog.records if "작업 스레드가" in r.getMessage()]
        assert 오류줄, "안 끝났는데 조용히 지나갔다"
        assert "마이크가 열린 채 남았을 수 있다" in 오류줄[0]
    finally:
        풀어줄것.set()
