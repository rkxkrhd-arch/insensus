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

import device.alsa_card as alsa_card
import device.audio_in as A
from device.audio_in import (
    BLOCK_BYTES,
    BLOCK_FRAMES,
    CAPTURE_RATES,
    SAMPLE_RATE,
    AudioFormatError,
    DeviceSource,
    MicContractError,
    MicInput,
    WavSource,
    _Decimator,
    _levels,
    _lowpass_taps,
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
    amp = int((2 ** (8 * width - 1) - 1) * 0.3)
    samples = bytearray()
    for i in range(frames * channels):
        value = int(amp * math.sin(2 * math.pi * 440 * (i // channels) / rate))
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
    out = []

    def run():
        try:
            fn(*args)
        except BaseException as e:  # noqa: BLE001 - 어느 예외가 빠져나왔는지 보려는 것
            out.append(e)

    worker = threading.Thread(target=run)
    worker.start()
    worker.join(timeout=5)
    return out[0] if out else None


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

    def fire(self, status: FakeStatus = None, pcm: bytes = None) -> None:
        """PortAudio 가 제 스레드에서 콜백을 부르는 것을 흉내 낸다.

        블록 크기는 **연 쪽이 정한 것**을 쓴다. 48kHz 로 열렸으면 960프레임이 들어온다.
        """
        frames = self.kwargs["blocksize"]
        in_other_thread(
            self.kwargs["callback"],
            pcm if pcm is not None else b"\x00" * (frames * 2),
            frames,
            None,
            status or FakeStatus(),
        )


# 파이에서 본 장치 목록을 흉내 낸다 (2026-10-31 ssafy-03).
# ⚠️ **USB 카드가 기본 입력 자리에 없다.** 이 모양이라야 「이름으로 고른다」가 잡힌다.
# 진짜 단말에서는 녹음할 수 있는 것이 USB 하나뿐이라 안 지목해도 맞아떨어진다 —
# 그래서 진짜 장치로는 이 결함이 안 드러난다.
PI_DEVICES = [
    {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_input_channels": 0, "hostapi": 0},
    {"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1, "hostapi": 0},
    {"name": "sysdefault", "max_input_channels": 1, "hostapi": 0},
    {"name": "default", "max_input_channels": 1, "hostapi": 0},
]

# 다시 켠 뒤. 같은 USB 카드가 다른 번호에 있다.
PI_DEVICES_REBOOTED = [
    {"name": "vc4-hdmi-1: MAI PCM i2s-hifi-0 (hw:1,0)", "max_input_channels": 0, "hostapi": 0},
    {"name": "sysdefault", "max_input_channels": 1, "hostapi": 0},
    {"name": "hdmi", "max_input_channels": 0, "hostapi": 0},
    {"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1, "hostapi": 0},
]


def fake_sounddevice(
    monkeypatch, *, fail_first: int = 0, rates=CAPTURE_RATES, devices=None, cards=None
) -> list[FakeStream]:
    """장치도 PortAudio 도 없이 DeviceSource 를 돌린다. 연 스트림 목록을 돌려준다.

    rates 는 가짜 장치가 받아 주는 샘플레이트다. 진짜 장치마다 다른 것이 이것뿐이라
    16kHz 를 거절하는 카드를 여기서 만들 수 있다 (파이의 GeneralPlus 가 그렇다).

    cards 는 /proc/asound/cards 글이다 (S15P31E111-200). 안 주면 「없는 기계」로 둔다 —
    카드 확인이 「모름」이 되어 지금까지처럼 연다. **시험하는 기계의 진짜 카드를 안 읽는다.**
    """
    set_cards(monkeypatch, cards)
    streams: list[FakeStream] = []
    left = [fail_first]

    def RawInputStream(**kwargs):
        stream = FakeStream(fail_start=left[0] > 0, **kwargs)
        left[0] -= 1
        streams.append(stream)
        return stream

    checked: list[tuple] = []

    def check_input_settings(*, device=None, samplerate, channels, dtype):
        # 어느 장치에 무엇을 물어봤는지 적어 둔다. 여는 자리와 같은 장치여야 한다.
        checked.append((device, samplerate))
        if samplerate not in rates:
            raise ValueError(f"Invalid sample rate: {samplerate}")

    table = PI_DEVICES if devices is None else devices

    def query_devices(device=None, kind=None):
        if device is None:
            return [dict(d, index=i) for i, d in enumerate(table)]
        if isinstance(device, int):
            return dict(table[device], index=device)
        for i, d in enumerate(table):
            if str(device).lower() in d["name"].lower():
                return dict(d, index=i)
        raise ValueError(f"No input device matching {device!r}")

    module = types.ModuleType("sounddevice")
    module.RawInputStream = RawInputStream
    module.check_input_settings = check_input_settings
    module.query_devices = query_devices
    # 파이는 호스트 API 가 ALSA·OSS 둘뿐이다. 윈도는 넷이 뜨는데 그건 여기서 안 흉내 낸다.
    module.query_hostapis = lambda i=None: {"name": "ALSA"}
    module.checked = checked  # (장치, 샘플레이트) 물어본 차례
    # PortAudio 기본 입력. 이름으로 고른 것(1번)과 **다른 자리**로 둔다.
    module.default = types.SimpleNamespace(device=[3, 0])
    monkeypatch.setitem(sys.modules, "sounddevice", module)
    return streams


def set_cards(monkeypatch, text):
    """/proc/asound/cards 를 이 글로 바꿔 끼운다. None 이면 그 파일이 없는 기계다."""
    monkeypatch.setattr(alsa_card, "_read_cards_text", lambda: text)


def tone(hz: float, frames: int, *, rate: int, amp: int = 10_000) -> bytes:
    """int16 리틀엔디언 톤. 내려 잡기가 무엇을 남기고 무엇을 버리는지 보려고 쓴다."""
    out = bytearray()
    for i in range(frames):
        out += int(amp * math.sin(2 * math.pi * hz * i / rate)).to_bytes(
            2, "little", signed=True
        )
    return bytes(out)


def peak(pcm: bytes) -> int:
    return max(
        (abs(int.from_bytes(pcm[i : i + 2], "little", signed=True))
         for i in range(0, len(pcm), 2)),
        default=0,
    )


def collect(source: WavSource) -> list[bytes]:
    blocks: list[bytes] = []
    mic = MicInput(source, on_block=blocks.append)
    mic.open()
    assert source.wait(timeout=5), "WAV 를 끝까지 읽지 못했다"
    mic.close()
    return blocks


# --- 입력 교체: WAV 쪽 ---------------------------------------------------


@pytest.mark.parametrize(
    "kwargs, wrong_part",
    [
        ({"rate": 44100}, "44100Hz"),
        ({"channels": 2}, "2채널"),
        ({"width": 1}, "8비트"),
    ],
)
def test_wav_의_형식이_다르면_거부한다(tmp_path, kwargs, wrong_part):
    path = write_wav(tmp_path / "wrong.wav", 1000, **kwargs)
    with pytest.raises(AudioFormatError) as e:
        WavSource(path).start(lambda pcm: None)
    assert wrong_part in str(e.value)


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
        original = w.readframes(1000)

    out = b"".join(collect(WavSource(path)))

    assert out[: len(original)] == original
    tail = out[len(original) :]
    assert len(tail) == 4 * BLOCK_BYTES - len(original)  # 280프레임 = 560바이트
    assert set(tail) == {0}, "자투리는 무음으로 채운다"


def test_딱_떨어지면_자투리가_없다(tmp_path):
    path = write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 3)
    with wave.open(str(path), "rb") as w:
        original = w.readframes(BLOCK_FRAMES * 3)

    blocks = collect(WavSource(path))

    assert len(blocks) == 3
    assert b"".join(blocks) == original  # 채운 것이 한 바이트도 없다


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
    got = []
    source = ManualSource()
    mic = MicInput(source, on_block=got.append)

    mic.open()
    source.push()
    assert len(got) == 1

    mic.close()
    source.push()  # 소스가 늦게 한 번 더 부르는 상황
    assert len(got) == 1, "닫은 뒤에 블록이 새어 나갔다"
    assert not mic.is_open


def test_열지_않고_닫아도_예외가_안_난다():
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
    deliver_threads = []
    first_block = threading.Event()

    def slow_consumer(pcm):
        deliver_threads.append(threading.current_thread().ident)
        if not first_block.is_set():
            first_block.set()
            time.sleep(1.4)  # join(1.0) 보다 길게 — 여기서 옛 스레드가 살아남는다

    source.start(slow_consumer)
    assert first_block.wait(timeout=5)
    time.sleep(0.05)
    source.stop()  # join 이 시간 초과한다

    deliver_threads.clear()  # 여기서부터 새 실행의 것만 센다
    source.start(slow_consumer)
    time.sleep(0.8)  # 옛 스레드가 1.4초에 깨어나는 구간을 지난다
    source.stop()

    assert len(set(deliver_threads)) == 1, f"읽는 스레드가 {len(set(deliver_threads))}개가 됐다"


def test_끝까지_읽은_뒤에도_다시_재생된다(tmp_path):
    # stop() 없이 start() 를 다시 부르는 경우. 전에는 예외도 블록도 없이 조용히 사라졌다.
    source = WavSource(write_wav(tmp_path / "t.wav", 1000))

    first_run, second_run = [], []
    source.start(first_run.append)
    assert source.wait(timeout=5)
    source.start(second_run.append)
    assert source.wait(timeout=5)

    assert len(first_run) == 4
    assert len(second_run) == 4, "두 번째 재생이 조용히 사라졌다"


def test_realtime_은_처리시간만큼_밀리지_않는다(tmp_path):
    # 10블록 = 0.20초. 블록마다 고정 20ms 를 쉬면 on_block 의 15ms 가 그대로 쌓여 0.35초가 된다.
    source = WavSource(write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 10), realtime=True)

    t0 = time.monotonic()
    source.start(lambda pcm: time.sleep(0.015))
    assert source.wait(timeout=5)
    elapsed = time.monotonic() - t0

    assert elapsed < 0.30, f"실시간은 0.20초인데 {elapsed:.3f}초 걸렸다"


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
    got = []

    def consumer(pcm):
        got.append(pcm)
        if len(got) == 3:
            raise RuntimeError("ASR 래퍼에서 예외가 났다")

    source = WavSource(path)
    mic = MicInput(source, on_block=consumer)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.open()
        assert source.wait(timeout=5)

        assert len(got) == 20, "한 번 예외가 난 뒤로 전달이 멎었다"
        assert mic.is_open
        assert mic.consumer_errors == 1

        mic.close()

    messages = [r.getMessage() for r in caplog.records]
    assert any("버리고 계속한다" in m for m in messages), "첫 예외의 자국이 없다"
    assert any("블록 1개를" in m for m in messages), "닫을 때 합계를 안 남겼다"


def test_소비자가_매번_터져도_자국은_한_번만_남긴다(tmp_path, caplog):
    # 콜백 안에서 매번 로그를 쓰면 그 I/O 가 다시 입력을 흘린다.
    path = write_wav(tmp_path / "t.wav", BLOCK_FRAMES * 10)

    def always_raises(pcm):
        raise RuntimeError("계속 예외가 난다")

    source = WavSource(path)
    mic = MicInput(source, on_block=always_raises)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.open()
        assert source.wait(timeout=5)
        mic.close()

    assert mic.consumer_errors == 10
    marks = [r for r in caplog.records if "버리고 계속한다" in r.getMessage()]
    assert len(marks) == 1, f"10번 예외가 났는데 자국이 {len(marks)}개다"


def test_다시_열면_소비자_자국을_처음부터_남긴다(caplog):
    """`open()` 이 구간을 닫지 않으면, 지난 개방에서 난 예외가 **이번 개방의 첫 자국을 누른다.**

    ⚠️ 이 줄을 지워도 지금까지는 시험이 다 통과했다 (S15P31E111-149 ③).
    발언마다 마이크를 여닫으므로, 눌리면 **두 번째 발언부터 추적이 통째로 사라진다.**
    """

    def boom(pcm):
        raise RuntimeError("소비자에서 예외가 난다")

    source = ManualSource()
    mic = MicInput(source, on_block=boom)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        for _ in range(2):  # 발언 둘. 각각 한 블록씩 예외가 난다
            caplog.clear()
            mic.open()
            source.push()
            mic.close()
            marks = [r for r in caplog.records if "버리고 계속한다" in r.getMessage()]
            assert len(marks) == 1, f"이번 개방의 첫 자국이 눌렸다: {len(marks)}개"


def test_아무것도_안_버린_개방은_조용히_닫힌다(caplog):
    """닫을 때 적는 수는 **이번 개방**의 것이다. 누계를 쓰면 안 버린 개방도 시끄럽다.

    ⚠️ `dropped` 를 `.run` 에서 `.total` 로 바꿔도 지금까지는 시험이 다 통과했다.
    """

    def boom(pcm):
        raise RuntimeError("소비자에서 예외가 난다")

    state = {"예외를_일으킨다": True}

    def maybe_boom(pcm):
        if state["예외를_일으킨다"]:
            boom(pcm)

    source = ManualSource()
    mic = MicInput(source, on_block=maybe_boom)

    mic.open()  # 첫 개방: 둘을 버린다
    source.push()
    source.push()
    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.close()
    버린줄 = [r.getMessage() for r in caplog.records if "소비자 예외로 버렸다" in r.getMessage()]
    assert 버린줄 == ["이번 개방에서 블록 2개를 소비자 예외로 버렸다"], 버린줄

    state["예외를_일으킨다"] = False
    caplog.clear()
    mic.open()  # 둘째 개방: 하나도 안 버린다
    source.push()
    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        mic.close()
    조용한가 = [r.getMessage() for r in caplog.records if "소비자 예외로 버렸다" in r.getMessage()]
    assert 조용한가 == [], f"안 버렸는데 누계를 적었다: {조용한가}"
    assert mic.consumer_errors == 2, "누계는 그대로 둬야 한다"


def test_블록을_주는_스레드에서_닫으려_하면_알려_준다():
    # PortAudio 콜백 안에서 스트림을 멈추면 그 콜백이 끝나기를 기다려 영영 안 돌아온다.
    # 한 스레드 계약이라 막는 장치를 두지 않고, 멈추는 대신 그 자리에서 알려 준다.
    #
    # 소비자 예외를 받는 try 가 이것까지 삼키면 안 된다. 삼키면 "블록 하나 버렸다"로 묻히고
    # 마이크는 안 닫힌 채 남아, 부르는 쪽은 자기가 뭘 잘못했는지 모른다.
    source = ManualSource()
    mic = MicInput(source, on_block=lambda pcm: mic.close())
    mic.open()

    escaped = source.push()

    assert isinstance(escaped, MicContractError), "계약 위반이 삼켜졌다"
    assert "open() 을 부른 스레드" in str(escaped)
    assert mic.is_open, "닫히지 않았다"
    assert source.stopped == 0
    assert mic.consumer_errors == 0, "계약 위반이 소비자 예외로 집계됐다"


# --- 장치 소스: 가짜 sounddevice 로 --------------------------------------


def test_스트림_시작이_실패하면_다음에_다시_연다(monkeypatch):
    """USB 사운드카드가 잠시 점유된 상태에서 발언권을 받은 경우.

    ⚠️ 점유된 장치는 **어느 표본율로도** 안 열린다. 그래서 후보 셋이 다 예외를 내고,
    그 뒤에야 올라온다 — 하나 예외가 났다고 바로 포기하지 않는다.
    """
    streams = fake_sounddevice(monkeypatch, fail_first=len(CAPTURE_RATES))
    source = DeviceSource()
    mic = MicInput(source, on_block=lambda pcm: None)

    with pytest.raises(OSError):
        mic.open()
    assert not mic.is_open
    assert len(streams) == len(CAPTURE_RATES), "후보를 다 열어 보지 않았다"
    assert all(st.closed for st in streams), "실패한 스트림을 안 닫으면 그대로 샌다"
    assert source.capture_rate is None, "못 열었는데 값을 기억하면 다음에도 같은 값으로 간다"

    mic.open()  # 다음 발언권
    assert mic.is_open
    assert len(streams) == len(CAPTURE_RATES) + 1, (
        "새 스트림을 안 열어 마이크가 열린 줄만 알고 소리가 안 온다"
    )
    assert streams[-1].started


def test_받는다고_해_놓고_못_여는_값이면_다음_값으로_간다(monkeypatch):
    """check_input_settings 는 블록 크기를 안 본다 — 「받는다」고 해 놓고 예외를 내는 카드가 있다.

    ALSA 최소 기간이 320프레임보다 큰 카드가 그렇다. 16000 은 320프레임으로 여는데
    48000 은 960프레임이라 열렸을 수 있다. 첫 값에서 멈춰 서면 거기까지 못 간다.
    """
    fake_sounddevice(monkeypatch)
    sd = sys.modules["sounddevice"]
    real_open = sd.RawInputStream

    def fails_at_16k(**kwargs):
        if kwargs["samplerate"] == SAMPLE_RATE:
            raise OSError("Error opening RawInputStream: Invalid number of frames")
        return real_open(**kwargs)

    sd.RawInputStream = fails_at_16k
    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()

    assert source.capture_rate == 32_000, "받는다고 말한 값에서 멈춰 섰다"


def test_여는_중_Ctrl_C_는_다음_후보로_삼켜지지_않는다(monkeypatch):
    """BaseException 까지 잡으면, 다음 후보가 열리면서 Ctrl-C 가 조용히 사라진다.

    누른 사람은 멈춘 줄 아는데 마이크는 열린 채로 계속 돈다.

    ⚠️ **한 번만** 중단이 오게 해야 이 시험이 센다. 매번 중단이 오게 하면 다시 열어 보다
    또 터져서, 삼키는 코드에서도 올라온다 — 통과하는 시험이 되어 버린다.
    """
    fake_sounddevice(monkeypatch, rates=(48_000,))
    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()
    assert source.capture_rate == 48_000, "기억한 값이 있어야 그 길로 들어간다"

    sd = sys.modules["sounddevice"]
    real_open = sd.RawInputStream
    interrupts_left = [1]

    def interrupt_once(**kwargs):
        if interrupts_left[0]:
            interrupts_left[0] -= 1
            raise KeyboardInterrupt
        return real_open(**kwargs)

    sd.RawInputStream = interrupt_once

    with pytest.raises(KeyboardInterrupt):
        source.start(lambda pcm: None)


def test_입력_유실을_센다(monkeypatch):
    streams = fake_sounddevice(monkeypatch)
    source = DeviceSource()
    got = []
    MicInput(source, on_block=got.append).open()

    streams[0].fire()
    streams[0].fire(FakeStatus(input_overflow=True))

    assert source.input_overflows == 1
    assert len(got) == 2, "유실이 나도 그 블록 자체는 그대로 넘긴다"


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


# --- 장치를 어떻게 고르나 (S15P31E111-147) --------------------------------


def test_장치를_안_주면_USB_카드를_이름으로_골라_연다(monkeypatch):
    # 출력 쪽에서 먼저 걸린 것과 같은 모양이다. 기본 장치에 맡기면 어디로 갈지 모른다.
    streams = fake_sounddevice(monkeypatch)
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 1, "PI_DEVICES 에서 USB 카드는 1번이다"
    assert "USB Audio" in src.device_name


def test_다시_켜서_번호가_바뀌어도_USB_카드로_연다(monkeypatch):
    # 번호로 쥐고 있으면 여기서 깨진다.
    streams = fake_sounddevice(monkeypatch, devices=PI_DEVICES_REBOOTED)
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 3
    assert "USB Audio" in src.device_name


def test_값을_재는_자리와_여는_자리가_같은_장치를_본다(monkeypatch):
    # ⚠️ 여기가 audio_in 에만 있는 위험이다. 고르는 것을 두 번 하면 그 사이에 목록이
    # 달라졌을 때, 이 카드가 받는다고 한 값으로 저 카드를 여는 꼴이 된다.
    streams = fake_sounddevice(monkeypatch, rates=(48000,))
    src = DeviceSource()
    src.start(lambda pcm: None)

    물어본_장치 = {dev for dev, _ in sys.modules["sounddevice"].checked}
    assert 물어본_장치 == {1}, "값을 재는 자리가 고른 장치를 봐야 한다"
    assert streams[0].kwargs["device"] == 1


def test_USB_카드가_없으면_기본_장치로_열되_경고를_남긴다(monkeypatch, caplog):
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    streams = fake_sounddevice(monkeypatch, devices=없는_목록)
    src = DeviceSource()

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] is None, "기본 장치에 맡긴다"
    경고 = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(경고) == 1
    assert "USB 사운드카드가 아닐 수 있다" in 경고[0].getMessage()


def test_장치를_직접_주면_고르지_않고_경고도_없다(monkeypatch, caplog):
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    streams = fake_sounddevice(monkeypatch, devices=없는_목록)
    src = DeviceSource(device=0)

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 0
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []


def test_이름_조각을_바꾸면_그대로_먹는다(monkeypatch):
    # hints 를 기본 인자에 묶으면 여기서 깨진다. 상수를 고쳐도 안 먹는 자리가 된다.
    streams = fake_sounddevice(monkeypatch)
    monkeypatch.setattr(A, "INPUT_NAME_HINTS", ("sysdefault",))
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 2, "PI_DEVICES 에서 sysdefault 는 2번이다"


def test_이름_조각에_대문자가_있어도_걸린다(monkeypatch):
    streams = fake_sounddevice(monkeypatch)
    monkeypatch.setattr(A, "INPUT_NAME_HINTS", ("USB Audio",))
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 1


def test_헤드셋이_먼저_꽂혀_있어도_단말_카드를_고른다(monkeypatch):
    # 마이크 쪽은 더 나쁘다 — 헤드셋에도 마이크가 달려 있어서 **소리가 들어오기까지 한다.**
    # 빈 입력이면 금방 알아챌 것을, 엉뚱한 마이크는 안 띈다 (MR !66 리뷰 2026-10-31).
    섞인_목록 = [
        {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_input_channels": 0, "hostapi": 0},
        {"name": "Jabra EVOLVE 20 MS: USB Audio (hw:1,0)", "max_input_channels": 1, "hostapi": 0},
        {"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1, "hostapi": 0},
    ]
    streams = fake_sounddevice(monkeypatch, devices=섞인_목록)
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 2, "Jabra(1번)가 아니라 단말 카드(2번)여야 한다"
    assert {dev for dev, _ in sys.modules["sounddevice"].checked} == {2}, "값도 그 카드에 물어야 한다"
    assert src.fell_back_to_default is False


def test_좁은_이름이_안_걸리면_넓은_조각으로_내려간다(monkeypatch):
    # 넓은 조각을 버리면 안 되는 이유. 같은 카드가 윈도에서 어떤 이름으로 뜨는지 아직 못 봤다.
    좁은_이름이_없는_목록 = [
        {"name": "vc4-hdmi-0: MAI PCM i2s-hifi-0 (hw:0,0)", "max_input_channels": 0, "hostapi": 0},
        {"name": "마이크 (USB Audio) (MME)", "max_input_channels": 1, "hostapi": 0},
    ]
    streams = fake_sounddevice(monkeypatch, devices=좁은_이름이_없는_목록)
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] == 1
    assert src.fell_back_to_default is False


def test_고른_장치_이름에_호스트_API_가_같이_붙는다(monkeypatch):
    fake_sounddevice(monkeypatch)
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert "USB Audio" in src.device_name
    assert "(ALSA)" in src.device_name


def test_여는_데_실패해도_어느_장치였는지_남는다(monkeypatch):
    # 어떤 값으로도 못 여는 장치. 「무엇을 열다 예외가 났나」가 남아야 한다.
    fake_sounddevice(monkeypatch, rates=())
    src = DeviceSource()
    with pytest.raises(AudioFormatError):
        src.start(lambda pcm: None)

    assert src.device_name is not None
    assert "USB Audio" in src.device_name


def test_USB_가_없는_채로_발화가_이어져도_경고가_쌓이지_않는다(monkeypatch, caplog):
    # ⚠️ start() 는 **발화마다** 불린다(MicInput.open). 누르지 않으면 USB 카드가 빠진 채로
    # 회의가 도는 동안 발화 한 번에 한 줄씩 쌓인다 — S15P31E111-143 이 막으려던 모양이다.
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    fake_sounddevice(monkeypatch, devices=없는_목록)
    src = DeviceSource()

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        for _ in range(3):
            src.start(lambda pcm: None)
            src.stop()

    경고 = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(경고) == 1, "세 번 열었어도 첫 번째만 적힌다"


def test_빠졌다_돌아왔다_다시_빠지면_두_번째도_적힌다(monkeypatch, caplog):
    # ⚠️ 여기가 ok() 와 clear() 를 가르는 자리다. ok() 는 settle_s(10초) 동안 **이어서**
    # 멀쩡해야 구간을 닫는데, 그 10초는 **1초 watchdog** 을 전제로 고른 값이다.
    # start() 는 watchdog 이 아니라 발화마다 불려서 10초가 안 차고, 구간이 안 닫힌 채
    # 두 번째 빠짐이 같은 구간의 2번째가 된다 — 1·10·100 에 안 걸려 **통째로 눌린다.**
    # (MR !66 리뷰 2026-10-31. 고치기 전 판에서는 경고가 하나만 남는다.)
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    src = DeviceSource()

    with caplog.at_level(logging.INFO, logger="device.audio_in"):
        for 목록 in (없는_목록, None, 없는_목록):  # 빠짐 → 돌아옴 → 다시 빠짐
            fake_sounddevice(monkeypatch, devices=목록)
            src.start(lambda pcm: None)
            src.stop()

    경고 = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(경고) == 2, "복구가 구간을 닫아야 두 번째 빠짐이 「1번째」로 다시 적힌다"
    복구 = [r for r in caplog.records if r.levelno == logging.INFO]
    assert len(복구) == 1, "돌아온 것도 한 줄 남아야 한다"
    assert "다시 찾았다" in 복구[0].getMessage()


def test_고르다_난_예외는_장치가_없다와_다른_줄로_남는다(monkeypatch, caplog):
    # 난 예외를 「이름에 걸리는 장치가 없다」로만 적으면, 카드도 케이블도 멀쩡한데
    # 거기부터 뽑아 보게 된다 (MR !66 리뷰 2026-10-31).
    fake_sounddevice(monkeypatch)
    sys.modules["sounddevice"].query_devices = lambda *a, **k: 1 / 0
    src = DeviceSource()

    with caplog.at_level(logging.WARNING, logger="device.audio_in"):
        src.start(lambda pcm: None)

    assert len(caplog.records) == 1, "장애는 하나다 — 줄만 갈린다"
    기록 = caplog.records[0]
    assert "읽다 예외가 났다" in 기록.getMessage()
    assert "없다" not in 기록.getMessage()
    assert 기록.exc_info is not None, "무엇에서 예외가 났는지가 같이 남아야 한다"


def test_기본_장치로_떨어진_것을_깃발로_알린다(monkeypatch):
    없는_목록 = [d for d in PI_DEVICES if "usb" not in d["name"].lower()]
    fake_sounddevice(monkeypatch, devices=없는_목록)
    src = DeviceSource()
    src.start(lambda pcm: None)
    assert src.fell_back_to_default is True
    src.stop()

    fake_sounddevice(monkeypatch)  # USB 가 돌아왔다
    src.start(lambda pcm: None)
    assert src.fell_back_to_default is False, "돌아오면 깃발도 내려야 한다"


def test_고르다_터져도_여는_것을_막지_않는다(monkeypatch):
    streams = fake_sounddevice(monkeypatch)
    sys.modules["sounddevice"].query_devices = lambda *a, **k: 1 / 0
    src = DeviceSource()
    src.start(lambda pcm: None)

    assert streams[0].kwargs["device"] is None
    assert src.fell_back_to_default is True


# --- 샘플레이트: 어떤 값으로 여는가 (S15P31E111-102) ----------------------
#
# 파이의 USB 카드(GeneralPlus)가 16kHz 를 거절했다. 여기 가짜 장치의 rates 가
# 그 카드를 흉내 내는 자리다 — (44100, 48000) 이 그 카드다.


def test_16kHz_를_받는_장치는_그대로_연다(monkeypatch):
    """노트북이 이 경우다. 내려 잡기가 아예 안 끼어들어야 한다."""
    streams = fake_sounddevice(monkeypatch, rates=(16_000, 44_100, 48_000))
    source = DeviceSource()
    out = []

    source.start(out.append)
    streams[0].fire()
    source.stop()

    assert streams[0].kwargs["samplerate"] == SAMPLE_RATE
    assert streams[0].kwargs["blocksize"] == BLOCK_FRAMES
    assert source.capture_rate == SAMPLE_RATE
    assert [len(b) for b in out] == [BLOCK_BYTES]


def test_16kHz_를_거절하면_정수배로_열고_내려_잡는다(monkeypatch):
    """파이의 USB 카드. 960프레임을 받아 320프레임으로 내보낸다."""
    streams = fake_sounddevice(monkeypatch, rates=(44_100, 48_000))
    source = DeviceSource()
    out = []

    source.start(out.append)
    streams[0].fire()
    source.stop()

    assert streams[0].kwargs["samplerate"] == 48_000
    assert streams[0].kwargs["blocksize"] == BLOCK_FRAMES * 3
    assert source.capture_rate == 48_000
    assert [len(b) for b in out] == [BLOCK_BYTES], "나가는 블록은 어느 경우에도 640바이트다"


def test_낮은_값부터_고른다(monkeypatch):
    """32000 과 48000 을 둘 다 받으면 32000. 적게 나를수록 좋다."""
    streams = fake_sounddevice(monkeypatch, rates=(32_000, 48_000))
    source = DeviceSource()

    source.start(lambda pcm: None)
    source.stop()

    assert streams[0].kwargs["samplerate"] == 32_000


def test_정수배를_하나도_안_받으면_무엇을_받는지_적어_예외를_낸다(monkeypatch):
    """44100 만 받는 카드. 16000 과 441:160 이라 정수배 솎음으로 안 된다.

    ⚠️ 그런 카드를 아직 본 적이 없다. 조용히 틀린 소리를 내보내는 것보다 멈추는 쪽으로 둔다.
    """
    fake_sounddevice(monkeypatch, rates=(44_100,))
    source = DeviceSource()

    with pytest.raises(AudioFormatError) as e:
        source.start(lambda pcm: None)

    assert "44100" in str(e.value), "무엇은 받는지를 메시지가 말해야 고칠 수 있다"
    assert source.capture_rate is None


def test_장치가_아예_안_열리면_장치_이야기를_한다(monkeypatch):
    """이름을 잘못 줬거나 안 꽂혀 있을 때 「정수배를 안 받는다」고 하면 ALSA 설정을 뒤지게 된다."""
    fake_sounddevice(monkeypatch, rates=())  # 어떤 값도 안 받는다
    import sys as _sys

    sd = _sys.modules["sounddevice"]

    def no_device(**kw):
        raise ValueError("No input device matching 'USB Audio'")

    sd.check_input_settings = no_device
    source = DeviceSource("USB Audio")

    with pytest.raises(AudioFormatError) as e:
        source.start(lambda pcm: None)

    message = str(e.value)
    assert "장치" in message, "표본율 이야기만 하면 엉뚱한 데를 고친다"
    assert "No input device matching" in message, "밑에서 올라온 말을 그대로 붙여야 한다"
    assert e.value.__cause__ is not None, "원래 예외를 달아 둬야 추적이 된다"


def test_여는_값을_직접_줄_수_있다(monkeypatch):
    """실측용. 고르는 자리를 건너뛴다."""
    streams = fake_sounddevice(monkeypatch, rates=(16_000, 48_000))
    source = DeviceSource(capture_rate=48_000)

    source.start(lambda pcm: None)
    source.stop()

    assert streams[0].kwargs["samplerate"] == 48_000, "16000 을 받는 장치여도 시킨 값으로"


@pytest.mark.parametrize("bad_rate", [44_100, 8_000, 0])
def test_정수배가_아닌_값은_만들_때_거절한다(bad_rate):
    with pytest.raises(AudioFormatError):
        DeviceSource(capture_rate=bad_rate)


def test_두_번째_개방은_다시_고르지_않는다(monkeypatch):
    """마이크는 발언마다 여닫는다. 고르는 자리가 파이에서 62ms 라 매번 붙으면 안 된다."""
    streams = fake_sounddevice(monkeypatch, rates=(48_000,))
    import sys as _sys

    sd = _sys.modules["sounddevice"]
    counter = [0]
    real = sd.check_input_settings
    sd.check_input_settings = lambda **kw: (counter.__setitem__(0, counter[0] + 1), real(**kw))[1]

    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()
    probe_count = counter[0]
    source.start(lambda pcm: None)
    source.stop()

    assert probe_count > 0, "첫 판은 골라야 한다 — 안 셌으면 이 시험이 아무것도 안 본 것이다"
    assert counter[0] == probe_count, "두 번째 개방에서 또 골랐다"
    assert streams[1].kwargs["samplerate"] == 48_000


def test_열기가_실패하면_기억한_값을_버린다(monkeypatch):
    """장치를 바꿔 꽂으면 기억한 값이 틀릴 수 있다. 한 번 틀린 값에 갇히면 영영 못 연다."""
    fake_sounddevice(monkeypatch, rates=(48_000,), fail_first=0)
    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()
    assert source.capture_rate == 48_000

    import sys as _sys

    sd = _sys.modules["sounddevice"]
    real = sd.RawInputStream

    def open_fails(**kwargs):
        raise OSError("Invalid sample rate")

    sd.RawInputStream = open_fails
    with pytest.raises(OSError):
        source.start(lambda pcm: None)
    assert source.capture_rate is None, "기억한 값을 안 버리면 다음 개방도 같은 값으로 예외가 난다"

    sd.RawInputStream = real
    source.start(lambda pcm: None)  # 다시 고른다
    source.stop()
    assert source.capture_rate == 48_000


def test_기억한_값이_안_먹으면_그_자리에서_다시_고른다(monkeypatch):
    """다음 개방까지 미루면 카드를 바꿔 꽂은 뒤 **첫 발언**이 마이크 없이 지나간다."""
    fake_sounddevice(monkeypatch, rates=(48_000,))
    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()
    assert source.capture_rate == 48_000

    # 카드를 바꿔 꽂았다 — 이제 16000 만 받는다.
    sd = sys.modules["sounddevice"]
    real_open = sd.RawInputStream

    def swapped_card(**kwargs):
        if kwargs["samplerate"] != SAMPLE_RATE:
            raise OSError("Invalid sample rate")
        return real_open(**kwargs)

    sd.RawInputStream = swapped_card
    sd.check_input_settings = lambda *, device=None, samplerate, channels, dtype: (
        None if samplerate == SAMPLE_RATE else _reject_rate(samplerate)
    )

    source.start(lambda pcm: None)  # 예외가 나지 않아야 한다
    source.stop()
    assert source.capture_rate == SAMPLE_RATE, "기억한 값만 보고 포기했다"


def _reject_rate(rate):
    raise ValueError(f"Invalid sample rate: {rate}")


# --- 내려 잡기 그 자체 ----------------------------------------------------


def test_내려_잡기가_8kHz_위를_버린다():
    """그냥 세 개마다 하나씩 집으면 20kHz 가 4kHz 로 접혀 **없던 소리**가 된다.

    말소리 대역(1kHz)은 그대로 남고 접힐 것(20kHz)은 사라져야 한다.
    """
    remaining = {}
    for hz in (1_000, 3_000, 20_000):
        d = _Decimator(3)
        out = b"".join(
            d.feed(tone(hz, BLOCK_FRAMES * 3, rate=48_000)) for _ in range(4)
        )
        remaining[hz] = peak(out)

    assert remaining[1_000] > 9_000, "말소리 대역이 깎였다"
    assert remaining[3_000] > 9_000, "말소리 대역이 깎였다"
    assert remaining[20_000] < 500, f"8kHz 위가 접혀 들어왔다 (피크 {remaining[20_000]})"


def test_블록을_나눠_넣어도_이음매가_안_튄다():
    """꼬리를 안 들고 블록마다 따로 거르면 20ms 마다 한 번씩 이음매가 생긴다.

    한 번에 넣은 것과 나눠 넣은 것이 **바이트로 같아야** 한다.
    """
    whole = tone(1_000, BLOCK_FRAMES * 3 * 4, rate=48_000)
    chunk = BLOCK_FRAMES * 3 * 2  # 한 블록은 샘플 960개 = 1920바이트

    at_once = _Decimator(3).feed(whole)
    chunked_d = _Decimator(3)
    chunked = b"".join(
        chunked_d.feed(whole[i : i + chunk]) for i in range(0, len(whole), chunk)
    )

    assert at_once == chunked


def test_다시_열면_내려_잡기도_새것이다(monkeypatch):
    """꼬리가 남아 있으면 앞 발언의 끝이 다음 발언의 앞에 섞인다."""
    streams = fake_sounddevice(monkeypatch, rates=(48_000,))
    source = DeviceSource()
    sound = tone(1_000, BLOCK_FRAMES * 3, rate=48_000)

    first_run = []
    source.start(first_run.append)
    streams[0].fire(pcm=sound)
    source.stop()

    second_run = []
    source.start(second_run.append)
    streams[1].fire(pcm=sound)
    source.stop()

    assert first_run == second_run, "두 번째 개방이 첫 번째의 꼬리를 물고 시작했다"


def goertzel(pcm: bytes, hz: float, rate: int = SAMPLE_RATE) -> float:
    """그 높이의 소리가 얼마나 들어 있는가 (괴르첼). 음높이가 틀어졌는지 보려고 쓴다."""
    n = len(pcm) // 2
    w = 2 * math.cos(2 * math.pi * hz / rate)
    s1 = s2 = 0.0
    for i in range(n):
        v = int.from_bytes(pcm[i * 2 : i * 2 + 2], "little", signed=True)
        s1, s2 = v + w * s1 - s2, s1
    return math.sqrt(max(s1 * s1 + s2 * s2 - w * s1 * s2, 0.0)) / n


def test_배수가_아닌_블록을_넣어도_표본율이_안_밀린다():
    """매번 꼬리 끝에서 새로 시작하면 자리가 앞으로 밀린다.

    960 대신 961 을 주면 320 이 아니라 321 개가 나와서(642바이트) 표본율이 조금씩
    올라간다. 장치 쪽은 PortAudio 가 늘 배수로 주지만, 그 약속에만 기대지 않는다.
    """
    d = _Decimator(3)
    rounds = 30
    samples_out = sum(len(d.feed(tone(1_000, 961, rate=48_000))) // 2 for _ in range(rounds))

    samples_in = 961 * rounds
    assert abs(samples_out - samples_in / 3) <= 1, (
        f"{samples_in}개를 넣었으면 {samples_in/3:.0f}개가 나와야 하는데 {samples_out}개가 나왔다"
    )


def test_필터가_얼마나_깎는지_못_박는다():
    """「8kHz 위를 버린다」는 말이 과장이 되지 않게 실제 응답을 시험으로 묶어 둔다.

    31탭으로는 말소리 위쪽을 살리는 것과 그 위를 죽이는 것이 동시에 안 된다.
    탭 수를 바꾸면 이 시험이 먼저 깨진다 — 그때 숫자를 다시 적는다.
    """
    taps = _lowpass_taps(3)

    def response(hz, fs=48_000):
        half = (len(taps) - 1) / 2
        re = sum(t * math.cos(-2 * math.pi * hz * (i - half) / fs) for i, t in enumerate(taps))
        im = sum(t * math.sin(-2 * math.pi * hz * (i - half) / fs) for i, t in enumerate(taps))
        return 20 * math.log10(math.hypot(re, im) / 32768)

    assert response(1_000) > -0.2, "말소리 한가운데를 깎으면 안 된다"
    assert response(5_500) > -0.5, "말소리 위쪽도 거의 그대로여야 한다"
    assert -2.5 < response(7_000) < -1.0, "7kHz 는 조금 깎인다 (잰 값 -1.9 dB)"
    assert -8.0 < response(8_000) < -4.0, "접히는 자리는 -6 dB 근처다"
    assert response(9_000) < -12, "9kHz 는 7kHz 자리로 접힌다. 이만큼만 깎인다 (잰 값 -14.2)"
    assert response(12_000) < -50, "확실히 죽는 자리"


def test_무음이면_세기가_빼기로는_안_걸린다():
    """_levels 를 쓰는 쪽이 -inf 를 **먼저** 봐야 하는 이유를 못 박는다.

    둘 다 -inf 면 빼기가 nan 이고 nan < 2.5 는 거짓이라, 가장 수상한 경우에 경고가
    조용히 안 뜬다.
    """
    peak, rms, dc = _levels(b"\x00" * BLOCK_BYTES)

    assert peak == -math.inf and rms == -math.inf and dc == 0.0
    assert math.isnan(peak - rms), "nan 이 아니게 되면 부르는 쪽의 -inf 검사를 다시 본다"
    assert not (peak - rms < 2.5), "그래서 빼기만으로는 못 걸린다"


def test_붙박인_값도_흔들림이_0_이라_같은_자리에_걸린다():
    """직류를 빼고 재므로, 모든 샘플이 +163 으로 붙박여도 peak 가 -inf 다.

    「전부 0 이다」로 읽으면 안 되는 자리다 — 직류는 +163 이라고 같이 찍힌다.
    """
    flat_dc = (163).to_bytes(2, "little", signed=True) * (BLOCK_BYTES // 2)

    peak, rms, dc = _levels(flat_dc)

    assert peak == -math.inf and rms == -math.inf
    assert dc == 163.0, "직류는 그대로 보여야 무엇이 붙박였는지 알 수 있다"


def test_순음은_붙박이_값으로_안_읽힌다():
    """피크와 평균이 벌어지는 정도는 파형이 정한다 — 순음은 3.0 이 정상이다.

    문턱이 6 이면 시험용 톤을 넣을 때마다 경고가 뜬다.
    """
    peak, rms, _ = _levels(tone(440, SAMPLE_RATE, rate=SAMPLE_RATE, amp=20_000))

    assert 2.9 < peak - rms < 3.1, f"순음인데 {peak - rms:.2f} dB 다"
    assert not (peak - rms < 2.5), "순음이 붙박이 값으로 걸린다"


def test_음높이가_안_틀어진다():
    """내려 잡기를 잘못하면 소리가 통째로 높아지거나 낮아진다 — 사람 목소리가 아니게 된다.

    48kHz 의 1kHz 를 넣었으면 16kHz 쪽에서도 1kHz 에 몰려 있어야 한다.
    """
    d = _Decimator(3)
    out = b"".join(
        d.feed(tone(1_000, BLOCK_FRAMES * 3, rate=48_000)) for _ in range(8)
    )
    out = out[BLOCK_BYTES:]  # 첫 블록은 꼬리가 비어 있던 자리라 뺀다

    at_tone = goertzel(out, 1_000)
    for other_hz in (500, 2_000, 3_000):
        assert at_tone > 20 * goertzel(out, other_hz), (
            f"1kHz 로 넣었는데 {other_hz}Hz 에도 소리가 있다 (음높이가 틀어졌다)"
        )


def test_직류가_얹혀_와도_여는_자리에_계단이_없다():
    """꼬리를 0 으로 시작하면 첫 출력이 0 에서 직류까지 기어오른다 — 여는 자리마다 계단이다.

    파이의 USB 사운드카드는 +79 가 얹혀 들어온다. 바닥 잡음이 -76dBFS 인데 계단은
    -52dBFS 로 24dB 더 크고, 마이크는 발언마다 여닫으므로 **매번** 붙는다
    (실측 2026-10-27 ssafy-03). 무음 판정이 여는 순간마다 거기서 소리를 듣는다.
    """
    dc = 79
    one_sample = dc.to_bytes(2, "little", signed=True)
    flat = one_sample * (BLOCK_FRAMES * 3)
    # 장치가 맨 앞에 0 을 하나 끼워 보낼 때가 있다 (12판 중 3판, 언제나 한 개).
    zero_first = b"\x00\x00" + one_sample * (BLOCK_FRAMES * 3 - 1)

    # ⚠️ 두 경우의 문턱이 다르다. 끼어든 0 **한 개**는 데이터에 실제로 있는 것이라
    # 필터를 그대로 지나간다(31개를 섞으므로 한가운데 계수를 지날 때 제일 크게 나온다).
    # 그건 이 코드가 만든 것이 아니다. 여기서 막으려는 것은 **꼬리가 비어서 생기는
    # 계단**이고, 그건 직류만 한 크기로 난다 — 그래서 직류의 절반을 문턱으로 둔다.
    for label, first_block, threshold in (
        ("깨끗하게 시작", flat, 1),
        ("맨 앞에 0 이 하나", zero_first, dc // 2),
    ):
        d = _Decimator(3)
        out = d.feed(first_block) + b"".join(d.feed(flat) for _ in range(2))

        samples = [
            int.from_bytes(out[i : i + 2], "little", signed=True)
            for i in range(0, len(out), 2)
        ]
        assert samples, "나온 것이 없다"
        assert max(abs(v - dc) for v in samples) <= threshold, (
            f"{label}: 여는 자리에 계단이 생겼다 "
            f"(나온 값 {min(samples)}~{max(samples)}, 넣은 직류 {dc})"
        )


def test_무음은_무음으로_남는다():
    """계수 합이 어긋나면 세기가 변한다. 무음이 흔들리면 VAD 가 거기서 말을 듣는다."""
    d = _Decimator(3)
    out = b"".join(d.feed(b"\x00" * BLOCK_BYTES * 3) for _ in range(3))

    assert peak(out) == 0


def test_세기가_변하지_않는다():
    """같은 소리가 조금 커지거나 작아지면 피크 판정이 기기마다 달라진다."""
    d = _Decimator(3)
    out = b"".join(
        d.feed(tone(1_000, BLOCK_FRAMES * 3, rate=48_000, amp=20_000)) for _ in range(4)
    )

    assert 19_000 < peak(out) < 21_000


# --- 카드가 빠진 채로 열기 (S15P31E111-200) ---------------------------------
#
# 2026-11-09 14:56 ssafy-01. 카드가 빠졌는데 PortAudio 목록에는 hw:2,0 이 남아 있었다.
# 그 자리를 열다 PortAudio 의 C assert 가 터져 프로세스가 SIGABRT 로 죽었다.

PI_CARDS = """\
 0 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0
                      vc4-hdmi-0
 1 [vc4hdmi1       ]: vc4-hdmi - vc4-hdmi-1
                      vc4-hdmi-1
 2 [Device         ]: USB-Audio - USB Audio Device
                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed
"""
PI_CARDS_UNPLUGGED = "\n".join(PI_CARDS.splitlines()[:4]) + "\n"
PI_CARDS_MOVED = PI_CARDS_UNPLUGGED + (
    " 3 [Device         ]: USB-Audio - USB Audio Device\n"
    "                      GeneralPlus USB Audio Device at usb-xhci-hcd.1-1, full speed\n"
)


def test_카드가_빠졌으면_PortAudio_를_안_부르고_예외로_끝난다(monkeypatch):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS_UNPLUGGED)
    source = DeviceSource()
    mic = MicInput(source, on_block=lambda pcm: None)

    with pytest.raises(AudioFormatError, match="card2"):
        mic.open()
    assert not mic.is_open
    assert streams == [], "스트림을 만들면 PortAudio 가 ALSA 를 연다 - 거기서 죽었다"
    assert sys.modules["sounddevice"].checked == [], "값을 묻는 것도 PortAudio 가 장치를 여는 일이다"


def test_기억한_값으로_곧장_열던_길도_막는다(monkeypatch):
    """ssafy-01 이 죽은 길. 한 번 열어 값(48000)을 기억하면 다음엔 값을 안 묻고 곧장 스트림을 만든다."""
    streams = fake_sounddevice(monkeypatch, rates=(48_000,), cards=PI_CARDS)
    source = DeviceSource()
    source.start(lambda pcm: None)
    source.stop()
    assert source.capture_rate == 48_000
    sd = sys.modules["sounddevice"]
    sd.checked.clear()

    set_cards(monkeypatch, PI_CARDS_UNPLUGGED)
    with pytest.raises(AudioFormatError, match="card2"):
        source.start(lambda pcm: None)
    assert len(streams) == 1, "기억한 값으로 스트림을 또 만들었다"
    assert sd.checked == []


def test_같은_번호로_다시_꽂으면_재시작_없이_다음_열기에서_연다(monkeypatch, caplog):
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS_UNPLUGGED)
    source = DeviceSource()
    with pytest.raises(AudioFormatError):
        source.start(lambda pcm: None)

    set_cards(monkeypatch, PI_CARDS)
    with caplog.at_level(logging.INFO, logger="device.alsa_card"):
        source.start(lambda pcm: None)
    assert streams[-1].started and streams[-1].kwargs["device"] == 1
    assert any("마이크 카드가 돌아왔다" in r.getMessage() for r in caplog.records)


def test_다른_번호로_돌아오면_막고_다시_켜라고_알린다(monkeypatch):
    # PortAudio 목록은 hw:2,0 을 쥐고 있다. hw:3 은 그 목록에 없다 - 다시 읽지 않기로 했다 (alsa_card.py 머리)
    streams = fake_sounddevice(monkeypatch, cards=PI_CARDS_MOVED)
    with pytest.raises(AudioFormatError, match="card3 로 돌아왔는데.*다시 켜야"):
        DeviceSource().start(lambda pcm: None)
    assert streams == []


def test_값을_고르는_사이에_빠지면_스트림을_만들기_전에_한_번_더_본다(monkeypatch):
    """처음 여는 회차에는 값을 묻는 데 파이에서 62ms 가 든다. 그 사이에 빠진 경우."""
    # 32000 · 48000 둘 다 받는 카드. 32000 을 받는다고 답한 직후에 빠진다
    streams = fake_sounddevice(monkeypatch, rates=(32_000, 48_000), cards=PI_CARDS)
    sd = sys.modules["sounddevice"]
    real_check = sd.check_input_settings

    def check_then_unplug(**kwargs):
        real_check(**kwargs)
        if kwargs["samplerate"] == 32_000:
            set_cards(monkeypatch, PI_CARDS_UNPLUGGED)

    sd.check_input_settings = check_then_unplug
    with pytest.raises(A.CardGoneError, match="card2"):
        DeviceSource().start(lambda pcm: None)
    assert streams == []
    assert [rate for _, rate in sd.checked] == [16_000, 32_000], (
        "빠진 것을 본 뒤에 다음 값(48000)을 또 물었다 - 빠진 카드에 PortAudio 를 또 부른 것이다"
    )


# 가짜 sounddevice. 카드 2 가 없을 때 스트림을 만들면 PortAudio 처럼 abort 한다.
# ⚠️ 흉내다. 진짜 PortAudio 가 어느 줄에서 왜 assert 에 닿는지는 이 시험이 보이지 않는다.
_ABORTING_FAKE = r"""
import os, sys, types
sys.path.insert(0, sys.argv[1])
import device.alsa_card as C
cards = {"text": sys.argv[2]}
C._read_cards_text = lambda: cards["text"]

def card2_present():
    return " 2 [" in cards["text"]

class Stream:
    def __init__(self, **kw): pass
    def start(self): pass
    def stop(self): pass
    def close(self): pass

def RawInputStream(**kw):
    if not card2_present():
        os.write(2, b"Assertion `self->capture.nfds || self->playback.nfds' failed.\n")
        os.abort()
    return Stream(**kw)

def check_input_settings(*, device, samplerate, channels, dtype):
    if not card2_present() or samplerate != 48000:
        raise ValueError("Error querying device")

sd = types.ModuleType("sounddevice")
sd.RawInputStream = RawInputStream
sd.check_input_settings = check_input_settings
sd.query_devices = lambda device=None, kind=None: (
    [{"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1, "hostapi": 0}]
    if device is None else {"name": "USB Audio Device: - (hw:2,0)", "max_input_channels": 1, "hostapi": 0})
sd.query_hostapis = lambda i=None: {"name": "ALSA"}
sd.default = types.SimpleNamespace(device=[-1, -1])
sys.modules["sounddevice"] = sd

from device.audio_in import AudioFormatError, DeviceSource, MicInput
mic = MicInput(DeviceSource(), on_block=lambda pcm: None)
mic.open(); mic.close()                 # 카드가 있을 때 한 번 연다. 48000 을 기억한다
cards["text"] = sys.argv[3]             # 카드를 뺀다
try:
    mic.open()
except AudioFormatError as e:
    print("예외로 끝났다:", e)
print("살아 있다")
"""


def test_카드가_빠진_채로_열어도_프로세스가_산다():
    out = subprocess.run(
        [sys.executable, "-c", _ABORTING_FAKE, str(REPO_ROOT / "backend"), PI_CARDS, PI_CARDS_UNPLUGGED],
        capture_output=True, text=True, timeout=30,
    )
    assert out.returncode == 0, f"프로세스가 죽었다 (종료 코드 {out.returncode})\n{out.stderr[-800:]}"
    assert "예외로 끝났다" in out.stdout and "살아 있다" in out.stdout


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


# --- 열린 스트림 수와 PortAudio 락 (S15P31E111-218) -----------------------------------


def test_마이크_스트림을_열고_닫으면_열린_스트림_수가_오르내린다(monkeypatch):
    fake_sounddevice(monkeypatch, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    source = DeviceSource(portaudio=pa)
    source.start(lambda pcm: None)
    assert pa.streams == 1
    source.stop()
    assert pa.streams == 0


def test_표본율을_고르다_실패한_마이크_스트림은_세지_않는다(monkeypatch):
    """처음 여는 회차는 16000 · 32000 을 열어 보고 실패한 뒤 48000 에서 멎는다 (파이). 실패한 것은 남지 않는다."""
    streams = fake_sounddevice(monkeypatch, fail_first=2, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    source = DeviceSource(portaudio=pa)
    source.start(lambda pcm: None)
    assert len(streams) == 3 and pa.streams == 1
    source.stop()
    assert pa.streams == 0


def test_마이크_열기는_PortAudio_락을_쥔다(monkeypatch):
    fake_sounddevice(monkeypatch, cards=PI_CARDS)
    pa = alsa_card.PortAudio()
    source = DeviceSource(portaudio=pa)
    opened = threading.Event()
    with pa.lock:
        t = threading.Thread(target=lambda: (source.start(lambda pcm: None), opened.set()))
        t.start()
        assert not opened.wait(0.1), "감시 스레드가 목록을 다시 읽는 중에 마이크 스트림을 만들면 안 된다"
    assert opened.wait(1.0)
    t.join(1.0)
    source.stop()
