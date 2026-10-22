# 마이크 어댑터 테스트 (S15P31E111-31)
#
# 돌려 보기
#   .venv\Scripts\python -m pytest backend\device\tests -q
#
# 장치가 없는 곳에서도 전부 돈다. sounddevice 를 import 하는 테스트가 하나도 없다 —
# 그게 돌아가는지를 마지막 테스트가 확인한다.

import logging
import math
import subprocess
import sys
import threading
import time
import types
import wave
from pathlib import Path

import pytest

from device.audio_in import (
    BLOCK_BYTES,
    BLOCK_FRAMES,
    SAMPLE_RATE,
    AudioFormatError,
    DeviceSource,
    MicContractError,
    MicInput,
    WavSource,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def write_wav(
    path: Path,
    frames: int,
    *,
    rate: int = SAMPLE_RATE,
    channels: int = 1,
    width: int = 2,
) -> Path:
    """440Hz 톤을 쓴다. 픽스처를 저장소에 넣지 않으려고 그 자리에서 만든다."""
    진폭 = int((2 ** (8 * width - 1) - 1) * 0.3)
    samples = bytearray()
    for i in range(frames * channels):
        value = int(진폭 * math.sin(2 * math.pi * 440 * (i // channels) / rate))
        if width == 1:
            samples += (value + 128).to_bytes(1, "little")  # WAV 8비트는 부호가 없다
        else:
            samples += value.to_bytes(width, "little", signed=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(bytes(samples))
    return path


class ManualSource:
    """테스트가 블록을 손으로 밀어 넣는 소스. 스레드도 장치도 없어서 타이밍에 안 흔들린다."""

    def __init__(self) -> None:
        self.started = 0
        self.stopped = 0
        self._on_block = None

    def start(self, on_block):
        self.started += 1
        self._on_block = on_block

    def stop(self):
        self.stopped += 1

    def push(self, pcm: bytes = b"\x00" * BLOCK_BYTES):
        assert self._on_block is not None
        return in_other_thread(self._on_block, pcm)


class FakeStatus:
    """sounddevice 의 CallbackFlags 흉내. 아무 플래그도 없으면 거짓이다."""

    def __init__(self, input_overflow: bool = False) -> None:
        self.input_overflow = input_overflow

    def __bool__(self) -> bool:
        return self.input_overflow

    def __str__(self) -> str:
        return "input overflow" if self.input_overflow else ""


def in_other_thread(fn, *args):
    """소스의 제 스레드에서 부르는 것을 흉내 낸다. 빠져나온 예외가 있으면 돌려준다.

    실제로 블록은 PortAudio 나 WavSource 의 스레드에서 오지 테스트 스레드에서 오지 않는다.
    여기서 그냥 부르면 테스트 스레드가 전달 스레드로 기록돼, 이어지는 close() 가
    「on_block 안에서 부르지 마라」에 걸린다.
    """
    나온것 = []

    def 돌린다():
        try:
            fn(*args)
        except BaseException as e:  # noqa: BLE001 - 어느 예외가 빠져나왔는지 보려는 것
            나온것.append(e)

    worker = threading.Thread(target=돌린다)
    worker.start()
    worker.join(timeout=5)
    return 나온것[0] if 나온것 else None


class FakeStream:
    def __init__(self, fail_start: bool = False, **kwargs) -> None:
        self.kwargs = kwargs
        self._fail_start = fail_start
        self.started = False
        self.closed = False

    def start(self):
        if self._fail_start:
            raise OSError("Error opening RawInputStream: Device unavailable")
        self.started = True

    def stop(self):
        self.started = False

    def close(self):
        self.closed = True

    def fire(self, status: FakeStatus = None) -> None:
        """PortAudio 가 제 스레드에서 콜백을 부르는 것을 흉내 낸다."""
        in_other_thread(
            self.kwargs["callback"],
            b"\x00" * BLOCK_BYTES,
            BLOCK_FRAMES,
            None,
            status or FakeStatus(),
        )


def fake_sounddevice(monkeypatch, *, fail_first: int = 0) -> list[FakeStream]:
    """장치도 PortAudio 도 없이 DeviceSource 를 돌린다. 연 스트림 목록을 돌려준다."""
    streams: list[FakeStream] = []
    left = [fail_first]

    def RawInputStream(**kwargs):
        stream = FakeStream(fail_start=left[0] > 0, **kwargs)
        left[0] -= 1
        streams.append(stream)
        return stream

    module = types.ModuleType("sounddevice")
    module.RawInputStream = RawInputStream
    monkeypatch.setitem(sys.modules, "sounddevice", module)
    return streams


def collect(source: WavSource) -> list[bytes]:
    blocks: list[bytes] = []
    mic = MicInput(source, on_block=blocks.append)
    mic.open()
    assert source.wait(timeout=5), "WAV 를 끝까지 읽지 못했다"
    mic.close()
    return blocks


# --- 입력 교체: WAV 쪽 ---------------------------------------------------


@pytest.mark.parametrize(
    "kwargs, 틀린곳",
    [
        ({"rate": 44100}, "44100Hz"),
        ({"channels": 2}, "2채널"),
        ({"width": 1}, "8비트"),
    ],
)
def test_wav_의_형식이_다르면_거부한다(tmp_path, kwargs, 틀린곳):
    path = write_wav(tmp_path / "wrong.wav", 1000, **kwargs)
    with pytest.raises(AudioFormatError) as e:
        WavSource(path).start(lambda pcm: None)
    assert 틀린곳 in str(e.value)


def test_블록은_전부_640바이트다(tmp_path):
    blocks = collect(WavSource(write_wav(tmp_path / "t.wav", 1000)))
    assert blocks, "블록이 하나도 안 왔다"
    assert {len(b) for b in blocks} == {BLOCK_BYTES}


def test_블록_개수는_올림이다(tmp_path):
    # 1000프레임 / 320 = 3.125 → 4블록
    blocks = collect(WavSource(write_wav(tmp_path / "t.wav", 1000)))
    assert len(blocks) == 4


def test_원본이_순서대로_다_나오고_뒤에_무음만_붙는다(tmp_path):
    path = write_wav(tmp_path / "t.wav", 1000)
    with wave.open(str(path), "rb") as w:
        원본 = w.readframes(1000)

    나온것 = b"".join(collect(WavSource(path)))

    assert 나온것[: len(원본)] == 원본
    꼬리 = 나온것[len(원본) :]
    assert len(꼬리) == 4 * BLOCK_BYTES - len(원본)  # 280프레임 = 560바이트
    assert set(꼬리) == {0}, "자투리는 무음으로 채운다"


def test_딱_떨어지면_자투리가_없다(tmp_path):
    path = write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 3)
    with wave.open(str(path), "rb") as w:
        원본 = w.readframes(BLOCK_FRAMES * 3)

    blocks = collect(WavSource(path))

    assert len(blocks) == 3
    assert b"".join(blocks) == 원본  # 채운 것이 한 바이트도 없다


# --- 개방·차단: SRS F-07-R5 ----------------------------------------------


def test_두_번_열어도_한_번만_연다():
    # 발언권 메시지는 두 번 와도 결과가 같아야 한다 (backend-split.md A-2 멱등)
    source = ManualSource()
    mic = MicInput(source, on_block=lambda pcm: None)
    mic.open()
    mic.open()
    assert source.started == 1
    assert mic.is_open


def test_닫은_뒤에는_블록이_안_나간다():
    받은것 = []
    source = ManualSource()
    mic = MicInput(source, on_block=받은것.append)

    mic.open()
    source.push()
    assert len(받은것) == 1

    mic.close()
    source.push()  # 소스가 늦게 한 번 더 부르는 상황
    assert len(받은것) == 1, "닫은 뒤에 블록이 새어 나갔다"
    assert not mic.is_open


def test_열지_않고_닫아도_안_터진다():
    source = ManualSource()
    mic = MicInput(source, on_block=lambda pcm: None)
    mic.close()
    assert source.stopped == 0
    assert not mic.is_open


def test_닫았다_다시_열_수_있다():
    # 회수당했다가 다시 승인받는 경우
    source = ManualSource()
    mic = MicInput(source, on_block=lambda pcm: None)
    mic.open()
    mic.close()
    mic.open()
    assert (source.started, source.stopped) == (2, 1)
    assert mic.is_open


def test_소스가_못_열리면_마이크도_안_열린_채로_남는다(tmp_path):
    path = write_wav(tmp_path / "wrong.wav", 1000, rate=44100)
    mic = MicInput(WavSource(path), on_block=lambda pcm: None)
    with pytest.raises(AudioFormatError):
        mic.open()
    assert not mic.is_open


def test_느린_소비자_뒤에_다시_열어도_읽는_쪽은_하나다(tmp_path):
    # MR !21 리뷰(2026-10-22). stop() 의 join 은 1초에 끊긴다. 소비자가 그보다 오래 걸리면
    # 옛 스레드가 살아 있는 채로 stop() 이 끝나는데, 그때 신호를 실행끼리 나눠 쓰면
    # 이어진 start() 가 그 신호를 끄면서 옛 스레드까지 되살린다 → 읽는 쪽이 둘이 된다.
    source = WavSource(write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 40))
    준쪽 = []
    첫블록 = threading.Event()

    def 느린_소비자(pcm):
        준쪽.append(threading.current_thread().ident)
        if not 첫블록.is_set():
            첫블록.set()
            time.sleep(1.4)  # join(1.0) 보다 길게 — 여기서 옛 스레드가 살아남는다

    source.start(느린_소비자)
    assert 첫블록.wait(timeout=5)
    time.sleep(0.05)
    source.stop()  # join 이 시간 초과한다

    준쪽.clear()  # 여기서부터 새 실행의 것만 센다
    source.start(느린_소비자)
    time.sleep(0.8)  # 옛 스레드가 1.4초에 깨어나는 구간을 지난다
    source.stop()

    assert len(set(준쪽)) == 1, f"읽는 스레드가 {len(set(준쪽))}개가 됐다"


def test_끝까지_읽은_뒤에도_다시_재생된다(tmp_path):
    # stop() 없이 start() 를 다시 부르는 경우. 전에는 예외도 블록도 없이 조용히 사라졌다.
    source = WavSource(write_wav(tmp_path / "t.wav", 1000))

    첫판, 둘째판 = [], []
    source.start(첫판.append)
    assert source.wait(timeout=5)
    source.start(둘째판.append)
    assert source.wait(timeout=5)

    assert len(첫판) == 4
    assert len(둘째판) == 4, "두 번째 재생이 조용히 사라졌다"


def test_realtime_은_처리시간만큼_밀리지_않는다(tmp_path):
    # 10블록 = 0.20초. 블록마다 고정 20ms 를 쉬면 on_block 의 15ms 가 그대로 쌓여 0.35초가 된다.
    source = WavSource(write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 10), realtime=True)

    시작 = time.monotonic()
    source.start(lambda pcm: time.sleep(0.015))
    assert source.wait(timeout=5)
    걸린시간 = time.monotonic() - 시작

    assert 걸린시간 < 0.30, f"실시간은 0.20초인데 {걸린시간:.3f}초 걸렸다"


def test_느린_소비자여도_읽는_쪽이_끝까지_정리한다(tmp_path):
    # stop() 의 join 은 1초에서 끊긴다. 그때 stop() 이 파일을 닫으면 아직 읽고 있는
    # 스레드의 파일을 닫는 셈이 된다. 닫는 책임이 읽는 스레드에 있는지 본다.
    source = WavSource(write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 3))
    source.start(lambda pcm: time.sleep(1.2))
    time.sleep(0.1)  # 첫 블록이 콜백 안으로 들어가도록

    source.stop()  # join 1초가 시간 초과한다
    assert not source.wait(timeout=0), "아직 읽는 중인데 끝난 것으로 나온다"

    assert source.wait(timeout=5), "읽던 쪽이 스스로 끝내야 한다"


def test_소비자가_터져도_마이크가_안_죽는다(tmp_path, caplog):
    # on_block 은 ASR 래퍼를 부르는 자리이고, 래퍼는 WrapperError 를 올릴 수 있다
    # (model-wrapper.md 2절). 그게 위로 올라가면 읽는 스레드가 죽고 어댑터는 그걸 모른다.
    path = write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 20)
    받은것 = []

    def 소비자(pcm):
        받은것.append(pcm)
        if len(받은것) == 3:
            raise RuntimeError("ASR 래퍼가 터졌다")

    source = WavSource(path)
    mic = MicInput(source, on_block=소비자)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.open()
        assert source.wait(timeout=5)

        assert len(받은것) == 20, "한 번 터진 뒤로 전달이 멎었다"
        assert mic.is_open
        assert mic.consumer_errors == 1

        mic.close()

    메시지 = [r.getMessage() for r in caplog.records]
    assert any("버리고 계속한다" in m for m in 메시지), "첫 예외의 자국이 없다"
    assert any("블록 1개를" in m for m in 메시지), "닫을 때 합계를 안 남겼다"


def test_소비자가_매번_터져도_자국은_한_번만_남긴다(tmp_path, caplog):
    # 콜백 안에서 매번 로그를 쓰면 그 I/O 가 다시 입력을 흘린다.
    path = write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 10)

    def 늘_터진다(pcm):
        raise RuntimeError("계속 터진다")

    source = WavSource(path)
    mic = MicInput(source, on_block=늘_터진다)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.open()
        assert source.wait(timeout=5)
        mic.close()

    assert mic.consumer_errors == 10
    자국 = [r for r in caplog.records if "버리고 계속한다" in r.getMessage()]
    assert len(자국) == 1, f"10번 터졌는데 자국이 {len(자국)}개다"


def test_블록을_주는_스레드에서_닫으려_하면_알려_준다():
    # PortAudio 콜백 안에서 스트림을 멈추면 그 콜백이 끝나기를 기다려 영영 안 돌아온다.
    # 한 스레드 계약이라 막는 장치를 두지 않고, 멈추는 대신 그 자리에서 알려 준다.
    #
    # 소비자 예외를 받는 try 가 이것까지 삼키면 안 된다. 삼키면 "블록 하나 버렸다"로 묻히고
    # 마이크는 안 닫힌 채 남아, 부르는 쪽은 자기가 뭘 잘못했는지 모른다.
    source = ManualSource()
    mic = MicInput(source, on_block=lambda pcm: mic.close())
    mic.open()

    빠져나온것 = source.push()

    assert isinstance(빠져나온것, MicContractError), "계약 위반이 삼켜졌다"
    assert "이벤트 루프" in str(빠져나온것)
    assert mic.is_open, "닫히지 않았다"
    assert source.stopped == 0
    assert mic.consumer_errors == 0, "계약 위반이 소비자 예외로 집계됐다"


# --- 장치 소스: 가짜 sounddevice 로 --------------------------------------


def test_스트림_시작이_실패하면_다음에_다시_연다(monkeypatch):
    # USB 사운드카드가 잠시 점유된 상태에서 발언권을 받은 경우
    streams = fake_sounddevice(monkeypatch, fail_first=1)
    source = DeviceSource()
    mic = MicInput(source, on_block=lambda pcm: None)

    with pytest.raises(OSError):
        mic.open()
    assert not mic.is_open
    assert streams[0].closed, "실패한 스트림을 안 닫으면 그대로 샌다"

    mic.open()  # 다음 발언권
    assert mic.is_open
    assert len(streams) == 2, "새 스트림을 안 열어 마이크가 열린 줄만 알고 소리가 안 온다"
    assert streams[1].started


def test_입력_유실을_센다(monkeypatch):
    streams = fake_sounddevice(monkeypatch)
    source = DeviceSource()
    받은것 = []
    MicInput(source, on_block=받은것.append).open()

    streams[0].fire()
    streams[0].fire(FakeStatus(input_overflow=True))

    assert source.input_overflows == 1
    assert len(받은것) == 2, "유실이 나도 그 블록 자체는 그대로 넘긴다"


def test_콜백_안에서는_로그를_쓰지_않는다(monkeypatch, caplog):
    # 콜백에서 로그를 쓰면 그 I/O 가 콜백을 늦추고, 늦은 콜백이 다시 유실을 부른다.
    streams = fake_sounddevice(monkeypatch)
    source = DeviceSource()
    mic = MicInput(source, on_block=lambda pcm: None)
    mic.open()

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        streams[0].fire(FakeStatus(input_overflow=True))
        assert caplog.records == [], "콜백 안에서 로그를 썼다"

        # fire() 를 이 스레드에서 불렀으니 이 스레드가 전달 스레드로 기록돼 있다.
        # 그래서 close() 는 멈추는 일을 다른 스레드로 넘긴다 — 로그도 거기서 찍힌다.
        mic.close()
        for _ in range(200):
            if caplog.records:
                break
            time.sleep(0.01)

        assert len(caplog.records) == 1, "닫을 때 한 번은 남겨야 한다"
        assert "유실 1회" in caplog.records[0].getMessage()


def test_유실이_없는_구간에는_로그가_없다(monkeypatch, caplog):
    # 누적값으로 판정하면 한 번 유실된 뒤로는 깨끗한 구간마다 「유실 0회」가 찍힌다.
    streams = fake_sounddevice(monkeypatch)
    source = DeviceSource()

    source.start(lambda pcm: None)
    streams[0].fire(FakeStatus(input_overflow=True))
    source.stop()

    caplog.clear()  # caplog.records 는 with 블록이 아니라 테스트 전체 것을 담는다
    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        source.start(lambda pcm: None)
        streams[1].fire()  # 이번 구간은 깨끗하다
        source.stop()

    assert caplog.records == [], "깨끗한 구간인데 로그가 남았다"
    assert source.input_overflows == 1, "누적값 자체는 남아 있어야 한다"


# --- 장치 없는 환경 -------------------------------------------------------


def test_모듈을_열_때_sounddevice_를_import_하지_않는다():
    """libportaudio2 가 없는 곳에서도 이 파일이 열려야 한다. DeviceSource.start 안에서만 import 한다."""
    code = (
        "import sys; sys.path.insert(0, r'%s');"
        " import device.audio_in; print('sounddevice' in sys.modules)"
        % (REPO_ROOT / "backend")
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"
